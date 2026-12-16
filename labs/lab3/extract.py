"""Extract code from a local plain-text copy of the course handout for review."""
import re
import sys
from pathlib import Path

lines = Path(sys.argv[1]).read_text(encoding="utf-8-sig").splitlines()
starts = [(i, line[7:]) for i, line in enumerate(lines)
          if re.fullmatch(r"python 0[0-9]_\w+\.py", line)]
if [name[:2] for _, name in starts] != [f"{i:02d}" for i in range(10)]:
    raise ValueError("Expected ten standalone python 00_…py through python 09_…py lines")
end = lines.index("print('实验3全部核心验证完成')", starts[-1][0]) + 1
scripts = {}
for (i, name), stop in zip(starts, [j for j, _ in starts[1:]] + [end]):
    script = "\n".join(lines[i+1:stop]) + "\n"
    compile(script, name, "exec")
    scripts[name] = script
target = Path(sys.argv[2])
target.mkdir(parents=True, exist_ok=False)
for name, script in scripts.items():
    (target / name).write_text(script, encoding="utf-8")
print("Extracted 10 scripts. Review before running.")
