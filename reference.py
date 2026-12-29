"""Independent SQLite baseline. Every snapshot executes the complete query."""
import sqlite3

from engine import Change

QUERY = """
SELECT p.value, COUNT(*)
FROM orders AS o
JOIN products AS p ON o.product = p.product
WHERE o.value >= ?
GROUP BY p.value
"""


class Reference:
    def __init__(self, minimum: int):
        self.minimum = minimum
        self.db = sqlite3.connect(":memory:")
        for table in ("orders", "products"):
            self.db.execute(f"CREATE TABLE {table} (product INTEGER NOT NULL, value INTEGER NOT NULL)")
            self.db.execute(f"CREATE INDEX {table}_lookup ON {table}(product, value)")

    def apply(self, change: Change):
        # Change validates the table name. Bind all data values separately.
        table = change.table
        row = (change.product, change.value)
        if change.weight == 1:
            self.db.execute(f"INSERT INTO {table} VALUES (?, ?)", row)
        else:
            cursor = self.db.execute(
                f"DELETE FROM {table} WHERE rowid = ("
                f"SELECT rowid FROM {table} WHERE product = ? AND value = ? LIMIT 1)", row
            )
            if cursor.rowcount != 1:
                raise ValueError("missing row")

    def snapshot(self) -> dict[int, int]:
        return dict(self.db.execute(QUERY, (self.minimum,)))

    def close(self):
        self.db.close()
