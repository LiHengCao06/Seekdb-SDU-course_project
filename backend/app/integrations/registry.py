from importlib import import_module

from ..core.errors import ApiError
from .demo import DemoLibrary


class Unavailable:
    def __init__(self, component):
        self.component = component

    def __getattr__(self, name):
        def unavailable(*args, **kwargs):
            raise ApiError(503, "MODULE_NOT_CONNECTED", f"{self.component}服务尚未接入，请稍后再试")
        return unavailable


class Integrations:
    def __init__(self, database, settings, identities):
        # Never pair real catalog IDs with unrelated memory-fixture loan data.
        has_plugins = any((settings.catalog_factory, settings.loans_factory, settings.search_factory))
        demo = DemoLibrary(identities) if settings.integration_mode == "demo" and not has_plugins else None
        self.labels = {}
        for component, factory in (("catalog", settings.catalog_factory), ("loans", settings.loans_factory),
                                   ("search", settings.search_factory)):
            if factory:
                module, attribute = factory.split(":", 1)
                service = getattr(import_module(module), attribute)(database, settings)
                self.labels[component] = "connected"
            elif demo is not None and component != "search":
                service = demo
                self.labels[component] = "demo"
            else:
                service = Unavailable({"catalog": "图书", "loans": "借阅", "search": "语义检索"}[component])
                self.labels[component] = "unavailable"
            setattr(self, component, service)

    def close(self):
        # Optional cleanup hook for model handles or clients owned by adapters.
        seen = set()
        for name in ("catalog", "loans", "search"):
            service = getattr(self, name)
            if id(service) in seen or isinstance(service, (DemoLibrary, Unavailable)):
                continue
            seen.add(id(service))
            close = getattr(service, "close", None)
            if callable(close):
                close()
