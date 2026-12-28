import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

from _load import load, ROOT, FIX

ticket = load("trader-broker", "ticket")
check = load("trader-risk", "check")
journal = load("trader-broker", "journal")

CFG_PATH = os.path.join(ROOT, "trader-budget", "config.example.json")
ORDERS_PATH = os.path.join(FIX, "trader-risk", "orders-tsla.json")
DAY = "2026-10-19"


def run(tool, argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = tool.main(argv)
    return code, out.getvalue(), err.getvalue()


def entry(sym, qty, day=DAY, at="10:15", max_loss=46.88, stop=358.32, paper=True, plain=""):
    """The two records ticket.py writes for an approved and placed buy."""
    base = {"at": "%sT%s:00-04:00" % (day, at), "date": day, "fingerprint": "%s-%s-%s" % (sym, day, at),
            "symbol": sym, "side": "buy", "kind": "entry", "max_loss": max_loss, "stop": stop, "plain": plain}
    if qty is not None:
        base["qty"] = str(qty)
    return [dict(base, status="approved", reply="yes", paper=paper), dict(base, status="placed")]


def fill(sym, side, qty, price, day=DAY):
    return {"at": day + "T12:00:00-04:00", "date": day, "status": "filled", "symbol": sym, "side": side,
            "qty": str(qty), "price": price}


def build(records, cfg=None, old=None, today=DAY):
    return journal.build(records, cfg or {}, old, today)


def status(t):
    return {r["rule"]: r["status"] for r in t["rules"]}


class GainsAndLosses(unittest.TestCase):
    def test_a_win_at_the_target(self):
        (t,), w = build(entry("TSLA", 8) + [fill("TSLA", "buy", 8, 364.18), fill("TSLA", "sell", 8, 370.04)])
        self.assertEqual((t["id"], t["pnl"], t["r"], t["verdict"], w), ("TSLA-2026-10-19", 46.88, 1.0, "kept", []))
        self.assertEqual(set(status(t)), {"yes", "stop", "max loss", "daily loss", "trades", "window", "flat"})

    def test_a_loss_at_the_stop(self):
        (t,), _ = build(entry("TSLA", 8) + [fill("TSLA", "buy", 8, 364.18), fill("TSLA", "sell", 8, 358.32)])
        self.assertEqual((t["pnl"], t["r"], t["verdict"]), (-46.88, -1.0, "kept"))

    def test_partial_fills_make_one_trade(self):
        (t,), _ = build(entry("TSLA", 8) + [
            fill("TSLA", "buy", 5, 364), fill("TSLA", "buy", 3, 365), fill("TSLA", "sell", 4, 370),
            fill("TSLA", "sell", 4, 360)])
        self.assertEqual((t["shares"], t["pnl"], t["verdict"]), (8.0, 5.0, "kept"))

    def test_an_open_trade_has_no_gain_yet(self):
        (t,), _ = build(entry("TSLA", 8) + [fill("TSLA", "buy", 8, 364), fill("TSLA", "sell", 3, 370)])
        self.assertEqual((t["pnl"], t["closed"], t["shares_open"], t["verdict"]), (None, None, 5.0, "pending"))
        self.assertEqual(journal.totals([t])["closed"], 0)

    def test_two_trades_on_one_symbol_the_same_day(self):
        ts, _ = build(entry("KO", 1) + [fill("KO", "buy", 1, 70), fill("KO", "sell", 1, 71)]
                      + entry("KO", 1, at="11:00") + [fill("KO", "buy", 1, 72), fill("KO", "sell", 1, 71.5)])
        self.assertEqual([(t["id"], t["pnl"], t["verdict"]) for t in ts],
                         [("KO-2026-10-19", 1.0, "kept"), ("KO-2026-10-19-2", -0.5, "kept")])

    def test_a_backfilled_day_is_put_in_order(self):
        (t,), w = build([fill("KO", "sell", 1, 71, "2026-10-20"), fill("KO", "buy", 1, 70)])
        self.assertEqual((t["opened"], t["closed"], t["pnl"], w), (DAY, "2026-10-20", 1.0, []))

    def test_a_sell_without_its_buy_is_said_and_left_out(self):
        ts, w = build([fill("KO", "sell", 1, 71)])
        self.assertEqual(ts, [])
        self.assertIn("sold 1 KO", w[0])
        (t,), w = build([fill("KO", "buy", 1, 70), fill("KO", "sell", 3, 71)])
        self.assertEqual((t["pnl"], len(w)), (1.0, 1))

    def test_live_trades_are_left_out(self):
        live = entry("TSLA", 8, paper=False) + [fill("TSLA", "buy", 8, 364), fill("TSLA", "sell", 8, 370)]
        ts, w = build(live + entry("KO", 1) + [fill("KO", "buy", 1, 70)])
        self.assertEqual([t["symbol"] for t in ts], ["KO"])
        self.assertIn("1 trade on a live account left out", w[0])
        self.assertEqual(build([fill("KO", "buy", 1, 70)], {"paper": False})[0], [])

    def test_totals(self):
        recs = []
        for sym, out in (("AAA", 104), ("BBB", 101), ("CCC", 97), ("DDD", 100)):
            recs += entry(sym, 1, max_loss=2) + [fill(sym, "buy", 1, 100), fill(sym, "sell", 1, out)]
        s = journal.totals(build(recs)[0])
        self.assertEqual((s["won"], s["lost"], s["even"], s["win_rate_pct"]), (2, 1, 1, 50.0))
        self.assertEqual((s["gains"], s["losses"], s["net"], s["avg_r"]), (5, -3, 2, 0.25))
        self.assertEqual(s["broken_by_rule"], {"trades": 1})          # the fourth trade of the day
        self.assertEqual(s["rules_kept"], {"trades": 3, "net": 2})


class Rules(unittest.TestCase):
    def one(self, records, cfg=None, today=DAY):
        return status(build(records, cfg, None, today)[0][-1])

    def test_a_buy_nobody_approved(self):
        s = self.one([fill("KO", "buy", 1, 70), fill("KO", "sell", 1, 71)])
        self.assertEqual(s["yes"], "broken")
        self.assertEqual({s[k] for k in ("stop", "max loss", "daily loss", "window")}, {"unknown"})

    def test_more_shares_than_approved(self):
        self.assertEqual(self.one(entry("TSLA", 8) + [fill("TSLA", "buy", 9, 364)])["yes"], "broken")

    def test_a_dollar_order_covers_its_fill(self):
        s = self.one(entry("KO", None, max_loss=None) + [fill("KO", "buy", 1.42, 70)])
        self.assertEqual((s["yes"], s["max loss"]), ("kept", "unknown"))

    def test_a_day_order_does_not_cover_the_next_day(self):
        nxt = [fill("TSLA", "buy", 8, 364, "2026-10-20")]
        self.assertEqual(self.one(entry("TSLA", 8) + nxt)["yes"], "broken")
        self.assertEqual(self.one(entry("TSLA", 8, plain="BUY 8 TSLA, limit 364, good until canceled") + nxt)["yes"],
                         "kept")

    def test_no_stop(self):
        recs = entry("TSLA", 8, stop=None, max_loss=None) + [fill("TSLA", "buy", 8, 364)]
        self.assertEqual(self.one(recs)["stop"], "broken")
        self.assertNotIn("stop", self.one(recs, {"require_stop": False}))

    def test_max_loss_real_and_planned(self):
        buy = [fill("TSLA", "buy", 8, 364)]
        self.assertEqual(self.one(entry("TSLA", 8) + buy + [fill("TSLA", "sell", 8, 357.75)])["max loss"], "kept")
        self.assertEqual(self.one(entry("TSLA", 8) + buy + [fill("TSLA", "sell", 8, 357.74)])["max loss"], "broken")
        self.assertEqual(self.one(entry("TSLA", 8, max_loss=60) + buy)["max loss"], "broken")

    def test_daily_loss_adds_up_the_day(self):
        recs = []
        for s in ("AAA", "BBB", "CCC", "DDD"):
            recs += entry(s, 1, max_loss=45) + [fill(s, "buy", 1, 100)]
        ts, _ = build(recs, {"max_trades_per_day": 0})
        self.assertEqual([status(t)["daily loss"] for t in ts], ["kept", "kept", "kept", "broken"])
        self.assertNotIn("trades", status(ts[0]))

    def test_window_uses_the_time_of_your_yes(self):
        for at, want in (("09:44", "broken"), ("09:45", "kept"), ("15:30", "kept"), ("15:31", "broken")):
            self.assertEqual(self.one(entry("TSLA", 8, at=at) + [fill("TSLA", "buy", 8, 364)])["window"], want, at)
        cfg = {"no_entries_before": "9:45", "no_entries_after": None}
        self.assertEqual(self.one(entry("TSLA", 8, at="10:00") + [fill("TSLA", "buy", 8, 364)], cfg)["window"], "kept")

    def test_flat_by_the_close(self):
        recs = entry("TSLA", 8) + [fill("TSLA", "buy", 8, 364)]
        self.assertEqual(self.one(recs)["flat"], "pending")
        self.assertEqual(self.one(recs, today="2026-10-20")["flat"], "broken")
        self.assertEqual(self.one(recs + [fill("TSLA", "sell", 8, 365, "2026-10-20")])["flat"], "broken")
        self.assertNotIn("flat", self.one(recs, {"flat_by": None}))

    def test_a_new_config_does_not_rewrite_the_past(self):
        recs = entry("TSLA", 8) + [fill("TSLA", "buy", 8, 364)]
        first, _ = build(recs, {"max_loss_per_trade_usd": 50})
        again, _ = build(recs, {"max_loss_per_trade_usd": 20, "paper": False}, {"trades": first})
        self.assertEqual(status(again[0])["max loss"], "kept")
        self.assertEqual(status(build(recs, {"max_loss_per_trade_usd": 20})[0][0])["max loss"], "broken")

    def test_the_defaults_are_the_ones_trader_risk_uses(self):
        for k, v in journal.LIMITS.items():
            self.assertEqual(check.DEFAULTS[k], v, k)


class FromTheRealLog(unittest.TestCase):
    """trader-risk, ticket.py, then the journal, on files, as a user runs them."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.state, self.pf, self.risk, self.out = (
            os.path.join(self.dir, f) for f in ("broker.json", "portfolio.json", "risk.json", "journal.json"))

    def journal(self, cmd, *extra):
        return run(journal, [cmd, "--state", self.state, "--config", CFG_PATH, "--journal", self.out,
                             "--now", "2026-10-19 16:30"] + list(extra))

    def trade(self, sell):
        now = ["--now", "2026-10-19 10:15"]
        run(check, ["--orders", ORDERS_PATH, "--config", CFG_PATH, "--portfolio", self.pf, "--state", self.state,
                    "--prices", os.path.join(self.dir, "none.json"), "--out", self.risk] + now)
        args = ["--index", "1", "--orders", ORDERS_PATH, "--config", CFG_PATH, "--risk", self.risk,
                "--state", self.state] + now
        self.assertEqual(run(ticket, ["approve", "--reply", "yes"] + args)[0], 0)
        self.assertEqual(run(ticket, ["result", "--status", "placed", "--filled-qty", "8", "--filled-price",
                                      "364.20", "--portfolio", self.pf] + args)[0], 0)
        self.assertEqual(run(ticket, ["fill", "--symbol", "TSLA", "--side", "sell", "--qty", "8", "--price", sell,
                                      "--now", "2026-10-19 11:05", "--portfolio", self.pf, "--config", CFG_PATH,
                                      "--state", self.state])[0], 0)

    def test_the_reel_trade(self):
        self.trade("370.04")
        with open(self.state, encoding="utf-8") as fh:
            log = fh.read()
        code, text, _ = self.journal("show")
        self.assertEqual(code, 0)
        self.assertIn("TSLA-2026-10-19  8 shares, in at 364.20, out at 370.04: +$46.72 (+1.00R)", text)
        self.assertIn("rules: 7 of 7 kept", text)
        self.assertIn("net +$46.72 before fees and taxes", text)
        with open(self.pf) as fh:                                      # same money as the portfolio
            self.assertEqual(json.load(fh)["cash"], 5046.72)
        with open(self.state, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), log)                           # the log is never changed

    def test_a_note_stays_with_its_trade(self):
        self.trade("350")
        self.assertEqual(self.journal("note", "--id", "tsla-2026-10-19", "--text", "held past the stop")[0], 0)
        code, text, _ = self.journal("show")
        self.assertIn("note: held past the stop", text)
        self.assertIn("BROKEN max loss: lost $113.60, over your $50 limit", text)
        code, text, _ = self.journal("show", "--json")
        self.assertEqual(json.loads(text)["totals"]["rules_broken"], {"trades": 1, "net": -113.6})
        code, _, err = self.journal("note", "--id", "KO-2026-10-19", "--text", "x")
        self.assertEqual(code, 1)
        self.assertIn("there is no trade", err)

    def test_since_and_no_write(self):
        self.trade("370.04")
        self.assertEqual(self.journal("show", "--no-write")[0], 0)
        self.assertFalse(os.path.exists(self.out))
        code, text, _ = self.journal("show", "--since", "2026-10-20")
        self.assertEqual(code, 1)
        self.assertIn("No paper trades in the log since 2026-10-20", text)
        with open(self.out) as fh:
            self.assertEqual(len(json.load(fh)["trades"]), 1)          # the file keeps every trade
        self.assertEqual(self.journal("show", "--since", "soon")[0], 1)

    def test_a_lost_log_never_wipes_the_journal(self):
        code, _, err = self.journal("show")
        self.assertEqual(code, 1)
        self.assertIn("no broker log", err)
        self.trade("370.04")
        self.journal("note", "--id", "TSLA-2026-10-19", "--text", "keep me")
        with open(self.state, "w") as fh:
            json.dump({"orders": []}, fh)
        code, _, err = self.journal("show")
        self.assertEqual(code, 1)
        self.assertIn("no longer in the broker log", err)
        with open(self.out) as fh:
            self.assertEqual(json.load(fh)["trades"][0]["notes"][0]["text"], "keep me")


class OutOfGit(unittest.TestCase):
    def test_the_trader_folder_is_ignored(self):
        with open(os.path.join(ROOT, ".gitignore"), encoding="utf-8") as fh:
            self.assertIn("trader/", fh.read().splitlines())

    @unittest.skipUnless(shutil.which("git") and os.path.exists(os.path.join(ROOT, ".git")), "not a git checkout")
    def test_git_agrees_and_still_tracks_the_skills(self):
        def ignored(path):
            return subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=ROOT).returncode == 0
        for f in ("journal.json", "portfolio.json", "orders.json", "config.json", "state/broker.json"):
            self.assertTrue(ignored("trader/" + f), f)
        for f in ("trader-broker/journal.py", "tests/fixtures/trader-risk/orders-tsla.json"):
            self.assertFalse(ignored(f), f)


if __name__ == "__main__":
    unittest.main()
