#!/usr/bin/env python3
"""Black-box checks that any tally program must pass, whatever language it is written in.

    python3 conformance/run.py                      # checks `python3 -m tally`
    TALLY_BIN=./tally-go python3 conformance/run.py # checks another build
    python3 conformance/run.py --update             # record what the Python tally prints

Each case in conformance/cases runs in an empty folder. A step runs the program once and
compares its exit code, its output and, unless the step says otherwise, its error output.
A case can also compare the ledger file it leaves, and talk to `tally serve` over HTTP.
"""

import json
import os
import shlex
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COMMAND = shlex.split(os.environ.get("TALLY_BIN") or f"{sys.executable} -m tally")
UPDATE = "--update" in sys.argv


def environment() -> dict:
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8", "LC_ALL": "C.UTF-8"}
    env.pop("TALLY_FILE", None)
    return env


def run_step(step: dict, folder: Path) -> dict:
    done = subprocess.run(
        [*COMMAND, *step["args"]], cwd=folder, env=environment(), input=step.get("stdin", ""),
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    return {"exit": done.returncode, "stdout": done.stdout, "stderr": done.stderr}


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def call(port: int, request: dict) -> dict:
    body = request.get("raw")
    if "body" in request:
        body = json.dumps(request["body"])
    made = urllib.request.Request(
        f"http://127.0.0.1:{port}{request['path']}", method=request["method"],
        data=body.encode("utf-8") if body is not None else None,
        headers={"Content-Type": "application/json"} if body is not None else {},
    )
    try:
        with urllib.request.urlopen(made, timeout=10) as answer:
            status, text = answer.status, answer.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        status, text = error.code, error.read().decode("utf-8")
    return {"status": status, "json": json.loads(text)}


def run_http(requests: list, folder: Path) -> list:
    port = free_port()
    server = subprocess.Popen(
        [*COMMAND, "serve", "--port", str(port)], cwd=folder, env=environment(),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            try:
                call(port, {"method": "GET", "path": "/health"})
                break
            except (OSError, ValueError):
                time.sleep(0.1)
        else:
            raise RuntimeError("tally serve did not answer on /health within 10 seconds")
        return [call(port, request) for request in requests]
    finally:
        server.terminate()
        server.wait(timeout=10)


def run_case(path: Path) -> list[str]:
    case = json.loads(path.read_text(encoding="utf-8"))
    problems: list[str] = []

    def compare(where: str, name: str, wanted, got) -> None:
        if wanted != got:
            problems.append(f"{where}: {name}\n      wanted: {wanted!r}\n      got:    {got!r}")

    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        for name, content in case.get("files", {}).items():
            (folder / name).write_text(content, encoding="utf-8")
        for number, step in enumerate(case.get("steps", []), start=1):
            got = run_step(step, folder)
            where = f"step {number} `tally {' '.join(step['args'])}`"
            if UPDATE:
                step.update(exit=got["exit"], stdout=got["stdout"])
                if step.get("check_stderr", True):
                    step["stderr"] = got["stderr"]
                continue
            compare(where, "exit code", step["exit"], got["exit"])
            compare(where, "output", step["stdout"], got["stdout"])
            if step.get("check_stderr", True):
                compare(where, "error output", step["stderr"], got["stderr"])
        if "http" in case:
            answers = run_http([entry["request"] for entry in case["http"]], folder)
            for entry, got in zip(case["http"], answers):
                where = f"{entry['request']['method']} {entry['request']['path']}"
                if UPDATE:
                    entry["answer"] = got
                    continue
                compare(where, "status", entry["answer"]["status"], got["status"])
                compare(where, "body", entry["answer"]["json"], got["json"])
        if case.get("check_ledger", True):
            ledger = folder / "tally.jsonl"
            got = ledger.read_text(encoding="utf-8") if ledger.exists() else None
            if UPDATE:
                case["ledger"] = got
            else:
                compare("after the last step", "tally.jsonl", case.get("ledger"), got)
    if UPDATE:
        path.write_text(json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return problems


def main() -> int:
    if UPDATE and os.environ.get("TALLY_BIN"):
        print("--update records the Python tally only. Unset TALLY_BIN.", file=sys.stderr)
        return 2
    failed = 0
    cases = sorted((HERE / "cases").glob("*.json"))
    for path in cases:
        problems = run_case(path)
        print(f"{'FAIL' if problems else 'ok  '}  {path.stem}")
        for problem in problems:
            print(f"    {problem}")
        failed += bool(problems)
    print(f"\n{len(cases) - failed} of {len(cases)} cases passed ({' '.join(COMMAND)})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
