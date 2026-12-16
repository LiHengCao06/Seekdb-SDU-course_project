"""Idempotent demo catalog seed with summaries.

Base data (categories 计算机/文学/艺术, authors 顾青/许文, book 数据库入门 with
ISBN 9787300000008) matches member A's sql/002_seed.sql. Books are created
through CatalogService so they get validation and an UPSERT sync job.
Existing categories/authors/books (by name/title) are skipped.
"""
import json

from .catalog import CatalogService

DEMO_CATEGORIES = ["计算机", "文学", "艺术"]
DEMO_AUTHORS = ["顾青", "许文", "刘慈欣", "费孝通"]
DEMO_BOOKS = [
    {"title": "数据库入门", "isbn": "9787300000008", "category": "计算机", "authors": ["顾青", "许文"],
     "summary": "系统讲解关系模型、SQL 查询与事务处理，从范式设计到并发控制，适合数据库课程配套阅读。",
     "total_copies": 2},
    {"title": "山间来信", "isbn": None, "category": "文学", "authors": ["许文"],
     "summary": "以书信体记录山间四季与普通人家生活的短篇散文集，文字质朴温暖。", "total_copies": 1},
    {"title": "色彩练习", "isbn": None, "category": "艺术", "authors": ["顾青"],
     "summary": "从色相、明度与饱和度出发的绘画基础训练，配有大量练习与配色示例。", "total_copies": 1},
    {"title": "三体", "isbn": "9787536692930", "category": "文学", "authors": ["刘慈欣"],
     "summary": "长篇科幻小说：人类文明与三体文明相遇，在宇宙尺度上思考科学、社会与未来命运。",
     "total_copies": 2},
    {"title": "乡土中国", "isbn": "9787301174821", "category": "文学", "authors": ["费孝通"],
     "summary": "社会学经典：从差序格局与礼治秩序出发，理解中国乡土社会的结构与人与人之间的联系。",
     "total_copies": 2},
    {"title": "人工智能：现代方法", "isbn": "9787111636243", "category": "计算机", "authors": ["顾青"],
     "summary": "人工智能经典教材，覆盖搜索、知识表示、机器学习与深度学习，系统梳理智能体与未来社会的技术基础。",
     "total_copies": 2},
]


def seed_demo_catalog(service):
    if not getattr(type(service), "supports_admin", False):
        raise RuntimeError("catalog service is not connected")
    created = {"categories": 0, "authors": 0, "books": 0}

    categories = {item["name"]: item["id"] for item in service.categories()}
    for name in DEMO_CATEGORIES:
        if name not in categories:
            categories[name] = service.create_category(name)["id"]
            created["categories"] += 1

    authors = {item["name"]: item["id"] for item in service.authors()}
    for name in DEMO_AUTHORS:
        if name not in authors:
            authors[name] = service.create_author(name)["id"]
            created["authors"] += 1

    existing_titles = {
        book["title"]
        for book in service.admin_list_books(page=1, page_size=1000)["items"]
    }
    for book in DEMO_BOOKS:
        if book["title"] in existing_titles:
            continue
        service.create_book({
            "title": book["title"],
            "isbn": book["isbn"],
            "category_id": categories[book["category"]],
            "author_ids": [authors[name] for name in book["authors"]],
            "summary": book["summary"],
            "total_copies": book["total_copies"],
        })
        created["books"] += 1
    return created


def main():
    from ..core.config import Settings
    from ..core.database import Database

    settings = Settings.from_env()
    database = Database(settings)
    database.start()
    try:
        service = CatalogService(database, settings)
        service.initialize()
        print(json.dumps(seed_demo_catalog(service), ensure_ascii=False))
    finally:
        database.close()


if __name__ == "__main__":
    main()
