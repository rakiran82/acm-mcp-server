import pytest

from filenet_case_mcp.server import reassign_case


@pytest.mark.asyncio
async def test_reassignment_requires_confirmation():
    result = await reassign_case(
        workitem_id="WI-1",
        participant="jdoe",
        confirm=False,
    )

    assert result["dryRun"] is True
    assert result["workitemId"] == "WI-1"
    assert "confirm=true" in result["message"]
