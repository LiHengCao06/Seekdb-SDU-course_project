"""Catalog service: CatalogPort (reader reads) plus admin catalog operations.

Business checks, row locks and sync-job enqueueing live in CatalogRepository;
this layer is the wiring point for the plugin factory and the FastAPI routes.
"""
from ..repositories.catalog import CatalogRepository


class CatalogService:
    supports_admin = True

    def __init__(self, database, settings=None):
        self.database = database
        self.settings = settings
        self.repository = CatalogRepository(database)

    def initialize(self):
        self.repository.initialize()

    # ---- CatalogPort (used by backend/app/api/portal.py) ----

    def list_books(self, *, q="", category_id=None, author_id=None, available_only=False,
                   page=1, page_size=12):
        return self.repository.list_books(
            q=q, category_id=category_id, author_id=author_id,
            available_only=available_only, page=page, page_size=page_size,
        )

    def get_book(self, book_id):
        return self.repository.get_book_view(book_id, active_only=True)

    def categories(self):
        return self.repository.categories()

    # ---- admin: books ----

    def admin_list_books(self, *, q="", category_id=None, author_id=None, page=1, page_size=20,
                         status=None):
        return self.repository.list_all_books(
            q=q, category_id=category_id, author_id=author_id,
            page=page, page_size=page_size, status=status,
        )

    def admin_get_book(self, book_id):
        return self.repository.get_book_view(book_id, active_only=False)

    def create_book(self, values):
        return self.repository.create_book(values)

    def update_book(self, book_id, changes):
        return self.repository.update_book(book_id, changes)

    def deactivate_book(self, book_id):
        return self.repository.deactivate_book(book_id)

    def adjust_inventory(self, book_id, delta, reason):
        return self.repository.adjust_inventory(book_id, delta, reason)

    # ---- admin: authors / categories ----

    def authors(self, q=""):
        return self.repository.authors(q)

    def create_author(self, name):
        return self.repository.create_author(name)

    def rename_author(self, author_id, name):
        return self.repository.rename_author(author_id, name)

    def delete_author(self, author_id):
        return self.repository.delete_author(author_id)

    def create_category(self, name):
        return self.repository.create_category(name)

    def rename_category(self, category_id, name):
        return self.repository.rename_category(category_id, name)

    def delete_category(self, category_id):
        return self.repository.delete_category(category_id)

    # ---- admin: search sync ----

    def list_sync_jobs(self, *, state=None, book_id=None, page=1, page_size=20):
        return self.repository.list_sync_jobs(state=state, book_id=book_id, page=page, page_size=page_size)

    def sync_status(self):
        return self.repository.sync_status()

    def retry_sync_job(self, job_id):
        return self.repository.retry_sync_job(job_id)

    def rebuild_sync_jobs(self):
        return self.repository.rebuild_sync_jobs()

    def close(self):
        return None
