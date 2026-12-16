"""按课程实验 0 完成 CRUD、过滤、向量查询和三个变式任务。

每次创建独立的实验数据库目录，不自动删除既有数据库。
仅使用人工三维向量，不调用 Embedding 模型或大模型 API。
"""
import argparse
import gc
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pyseekdb
from pyseekdb import HNSWConfiguration


VECTORS = {"apple": [1.0, 0.0, 0.0], "banana": [0.95, 0.05, 0.0],
           "database": [0.0, 1.0, 0.0]}


def run(query_target="apple", filter_mode="fruit"):
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    # 数据库放在 Linux 本地文件系统，避免 Windows 挂载盘的文件/锁语义差异。
    db_path = Path.home() / "seekdb-labs" / "lab0" / "runtime" / run_id
    db_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"实验数据库目录：{db_path}", flush=True)
    admin = pyseekdb.AdminClient(path=str(db_path))
    admin.create_database("lab0")
    client = pyseekdb.Client(path=str(db_path), database="lab0")
    collection = client.create_collection(
        name="basic_demo", configuration=HNSWConfiguration(dimension=3, distance="l2"),
        embedding_function=None,
    )
    print(f"Collection 向量维度：{collection.dimension}", flush=True)
    print(f"Collection Embedding Function：{collection.embedding_function}", flush=True)
    assert collection.dimension == 3
    assert collection.embedding_function is None

    collection.add(
        ids=["apple", "banana", "database"],
        documents=["苹果是一种水果。", "香蕉是一种水果。", "数据库用于存储和管理数据。"],
        metadatas=[{"category": "fruit", "score": 95},
                   {"category": "fruit", "score": 90},
                   {"category": "technology", "score": 98}],
        embeddings=[VECTORS[x] for x in ("apple", "banana", "database")],
    )
    collection.refresh_index()
    initial_count = collection.count()
    print(f"初始数据数量：{initial_count}", flush=True)
    assert initial_count == 3
    by_id = collection.get(ids="apple", include=["documents", "metadatas"])
    print("按 ID 查询：", by_id, flush=True)
    assert by_id["ids"] == ["apple"]
    assert by_id["documents"] == ["苹果是一种水果。"]

    where = {"category": {"$eq": "fruit"}} if filter_mode == "fruit" else {"score": {"$gte": 95}}
    filtered = collection.get(where=where, limit=10, include=["documents", "metadatas"])
    print("metadata 过滤条件：", where, flush=True)
    print("metadata 过滤结果：", filtered, flush=True)
    expected_ids = {"apple", "banana"} if filter_mode == "fruit" else {"apple", "database"}
    assert set(filtered["ids"]) == expected_ids

    result = collection.query(query_embeddings=VECTORS[query_target], n_results=3,
                              include=["documents", "metadatas", "distances"])
    ranking = result["ids"][0]
    print(f"向量查询目标：{query_target}，向量：{VECTORS[query_target]}", flush=True)
    for rank, (record_id, distance) in enumerate(zip(ranking, result["distances"][0]), 1):
        print(f"第 {rank} 名：{record_id} | distance = {distance}", flush=True)
    expected_ranking = {
        "apple": ["apple", "banana", "database"],
        "banana": ["banana", "apple", "database"],
        "database": ["database", "banana", "apple"],
    }
    assert ranking == expected_ranking[query_target]

    collection.update(ids="apple", metadatas={"category": "fruit", "score": 100, "color": "red"})
    updated = collection.get(ids="apple", include=["documents", "metadatas"])
    print("修改 apple 后：", updated, flush=True)
    assert updated["metadatas"][0]["score"] == 100
    assert updated["metadatas"][0]["color"] == "red"
    collection.upsert(ids="orange", documents="橙子是一种水果。",
                      metadatas={"category": "fruit", "score": 88}, embeddings=[0.9, 0.1, 0.0])
    collection.refresh_index()
    after_upsert_count = collection.count()
    print(f"upsert orange 后数量：{after_upsert_count}", flush=True)
    assert after_upsert_count == 4
    collection.delete(ids="database")
    final_data = collection.get(limit=10, include=["documents", "metadatas"])
    final_count = collection.count()
    print("最终剩余数据：", final_data, flush=True)
    assert final_count == 3
    assert set(final_data["ids"]) == {"apple", "banana", "orange"}
    summary = {
        "query_target": query_target, "filter_mode": filter_mode,
        "dimension": collection.dimension, "embedding_function": None,
        "initial_count": initial_count, "filtered_ids": sorted(filtered["ids"]),
        "ranking": ranking, "distances": [float(x) for x in result["distances"][0]],
        "updated_apple": updated["metadatas"][0], "after_upsert_count": after_upsert_count,
        "final_count": final_count, "final_ids": sorted(final_data["ids"]), "passed": True,
    }
    print("RESULT_JSON=" + json.dumps(summary, ensure_ascii=False), flush=True)
    # 课程版本不调用 admin.close()；清除引用后由 SDK 退出清理。
    del collection, client, admin
    gc.collect()
    print("实验0执行完成；所有检查通过。", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query-target", choices=VECTORS, default="apple")
    parser.add_argument("--filter", dest="filter_mode", choices=("fruit", "score95"), default="fruit")
    args = parser.parse_args()
    run(args.query_target, args.filter_mode)
