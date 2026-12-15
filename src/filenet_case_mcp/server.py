import asyncio
from typing import Optional

from fastmcp import FastMCP
from pydantic import Field

from .client import CaseClient, CaseClientError, case_id
from .config import Settings


settings = Settings()
mcp = FastMCP(
    "ACM MCP Server",
    instructions=(
        "Tools for IBM FileNet P8 Case Manager REST APIs. "
        "Use environment to select the target domain. "
        "Read tools are safe; reassignment and workflow actions require explicit confirmation."
    ),
)


def client(environment: Optional[str]) -> CaseClient:
    return CaseClient(settings, environment or settings.default_domain)


@mcp.tool
async def acm_pick_domain_for_solution(
    solution: str,
    environment: Optional[str] = None,
) -> dict:
    """Choose an environment for a solution, favoring an exact environment match."""
    env = environment or settings.default_domain
    if not solution.strip():
        raise ValueError("solution is required")
    return {"solution": solution, "environment": env}


@mcp.tool
async def acm_browse_workbasket(
    workbasket_name: str,
    queue_name: Optional[str] = None,
    target_object_store: Optional[str] = None,
    connection_point: Optional[str] = None,
    participant: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List work items in a workbasket or queue."""
    c = client(environment)
    params = {
        "workbasketName": workbasket_name,
        "queueName": queue_name,
        "targetObjectStore": target_object_store,
        "connectionPoint": connection_point,
        "participant": participant,
    }
    params = {k: v for k, v in params.items() if v is not None}
    return await c.get("workitems", params)


@mcp.tool
async def acm_get_details(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get case details for a case identifier."""
    c = client(environment)
    params = {"targetObjectStore": target_object_store} if target_object_store else None
    return await c.get(f"case/{case_id(case_id_value)}", params)


@mcp.tool
async def acm_get_case_history(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get audit history for a case."""
    c = client(environment)
    params = {"targetObjectStore": target_object_store} if target_object_store else None
    return await c.get(f"case/{case_id(case_id_value)}/history", params)


@mcp.tool
async def acm_get_case_comments(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get comments attached to a case."""
    c = client(environment)
    params = {"targetObjectStore": target_object_store} if target_object_store else None
    return await c.get(f"case/{case_id(case_id_value)}/comments", params)


@mcp.tool
async def acm_get_case_tasks(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get tasks associated with a case."""
    c = client(environment)
    params = {"targetObjectStore": target_object_store} if target_object_store else None
    return await c.get(f"case/{case_id(case_id_value)}/tasks", params)


@mcp.tool
async def acm_get_360_view(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Aggregate case details, history, comments, and tasks into a 360-degree view."""
    c = client(environment)
    params = {"targetObjectStore": target_object_store} if target_object_store else None
    id = case_id(case_id_value)
    details, history, comments, tasks = await asyncio.gather(
        c.get(f"case/{id}", params),
        c.get(f"case/{id}/history", params),
        c.get(f"case/{id}/comments", params),
        c.get(f"case/{id}/tasks", params),
    )
    return {
        "caseId": case_id_value,
        "environment": environment or settings.default_domain,
        "details": details,
        "history": history,
        "comments": comments,
        "tasks": tasks,
    }


@mcp.tool
async def acm_search_cases(
    query: str,
    max_results: int = Field(default=50, ge=1, le=500),
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Search cases with a FileNet P8 SQL query or user-friendly search text."""
    c = client(environment)
    return await c.post(
        "search",
        {
            "query": query,
            "maxResults": max_results,
            "targetObjectStore": target_object_store,
        },
    )


async def reassign_case(
    workitem_id: str,
    participant: str,
    environment: Optional[str] = None,
    confirm: bool = False,
) -> dict:
    """Reassign a work item. Set confirm=true after an explicit user confirmation."""
    if not confirm:
        return {
            "dryRun": True,
            "action": "reassign",
            "workitemId": workitem_id,
            "participant": participant,
            "message": "No change made. Review and call again with confirm=true.",
        }
    c = client(environment)
    return await c.post(
        f"workitems/{case_id(workitem_id)}/reassign",
        {"participant": participant},
    )


@mcp.tool
async def acm_reassign_case(
    workitem_id: str,
    participant: str,
    environment: Optional[str] = None,
    confirm: bool = False,
) -> dict:
    """Reassign a work item. Set confirm=true after an explicit user confirmation."""
    return await reassign_case(workitem_id, participant, environment, confirm)


@mcp.tool
async def acm_save_workitem(
    workitem_id: str,
    properties: dict,
    environment: Optional[str] = None,
    confirm: bool = False,
) -> dict:
    """Save work-item properties. Set confirm=true after an explicit user confirmation."""
    if not confirm:
        return {
            "dryRun": True,
            "action": "save",
            "workitemId": workitem_id,
            "properties": properties,
            "message": "No change made. Review and call again with confirm=true.",
        }
    c = client(environment)
    return await c.post(
        f"workitems/{case_id(workitem_id)}",
        {"properties": properties},
    )


@mcp.tool
async def acm_explore_case_types(
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List case types and launchable workflows for discovery."""
    c = client(environment)
    params = {"targetObjectStore": target_object_store} if target_object_store else None
    return await c.get("casetypes", params)


@mcp.tool
async def acm_get_target_object_stores(
    environment: Optional[str] = None,
) -> dict:
    """List available target object stores."""
    c = client(environment)
    return await c.get("targetobjectstores")


def main() -> None:
    mcp.run(
        transport="streamable-http",
        host=settings.mcp_host,
        port=settings.mcp_port,
        path="/mcp",
    )


if __name__ == "__main__":
    main()
