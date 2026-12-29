"""Single-writer maintenance of a filtered, two-table grouped count."""
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class Change:
    table: str
    product: int
    value: int  # order amount or product category
    weight: int  # exactly one insertion (+1) or deletion (-1)

    def __post_init__(self):
        if self.table not in ("orders", "products"):
            raise ValueError("expected orders or products")
        for number in (self.product, self.value, self.weight):
            if type(number) is not int or not -(2**63) <= number < 2**63:
                raise ValueError("expected signed 64-bit integers")
        if self.weight not in (-1, 1):
            raise ValueError("weight must be +1 or -1")


class View:
    def __init__(self, minimum: int):
        if type(minimum) is not int or not -(2**63) <= minimum < 2**63:
            raise ValueError("expected a signed 64-bit minimum")
        self.minimum = minimum
        self.orders = Counter()  # (product, amount) -> copies, including filtered rows
        self.qualified = Counter()  # product -> number of qualifying orders
        self.products = {}  # product -> Counter(category -> copies)
        self.groups = Counter()  # category -> joined row count

    def apply(self, change: Change) -> dict[int, int]:
        """Return signed count changes by category. Reject missing deletes before mutation."""
        key, value, weight = change.product, change.value, change.weight
        if change.table == "orders":
            row = (key, value)
            if self.orders[row] + weight < 0:
                raise ValueError("missing order")
            self.orders[row] += weight
            if not self.orders[row]:
                del self.orders[row]
            if value < self.minimum:
                return {}
            self.qualified[key] += weight
            if not self.qualified[key]:
                del self.qualified[key]
            delta = {category: weight * copies
                     for category, copies in self.products.get(key, {}).items()}
        else:
            bucket = self.products.get(key, Counter())
            if bucket[value] + weight < 0:
                raise ValueError("missing product")
            bucket[value] += weight
            if not bucket[value]:
                del bucket[value]
            if bucket:
                self.products[key] = bucket
            else:
                del self.products[key]
            contribution = weight * self.qualified[key]
            delta = {value: contribution} if contribution else {}

        for category, amount in delta.items():
            self.groups[category] += amount
            if not self.groups[category]:
                del self.groups[category]
        return delta

    def snapshot(self) -> dict[int, int]:
        return dict(self.groups)
