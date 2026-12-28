#!/usr/bin/env python3
"""The paper-trade journal for trader-broker. Standard library only, no network.

ticket.py logs every yes, every placed order and every fill. This tool reads
that log and turns the fills into trades: what each one made or lost, and
whether it kept your rules. It never talks to a broker, never places anything
and never changes the log.

  show      every paper trade with its gain or loss and its rules, then totals
  note      adds your own words to one trade (why you took it, what you learned)

    python3 journal.py show                         # and writes trader/journal.json
    python3 journal.py show --since 2026-10-01 --json
    python3 journal.py show --no-write              # look without writing
    python3 journal.py note --id TSLA-2026-10-19 --text "moved too fast, waited for the retest"

A trade opens with the first buy of a symbol and closes when all its shares
are sold. Its gain or loss is what the sells brought in minus what the buys
cost, before fees and taxes. Open trades have no gain or loss yet. Trades
approved on a live account are left out.

The rules, from trader/config.json (a limit that is off is not judged):

  yes         every share bought was in an order trader-risk passed and you approved
  stop        every entry had a stop (require_stop)
  max loss    the planned loss at the stop and the real loss are both within
              max_loss_per_trade_usd
  daily loss  the planned losses of the day's trades, this one included, are
              within max_daily_loss_usd (win or lose, each counts in full)
  trades      within max_trades_per_day
  window      you said yes between no_entries_before and no_entries_after
  flat        closed on the day it was opened (flat_by)

Each is kept, broken or unknown (the log cannot tell). A trade is judged by the
limits you had when the journal first saw it, so changing the config later
does not rewrite the past.
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ticket import (TicketError, _f, _money, _p, _str_num, ny_iso, parse_now, read_json, rec_day,  # noqa: E402
                    to_eastern, write_json)

LIMITS = {  # same defaults as trader-risk/check.py
    "max_loss_per_trade_usd": 50, "max_daily_loss_usd": 150, "max_trades_per_day": 3, "require_stop": True,
    "no_entries_before": "09:45", "no_entries_after": "15:30", "flat_by": "15:55",
}
CENT = 0.005
EPS = 1e-9


def _signed(v):
    return ("-" if v < 0 else "+") + _money(abs(v))


# ---------------------------------------------------------------- the log -> trades

def _attach(trade, placed, fill_pos, day):
    """Link placed buys to the trade until they cover the shares it has bought.
    A day order can only have filled on its own day."""
    for p in placed:
        if trade["bought"] <= trade["covered"] + EPS:
            return
        if p["used"] or p["pos"] > fill_pos or p["symbol"] != trade["symbol"]:
            continue
        if p["day"] != day and not (p["gtc"] and p["day"] < day):
            continue
        p["used"] = True
        trade["orders"].append(p)
        trade["covered"] += p["qty"]


def read_log(records):
    """(trades, warnings). One trade per symbol from flat to flat, in the order they opened."""
    placed, fills, approvals, warnings = [], [], {}, []
    for pos, r in enumerate(records):
        status, side = r.get("status"), str(r.get("side", "")).lower()
        if status == "approved":
            approvals[r.get("fingerprint")] = r
        elif status == "placed" and side == "buy":
            yes = approvals.get(r.get("fingerprint")) or {}
            qty = _f(r.get("qty"))
            placed.append({"pos": pos, "symbol": str(r.get("symbol", "")).upper(), "day": rec_day(r),
                           "qty": float("inf") if qty is None else qty,      # a dollar order has no qty
                           "gtc": "good until canceled" in str(r.get("plain", "")),
                           "max_loss": _f(r.get("max_loss")), "stop": _f(r.get("stop")),
                           "yes_at": str(yes.get("at", ""))[11:16], "paper": yes.get("paper", True), "used": False})
        elif status == "filled":
            qty, price = _f(r.get("qty")), _f(r.get("price"))
            if side not in ("buy", "sell") or not qty or not price or qty <= 0 or price <= 0:
                warnings.append("skipped a fill that cannot be read: %s" % (r.get("plain") or r))
                continue
            fills.append((rec_day(r), pos, str(r.get("symbol", "")).upper(), side, qty, price))

    trades, live, count = [], {}, {}
    for day, pos, sym, side, qty, price in sorted(fills):
        t = live.get(sym)
        if side == "buy":
            if t is None:
                n = count[(sym, day)] = count.get((sym, day), 0) + 1
                t = live[sym] = {"id": "%s-%s%s" % (sym, day, "" if n == 1 else "-%d" % n), "symbol": sym,
                                 "opened": day, "closed": None, "bought": 0.0, "sold": 0.0, "cost": 0.0,
                                 "proceeds": 0.0, "covered": 0.0, "orders": []}
                trades.append(t)
            t["bought"] += qty
            t["cost"] += round(qty * price, 2)
            _attach(t, placed, pos, day)
            continue
        held = t["bought"] - t["sold"] if t else 0.0
        if qty > held + EPS:
            warnings.append("sold %s %s on %s but the log shows %s bought: the rest is left out"
                            % (_str_num(qty), sym, day, _str_num(round(held, 6))))
            if t is None:
                continue
            qty = held
        t["sold"] += qty
        t["proceeds"] += round(qty * price, 2)
        if t["bought"] - t["sold"] <= EPS:
            t["closed"] = day
            del live[sym]
    return trades, warnings


# ---------------------------------------------------------------- the rules

def _clock_time(value):
    return str(value).strip().zfill(5) if value else None


def judge(t, nth, day_losses, today):
    """[{"rule", "status", "why"}] for one trade.

    nth         its place among the trades opened that day (1 is the first)
    day_losses  planned max loss of each trade opened that day, up to and including this one"""
    c, out = t["limits"], []

    def add(rule, status, why):
        out.append({"rule": rule, "status": status, "why": why})

    covered = t["approved_shares"] is None or t["shares"] <= t["approved_shares"] + EPS
    if covered:
        add("yes", "kept", "every share was in an order you approved")
    else:
        add("yes", "broken", "%s of %s shares were bought without an approved order in the log"
            % (_str_num(round(t["shares"] - t["approved_shares"], 6)), _str_num(t["shares"])))

    if c["require_stop"]:
        if None in t["stops"]:
            add("stop", "broken", "an entry had no stop")
        elif not covered:
            add("stop", "unknown", "no stop in the log for the shares bought without an approved order")
        else:
            add("stop", "kept", "stop " + ", ".join(_p(s) for s in t["stops"]))

    cap, planned = _f(c["max_loss_per_trade_usd"]), t["planned_max_loss"]
    if cap:
        lost = -t["pnl"] if t["pnl"] is not None and t["pnl"] < 0 else 0.0
        if lost > cap + CENT:
            add("max loss", "broken", "lost %s, over your %s limit" % (_money(lost), _money(cap)))
        elif planned is None:
            add("max loss", "unknown", "no planned max loss in the log")
        elif planned > cap + CENT:
            add("max loss", "broken", "%s planned at the stop, over your %s limit" % (_money(planned), _money(cap)))
        else:
            add("max loss", "kept", "%s planned at the stop, limit %s" % (_money(planned), _money(cap)))

    cap = _f(c["max_daily_loss_usd"])
    if cap:
        known = sum(x for x in day_losses if x is not None)
        if known > cap + CENT:
            add("daily loss", "broken", "%s at risk that day with this trade, over your %s limit"
                % (_money(known), _money(cap)))
        elif None in day_losses:
            add("daily loss", "unknown", "a trade that day has no planned max loss in the log")
        else:
            add("daily loss", "kept", "%s at risk that day, limit %s" % (_money(known), _money(cap)))

    cap = int(_f(c["max_trades_per_day"]) or 0)
    if cap:
        add("trades", "broken" if nth > cap else "kept", "trade %d of the day, limit %d" % (nth, cap))

    before, after = _clock_time(c["no_entries_before"]), _clock_time(c["no_entries_after"])
    if before or after:
        late = [y for y in t["yes_times"] if y and ((before and y < before) or (after and y > after))]
        span = " ".join(x for x in (before and "from " + before, after and "to " + after) if x)
        if late:
            add("window", "broken", "you said yes at %s, your window is %s New York" % (", ".join(late), span))
        elif not covered or "" in t["yes_times"]:
            add("window", "unknown", "no time of approval in the log for every share")
        else:
            add("window", "kept", "yes at %s, window %s New York" % (", ".join(t["yes_times"]), span))

    if c["flat_by"]:
        if t["closed"]:
            same = t["closed"] == t["opened"]
            add("flat", "kept" if same else "broken", "closed the same day" if same
                else "opened %s, closed %s" % (t["opened"], t["closed"]))
        elif today > t["opened"]:
            add("flat", "broken", "opened %s and still open" % t["opened"])
        else:
            add("flat", "pending", "still open, flat by %s New York" % c["flat_by"])
    return out


def verdict(rules):
    found = {r["status"] for r in rules}
    for s in ("broken", "unknown", "pending"):
        if s in found:
            return s
    return "kept"


# ---------------------------------------------------------------- the journal

def build(records, cfg, old, today):
    """Pure function. (trades, warnings) from the broker log. "old" is the journal as
    last written: it keeps each trade's notes and the limits it was judged by."""
    current = {k: cfg.get(k, v) for k, v in LIMITS.items()}
    stored = {t["id"]: t for t in (old or {}).get("trades", [])}
    raw, warnings = read_log(records)
    trades, days, left_out = [], {}, 0
    for r in raw:
        before = stored.get(r["id"])
        # shares nobody approved carry no account in the log: the config says which one it is
        paper = all(o["paper"] for o in r["orders"]) if r["orders"] else bool(before or cfg.get("paper", True))
        if not paper:
            left_out += 1
            continue
        approved = r["covered"]
        losses = [o["max_loss"] for o in r["orders"]]
        whole = r["bought"] <= approved + EPS and None not in losses
        planned = round(sum(losses), 2) if whole else None
        pnl = round(r["proceeds"] - r["cost"], 2) if r["closed"] else None
        t = {"id": r["id"], "symbol": r["symbol"], "opened": r["opened"], "closed": r["closed"],
             "shares": round(r["bought"], 6), "shares_open": round(r["bought"] - r["sold"], 6),
             "avg_in": round(r["cost"] / r["bought"], 4),
             "avg_out": round(r["proceeds"] / r["sold"], 4) if r["sold"] else None,
             "pnl": pnl, "planned_max_loss": planned,
             "r": round(pnl / planned, 2) if pnl is not None and planned else None,
             "approved_shares": None if approved == float("inf") else round(approved, 6),
             "stops": [o["stop"] for o in r["orders"]], "yes_times": [o["yes_at"] for o in r["orders"]],
             "limits": before["limits"] if before else current, "notes": before["notes"] if before else []}
        day = days.setdefault(r["opened"], [])
        day.append(planned)
        t["rules"] = judge(t, len(day), day, today)
        t["verdict"] = verdict(t["rules"])
        trades.append(t)
    gone = sorted(set(stored) - {t["id"] for t in trades})
    if gone:
        raise TicketError("the journal has trades that are no longer in the broker log (%s). Nothing was "
                          "written. Restore the log, or move the journal file away to start a new one"
                          % ", ".join(gone))
    if left_out:
        warnings.append("%d trade%s on a live account left out: this journal is for paper trades"
                        % (left_out, "" if left_out == 1 else "s"))
    return trades, warnings


def totals(trades):
    """Closed trades only."""
    done = [t for t in trades if t["closed"]]
    wins, losses = [t["pnl"] for t in done if t["pnl"] > 0], [t["pnl"] for t in done if t["pnl"] < 0]
    rs = [t["r"] for t in done if t["r"] is not None]
    broken = {}
    for t in done:
        for r in t["rules"]:
            if r["status"] == "broken":
                broken[r["rule"]] = broken.get(r["rule"], 0) + 1

    def by(v):
        some = [t["pnl"] for t in done if t["verdict"] == v]
        return {"trades": len(some), "net": round(sum(some), 2)}

    return {"closed": len(done), "open": len(trades) - len(done), "won": len(wins), "lost": len(losses),
            "even": len(done) - len(wins) - len(losses),
            "win_rate_pct": round(100.0 * len(wins) / len(done), 1) if done else None,
            "gains": round(sum(wins), 2), "losses": round(sum(losses), 2),
            "net": round(sum(wins) + sum(losses), 2),
            "avg_r": round(sum(rs) / len(rs), 2) if rs else None, "r_trades": len(rs),
            "rules_kept": by("kept"), "rules_broken": by("broken"), "rules_unknown": by("unknown"),
            "broken_by_rule": broken}


# ---------------------------------------------------------------- rendering

def render(t):
    line = "%s  %s share%s, in at %s" % (t["id"], _str_num(t["shares"]), "" if t["shares"] == 1 else "s",
                                         _p(t["avg_in"]))
    if t["closed"]:
        line += ", out at %s: %s" % (_p(t["avg_out"]), _signed(t["pnl"]))
        if t["r"] is not None:
            line += " (%+.2fR)" % t["r"]
    else:
        line += ", OPEN (%s left)" % _str_num(t["shares_open"])
    lines = [line]
    bad = [r for r in t["rules"] if r["status"] != "kept"]
    lines.append("  rules: %d of %d kept" % (len(t["rules"]) - len(bad), len(t["rules"])))
    for r in bad:
        lines.append("    %s %s: %s" % (r["status"].upper(), r["rule"], r["why"]))
    for n in t["notes"]:
        lines.append("  note: " + n["text"])
    return "\n".join(lines)


def render_totals(s):
    lines = ["%d closed, %d open." % (s["closed"], s["open"])]
    if s["closed"]:
        lines.append("Won %d, lost %d, even %d: win rate %s%%." % (s["won"], s["lost"], s["even"],
                                                                _str_num(s["win_rate_pct"])))
        lines.append("Gains %s, losses %s, net %s before fees and taxes."
                     % (_signed(s["gains"]), _signed(s["losses"]) if s["losses"] else "-$0", _signed(s["net"])))
        if s["avg_r"] is not None:
            lines.append("Average %+.2fR over %d trade%s (1R is the planned max loss)."
                         % (s["avg_r"], s["r_trades"], "" if s["r_trades"] == 1 else "s"))
        for key, words in (("rules_kept", "All rules kept"), ("rules_broken", "A rule broken"),
                           ("rules_unknown", "Cannot tell")):
            if s[key]["trades"]:
                lines.append("%s: %d trade%s, net %s." % (words, s[key]["trades"],
                                                          "" if s[key]["trades"] == 1 else "s",
                                                          _signed(s[key]["net"])))
        if s["broken_by_rule"]:
            ranked = sorted(s["broken_by_rule"].items(), key=lambda x: (-x[1], x[0]))
            lines.append("Broken most: " + ", ".join("%s (%d)" % x for x in ranked) + ".")
    return "\n".join(lines)


# ---------------------------------------------------------------- commands

def _date(text, flag):
    if text and not re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        raise TicketError("%s wants a date like 2026-10-19" % flag)
    return text


def _load(a):
    log = read_json(a.state, "broker log (ticket.py writes it when you approve or fill an order)")
    cfg = read_json(a.config, "config", required=False) or {}
    old = read_json(a.journal, "journal", required=False)
    now = parse_now(a.now)
    trades, warnings = build(log.get("orders", []), cfg, old, to_eastern(now).date().isoformat())
    return trades, warnings, now


def _save(a, trades, now):
    write_json(a.journal, {"created_by": "trader-broker", "updated_at": ny_iso(now), "paper": True,
                           "totals": totals(trades), "trades": trades})


def cmd_show(a):
    since = _date(a.since, "--since")
    trades, warnings, now = _load(a)
    if trades and not a.no_write:
        _save(a, trades, now)
    shown = [t for t in trades if not since or t["opened"] >= since]
    if a.json:
        print(json.dumps({"totals": totals(shown), "trades": shown, "warnings": warnings}, indent=2))
        return 0 if shown else 1
    for w in warnings:
        print("WARNING: " + w)
    if not shown:
        print("No paper trades in the log%s." % (" since " + since if since else ""))
        return 1
    print("PAPER TRADES%s\n" % (" since " + since if since else ""))
    print("\n\n".join(render(t) for t in shown))
    print("\n" + render_totals(totals(shown)))
    print("\nPaper fills can be better than real ones. Education and tooling, not financial advice.")
    return 0


def cmd_note(a):
    text = " ".join(a.text.split())
    if not text:
        raise TicketError("the note is empty")
    trades, _, now = _load(a)
    for t in trades:
        if t["id"].upper() == a.id.strip().upper():
            t["notes"] = t["notes"] + [{"at": ny_iso(now), "text": text}]
            _save(a, trades, now)
            print("Added your note to %s." % t["id"])
            return 0
    raise TicketError("there is no trade %s (journal.py show lists them)" % a.id)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Paper-trade journal: gains, losses and rules (trader-broker).")
    sub = ap.add_subparsers(dest="cmd")

    def common(p):
        p.add_argument("--state", default="trader/state/broker.json", help="the log ticket.py writes (read only)")
        p.add_argument("--config", default="trader/config.json")
        p.add_argument("--journal", default="trader/journal.json")
        p.add_argument("--now", help="pretend it is this New York time, e.g. \"2026-10-19 10:15\"")

    p = sub.add_parser("show", help="every paper trade, its gain or loss and its rules")
    common(p)
    p.add_argument("--since", help="only trades opened on or after YYYY-MM-DD")
    p.add_argument("--json", action="store_true")
    p.add_argument("--no-write", action="store_true", help="do not write the journal file")
    p = sub.add_parser("note", help="add your own words to one trade")
    common(p)
    p.add_argument("--id", required=True, help="the trade, e.g. TSLA-2026-10-19")
    p.add_argument("--text", required=True)
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 1
    try:
        return {"show": cmd_show, "note": cmd_note}[a.cmd](a)
    except TicketError as e:
        print("journal.py: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
