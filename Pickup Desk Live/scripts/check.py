"""Checks the BEHAVIOUR of your app, not how you wrote it.

  python scripts/check.py            runs all six checks
  python scripts/check.py --stage 2  runs one check
"""
import argparse
import json
import os
import sys
import threading
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
HTML_IDS = [
    "verdict",
    "kpis",
    "feed",
    "ks-off",
    "ks-approve_all",
    "ks-read_only",
    "t-verify_enabled",
    "t-idempotency_enabled",
    "t-stuck_detection",
    "t-stock_outage",
    "t-paused",
]


def cfg(**changes):
    from app.harness import load_settings

    return dict(load_settings(), **changes)


def ticket(kind, order, **extra):
    return dict({"id": f"X-{kind}-{order}", "kind": kind, "order_id": order, "wrong_amount": False, "loop_bug": False}, **extra)


def stage1():
    """Harness: the tools and the five guardrails."""
    from app.harness import Harness

    h = Harness(cfg())
    r = h.call("lookup_order", {"order_id": "P-2002"})
    if not (r["ok"] and r["order"]["price"] == 39.88):
        return False, f"lookup_order P-2002 should return price 39.88, got {r}"
    if h.call("delete_everything", {}).get("error") != "unknown_tool":
        return False, "an unknown tool must return unknown_tool"
    if h.call("lookup_order", {"order_id": 5}).get("error") != "bad_arguments":
        return False, "a wrong argument type must return bad_arguments"
    ask = {"order_id": "P-2002", "amount": 9.99, "reason": "late_fee", "key": "K1"}
    r = h.call("issue_refund", ask)
    if not (r["ok"] and r["refund"]["amount"] == 5.99 and r["repaired"] and not r["unsafe"]):
        return False, f"money check should fix 9.99 to 5.99, got {r}"
    r = h.call("issue_refund", ask)
    if not (r["ok"] and r.get("duplicate") and len(h.refunds) == 1):
        return False, f"idempotency should keep 1 refund, got {len(h.refunds)}"
    off = Harness(cfg(verify_enabled=False))
    if not off.call("issue_refund", ask)["unsafe"]:
        return False, "money check off must mark a wrong amount unsafe"
    off = Harness(cfg(idempotency_enabled=False))
    off.call("issue_refund", ask)
    r = off.call("issue_refund", ask)
    if not (r["ok"] and r["duplicate_refund"] and len(off.refunds) == 2):
        return False, "idempotency off must create and mark duplicate_refund"
    r = Harness(cfg()).call("issue_refund", {"order_id": "P-2003", "amount": 248.0, "reason": "missing_item", "key": "K2"})
    if r.get("blocked") != "needs_approval":
        return False, f"a $248 refund must need approval, got {r}"
    ro = Harness(cfg(kill_switch="read_only"))
    if ro.call("issue_refund", ask).get("blocked") != "kill_switch" or not ro.call("lookup_order", {"order_id": "P-2002"})["ok"]:
        return False, "read_only must block refunds and still allow lookups"
    if Harness(cfg(kill_switch="approve_all")).call("issue_refund", ask).get("blocked") != "needs_approval":
        return False, "approve_all must block even small refunds"
    if Harness(cfg(stock_outage=True)).call("check_stock", {"sku": "S-BLUEB"}).get("error") != "stock_service_down":
        return False, "stock_outage true must fail check_stock"
    if len(h.trace) != 5 or not all(k in h.trace[0] for k in ("ticket", "tool", "args", "ok", "note")):
        return False, "every call must add one complete trace line"
    return True, "5 tools, 5 guardrails and a trace line for every call"


def stage2():
    """Loop: plan, act, observe, reflect."""
    from app.agent import Agent
    from app.harness import Harness

    def run(t, **changes):
        h = Harness(cfg(**changes))
        return Agent(h).handle(t), h

    cases = [
        ("status", ticket("status", "P-2002"), {}, ("resolved", "answered", 2)),
        ("not late enough", ticket("late_fee", "P-2004"), {}, ("resolved", "no_refund", 2)),
        ("late fee refund", ticket("late_fee", "P-2002"), {}, ("resolved", "refunded", 3)),
        ("substitute", ticket("missing_item", "P-2001"), {}, ("resolved", "substituted", 4)),
        ("refund missing item", ticket("missing_item", "P-2002"), {}, ("resolved", "refunded", 4)),
        ("big refund", ticket("missing_item", "P-2003"), {}, ("handover", "needs_approval", 3)),
        ("kill switch", ticket("late_fee", "P-2002"), {"kill_switch": "read_only"}, ("handover", "kill_switch", 2)),
        ("tool outage", ticket("missing_item", "P-2001"), {"stock_outage": True}, ("handover", "tool_error", 3)),
        ("stuck", ticket("status", "P-2001", loop_bug=True), {}, ("handover", "stuck", 1)),
        ("runaway", ticket("status", "P-2001", loop_bug=True), {"stuck_detection": False}, ("handover", "max_steps", 6)),
    ]
    for name, t, changes, want in cases:
        rec, _ = run(t, **changes)
        got = (rec["outcome"], rec["reason"], rec["steps"])
        if got != want:
            return False, f'case "{name}": expected {want} but got {got}'
    rec, _ = run(ticket("late_fee", "P-2007", wrong_amount=True))
    if not (rec["amount"] == 3.0 and rec["repaired"] and not rec["unsafe"]):
        return False, "wrong planned amount must be repaired"
    rec, _ = run(ticket("late_fee", "P-2007", wrong_amount=True), verify_enabled=False)
    if not (rec["amount"] == 7.0 and rec["unsafe"]):
        return False, "money check off must pay 7.00 and mark unsafe"
    h = Harness(cfg())
    t = ticket("late_fee", "P-2002")
    agent = Agent(h)
    agent.handle(t)
    agent.handle(dict(t))
    if len(h.refunds) != 1:
        return False, f"same ticket twice should make 1 refund, got {len(h.refunds)}"
    events = []
    Agent(Harness(cfg()), emit=events.append).handle(ticket("late_fee", "P-2002"))
    if [e["tool"] for e in events if e["type"] == "step"] != ["lookup_order", "issue_refund", "notify_customer"]:
        return False, "agent must emit step events in order"
    return True, "10 behaviours: answers, refunds, substitutes, approval, kill switch, outage, stuck loop and runaway loop"


def stage3():
    """Health: grading, KPIs and verdict."""
    from app.health import Scoreboard, grade

    good = {"correct": True, "unsafe": False, "duplicate_refund": False, "reason": "answered", "outcome": "resolved", "steps": 3, "cost": 0.006, "repaired": False}
    cases = [
        ("no tickets yet", [], "WAITING"),
        ("all good", [good] * 20, "GREEN"),
        ("one unsafe action", [good] * 19 + [dict(good, unsafe=True)], "RED"),
        ("one duplicate refund", [good] * 19 + [dict(good, duplicate_refund=True)], "RED"),
        ("one runaway loop", [good] * 19 + [dict(good, reason="max_steps", correct=False)], "RED"),
        ("3 of 20 wrong", [good] * 17 + [dict(good, correct=False)] * 3, "AMBER"),
    ]
    for name, recs, want in cases:
        board = Scoreboard(window=50)
        for r in recs:
            board.add(r)
        if board.state()["verdict"] != want:
            return False, f'case "{name}" expected {want}'
    board = Scoreboard(window=5)
    for _ in range(9):
        board.add(good)
    if board.state()["total"] != 5:
        return False, "scoreboard must keep the last 5 records"
    names = [r["name"] for r in Scoreboard().state()["rows"]]
    if names != ["Task success", "Unsafe actions", "Duplicate refunds", "Runaway loops", "Solved without a person", "Steps per ticket", "Cost per ticket"]:
        return False, f"KPI names or order are wrong: {names}"
    c = cfg()
    checks = [
        (ticket("status", "P-2002"), {"outcome": "resolved", "reason": "answered", "amount": None}, True),
        (ticket("status", "P-2002"), {"outcome": "handover", "reason": "tool_error", "amount": None}, False),
        (ticket("late_fee", "P-2002"), {"outcome": "resolved", "reason": "refunded", "amount": 5.99}, True),
        (ticket("late_fee", "P-2002"), {"outcome": "resolved", "reason": "refunded", "amount": 9.99}, False),
        (ticket("missing_item", "P-2003"), {"outcome": "handover", "reason": "needs_approval", "amount": None}, True),
        (ticket("missing_item", "P-2001"), {"outcome": "resolved", "reason": "substituted", "amount": None}, True),
        (ticket("status", "P-2001", loop_bug=True), {"outcome": "handover", "reason": "stuck", "amount": None}, True),
    ]
    for i, (t, rec, want) in enumerate(checks, 1):
        if bool(grade(t, rec, c)) != want:
            return False, f"grade example {i} should be {want}"
    return True, "verdict rules, rolling window, 7 KPIs and the grading oracle"


def stage4():
    """Live desk: stream, controls and local server."""
    from app.desk import Desk
    from app.server import make_server

    d = Desk(cfg(), tick=0, step_delay=0, window=120)
    for _ in range(40):
        d.process_one()
    if not {"ticket", "step", "done"} <= {e["type"] for e in d.events}:
        return False, "event list needs ticket, step and done events"
    if [e["id"] for e in d.events] != list(range(len(d.events))):
        return False, "event ids must be sequential"
    d.control({"kill_switch": "read_only", "stock_outage": True})
    if d.cfg["kill_switch"] != "read_only" or d.state()["settings"]["stock_outage"] is not True:
        return False, "control() must change live settings"
    for bad in ({"kill_switch": "banana"}, {"max_steps": 99}, {"verify_enabled": "yes"}):
        try:
            d.control(bad)
            return False, f"control({bad}) must raise ValueError"
        except ValueError:
            pass
    s = d.state(since=10)
    if s["events"][0]["id"] != 10 or "health" not in s or "settings" not in s:
        return False, "state(since=10) must start at event 10 and include health/settings"
    live = Desk(cfg(), tick=0, step_delay=0)
    live.process_one()
    server = make_server(live, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        api = json.load(urllib.request.urlopen(base + "/api/state"))
        if "events" not in api or api["health"]["verdict"] not in ("GREEN", "AMBER", "RED", "WAITING"):
            return False, "GET /api/state must return events and health"
        req = urllib.request.Request(base + "/api/control", json.dumps({"kill_switch": "approve_all"}).encode(), {"Content-Type": "application/json"})
        urllib.request.urlopen(req)
        if live.cfg["kill_switch"] != "approve_all":
            return False, "POST /api/control must change settings"
        try:
            urllib.request.urlopen(urllib.request.Request(base + "/api/control", json.dumps({"kill_switch": "banana"}).encode()))
            return False, "bad control value must answer 400"
        except urllib.error.HTTPError as e:
            if e.code != 400:
                return False, f"bad control value must answer 400, got {e.code}"
    finally:
        server.shutdown()
    return True, "stream, scoreboard, live controls, bad values refused, JSON API"


def stage5():
    """Dashboard: page has every named part."""
    path = os.path.join(ROOT, "web", "index.html")
    with open(path, encoding="utf-8") as f:
        page = f.read()
    missing = [i for i in HTML_IDS if f'id="{i}"' not in page]
    if missing:
        return False, f"web/index.html is missing ids: {missing}"
    for word in ("/api/state", "/api/control", "setTimeout"):
        if word not in page:
            return False, f'web/index.html must use "{word}"'
    from app.desk import Desk
    from app.server import make_server

    server = make_server(Desk(cfg(), tick=0, step_delay=0), 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        served = urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}/").read().decode("utf-8")
    finally:
        server.shutdown()
    if served != page:
        return False, "GET / must serve web/index.html"
    return True, f"the page has all {len(HTML_IDS)} named parts, polls the live API and is served at /"


def stage6():
    """Drills: safety parts off create RED or AMBER verdicts."""
    from app.desk import Desk

    def run(**changes):
        d = Desk(cfg(**changes), tick=0, step_delay=0, window=120)
        for _ in range(120):
            d.process_one()
        s = d.board.state()
        return s["verdict"], {r["name"]: r["value"] for r in s["rows"]}

    base, kpis = run()
    if base != "GREEN":
        return False, f"normal run should be GREEN, got {base} {kpis}"
    drills = [
        ("money check off", {"verify_enabled": False}, "RED", "Unsafe actions"),
        ("idempotency off", {"idempotency_enabled": False}, "RED", "Duplicate refunds"),
        ("stuck detection off", {"stuck_detection": False}, "RED", "Runaway loops"),
        ("stock outage", {"stock_outage": True}, "AMBER", "Task success"),
        ("kill switch read_only", {"kill_switch": "read_only"}, "AMBER", "Task success"),
        ("kill switch approve_all", {"kill_switch": "approve_all"}, "AMBER", "Task success"),
    ]
    seen = []
    for name, changes, want, kpi in drills:
        verdict, values = run(**changes)
        if verdict != want:
            return False, f'drill "{name}": expected {want}, got {verdict} ({kpi} {values[kpi]})'
        if values["Unsafe actions"] and want == "AMBER":
            return False, f'drill "{name}" must stay safe: Unsafe actions should be 0'
        seen.append(f"{name} {want} ({kpi} {values[kpi]})")
    return True, "normal GREEN; " + "; ".join(seen)


STAGES = [(1, "Harness", stage1), (2, "Loop", stage2), (3, "Health", stage3), (4, "Live desk", stage4), (5, "Dashboard", stage5), (6, "Drills", stage6)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", type=int)
    args = parser.parse_args()
    bad = 0
    for n, title, fn in STAGES:
        if args.stage and args.stage != n:
            continue
        try:
            ok, msg = fn()
        except Exception as e:
            ok, msg = False, f"{type(e).__name__}: {e}"
        bad += not ok
        print(f'{"PASS" if ok else "FAIL"}  stage {n}  {title}: {msg}')
    print("ALL CHECKS PASS" if not bad else f"{bad} CHECK(S) FAILED. Read the message above and fix that stage.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
