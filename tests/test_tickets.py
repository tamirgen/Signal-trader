"""Tests for the trade-ticket executor. No network: the broker is a fake that records orders. Run: python -m unittest -v"""
import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import common  # noqa: E402
import execute_tickets as et  # noqa: E402
import sleeve  # noqa: E402

sleeve.LEDGER_PATH = Path(tempfile.mkdtemp()) / "ledger.json"      # tests never touch the real ledger

D = dt.date.fromisoformat
RULES = {**common.load_rules(), "contest": {"start_date": "2026-12-01", "days": 60}, "risk": {}}   # the old $100K contest settings, independent of the live rules
GOOD = {"asset_class": "us_equity", "tradable": True, "status": "active", "exchange": "NASDAQ", "name": "Apple Inc.",
        "shortable": True, "easy_to_borrow": True, "fractionable": True}


def ticket(**kw):
    t = {"id": "20261201-0935-01", "action": "buy", "symbol": "AAPL", "usd": 10_000, "source": "signal",
         "reason": "Strong demand signal in two sources", "sanity": "About 25x earnings, near its 5-year average; a 15% drop is plausible.", "date": "2026-12-01", "file": "x.yaml"}
    t.update(kw)
    return t


def state(positions=(), halt=None, equity=100_000.0):
    return {"account": {"equity": equity}, "halt": halt,
            "positions": [{"symbol": s, "side": side, "qty": q, "value": v if side == "long" else -v} for s, side, q, v in positions]}


class Broker:
    def __init__(self, open_=True, fail=False):
        self.orders, self.open_, self.fail = [], open_, fail

    def get_clock(self):
        return SimpleNamespace(is_open=self.open_)

    def submit_order(self, req):
        if self.fail:
            from alpaca.common.exceptions import APIError
            raise APIError('{"message":"insufficient buying power"}')
        self.orders.append(req)
        return SimpleNamespace(status=SimpleNamespace(value="accepted"))


def run(tickets, broker=None, st=None, paper=True, today="2026-12-01", price=200.0, asset=GOOD, existing=None):
    broker = broker or Broker()
    import sleeve
    with __import__("unittest").mock.patch.object(sleeve, "append_flow", lambda *a, **k: None):   # never write the real ledger
        res = _run(broker, tickets, st, paper, today, price, asset, existing)
    return broker, res


def _run(broker, tickets, st, paper, today, price, asset, existing):
    res = et.run(broker, RULES, tickets, D(today), paper, state=st or state(), price_fn=lambda s: price,
                 asset_fn=lambda s: asset, fetch=lambda tc, coid: (existing or {}).get(coid))
    return res


class Validate(unittest.TestCase):
    def test_a_good_ticket_is_valid(self):
        self.assertIsNone(et.validate(ticket()))
        self.assertIsNone(et.validate(ticket(usd=None, shares=10)))
        self.assertIsNone(et.validate(ticket(action="sell", usd=None, shares="all")))

    def test_bad_tickets_are_described(self):
        self.assertIn("sanity", et.validate(ticket(sanity="")))
        self.assertIsNone(et.validate(ticket(action="sell", sanity="")))             # closing needs no valuation line
        for kw, word in [({"reason": "short"}, "reason"), ({"id": "a b"}, "id"), ({"action": "borrow"}, "action"),
                         ({"symbol": "aapl"}, "ticker"), ({"source": "gut"}, "source"), ({"date": "tomorrow"}, "date"),
                         ({"usd": 5, "shares": 5}, "exactly one"), ({"usd": None, "shares": None}, "exactly one"),
                         ({"usd": -5}, "positive"), ({"usd": None, "shares": "all"}, "only for sell"),
                         ({"usd": None, "shares": "lots", "action": "sell"}, "positive")]:
            self.assertIn(word, et.validate(ticket(**kw)) or "", kw)

    def test_stale_after_one_day(self):
        self.assertFalse(et.is_stale(ticket(), D("2026-12-02")))
        self.assertTrue(et.is_stale(ticket(), D("2026-12-03")))

    def test_tickets_load_from_yaml_and_invalid_yaml_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.yaml").write_text("date: 2026-12-01\ntickets:\n  - {id: abcd1234, action: buy, symbol: AAPL, usd: 100, source: news, reason: a long enough reason}\n")
            (Path(d) / "b.yaml").write_text("tickets: [unclosed")
            (Path(d) / "README.md").write_text("ignored")
            ts = et.load_tickets(Path(d))
            self.assertEqual(len(ts), 2)
            self.assertEqual(ts[0]["date"], "2026-12-01")                    # the file's date is the default
            self.assertIn("YAML", et.validate(ts[1]))


class PlanOrder(unittest.TestCase):
    def test_buys(self):
        o, p = et.plan_order(ticket(), 200.0, 0.0, GOOD)
        self.assertEqual((o["side"], o["notional"], o["qty"]), ("buy", 10_000.0, None))
        o, _ = et.plan_order(ticket(), 200.0, 0.0, {**GOOD, "fractionable": False})
        self.assertEqual((o["qty"], o["notional"]), (50.0, None))                      # whole shares only
        self.assertIn("whole share", et.plan_order(ticket(usd=100), 200.0, 0.0, {**GOOD, "fractionable": False})[1])
        self.assertIn("cover", et.plan_order(ticket(), 200.0, -5.0, GOOD)[1])

    def test_sells(self):
        o, _ = et.plan_order(ticket(action="sell", usd=None, shares="all"), 200.0, 7.5, GOOD)
        self.assertEqual((o["side"], o["qty"]), ("sell", 7.5))
        o, _ = et.plan_order(ticket(action="sell", usd=1_000), 200.0, 7.5, GOOD)
        self.assertEqual(o["qty"], 5.0)
        o, _ = et.plan_order(ticket(action="sell", usd=99_999), 200.0, 7.5, GOOD)
        self.assertEqual(o["qty"], 7.5)                                                 # never more than held
        self.assertIn("no long", et.plan_order(ticket(action="sell"), 200.0, 0.0, GOOD)[1])

    def test_shorts_and_covers_use_whole_shares(self):
        o, _ = et.plan_order(ticket(action="short", usd=1_050), 200.0, 0.0, GOOD)
        self.assertEqual((o["side"], o["qty"]), ("sell", 5.0))
        self.assertIn("sell it first", et.plan_order(ticket(action="short"), 200.0, 3.0, GOOD)[1])
        o, _ = et.plan_order(ticket(action="cover", usd=None, shares="all"), 200.0, -12.0, GOOD)
        self.assertEqual((o["side"], o["qty"]), ("buy", 12.0))
        o, _ = et.plan_order(ticket(action="cover", usd=99_999), 200.0, -12.0, GOOD)
        self.assertEqual(o["qty"], 12.0)
        self.assertIn("no short", et.plan_order(ticket(action="cover"), 200.0, 0.0, GOOD)[1])


class Run(unittest.TestCase):
    def test_dry_run_sends_nothing(self):
        b, res = run([ticket()], paper=False)
        self.assertEqual((len(b.orders), res[0]["status"]), (0, "dry run"))

    def test_paper_run_sends_one_order_with_a_stable_id(self):
        b, res = run([ticket()])
        self.assertEqual(res[0]["status"], "sent")
        self.assertEqual((len(b.orders), b.orders[0].client_order_id, b.orders[0].symbol), (1, "tkt-20261201-0935-01", "AAPL"))

    def test_a_ticket_never_runs_twice(self):
        b, res = run([ticket()], existing={"tkt-20261201-0935-01": object()})
        self.assertEqual((len(b.orders), res[0]["status"]), (0, "already"))

    def test_stale_and_invalid_tickets_are_not_sent(self):
        b, res = run([ticket(), ticket(id="bad id")], today="2026-12-05")
        self.assertEqual(sorted(r["status"] for r in res), ["invalid", "stale"])
        self.assertEqual(len(b.orders), 0)

    def test_market_closed_means_wait(self):
        b, res = run([ticket()], broker=Broker(open_=False))
        self.assertEqual((res[0]["status"], len(b.orders)), ("waiting", 0))

    def test_risk_limits_refuse_oversized_orders(self):
        b, res = run([ticket(usd=25_000)])
        self.assertEqual(res[0]["status"], "refused")
        self.assertIn("20% of equity", res[0]["note"])
        self.assertEqual(len(b.orders), 0)

    def test_tickets_in_one_run_see_each_other(self):
        b, res = run([ticket(id="aaaa0001", usd=15_000), ticket(id="aaaa0002", usd=15_000)])
        self.assertEqual([r["status"] for r in res], ["sent", "refused"])               # second would make AAPL 30% of equity

    def test_halt_blocks_new_risk_but_never_reductions(self):
        st = state(positions=[("AAPL", "long", 50, 10_000)], halt="down 6.0% today")
        b, res = run([ticket(id="aaaa0001"), ticket(id="aaaa0002", action="sell", usd=None, shares="all")], st=st)
        self.assertEqual([r["status"] for r in res], ["refused", "sent"])
        self.assertIn("halted", res[0]["note"])
        self.assertEqual(b.orders[0].side.value, "sell")

    def test_short_requires_a_borrowable_stock(self):
        b, res = run([ticket(action="short", usd=5_000)], asset={**GOOD, "easy_to_borrow": False})
        self.assertEqual(res[0]["status"], "refused")
        b, res = run([ticket(action="short", usd=5_000)])
        self.assertEqual((res[0]["status"], b.orders[0].qty, b.orders[0].side.value), ("sent", 25.0, "sell"))

    def test_the_benchmark_fund_is_refused(self):
        b, res = run([ticket(symbol="SPY")])
        self.assertEqual(res[0]["status"], "refused")
        self.assertEqual(len(b.orders), 0)

    def test_unknown_price_or_asset_is_refused(self):
        b = Broker()
        res = et.run(b, RULES, [ticket()], D("2026-12-01"), True, state=state(), price_fn=lambda s: None,
                     asset_fn=lambda s: GOOD, fetch=lambda tc, c: None)
        self.assertEqual(res[0]["status"], "refused")
        res = et.run(b, RULES, [ticket()], D("2026-12-01"), True, state=state(), price_fn=lambda s: 200.0,
                     asset_fn=lambda s: (_ for _ in ()).throw(RuntimeError("no such asset")), fetch=lambda tc, c: None)
        self.assertIn("no asset information", res[0]["note"])
        self.assertEqual(len(b.orders), 0)

    def test_order_count_limit_defers_the_rest(self):
        ts = [ticket(id=f"bbbb{i:04d}", usd=1_000, symbol="AAPL") for i in range(14)]
        b, res = run(ts, price=200.0)
        self.assertEqual(len(b.orders), 12)
        self.assertEqual([r["status"] for r in res].count("deferred"), 2)

    def test_broker_rejection_is_reported_not_raised(self):
        b, res = run([ticket()], broker=Broker(fail=True))
        self.assertEqual(res[0]["status"], "rejected")
        self.assertIn("broker", res[0]["note"])


class Guards(unittest.TestCase):
    def test_the_executor_uses_the_paper_guards(self):
        text = (Path(__file__).resolve().parents[1] / "execute_tickets.py").read_text()
        self.assertIn("assert_paper(tc)", text)
        self.assertIn("connect_alpaca(require=paper)", text)


if __name__ == "__main__":
    unittest.main()
