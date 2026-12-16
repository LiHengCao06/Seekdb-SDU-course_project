"""Run the ten reviewed course scripts in a fresh, private Linux directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from verify import verify

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path, help="Directory of reviewed course scripts 00–09")
args = parser.parse_args()
scripts = []
for i in range(10):
    script, = args.source.resolve().glob(f"{i:02d}_*.py")
    compile(script.read_bytes(), str(script), "exec")
    scripts.append(script)
base = Path.home() / "seekdb-labs/lab3"
base.mkdir(parents=True, exist_ok=True)
work = Path(tempfile.mkdtemp(dir=base, prefix="run-"))
print(work, flush=True)
env = dict(os.environ, HF_HUB_OFFLINE="1", OMP_NUM_THREADS="4",
           MKL_NUM_THREADS="4", TOKENIZERS_PARALLELISM="false", PYTHONHASHSEED="0")
for script in scripts:
    print(script.name, flush=True)
    with (work / (script.stem + ".log")).open("wb") as log:
        result = subprocess.run([sys.executable, "-u", str(script)], cwd=work,
                                env=env, stdout=log, stderr=subprocess.STDOUT)
    result.check_returncode()
    if script.name.startswith("06_"):
        # Steps 07 and 08 read query_text, while the handout's 06 emits text.
        path = work / "output/paraphrase_query_evaluation.json"
        data = json.loads(path.read_text())
        for row in data["per_query_results"]:
            if "query_text" not in row:
                row["query_text"] = row["text"]
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
verify(work)
files = scripts + sorted((work / "output").glob("*.json"))
hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
(work / "checksums.json").write_text(json.dumps(hashes, indent=2))
print("Verified all ten steps.")
