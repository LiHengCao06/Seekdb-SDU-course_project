"""Plugin factory entry point.

Configure with:
    LIBRARY_INTEGRATION_MODE=plugins
    LIBRARY_CATALOG_FACTORY=backend.app.services.catalog_adapter:build
"""
from .catalog import CatalogService


def build(database, settings):
    service = CatalogService(database, settings)
    service.initialize()
    return service
