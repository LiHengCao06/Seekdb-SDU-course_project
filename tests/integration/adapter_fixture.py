"""A contract-test fake, not an application implementation."""
class EmptyCatalog:
    def list_books(self, *, q, category_id, author_id, available_only, page, page_size):
        return {"items": [], "total": 0, "page": page, "page_size": page_size}

    def categories(self):
        return []


def build_catalog(database, settings):
    return EmptyCatalog()
