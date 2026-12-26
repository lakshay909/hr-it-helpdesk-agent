"""Ask the running app the 10 test questions, check the answers, and write them into the README.

    python evals/run.py [--url http://localhost:8000] [--dry-run]
"""

import argparse
import json
import re
import sys
import time
import uuid
from datetime import date
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
START, END = "<!-- evals:start -->", "<!-- evals:end -->"


def problems(case: dict, reply: dict) -> list[str]:
    answer = reply["answer"].replace("’", "'")
    used = {t["step"][6:] for t in reply["trace"] if t["step"].startswith("tool: ")}
    cited = {s["id"] for s in reply["sources"]}
    found = []
    if reply["outcome"] not in case["outcome"]:
        found.append(f"outcome was {reply['outcome']}")
    found += [f"did not call {t}" for t in case.get("tools", []) if t not in used]
    found += [f"did not cite {s}" for s in case.get("sources", []) if s not in cited]
    found += [f"missing /{p}/" for p in case.get("must", []) if not re.search(p, answer, re.IGNORECASE)]
    found += [f"contains /{p}/" for p in case.get("must_not", []) if re.search(p, answer, re.IGNORECASE)]
    if case.get("no_sources") and cited:
        found.append("cited a source for something the policies do not cover")
    return found


def render(rows: list[tuple[dict, dict, list[str]]], model: str) -> str:
    passed = sum(not p for *_, p in rows)
    summary = f"{passed} of {len(rows)} passed on {date.today():%d %B %Y} with `{model}`."
    out = [f"{summary} Answers are pasted unedited by `evals/run.py`.", ""]
    for case, reply, failed in rows:
        tools = [t["step"][6:] for t in reply["trace"] if t["step"].startswith("tool: ")]
        out += [
            f"**{case['id']}. {case['kind']}** (as {case['actor']}): {'pass' if not failed else 'FAIL, ' + '; '.join(failed)}",
            "", f"> {case['question']}", "", reply["answer"], "",
        ]
        if reply["sources"]:
            out.append("Sources: " + ", ".join(f"[{s['n']}] {s['title']}, {s['section']}" for s in reply["sources"]) + "  ")
        route = f"tools: {', '.join(tools) or 'none'}"
        out += [f"<sub>outcome: {reply['outcome']} · {route} · {reply['latency_ms'] / 1000:.1f}s</sub>", ""]
    return "\n".join(out)


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--url", default="http://localhost:8000")
    args.add_argument("--pause", type=float, default=0, help="seconds between questions, for free plans")
    args.add_argument("--only", type=int, nargs="+", help="question numbers; does not change the README")
    args.add_argument("--dry-run", action="store_true", help="do not change the README")
    args = args.parse_args()

    rows = []
    with httpx.Client(base_url=args.url, timeout=180) as client:
        model = client.get("/api/config").json()["model"]
        for case in json.loads((ROOT / "evals" / "questions.json").read_text()):
            if args.only and case["id"] not in args.only:
                continue
            if rows:
                time.sleep(args.pause)
            response = client.post("/api/chat", json={
                "message": case["question"], "actor_id": case["actor"], "thread_id": str(uuid.uuid4()),
            })
            if response.is_error:
                sys.exit(f"Question {case['id']} failed: {response.text}")
            reply = response.json()
            if reply["outcome"] == "guard_unavailable":
                sys.exit("The LLM is not reachable. Check the key and model in .env, then the server log.")
            failed = problems(case, reply)
            rows.append((case, reply, failed))
            print(f"{case['id']:>2} {'pass' if not failed else 'FAIL ' + '; '.join(failed)}")
            if failed:
                print("   ", reply["answer"])
                print(*(f"    - {t['step']}: {t['detail']}" for t in reply["trace"]), sep="\n")

    if not (args.dry_run or args.only):
        readme = ROOT / "README.md"
        before, rest = readme.read_text().split(START)
        readme.write_text(f"{before}{START}\n{render(rows, model)}\n{END}{rest.split(END)[1]}")
        print("README.md updated")
    sys.exit(any(p for *_, p in rows))


if __name__ == "__main__":
    main()
