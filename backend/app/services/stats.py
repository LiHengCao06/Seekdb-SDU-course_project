"""Historical popularity and classification, plus currently overdue loans."""
from datetime import datetime, timezone


def summary(database, *, limit, as_of=None):
    if as_of is None:
        as_of = datetime.now(timezone.utc)
    cutoff = as_of.astimezone(timezone.utc).replace(tzinfo=None)
    with database.connection() as connection, connection.cursor() as cursor:
        cursor.execute("""
            SELECT b.id,b.title,COUNT(*) AS loan_count
            FROM loans l JOIN books b ON b.id=l.book_id
            GROUP BY b.id,b.title ORDER BY loan_count DESC,b.id LIMIT %s
        """, (limit,))
        popular = cursor.fetchall()
        cursor.execute("""
            SELECT c.id,c.name,COUNT(l.id) AS loan_count
            FROM categories c LEFT JOIN books b ON b.category_id=c.id
            LEFT JOIN loans l ON l.book_id=b.id
            GROUP BY c.id,c.name ORDER BY c.id
        """)
        categories = cursor.fetchall()
        cursor.execute("""
            SELECT r.user_id,r.display_name,COUNT(*) AS overdue_count
            FROM loans l JOIN readers r ON r.user_id=l.reader_id
            WHERE l.state='ACTIVE' AND l.due_at < %s
            GROUP BY r.user_id,r.display_name ORDER BY overdue_count DESC,r.user_id
        """, (cutoff,))
        overdue = cursor.fetchall()
    return {"as_of": as_of, "popular": popular, "categories": categories, "overdue": overdue}
