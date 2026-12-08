"""Evaluate a proposed refund using facts from the order ledger."""

AUTO_LIMIT = 5000  # Whole rupees for this demo. This limit applies per order.


def decide(order, amount):
    if order is None:
        return "DENY", "Order is unknown"
    if order["status"] != "paid":
        return "DENY", "Order has no settled payment"
    available = order["paid"] - order["refunded"]
    if amount > available:
        return "DENY", "Request exceeds the remaining paid balance"
    if order["refunded"] + amount > AUTO_LIMIT:
        return "REVIEW", "Cumulative refund would exceed the automatic limit"
    return "ALLOW", "Paid order with enough balance and within the automatic limit"
