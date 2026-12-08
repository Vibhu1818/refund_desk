import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

from ledger import connect, submit


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "test.sqlite3"
        self.db = connect(self.path)
        self.addCleanup(self.db.close)

    def decision(self, ticket, order, amount):
        return submit(self.db, ticket, order, amount)[0]

    def refunded(self):
        return self.db.execute("SELECT refunded FROM orders WHERE id='A100'").fetchone()[0]

    def test_limit_is_inclusive(self):
        self.assertEqual(self.decision("1", "A100", 5000), "ALLOW")
        self.assertEqual(self.refunded(), 5000)

    def test_split_requests_trigger_review(self):
        self.decision("1", "A100", 3000)
        self.assertEqual(self.decision("2", "A100", 2500), "REVIEW")
        self.assertEqual(self.refunded(), 3000)

    def test_unpaid_unknown_and_over_balance(self):
        for order in ("C300", "missing", "B200"):
            with self.subTest(order=order):
                self.assertEqual(self.decision(order, order, 2501), "DENY")

    def test_remaining_balance_after_refund(self):
        self.decision("1", "B200", 2000)
        self.assertEqual(self.decision("2", "B200", 501), "DENY")

    def test_duplicate_survives_restart(self):
        self.decision("1", "A100", 4000)
        with closing(connect(self.path)) as reopened:
            self.assertTrue(submit(reopened, "1", "A100", 4000)[2])
        self.assertEqual(self.refunded(), 4000)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM decisions").fetchone()[0], 1)

    def test_conflicting_ticket(self):
        self.decision("1", "A100", 1000)
        with self.assertRaises(ValueError):
            self.decision("1", "A100", 2000)
        self.assertEqual(self.refunded(), 1000)

    def test_invalid_input(self):
        for amount in (0, -1, 1.5, True):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                self.decision("1", "A100", amount)

    def test_overlapping_requests(self):
        gate = Barrier(2)

        def worker(ticket):
            with closing(connect(self.path)) as db:
                gate.wait(timeout=5)
                return submit(db, ticket, "A100", 3000)[0]

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(worker, ("1", "2")))
        self.assertCountEqual(outcomes, ["ALLOW", "REVIEW"])
        self.assertEqual(self.refunded(), 3000)
