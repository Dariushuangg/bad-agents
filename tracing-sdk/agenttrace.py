"""
agenttrace — a minimal tracing SDK for agent/environment loops.

ONE interface:  Tracer.record_step(step, data)

Each call appends a single JSON record to a per-run JSONL trace file persisted
under the trace directory. The file is self-contained:

    {"type": "trace_start", "run_id": ..., "started_at": ..., "metadata": {...}}
    {"type": "step", "step": 0, "t": 1.23, "action": "click('22')", ...}
    {"type": "step", "step": 1, ...}
    {"type": "trace_end", "steps": 9, "duration_s": 42.0, "summary": {...}}

`browsergym_step(...)` is a thin adapter that wraps BrowserGym's per-step
trajectory data (the same fields BrowserGym's StepInfo keeps: obs / action /
reward / terminated / truncated) into a JSON-able dict — minus the heavy blobs
(screenshot, DOM) — ready to hand to `record_step`.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

__all__ = ["Tracer", "browsergym_step", "load_trace"]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Tracer:
    """Append-only JSONL tracer. Persists one trace file per run."""

    def __init__(self, trace_dir: str, run_name: Optional[str] = None,
                 metadata: Optional[dict] = None):
        os.makedirs(trace_dir, exist_ok=True)
        self.run_id = run_name or f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
        self.path = os.path.join(trace_dir, f"{self.run_id}.jsonl")
        self._f = open(self.path, "w", buffering=1)  # line-buffered: durable per step
        self._t0 = time.time()
        self._steps = 0
        self._emit("trace_start", run_id=self.run_id, started_at=_now_iso(),
                   metadata=metadata or {})

    def _emit(self, _type: str, **fields: Any) -> None:
        self._f.write(json.dumps({"type": _type, **fields}, default=str,
                                 ensure_ascii=False) + "\n")

    def record_step(self, step: int, data: dict) -> "Tracer":
        """THE interface — record one agent step. `data` is any JSON-able dict."""
        self._steps = max(self._steps, int(step) + 1)
        self._emit("step", step=int(step), t=round(time.time() - self._t0, 3), **data)
        return self

    def close(self, summary: Optional[dict] = None) -> str:
        self._emit("trace_end", steps=self._steps, ended_at=_now_iso(),
                   duration_s=round(time.time() - self._t0, 3), summary=summary or {})
        self._f.close()
        return self.path

    def __enter__(self) -> "Tracer":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()


def browsergym_step(obs: dict, action: str, reward: Any = None,
                    terminated: Any = None, truncated: Any = None,
                    axtree_txt: Optional[str] = None,
                    max_axtree_chars: int = 0) -> dict:
    """Wrap a BrowserGym (obs, action, reward, ...) tuple into a JSON-able step record."""
    urls = obs.get("open_pages_urls") or []
    titles = obs.get("open_pages_titles") or []
    idx = obs.get("active_page_index")
    try:
        idx = int(idx[0]) if hasattr(idx, "__len__") else int(idx)
    except Exception:
        idx = 0
    rec: dict = {
        "action": action,
        "reward": (float(reward) if reward is not None else None),
        "terminated": (bool(terminated) if terminated is not None else None),
        "truncated": (bool(truncated) if truncated is not None else None),
        "active_url": urls[idx] if 0 <= idx < len(urls) else (urls[0] if urls else None),
        "active_title": titles[idx] if 0 <= idx < len(titles) else (titles[0] if titles else None),
        "open_tabs": len(urls),
        "last_action_error": (obs.get("last_action_error") or "") or None,
    }
    ax = axtree_txt if axtree_txt is not None else obs.get("axtree_txt")
    if max_axtree_chars and ax:
        rec["axtree_excerpt"] = ax[:max_axtree_chars]
    return rec


def load_trace(path: str) -> list[dict]:
    """Read a .jsonl trace file back into a list of records."""
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]
