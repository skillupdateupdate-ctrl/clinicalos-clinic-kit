"""Explicit roles. Providers can only increase urgency. No automatic tool execution."""

import os, hashlib, random, time, threading
from pathlib import Path
from shared.security_guard import validate
from backend import triage_agent as triage
from backend.database import audit

ROLES = ("fast_intake", "clinical_verifier", "research_synthesizer")
SAFE = {
    "book",
    "book a visit",
    "book an appointment",
    "ask fees",
    "what is your appointment fee?",
    "డాక్టర్ అపాయింట్మెంట్ కావాలి",
}


class CircuitBreaker:
    def __init__(self):
        self.failures = 0
        self.until = 0
        self.lock = threading.Lock()
        self.probe = False

    def ready(self):
        with self.lock:
            if time.monotonic() < self.until or self.probe:
                return False
            self.probe = self.failures >= 3
            return True

    def finish(self, success):
        with self.lock:
            self.probe = False
            self.failures = 0 if success else self.failures + 1
            self.until = (
                time.monotonic()
                + min(300, 5 * 2 ** min(6, self.failures - 3))
                + random.random()
                if self.failures >= 3
                else 0
            )


breakers = {k: CircuitBreaker() for k in ("ollama", "modal", "openai", "gemini")}


class SovereignSkillCache:
    def __init__(self, db, path=None):
        self.db = db
        self.path = Path(path or os.getenv("SKILL_LEDGER", "skill_cache.md"))

    def replay(self, text, result):
        key = " ".join(text.casefold().split())
        if key not in SAFE or result not in ("callback", "booking"):
            return None
        digest = hashlib.sha256(("v3:" + key).encode()).hexdigest()
        row = self.db.execute(
            "SELECT vote FROM skills WHERE digest=?", (digest,)
        ).fetchone()
        if row and row[0] == result:
            return result
        self.db.execute("INSERT OR REPLACE INTO skills VALUES(?,?)", (digest, result))
        try:
            with self.path.open("a", encoding="utf8") as out:
                out.write(f"- {digest} · {result} · validated admin pattern\n")
        except OSError:
            audit(self.db, "ledger_unavailable", "cache")
        return result


def dispatch(role, invoke, offline):
    if role not in ROLES:
        raise ValueError("Unknown role")
    chain = (
        os.getenv("ROUTE_" + role.upper(), os.getenv("AI_PROVIDER", "offline"))
        .lower()
        .split(",")
    )
    for name in dict.fromkeys(x.strip() for x in chain):
        if name == "offline":
            break
        if name not in breakers or not breakers[name].ready():
            continue
        try:
            result = invoke(name)
        except Exception:
            breakers[name].finish(False)
            continue
        breakers[name].finish(True)
        return result
    return offline


def route(db, message, role="fast_intake", demo=False):
    try:
        text = validate(db, {"message": message}).message
    except ValueError:
        if isinstance(message, str) and triage.route(message) == "urgent":
            return "urgent"
        raise
    base = triage.route(text)
    if base == "urgent":
        return base
    if role not in ROLES:
        raise ValueError("Unknown role")
    if role == "fast_intake" and " ".join(text.casefold().split()) in SAFE:
        return SovereignSkillCache(db).replay(text, base) or base

    def ask(provider):
        vote = triage.model_vote(text, provider).strip().lower()
        if vote not in ("urgent", "callback", "booking"):
            raise ValueError
        return vote if vote != "booking" else base

    return base if demo else dispatch(role, ask, base)
