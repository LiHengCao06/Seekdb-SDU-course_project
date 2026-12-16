from dataclasses import replace

from backend.app.core.errors import ApiError
from backend.app.integrations.registry import Integrations


def test_plugin_factory_and_missing_peer_never_mix_fixture_ids(runtime):
    settings = replace(runtime.state.settings, catalog_factory="tests.integration.adapter_fixture:build_catalog")
    adapters = Integrations(runtime.state.database, settings, runtime.state.identities)
    assert adapters.labels == {"catalog": "connected", "loans": "unavailable", "search": "unavailable"}
    response = adapters.catalog.list_books(q="", category_id=None, author_id=None,
                                           available_only=False, page=1, page_size=12)
    assert response == {"items": [], "total": 0, "page": 1, "page_size": 12}
    try:
        adapters.loans.list_mine(2, page=1, page_size=20)
    except ApiError as exc:
        assert exc.status == 503 and exc.code == "MODULE_NOT_CONNECTED"
    else:
        raise AssertionError("A real catalog must not be paired with fixture loans")


def test_default_unconnected_ports_do_not_silently_enable_demo(runtime):
    settings = replace(runtime.state.settings, integration_mode="plugins")
    adapters = Integrations(runtime.state.database, settings, runtime.state.identities)
    assert set(adapters.labels.values()) == {"unavailable"}
