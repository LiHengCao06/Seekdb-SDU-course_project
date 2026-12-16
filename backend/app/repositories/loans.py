"""Read-side SQL. One row per loan before pagination."""
from datetime import timezone

LOAN_SOURCE = """
FROM loans l
JOIN books b ON b.id = l.book_id
JOIN categories c ON c.id = b.category_id
JOIN readers r ON r.user_id = l.reader_id
"""
LOAN_FIELDS = """
l.id, l.reader_id, l.operator_id, l.state, l.borrowed_at, l.due_at,
l.closed_at, l.renew_count, l.resolution_note, r.display_name AS reader_name,
b.id AS book_id, b.isbn, b.title, b.summary, b.total_copies, b.available_copies,
b.status, c.id AS category_id, c.name AS category_name
"""


def list_loans(database, *, page, page_size, reader_id=None, state=None, overdue_only=False):
    conditions, params = [], []
    if reader_id is not None:
        conditions.append("l.reader_id = %s")
        params.append(reader_id)
    if state is not None:
        conditions.append("l.state = %s")
        params.append(state)
    # Use the same cutoff for filtering, counting and displaying overdue rows.
    with database.connection() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT UTC_TIMESTAMP(6) AS as_of")
        as_of = cursor.fetchone()["as_of"]
        if overdue_only:
            conditions.append("l.state = 'ACTIVE' AND l.due_at < %s")
            params.append(as_of)
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        cursor.execute("SELECT COUNT(*) AS total FROM loans l" + where, params)
        total = cursor.fetchone()["total"]
        offset = (page - 1) * page_size
        if offset >= total:
            return {"items": [], "total": total, "page": page, "page_size": page_size}
        cursor.execute(
            "SELECT " + LOAN_FIELDS +
            ", l.state = 'ACTIVE' AND l.due_at < %s AS overdue " + LOAN_SOURCE + where +
            " ORDER BY l.borrowed_at DESC, l.id DESC LIMIT %s OFFSET %s",
            (as_of, *params, page_size, offset),
        )
        rows = cursor.fetchall()
        book_ids = list(dict.fromkeys(row["book_id"] for row in rows))
        authors = {book_id: [] for book_id in book_ids}
        if book_ids:
            placeholders = ", ".join("%s" for _ in book_ids)
            cursor.execute(
                "SELECT ba.book_id, a.id, a.name FROM book_authors ba "
                "JOIN authors a ON a.id = ba.author_id "
                f"WHERE ba.book_id IN ({placeholders}) ORDER BY ba.book_id, ba.author_order",
                book_ids,
            )
            for author in cursor.fetchall():
                authors[author["book_id"]].append({"id": author["id"], "name": author["name"]})

    items = []
    for row in rows:
        book = {name: row[name] for name in (
            "isbn", "title", "summary", "total_copies", "available_copies", "status",
        )}
        book.update(id=row["book_id"], authors=authors[row["book_id"]],
                    category={"id": row["category_id"], "name": row["category_name"]})
        for name in ("borrowed_at", "due_at", "closed_at"):
            if row[name] is not None:
                row[name] = row[name].replace(tzinfo=timezone.utc)
        row["book"] = book
        items.append(row)
    return {"items": items, "total": total, "page": page, "page_size": page_size}
