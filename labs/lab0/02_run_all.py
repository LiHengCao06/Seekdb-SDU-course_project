"""顺序运行环境检查、基准和三个任务，保存真实 stdout/stderr 与结果。"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def main():
    base = Path(__file__).resolve().parent
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = base / "evidence" / stamp
    output.mkdir(parents=True, exist_ok=False)
    cases = [
        ("environment", "00_check_env.py", []),
        ("baseline", "01_seekdb_basics.py", []),
        ("task1_database", "01_seekdb_basics.py", ["--query-target", "database"]),
        ("task2_banana", "01_seekdb_basics.py", ["--query-target", "banana"]),
        ("task3_score95", "01_seekdb_basics.py", ["--filter", "score95"]),
    ]
    results = []
    for name, script, args in cases:
        cmd = [sys.executable, "-u", str(base / script), *args]
        print("运行：", " ".join(cmd), flush=True)
        try:
            completed = subprocess.run(cmd, cwd=base, capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=180,
                                       env={**os.environ, "PYTHONUTF8": "1"})
            stdout, stderr, returncode = completed.stdout, completed.stderr, completed.returncode
        except subprocess.TimeoutExpired as exc:
            def decode(value):
                return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else (value or "")
            stdout, stderr, returncode = decode(exc.stdout), decode(exc.stderr) + "\nTIMEOUT after 180s", -1
        (output / f"{name}.stdout.txt").write_text(stdout, encoding="utf-8")
        (output / f"{name}.stderr.txt").write_text(stderr, encoding="utf-8")
        item = {"case": name, "command": cmd, "returncode": returncode, "passed": returncode == 0}
        for line in stdout.splitlines():
            if line.startswith("RESULT_JSON="):
                item["result"] = json.loads(line.removeprefix("RESULT_JSON="))
        if script == "01_seekdb_basics.py":
            item["passed"] = item["passed"] and item.get("result", {}).get("passed", False)
        results.append(item)
        print(f"{name}: {'PASS' if item['passed'] else 'FAIL'}", flush=True)
        if not item["passed"]:
            print(stdout, stderr, flush=True)
            break
    summary = {"timestamp_utc": stamp, "cases": results,
               "passed": len(results) == len(cases) and all(x["passed"] for x in results)}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"证据目录：{output}", flush=True)
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
