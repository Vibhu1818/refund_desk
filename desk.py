"""Run the refund desk locally with Python's standard library."""
import argparse
from contextlib import closing
from html import escape
from pathlib import Path

from ledger import connect, submit

DEMO = [
    ("CASE-01", "A100", 3000),
    ("CASE-02", "A100", 2500),
    ("CASE-03", "B200", 3000),
    ("CASE-04", "C300", 1000),
    ("CASE-01", "A100", 3000),
]


def propose(db, ticket, order, amount):
    outcome, reason, replay = submit(db, ticket, order, amount)
    suffix = " (previous decision returned)" if replay else ""
    print(f"{ticket} | {order} | INR {amount:,} | {outcome} | {reason}{suffix}")


def report(db, path):
    records = db.execute("SELECT * FROM decisions ORDER BY rowid DESC").fetchall()
    counts = {key: sum(row["outcome"] == key for row in records)
              for key in ("ALLOW", "REVIEW", "DENY")}
    rows = []
    for record in records:
        values = [record["ticket"], record["order_id"], f'{record["amount"]:,}',
                  record["outcome"], record["reason"], record["created"]]
        rows.append("<tr>" + "".join(f"<td>{escape(value)}</td>" for value in values) + "</tr>")
    body = "".join(rows) or '<tr><td colspan="6">No proposals recorded yet.</td></tr>'
    summary = " · ".join(f"{total} {label.lower()}" for label, total in counts.items())
    path.write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Refund Desk | Decision report</title>
<style>body{{font:16px/1.5 system-ui;color:#18342e;background:#f5f7f3;margin:5vw}}
h1{{font:normal 3rem Georgia;margin-bottom:0}}section{{overflow-x:auto}}
table{{border-collapse:collapse;background:white;width:100%}}td,th{{padding:.85rem;text-align:left;
border-bottom:1px solid #ccd7d1}}th{{background:#234c42;color:white}}</style>
<main><h1>Refund decisions</h1><p>{summary}</p><section><table>
<thead><tr><th>Ticket</th><th>Order</th><th>INR</th><th>Decision</th><th>Reason</th>
<th>Recorded (UTC)</th></tr></thead><tbody>{body}</tbody></table></section></main></html>""",
                    encoding="utf-8")
    print(f"Open {path.resolve()} in your browser")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="desk.sqlite3", help="SQLite ledger path")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="Replay five simulated agent proposals")
    commands.add_parser("orders", help="Inspect order balances")
    request = commands.add_parser("propose", help="Submit one simulated agent tool call")
    request.add_argument("ticket")
    request.add_argument("order")
    request.add_argument("amount", type=int, help="Whole INR")
    commands.add_parser("report", help="Write report.html in the current folder")
    args = parser.parse_args()
    with closing(connect(args.db)) as db:
        if args.command == "demo":
            for item in DEMO:
                propose(db, *item)
        elif args.command == "propose":
            try:
                propose(db, args.ticket, args.order, args.amount)
            except ValueError as error:
                parser.error(str(error))
        elif args.command == "report":
            report(db, Path("report.html"))
        else:
            for row in db.execute("SELECT * FROM orders ORDER BY id"):
                print(f'{row["id"]} | {row["status"]} | order value INR {row["paid"]:,} | '
                      f'refunded INR {row["refunded"]:,}')


if __name__ == "__main__":
    main()
