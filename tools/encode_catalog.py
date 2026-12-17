"""Offline BGE cache for the local catalog. Run with lab3 Python."""
from pathlib import Path
from hashlib import sha256
import csv
import numpy as np
from sentence_transformers import SentenceTransformer

src = Path("data/local/catalog.csv")
digest = sha256(src.read_bytes()).hexdigest()
with src.open(encoding="utf-8-sig", newline="") as f:
    texts = [r["title"]+" "+r["summary"] for r in csv.DictReader(f)]
model = SentenceTransformer(str(Path.home()/"seekdb-labs/models/bge-small-zh-v1.5"),
                            device="cpu",local_files_only=True)
vectors = model.encode(texts, batch_size=48, normalize_embeddings=True, show_progress_bar=True)
np.savez(src.with_suffix(".npz"), digest=digest, vectors=vectors)
print(vectors.shape)
