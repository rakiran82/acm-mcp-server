import pytest

from filenet_case_mcp import server
from filenet_case_mcp.client import ACMClientError
from filenet_case_mcp.config import DOMAINS, SOLUTION_DOMAIN_DEFAULTS, Settings


@pytest.mark.asyncio
async def test_deck_tool_and_prompt_catalog_counts():
    tools = await server.mcp.get_tools()
    prompts = await server.mcp.get_prompts()

    assert len(tools) == 49
    assert {
        "acm_get_case_details",
        "acm_get_queue_elements",
        "acm_reassign_workitem",
        "acm_lock_workitem",
        "acm_dispatch_workitem",
        "acm_list_domains",
        "acm_resolve_domain",
    }.issubset(tools)
    assert set(prompts) == {
        "getting_started",
        "case_lookup",
        "browse_workbasket",
        "act_on_workitem",
        "reassign_case",
        "explore_case_type",
        "explore_workclass",
        "who_has_access",
        "pick_domain_for_solution",
    }


@pytest.mark.asyncio
async def test_reassignment_previews_entire_batch_without_network():
    result = await server.acm_reassign_workitem.fn(
        workitem_ids=["WI-1", "WI-2"],
        participant="backup",
        connection_point="ACM",
        confirm=False,
    )

    assert result["dryRun"] is True
    assert [item["workitemId"] for item in result["items"]] == ["WI-1", "WI-2"]
    assert all(item["method"] == "POST" for item in result["items"])


@pytest.mark.asyncio
async def test_confirmed_reassignment_sends_etag(monkeypatch):
    class FakeProcessEngineClient:
        def __init__(self):
            self.writes = []

        async def get_with_etag(self, path, params=None):
            return {"id": path}, f'"etag-{path.rsplit("/", 1)[-1]}"'

        async def write(self, method, path, payload, headers=None):
            self.writes.append((method, path, payload, headers))
            return {"updated": True}

    fake_client = FakeProcessEngineClient()
    monkeypatch.setattr(server, "pe_client", lambda environment: fake_client)
    result = await server.acm_reassign_workitem.fn(
        workitem_ids=["WI-1", "WI-2"],
        participant="backup",
        connection_point="ACM",
        confirm=True,
    )

    assert result["dryRun"] is False
    assert len(fake_client.writes) == 2
    assert fake_client.writes[0][3]["If-Match"] == '"etag-WI-1"'
    assert fake_client.writes[1][3]["If-Match"] == '"etag-WI-2"'


@pytest.mark.asyncio
async def test_confirmed_reassignment_refuses_missing_etag(monkeypatch):
    class FakeProcessEngineClient:
        async def get_with_etag(self, path, params=None):
            return {"id": path}, None

        async def write(self, *args, **kwargs):
            pytest.fail("write must not run without an ETag")

    monkeypatch.setattr(server, "pe_client", lambda environment: FakeProcessEngineClient())
    with pytest.raises(ACMClientError, match="did not return an ETag"):
        await server.acm_reassign_workitem.fn(
            workitem_ids=["WI-1"],
            participant="backup",
            confirm=True,
        )


def test_four_domain_keys_are_configured():
    assert set(DOMAINS) == {"col", "ops", "bko", "cms"}


def test_spreadsheet_solution_assignments_are_loaded():
    mappings = Settings(acm_solutions_by_domain="{}").solutions_by_domain()

    assert len(SOLUTION_DOMAIN_DEFAULTS) == 28
    assert mappings["lossmit"] == "col"
    assert mappings["complients tracking"] == "bko"
    assert mappings["wwr/dmf"] == "ops"
    assert mappings["wwr"] == "ops"
    assert mappings["cms"] == "bko"


def test_solution_mapping_is_validated_and_case_insensitive():
    settings = Settings(
        acm_solutions_by_domain='{"BSG":"ops","Complaint Management":"cms"}'
    )
    mappings = settings.solutions_by_domain()
    assert mappings["bsg"] == "ops"
    assert mappings["complaint management"] == "cms"


def test_solution_mapping_rejects_unknown_domains():
    settings = Settings(acm_solutions_by_domain='{"BSG":"unknown"}')
    with pytest.raises(ValueError, match="Unknown domain"):
        settings.solutions_by_domain()
