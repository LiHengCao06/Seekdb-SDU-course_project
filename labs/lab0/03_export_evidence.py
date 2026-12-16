"""将真实实验输出转换为可截图的证据页；只脱敏路径，不修改实验数据。"""
import argparse
import html
import json
import re
from pathlib import Path

TITLES = {
    "environment": "环境检查：Ubuntu、Python 与 SeekDB",
    "baseline": "基础操作：CRUD、过滤与向量检索",
    "task1_database": "任务一：使用数据库向量查询",
    "task2_banana": "任务二：使用香蕉向量查询",
    "task3_score95": "任务三：按 score ≥ 95 过滤",
}
CSS = """
*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#14243b;font-family:'Microsoft YaHei',sans-serif}
main{width:1120px;margin:30px auto;background:white;border:1px solid #dfe4ea;padding:30px 36px}
.eyebrow{font-size:15px;color:#596b80;letter-spacing:1px}h1{font-size:28px;margin:12px 0 18px}
.meta{display:flex;justify-content:space-between;align-items:center;padding:13px 16px;background:#eef5fb;font-size:15px}
.pass{font-weight:700;color:#157052}pre{font:15px/1.65 Consolas,'Microsoft YaHei',monospace;white-space:pre-wrap;overflow-wrap:anywhere;background:#f8fafc;border:1px solid #dde4ed;padding:20px;margin:20px 0}
.note{font-size:13px;line-height:1.6;color:#58687b}nav a{display:inline-block;color:#245b91;font-size:14px;margin:5px 16px 5px 0}footer{border-top:1px solid #dde4ed;margin-top:18px;padding-top:12px;font-size:13px;color:#58687b}
"""


def redact(text):
    text = re.sub(r"/root/seekdb-labs/lab0/\.venv", "~/seekdb-labs/lab0/.venv", text)
    text = re.sub(r"实验数据库目录：[^\n]+", "实验数据库目录：Linux 本地独立实验实例", text)
    return "\n".join(line for line in text.splitlines() if not line.startswith("RESULT_JSON="))


def export(source, output):
    summary = json.loads((source / "summary.json").read_text(encoding="utf-8"))
    if not summary["passed"] or len(summary["cases"]) != 5:
        raise ValueError("只从完整通过的真实运行生成成果证据")
    output.mkdir(parents=True, exist_ok=True)
    nav = " ".join(f'<a href="{name}.html">{title.split("：")[0]}</a>' for name, title in TITLES.items())
    public = []
    for case in summary["cases"]:
        name = case["case"]
        content = redact((source / f"{name}.stdout.txt").read_text(encoding="utf-8"))
        doc = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>{TITLES[name]}</title><style>{CSS}</style>
<main><div class="eyebrow">SEEKDB 实验 0 · 真实运行记录</div><h1>{TITLES[name]}</h1>
<div class="meta"><span>运行批次：{summary['timestamp_utc']}（UTC）</span><span class="pass">PASS · 退出码 {case['returncode']}</span></div>
<pre>{html.escape(content)}</pre><div class="note">本页读取实际程序 stdout，保留数据、排序和数值。为便于共享，对本机绝对路径进行脱敏；原始日志单独留存。</div>
<footer>实验配置：3 维人工向量，L2 距离，embedding_function=None。无需模型或大模型 API。<nav>{nav}</nav></footer></main></html>'''
        (output / f"{name}.html").write_text(doc, encoding="utf-8")
        public.append({k: v for k, v in case.items() if k != "command"})
    (output / "results.json").write_text(json.dumps({"timestamp_utc": summary["timestamp_utc"], "passed": True, "cases": public}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Exported five evidence pages from verified run:", summary["timestamp_utc"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    export(args.source, args.output)
