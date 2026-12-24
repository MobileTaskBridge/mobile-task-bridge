"""Exercise the GMA buyer's database reader without Docker."""

import json
import runpy
import unittest
from pathlib import Path
from unittest.mock import Mock

from mtb.runtime.gma_mall import mall_pair, mall_state


class MallTest(unittest.TestCase):
    def setUp(self):
        self.owner = dict(owner_id=22, products=84, orders=0)
        self.empty = dict(self.owner, cart=[], addresses=[])
        self.item = dict(product=94, sku=291, name="iPhone 17 Pro", quantity=2)
        self.judge = runpy.run_path(
            str(Path(__file__).resolve().parents[1] / "examples/gma-mall/judge.py")
        )["judge"]

    def test_reader_filters_by_active_member_and_separates_address_rows(self):
        data = dict(
            name="Alex",
            phone="000",
            default=1,
            province="P",
            city="C",
            region="D",
            detail="42",
        )
        stack = Mock()
        stack.exec.return_value = "\n".join(
            map(json.dumps, [self.owner, self.item, data])
        )
        state = mall_state(stack)
        self.assertEqual(state, dict(self.owner, cart=[self.item], addresses=[data]))
        query = stack.exec.call_args.kwargs["stdin"]
        self.assertIn(b"username='owner' AND status=1", query)
        self.assertEqual(query.count(b"member_id=@uid"), 3)
        self.assertIn(b"delete_status=0", query)
        mall_pair(self.empty, state)

    def test_owner_cart_and_address_integrity(self):
        for change in (
            dict(owner_id=23),
            dict(products=0),
            dict(orders=True),
            dict(cart=None),
            dict(cart=[dict(self.item, quantity=True)]),
            dict(cart=[dict(self.item, sku=None)]),
            dict(addresses=[{"default": 2}]),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                mall_pair(self.empty, dict(self.empty, **change))
        with self.assertRaises(ValueError):
            mall_pair(dict(self.empty, cart=[self.item]), self.empty)

    def test_only_target_sku_quantity_and_no_orders(self):
        before = {"gma/mall": self.empty}

        def accepted(cart, orders=0):
            after = {"gma/mall": dict(self.empty, cart=cart, orders=orders)}
            mall_pair(self.empty, after["gma/mall"])
            return all(self.judge(before, after, None, None, None).values())

        self.assertTrue(accepted([self.item]))
        self.assertFalse(accepted([self.item], 1))
        self.assertFalse(accepted([self.item, dict(self.item, sku=292)]))
        for change in (
            dict(product=95),
            dict(sku=292),
            dict(quantity=1),
            dict(name="iPhone 16 Pro"),
        ):
            with self.subTest(change=change):
                self.assertFalse(accepted([dict(self.item, **change)]))
