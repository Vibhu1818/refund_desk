"""Commit a simulated refund and its decision record in one SQLite transaction."""
import sqlite3

from policy import decide

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY, status TEXT NOT NULL,
    paid INTEGER NOT NULL, refunded INTEGER NOT NULL DEFAULT 0,
    CHECK (refunded >= 0 AND refunded <= paid)
);
CREATE TABLE IF NOT EXISTS decisions (
    ticket TEXT PRIMARY KEY, order_id TEXT NOT NULL, amount INTEGER NOT NULL,
    outcome TEXT NOT NULL, reason TEXT NOT NULL,
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def initialize(db):
    db.executescript(SCHEMA)
    with db:
        db.executemany("INSERT OR IGNORE INTO orders(id,status,paid) VALUES (?,?,?)",
                       [("A100", "paid", 12000), ("B200", "paid", 2500),
                        ("C300", "pending", 8000)])


def submit(db, ticket, order_id, amount):
    if not isinstance(ticket, str) or not ticket.strip():
        raise ValueError("Provide a nonempty ticket ID")
    if not isinstance(order_id, str) or not order_id.strip():
        raise ValueError("Provide a nonempty order ID")
    if type(amount) is not int or not 0 < amount <= 10**12:
        raise ValueError("Use a positive whole-rupee amount up to one trillion")
    # Lock before reading the balance so concurrent requests see the latest refund.
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT * FROM decisions WHERE ticket=?", (ticket,)).fetchone()
        if old:
            if (old["order_id"], old["amount"]) != (order_id, amount):
                raise ValueError("Ticket ID already belongs to a different proposal")
            return old["outcome"], old["reason"], True
        order = db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        outcome, reason = decide(order, amount)
        if outcome == "ALLOW":
            db.execute("UPDATE orders SET refunded=refunded+? WHERE id=?", (amount, order_id))
        db.execute("INSERT INTO decisions(ticket,order_id,amount,outcome,reason) VALUES (?,?,?,?,?)",
                   (ticket, order_id, amount, outcome, reason))
        return outcome, reason, False


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    initialize(db)
    return db
