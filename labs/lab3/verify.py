"""Recompute reported metrics from retrieved IDs and course relevance labels."""
import json
from math import isclose
from pathlib import Path
import sys


def verify(work):
    def read(filename):
        return json.loads((work / filename).read_text(encoding="utf-8"))

    labels = read("data/semantic_qrels.json")
    passages = {p["id"] for p in read("data/semantic_corpus.json")}
    assert len(labels) == 20 and len(passages) == 100
    summary = read("output/experiment3_final_summary.json")
    sem = read("output/paraphrase_query_evaluation.json")["per_query_results"]
    lex = read("output/keyword_vs_semantic_evaluation.json")["lexical_per_query_results"]
    evidence = {}
    for name, rows, report in [("semantic", sem, "paraphrase_metrics"),
                               ("lexical", lex, "lexical_metrics")]:
        assert len(rows) == 60
        for variant in ("original", "colloquial", "semantic_rewrite"):
            group = [r for r in rows if r["variant"] == variant]
            assert len(group) == 20 and {r["base_query_id"] for r in group} == set(labels)
            ranks = {}
            for row in group:
                qid = row["base_query_id"]
                gold = set(labels[qid]["relevant_ids"])
                ids = row["top10_ids"]
                assert len(gold) == 2 and gold <= passages
                assert len(ids) == len(set(ids)) == 10 and set(ids) <= passages
                ranks[qid] = [i for i, doc in enumerate(ids, 1) if doc in gold]
            scores = {"mrr_at_10": sum(1/r[0] for r in ranks.values() if r)/20}
            for k in (1, 3, 5, 10):
                counts = [sum(i <= k for i in r) for r in ranks.values()]
                scores[f"recall_at_{k}"] = sum(counts)/40
                scores[f"hit_at_{k}"] = sum(bool(c) for c in counts)/20
            for metric, value in scores.items():
                assert isclose(value, summary[report][variant][metric]), (name, variant, metric)
            evidence[name + "/" + variant] = ranks
    (work / "ranks.json").write_text(json.dumps(evidence, ensure_ascii=False))
    print("Verified 120 rankings and 54 metrics.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
