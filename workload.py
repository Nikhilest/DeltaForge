"""Deterministic synthetic fixtures. No real customer data."""
from random import Random

from engine import Change

FIXTURE = (
    Change("orders", 7, 100, 1),
    Change("orders", 7, 100, 1),
    Change("orders", 7, 99, 1),
    Change("products", 7, 3, 1),
    Change("products", 7, 3, 1),
    Change("products", 7, 3, 1),
    Change("products", 7, 4, 1),
    Change("orders", 7, 100, -1),
    Change("products", 7, 3, -1),
    Change("orders", 7, 100, -1),
)


def workload(seed, initial, updates, keys, skew=False):
    """Return a preload and an ordered stream with valid single-copy deletes."""
    rng = Random(seed)
    live = {"orders": [], "products": []}
    events = []
    for step in range(initial + updates):
        table = "orders" if rng.random() < 0.8 else "products"
        rows = live[table]
        if step >= initial and rows and rng.random() < 0.45:
            index = rng.randrange(len(rows))
            product, value = rows[index]
            rows[index] = rows[-1]
            rows.pop()
            events.append(Change(table, product, value, -1))
        else:
            product = 0 if skew and rng.random() < 0.5 else rng.randrange(keys)
            value = rng.randrange(50, 151) if table == "orders" else rng.randrange(16)
            rows.append((product, value))
            events.append(Change(table, product, value, 1))
    return events[:initial], events[initial:]
