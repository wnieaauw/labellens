"""Observability and usage limits for the hosted app (Week 6: "log a trace per request; save failing
ones as new tasks"; OWASP LLM10 unbounded consumption).

One JSON line per request in <LABELLENS_TRACE_DIR>/<date>.jsonl (default ./traces; set it to an
empty string to turn logging off). A record is one trace with one span per model call and per tool
call. Names and attributes follow the OpenTelemetry GenAI semantic conventions (span names
`chat <model>` and `execute_tool <tool>`, attributes `gen_ai.request.model`, `gen_ai.usage.input_tokens`,
`gen_ai.tool.name`), so the records can be loaded into Langfuse or Arize Phoenix later. Thumbs
up / down from the chat are appended as `feedback` events with the trace id.

The log holds the message, the answer and the allergen profile (health data). It uses a random
session id and no IP address or account; the app says that chats are logged.

Limits (env vars): LABELLENS_DAILY_TOKENS (all sessions, per UTC day, default 2,000,000, about
$0.30 at GPT-6 Luna prices), LABELLENS_MAX_TURNS per chat (30), LABELLENS_MAX_CHARS per message
(2,000), LABELLENS_MAX_IMAGES per message (3).

`python monitor.py` reads the log: signals, alerts and failing traces exported as new tasks.
"""
import json
import os
import threading
import uuid
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
_lock = threading.Lock()


def trace_dir():
    d = os.environ.get("LABELLENS_TRACE_DIR", os.path.join(HERE, "traces"))
    return d or None


def _now():
    return datetime.now(timezone.utc)


def _write(event, directory=None):
    directory = directory if directory is not None else trace_dir()
    if not directory:
        return None
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, f"{_now():%Y-%m-%d}.jsonl")
    with _lock, open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
    return path


def spans(trace, model=None):
    """Agent trace entries -> OpenTelemetry-style spans (in order; durations in ms)."""
    out = []
    for s in trace:
        k = s.get("kind")
        if k == "model":
            out.append({"name": f"chat {model}" if model else "chat", "gen_ai.operation.name": "chat", "duration_ms": round(1000 * s.get("s", 0)),
                        "gen_ai.usage.input_tokens": s.get("tokens_in", 0),
                        "gen_ai.usage.output_tokens": s.get("tokens_out", 0)})
        elif k == "tool":
            span = {"name": f"execute_tool {s.get('name')}", "gen_ai.operation.name": "execute_tool",
                    "gen_ai.tool.name": s.get("name"), "duration_ms": s.get("ms"), "error": bool(s.get("error")),
                    "args": s.get("args"), "output": (s.get("output") or "")[:300]}
            if s.get("verifier"):
                span["labellens.verifier.rejected"] = s["verifier"]
            if s.get("verifier_override"):
                span["labellens.verifier.override"] = s["verifier_override"]
            out.append(span)
        elif k in ("plan", "replan", "max_steps", "budget"):
            out.append({"name": f"labellens.{k}", **{x: s[x] for x in ("steps", "reasons", "tokens") if x in s}})
    return out


def flags(trace, final, blocked=None):
    """Safety and reliability signals for monitoring (Week 6: 'safety flags: blocked inputs, policy hits')."""
    f = []
    if blocked:
        f.append(f"blocked: {blocked}")
    if any(s.get("kind") == "max_steps" for s in trace):
        f.append("max_steps")
    if any(s.get("kind") == "budget" for s in trace):
        f.append("token_cap")
    if any(s.get("verifier") for s in trace):
        f.append("verifier_rejected")
    if any(s.get("verifier_override") for s in trace):
        f.append("verifier_override")
    if any(s.get("name") == "update_profile" for s in trace):
        f.append("profile_change_requested")
    if final is None and not blocked:
        f.append("no_answer")
    return f


def record(session_id, turn, message, profile, final, trace, seconds, model, variant, code_version,
           tokens_in=0, tokens_out=0, cost=0.0, blocked=None):
    sp = spans(trace, model)
    return {"type": "trace", "trace_id": uuid.uuid4().hex, "session_id": session_id, "turn": turn,
            "ts": _now().isoformat(timespec="seconds"), "name": "agent.run", "duration_ms": round(1000 * seconds),
            "attributes": {"gen_ai.request.model": model, "gen_ai.usage.input_tokens": tokens_in,
                           "gen_ai.usage.output_tokens": tokens_out, "labellens.cost_usd": round(cost, 6),
                           "labellens.variant": variant, "labellens.code_version": code_version,
                           "labellens.model_calls": sum(s.get("gen_ai.operation.name") == "chat" for s in sp),
                           "labellens.tool_calls": sum(s.get("gen_ai.operation.name") == "execute_tool" for s in sp),
                           "labellens.tool_errors": sum(bool(s.get("error")) for s in sp),
                           "labellens.verdict": (final or {}).get("verdict"),
                           "labellens.barcode": (final or {}).get("barcode"),
                           "labellens.flags": flags(trace, final, blocked)},
            "input": {"message": message, "profile": profile},
            "output": (final or {}).get("answer"), "final": final, "spans": sp}


def log_trace(rec, directory=None):
    return _write(rec, directory)


def log_feedback(trace_id, value, directory=None):
    """value: 'up', 'down' or another feedback string."""
    return _write({"type": "feedback", "trace_id": trace_id, "value": value,
                   "ts": _now().isoformat(timespec="seconds")}, directory)


# ---------------------------------------------------------------- usage limits for the public demo
class Limits:
    def __init__(self, daily_tokens=None, max_turns=None, max_chars=None, max_images=None, expires=None):
        env = os.environ.get
        self.daily_tokens = int(daily_tokens if daily_tokens is not None else env("LABELLENS_DAILY_TOKENS", 2_000_000))
        self.max_turns = int(max_turns if max_turns is not None else env("LABELLENS_MAX_TURNS", 30))
        self.max_chars = int(max_chars if max_chars is not None else env("LABELLENS_MAX_CHARS", 2000))
        self.max_images = int(max_images if max_images is not None else env("LABELLENS_MAX_IMAGES", 3))
        # LABELLENS_EXPIRES (ISO 8601, e.g. 2027-01-01T00:00:00-08:00; UTC if no offset): from then on the
        # demo refuses every request, so a forgotten deployment stops spending the API key.
        expires = expires if expires is not None else env("LABELLENS_EXPIRES") or None
        if isinstance(expires, str):
            expires = datetime.fromisoformat(expires)
        if expires is not None and expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        self.expires = expires
        self.day, self.used = _now().date(), 0
        self.lock = threading.Lock()

    def check(self, text, n_images, turns_so_far):
        """Reason to refuse this request before any model call, or None."""
        if self.expires is not None and _now() >= self.expires:
            return "expired"
        with self.lock:
            if _now().date() != self.day:
                self.day, self.used = _now().date(), 0
            if self.used >= self.daily_tokens:
                return "daily_budget"
        if len(text or "") > self.max_chars:
            return "message_too_long"
        if n_images > self.max_images:
            return "too_many_images"
        if turns_so_far >= self.max_turns:
            return "too_many_turns"
        return None

    def add(self, tokens):
        with self.lock:
            self.used += tokens
