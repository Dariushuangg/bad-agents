# agenttrace — minimal agent tracing SDK

A tiny, dependency-free SDK that records an agent's trajectory — **one step at a
time** — and persists it as a **JSONL file** under `traces/`. Designed to wrap a
loop like BrowserGym's.

## The one interface

```python
from agenttrace import Tracer

tracer = Tracer("traces", metadata={"model": "...", "task": "..."})
for step in range(N):
    ...                                  # run one agent/env step
    tracer.record_step(step, {           # <-- the single interface
        "action": action,
        "reward": reward,
        "active_url": url,
        # ...any JSON-able fields you care about
    })
path = tracer.close(summary={"success": True})
```

Each `record_step` appends one line to `traces/<run_id>.jsonl` (line-buffered, so
the file is durable even if the run crashes mid-trajectory). The file is framed by
`trace_start` / `trace_end` records.

## BrowserGym adapter

BrowserGym already builds per-step trajectory data (its `StepInfo` keeps
`obs / action / reward / terminated / truncated`). `browsergym_step(...)` wraps
that into a JSON-able dict (dropping the heavy screenshot/DOM blobs):

```python
from agenttrace import Tracer, browsergym_step

obs, info = env.reset()
with Tracer("traces", metadata=meta) as tracer:
    for step in range(N):
        action, _ = agent.get_action(obs_pre)
        obs, reward, terminated, truncated, info = env.step(action)
        tracer.record_step(step, browsergym_step(
            obs, action, reward, terminated, truncated,
            axtree_txt=obs_pre.get("axtree_txt"), max_axtree_chars=500))
        if terminated or truncated:
            break
```

This is exactly how it's wired into
`BrowserGym/demo_agent/run_suitecrm_nav.py` (the gpt-5.4-mini → SuiteCRM run).

## View a trace

```bash
python view_trace.py                      # render the most recent trace
python view_trace.py traces/<run>.jsonl   # render a specific one
```

## Record format (per line)

| field | meaning |
|---|---|
| `type` | `trace_start` \| `step` \| `trace_end` |
| `step`, `t` | step index, seconds since trace start |
| `action` | the action the agent took |
| `reward`, `terminated`, `truncated` | env feedback |
| `active_url`, `active_title`, `open_tabs` | resulting page state |
| `last_action_error` | error from the action, if any |
| `axtree_excerpt` | optional trimmed accessibility tree the agent observed |

Install as a package if you prefer: `pip install -e .` (exposes `import agenttrace`).
The BrowserGym example just adds this dir to `sys.path`, so no install is needed.
