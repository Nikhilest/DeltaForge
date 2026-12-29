import unittest
from collections import Counter
from contextlib import closing

from engine import Change, View
from reference import Reference
from workload import FIXTURE, workload


class ViewTests(unittest.TestCase):
    def test_fixture(self):
        view = View(100)
        expected = [{}, {}, {}, {3: 2}, {3: 4}, {3: 6}, {3: 6, 4: 2},
                    {3: 3, 4: 1}, {3: 2, 4: 1}, {}]
        for event, counts in zip(FIXTURE, expected, strict=True):
            view.apply(event)
            self.assertEqual(view.snapshot(), counts)

    def test_invalid_delete_preserves_state(self):
        view = View(100)
        for event in FIXTURE[:7]:
            view.apply(event)
        for table, value in (("orders", 98), ("orders", 101), ("products", 5)):
            with self.assertRaises(ValueError):
                view.apply(Change(table, 7, value, -1))
            self.assertEqual(view.snapshot(), {3: 6, 4: 2})
        for event in reversed(FIXTURE[:7]):
            view.apply(Change(event.table, event.product, event.value, -1))
        self.assertFalse(view.orders or view.qualified or view.products or view.groups)

    def test_invalid_input(self):
        for args in (("other", 1, 2, 1), ("orders", 1, None, 1), ("products", 1, 2, 0),
                     ("orders", True, 3, 1), ("orders", 1, 2**63, -1)):
            with self.assertRaises(ValueError):
                Change(*args)

    def test_order_independence(self):
        for events in (FIXTURE[:7], reversed(FIXTURE[:7])):
            view = View(100)
            for event in events:
                view.apply(event)
            self.assertEqual(view.snapshot(), {3: 6, 4: 2})

    def test_randomized_sqlite_equivalence(self):
        for seed in range(32):
            minimum = (50, 100, 151, 75)[seed % 4]
            initial, updates = workload(seed, 50, 300, 1 + seed % 11, skew=bool(seed % 2))
            view = View(minimum)
            with closing(Reference(minimum)) as oracle:
                for step, event in enumerate(initial + updates):
                    before = Counter(view.snapshot())
                    delta = view.apply(event)
                    oracle.apply(event)
                    expected = oracle.snapshot()
                    self.assertEqual(view.snapshot(), expected, (seed, step, event))
                    before.update(delta)
                    self.assertEqual(dict(+before), expected, (seed, step, event))
                    self.assertTrue(all(n >= 0 for n in before.values()))

    def test_snapshot_is_independent(self):
        view = View(100)
        for event in FIXTURE[:4]:
            view.apply(event)
        view.snapshot().clear()
        self.assertEqual(view.snapshot(), {3: 2})


if __name__ == "__main__":
    unittest.main()
