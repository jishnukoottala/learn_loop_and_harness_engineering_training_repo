"""Live pickup desk stream, agent execution, reliability score, and controls."""
import copy
import random
import threading
import time

from app import world
from app.agent import Agent
from app.harness import Harness, load_settings
from app.health import Scoreboard, grade

KINDS = ["status", "late_fee", "missing_item"]
WEIGHTS = [0.3, 0.35, 0.35]
BOOLS = ("verify_enabled", "idempotency_enabled", "stock_outage", "stuck_detection")


class Desk:
    def __init__(self, cfg=None, seed=11, tick=0.8, step_delay=0.12, window=30):
        self.cfg = cfg if cfg is not None else load_settings()
        self.harness = Harness(self.cfg)
        self.agent = Agent(self.harness, emit=self._emit, step_delay=step_delay)
        self.board = Scoreboard(window)
        self.events = []
        self.lock = threading.Lock()
        self.rng = random.Random(seed)
        self.tick = tick
        self.paused = False
        self.stop = False
        self.n = 0
        self.last = None

    def _emit(self, event):
        with self.lock:
            event["id"] = len(self.events)
            self.events.append(event)

    def next_ticket(self):
        if self.last and self.rng.random() < 0.15:
            return dict(self.last)
        self.n += 1
        kind = self.rng.choices(KINDS, WEIGHTS)[0]
        ticket = {
            "id": f"T-{self.n:04d}",
            "kind": kind,
            "order_id": self.rng.choice(list(world.ORDERS)),
            "wrong_amount": kind != "status" and self.rng.random() < 0.30,
            "loop_bug": self.rng.random() < 0.08,
        }
        self.last = ticket if kind != "status" and not ticket["loop_bug"] else self.last
        return ticket

    def process_one(self):
        ticket = self.next_ticket()
        order = world.ORDERS[ticket["order_id"]]
        self._emit({"type": "ticket", "ticket": dict(ticket), "customer": order["customer"], "item": order["item"]})
        rec = self.agent.handle(ticket)
        rec["correct"] = grade(ticket, rec, self.cfg)
        self.board.add(rec)
        self._emit(dict(rec, type="done"))
        return rec

    def run(self):
        while not self.stop:
            if not self.paused:
                self.process_one()
            time.sleep(self.tick)

    def control(self, changes):
        for key, value in changes.items():
            if key == "kill_switch" and value in ("off", "approve_all", "read_only"):
                self.cfg[key] = value
            elif key in BOOLS and isinstance(value, bool):
                self.cfg[key] = value
            elif key == "paused" and isinstance(value, bool):
                self.paused = value
            else:
                raise ValueError(f"not allowed: {key}={value!r}")
        self._emit({"type": "control", "changes": dict(changes)})

    def state(self, since=0):
        with self.lock:
            events = self.events[since:]
        return {
            "events": events,
            "next": since + len(events),
            "paused": self.paused,
            "settings": copy.deepcopy(self.cfg),
            "health": self.board.state(),
            "tickets": self.n,
        }
