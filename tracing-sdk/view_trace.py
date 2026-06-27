"""Pretty-print an agenttrace .jsonl trace file as a readable trajectory.

    python view_trace.py traces/<run>.jsonl
    python view_trace.py            # uses the most recent trace in ./traces
"""
import glob
import os
import sys

from agenttrace import load_trace


def main():
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        here = os.path.dirname(os.path.abspath(__file__))
        files = sorted(glob.glob(os.path.join(here, "traces", "*.jsonl")))
        if not files:
            sys.exit("no traces found in ./traces")
        path = files[-1]

    recs = load_trace(path)
    start = next((r for r in recs if r["type"] == "trace_start"), {})
    end = next((r for r in recs if r["type"] == "trace_end"), {})
    steps = [r for r in recs if r["type"] == "step"]
    meta = start.get("metadata", {})

    print(f"\nTrace: {os.path.basename(path)}")
    print(f"  run_id : {start.get('run_id')}")
    for k, v in meta.items():
        v = str(v)
        print(f"  {k:7}: {v[:100] + ('…' if len(v) > 100 else '')}")
    print(f"  steps  : {end.get('steps', len(steps))}   duration: {end.get('duration_s')}s\n")

    print(f"  {'#':>2}  {'t(s)':>6}  {'action':<34}  result")
    print("  " + "-" * 78)
    for s in steps:
        act = (s.get("action") or "").replace("\n", " ").strip().strip("`")
        if len(act) > 33:
            act = act[:32] + "…"
        url = s.get("active_url") or ""
        tail = url.split("/")[-1] or url[:40]
        flags = []
        if s.get("last_action_error"):
            flags.append("ERR")
        if s.get("terminated"):
            flags.append("term")
        if s.get("truncated"):
            flags.append("trunc")
        flag = (" [" + ",".join(flags) + "]") if flags else ""
        print(f"  {s['step']:>2}  {s.get('t'):>6}  {act:<34}  {tail}{flag}")
    summ = end.get("summary") or {}
    if summ:
        print("\n  summary:", summ)
    print()


if __name__ == "__main__":
    main()
