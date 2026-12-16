"""实验 0：检查课程指定环境，不在错误环境中静默继续。"""
import importlib.metadata
import json
import platform
import sys
from pathlib import Path


def main():
    os_release = platform.freedesktop_os_release() if sys.platform == "linux" else {}
    report = {
        "system": platform.system(),
        "distribution": os_release.get("PRETTY_NAME", "unknown"),
        "python_version": platform.python_version(),
        "python_executable": sys.executable,
        "virtualenv": sys.prefix != sys.base_prefix,
    }
    errors = []
    if report["system"] != "Linux":
        errors.append("课程实验应在 WSL Linux 中运行")
    if os_release.get("ID") != "ubuntu" or os_release.get("VERSION_ID") != "24.04":
        errors.append("课程实验要求 Ubuntu 24.04")
    if sys.version_info[:2] != (3, 12):
        errors.append("课程实验要求 Python 3.12.x")
    if not report["virtualenv"]:
        errors.append("请创建并使用 .venv")
    for package in ("pyseekdb", "pylibseekdb"):
        try:
            module = __import__(package)
            report[package] = {"version": importlib.metadata.version(package),
                               "path": str(Path(module.__file__).resolve())}
        except (ImportError, importlib.metadata.PackageNotFoundError) as exc:
            errors.append(f"{package}: {exc}")
    if report.get("pyseekdb", {}).get("version") != "1.4.0.post1":
        errors.append("pyseekdb 必须为课程固定版本 1.4.0.post1")
    report["errors"] = errors
    report["passed"] = not errors
    print("SeekDB 实验0：环境检查", flush=True)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
