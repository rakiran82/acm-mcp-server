import asyncio
from typing import Optional

from fastmcp import FastMCP
from pydantic import Field

from .client import (
    ACMClientError,
    case_id,
)
from .case_client import CaseClient
from .config import (
    DOMAINS,
    SOLUTIONS_BY_DOMAIN,
    Settings,
    get_config_value,
    get_settings,
)
from .pe_client import ProcessEngineClient


settings = get_settings()
mcp = FastMCP(
    "ACM-MCP-Server",
    instructions=(
        "MCP tools for IBM Case Manager CASEREST and Process Engine P8BPMREST. "
        "Choose a domain with acm_resolve_domain or acm_list_domains. "
        "All Process Engine writes are dry-run by default and require confirm=true."
    ),
)


def _environment(environment: Optional[str]) -> str:
    selected = (environment or settings.default_domain).strip().lower()
    if selected not in DOMAINS:
        raise ValueError(f"Unknown environment {selected!r}; choose from {', '.join(DOMAINS)}")
    return selected


def case_client(environment: Optional[str]) -> CaseClient:
    return CaseClient(settings, _environment(environment))


def pe_client(environment: Optional[str]) -> ProcessEngineClient:
    return ProcessEngineClient(settings, _environment(environment))


def _params(**kwargs) -> dict:
    return {key: value for key, value in kwargs.items() if value is not None}


def _preview(method: str, path: str, params: dict | None = None) -> dict:
    return {
        "dryRun": True,
        "method": method,
        "path": f"/{path.lstrip('/')}",
        "params": params or {},
        "message": "No change made. Review this preview, then call again with confirm=true.",
    }


async def _workitem_write(
    workitem_id: str,
    action: str,
    payload: dict | None,
    method: str,
    environment: Optional[str],
    confirm: bool,
) -> dict:
    path = f"workitems/{case_id(workitem_id)}/{action}"
    if not confirm:
        return _preview(method, path, payload)

    client = pe_client(environment)
    _, etag = await client.get_with_etag(
        f"workitems/{case_id(workitem_id)}",
        _params(connectionPoint=(payload or {}).get("connectionPoint")),
    )
    if not etag:
        raise ACMClientError(
            "The work item response did not include an ETag; refusing the write to "
            "avoid overwriting concurrent changes."
        )
    return await client.write(method, path, payload, headers={"If-Match": etag})


@mcp.tool
async def acm_get_case_details(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get case details from CASEREST."""
    return await case_client(environment).get(
        f"case/{case_id(case_id_value)}",
        _params(targetObjectStore=target_object_store),
    )


@mcp.tool
async def acm_get_case_history(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get a case audit/history log."""
    return await case_client(environment).get(
        f"case/{case_id(case_id_value)}/history",
        _params(targetObjectStore=target_object_store),
    )


@mcp.tool
async def acm_get_case_comments(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get comments attached to a case."""
    return await case_client(environment).get(
        f"case/{case_id(case_id_value)}/comments",
        _params(targetObjectStore=target_object_store),
    )


@mcp.tool
async def acm_get_case_tasks(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get tasks associated with a case."""
    return await case_client(environment).get(
        f"case/{case_id(case_id_value)}/tasks",
        _params(targetObjectStore=target_object_store),
    )


@mcp.tool
async def acm_get_case_360_view(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Aggregate case details, history, comments, and tasks."""
    client = case_client(environment)
    encoded_id = case_id(case_id_value)
    params = _params(targetObjectStore=target_object_store)
    details, history, comments, tasks = await asyncio.gather(
        client.get(f"case/{encoded_id}", params),
        client.get(f"case/{encoded_id}/history", params),
        client.get(f"case/{encoded_id}/comments", params),
        client.get(f"case/{encoded_id}/tasks", params),
    )
    return {
        "caseId": case_id_value,
        "environment": _environment(environment),
        "details": details,
        "history": history,
        "comments": comments,
        "tasks": tasks,
    }


@mcp.tool
async def acm_search_case_details(
    query: str,
    target_object_store: str,
    max_results: int = Field(default=50, ge=1, le=500),
    environment: Optional[str] = None,
) -> dict:
    """Search cases by P8 query and optional object store."""
    client = case_client(environment)
    return await client.get_url(
        f"{client.origin_url}/CaseManager/resources/"
        f"{case_id(target_object_store)}/Query",
        _params(skipCount=0, maxItems=max_results, q=query),
    )


@mcp.tool
async def acm_get_case_types_for_solution(
    solution_name: str,
    environment: Optional[str] = None,
) -> dict:
    """List case types defined for an ACM solution."""
    return await case_client(environment).get(
        f"solution/{case_id(solution_name)}/casetypes"
    )


@mcp.tool
async def acm_get_target_object_stores(environment: Optional[str] = None) -> dict:
    """List available target object stores."""
    return await case_client(environment).get("targetobjectstores")


@mcp.tool
async def acm_get_target_object_store(
    object_store_name: str,
    environment: Optional[str] = None,
) -> dict:
    """Get metadata for a target object store."""
    return await case_client(environment).get(
        f"targetobjectstore/{case_id(object_store_name)}"
    )


@mcp.tool
async def acm_find_related_cases_by_reference(
    reference: str,
    reference_property: str = "AccountNumber",
    target_object_store: Optional[str] = None,
    max_results: int = Field(default=50, ge=1, le=500),
    environment: Optional[str] = None,
) -> dict:
    """Find cases sharing a reference value, such as an account or merchant reference."""
    params = _params(
        reference=reference,
        referenceProperty=reference_property,
        targetObjectStore=target_object_store,
        maxItems=max_results,
    )
    return await case_client(environment).get("relatedcases", params)


@mcp.tool
async def acm_get_queue_elements(
    queue_name: str,
    workbasket_name: Optional[str] = None,
    connection_point: Optional[str] = None,
    participant: Optional[str] = None,
    web_id: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List/filter work items in a queue or workbasket."""
    return await pe_client(environment).get(
        "workitems",
        _params(
            queueName=queue_name,
            workbasketName=workbasket_name,
            connectionPoint=connection_point,
            participant=participant,
            webId=web_id,
        ),
    )


@mcp.tool
async def acm_get_workbasket(
    workbasket_name: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get a workbasket definition and its metadata."""
    return await pe_client(environment).get(
        f"workbaskets/{case_id(workbasket_name)}",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_list_workbaskets(
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List workbaskets."""
    return await pe_client(environment).get(
        "workbaskets", _params(connectionPoint=connection_point)
    )


@mcp.tool
async def acm_list_queues(
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List queues."""
    return await pe_client(environment).get(
        "queues", _params(connectionPoint=connection_point)
    )


@mcp.tool
async def acm_get_queue_definition(
    queue_name: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get queue definition and columns."""
    return await pe_client(environment).get(
        f"queues/{case_id(queue_name)}",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_get_workclass(
    workclass_name: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get a work-class definition."""
    return await pe_client(environment).get(
        f"workclasses/{case_id(workclass_name)}",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_list_workclasses(
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List available work classes."""
    return await pe_client(environment).get(
        "workclasses", _params(connectionPoint=connection_point)
    )


@mcp.tool
async def acm_get_workclass_properties(
    workclass_name: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get properties for a work class."""
    return await pe_client(environment).get(
        f"workclasses/{case_id(workclass_name)}/properties",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_get_workclass_steps(
    workclass_name: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get workflow steps for a work class."""
    return await pe_client(environment).get(
        f"workclasses/{case_id(workclass_name)}/steps",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_explore_workclass(
    connection_point: str,
    workclass_name: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List work classes, or inspect a specific work class."""
    if workclass_name:
        return await acm_get_workclass.fn(workclass_name, connection_point, environment)
    return await acm_list_workclasses.fn(connection_point, environment)


@mcp.tool
async def acm_get_workitem(
    workitem_id: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get work-item data."""
    return await pe_client(environment).get(
        f"workitems/{case_id(workitem_id)}",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_get_workitem_history(
    workitem_id: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get history for a work item."""
    return await pe_client(environment).get(
        f"workitems/{case_id(workitem_id)}/history",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_lock_workitem(
    workitem_id: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
    confirm: bool = False,
) -> dict:
    """Lock a work item after a dry-run preview and explicit confirmation."""
    return await _workitem_write(
        workitem_id, "lock", _params(connectionPoint=connection_point),
        "POST", environment, confirm,
    )


@mcp.tool
async def acm_unlock_workitem(
    workitem_id: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
    confirm: bool = False,
) -> dict:
    """Unlock a work item after a dry-run preview and explicit confirmation."""
    return await _workitem_write(
        workitem_id, "unlock", _params(connectionPoint=connection_point),
        "POST", environment, confirm,
    )


@mcp.tool
async def acm_save_workitem(
    workitem_id: str,
    properties: dict,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
    confirm: bool = False,
) -> dict:
    """Save work-item properties after dry-run and explicit confirmation."""
    payload = {"properties": properties, **_params(connectionPoint=connection_point)}
    return await _workitem_write(
        workitem_id, "save", payload, "PUT", environment, confirm
    )


@mcp.tool
async def acm_dispatch_workitem(
    workitem_id: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
    confirm: bool = False,
) -> dict:
    """Dispatch a work item after dry-run and explicit confirmation."""
    return await _workitem_write(
        workitem_id, "dispatch", _params(connectionPoint=connection_point),
        "POST", environment, confirm,
    )


@mcp.tool
async def acm_reassign_workitem(
    workitem_ids: list[str],
    participant: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
    confirm: bool = False,
) -> dict:
    """Reassign one or more work items; preview first, then confirm with ETag protection."""
    if not workitem_ids:
        raise ValueError("workitem_ids must contain at least one work item")
    payload = _params(participant=participant, connectionPoint=connection_point)
    if not confirm:
        return {
            "dryRun": True,
            "action": "reassign",
            "items": [
                {
                    "workitemId": item_id,
                    **_preview(
                        "POST",
                        f"workitems/{case_id(item_id)}/reassign",
                        payload,
                    ),
                }
                for item_id in workitem_ids
            ],
            "message": "No changes made. Review the full batch preview and confirm explicitly.",
        }

    client = pe_client(environment)
    snapshots = []
    for item_id in workitem_ids:
        _, etag = await client.get_with_etag(
            f"workitems/{case_id(item_id)}",
            _params(connectionPoint=connection_point),
        )
        if not etag:
            raise ACMClientError(
                f"Work item {item_id!r} did not return an ETag; no reassignment was sent."
            )
        snapshots.append((item_id, etag))

    results = []
    for item_id, etag in snapshots:
        try:
            result = await client.write(
                "POST",
                f"workitems/{case_id(item_id)}/reassign",
                payload,
                headers={"If-Match": etag},
            )
        except ACMClientError as exc:
            completed = [item["workitemId"] for item in results]
            raise ACMClientError(
                f"Batch reassignment stopped at {item_id!r}; "
                f"completed work items: {completed!r}. {exc}"
            ) from exc
        results.append({"workitemId": item_id, "result": result})
    return {"dryRun": False, "action": "reassign", "items": results}


@mcp.tool
async def acm_complete_workitem(
    workitem_id: str,
    properties: Optional[dict] = None,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
    confirm: bool = False,
) -> dict:
    """Complete a work item after dry-run and explicit confirmation."""
    payload = _params(properties=properties, connectionPoint=connection_point)
    return await _workitem_write(
        workitem_id, "complete", payload, "POST", environment, confirm
    )


@mcp.tool
async def acm_get_workitem_properties(
    workitem_id: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Read work-item properties."""
    return await pe_client(environment).get(
        f"workitems/{case_id(workitem_id)}/properties",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_get_connection_points(environment: Optional[str] = None) -> dict:
    """List Process Engine connection points."""
    return await pe_client(environment).get("connectionpoints")


@mcp.tool
async def acm_get_participant_workitems(
    participant: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List work items assigned to a participant."""
    return await pe_client(environment).get(
        "workitems",
        _params(participant=participant, connectionPoint=connection_point),
    )


@mcp.tool
async def acm_list_users(
    appspace: Optional[str] = None,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List users available to the Process Engine."""
    return await pe_client(environment).get(
        "security/users",
        _params(appspace=appspace, connectionPoint=connection_point),
    )


@mcp.tool
async def acm_get_user_details(
    user_name: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get security attributes for a user."""
    return await pe_client(environment).get(
        f"security/users/{case_id(user_name)}",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_list_roles(
    appspace: Optional[str] = None,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List security roles."""
    return await pe_client(environment).get(
        "security/roles",
        _params(appspace=appspace, connectionPoint=connection_point),
    )


@mcp.tool
async def acm_get_role_details(
    role_name: str,
    appspace: Optional[str] = None,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get role attributes and members."""
    return await pe_client(environment).get(
        f"security/roles/{case_id(role_name)}",
        _params(appspace=appspace, connectionPoint=connection_point),
    )


@mcp.tool
async def acm_who_has_access(
    appspace: str,
    role_name: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Get members and role attributes for an app-space role."""
    return await pe_client(environment).get(
        f"security/appspaces/{case_id(appspace)}/roles/{case_id(role_name)}",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_list_appspaces(
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List application spaces."""
    return await pe_client(environment).get(
        "security/appspaces", _params(connectionPoint=connection_point)
    )


@mcp.tool
async def acm_get_appspace_roles(
    appspace: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """List roles configured in an app space."""
    return await pe_client(environment).get(
        f"security/appspaces/{case_id(appspace)}/roles",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_get_security_policy(
    appspace: str,
    connection_point: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Read the security policy for an app space."""
    return await pe_client(environment).get(
        f"security/appspaces/{case_id(appspace)}/policy",
        _params(connectionPoint=connection_point),
    )


@mcp.tool
async def acm_get_audit_history(
    case_id_value: Optional[str] = None,
    workitem_id: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Read case or work-item audit history."""
    if case_id_value:
        return await acm_get_case_history.fn(case_id_value, environment=environment)
    if workitem_id:
        return await acm_get_workitem_history.fn(workitem_id, environment=environment)
    raise ValueError("Provide case_id_value or workitem_id")


@mcp.tool
async def acm_get_server_status(environment: Optional[str] = None) -> dict:
    """Check Process Engine service status."""
    return await pe_client(environment).get("diagnostics/status")


@mcp.tool
async def acm_test_connection(environment: Optional[str] = None) -> dict:
    """Check connectivity and authentication for both REST backends."""
    selected = _environment(environment)
    case_result = await case_client(selected).get("targetobjectstores")
    pe_result = await pe_client(selected).get("connectionpoints")
    return {
        "environment": selected,
        "caserest": "ok",
        "p8bpmrest": "ok",
        "targetObjectStores": case_result,
        "connectionPoints": pe_result,
    }


@mcp.tool
async def acm_get_diagnostics(environment: Optional[str] = None) -> dict:
    """Run a live connectivity check against both configured REST backends."""
    selected = _environment(environment)
    case_result, pe_result = await asyncio.gather(
        case_client(selected).get("targetobjectstores"),
        pe_client(selected).get("connectionpoints"),
    )
    return {
        "environment": selected,
        "caserest": "ok",
        "p8bpmrest": "ok",
        "targetObjectStores": case_result,
        "connectionPoints": pe_result,
        "tlsVerification": {
            "case": settings.case_verify_tls,
            "processEngine": settings.pe_verify_tls,
        },
    }


@mcp.tool
async def acm_list_domains() -> dict:
    """List configured domains and credential readiness without returning secret values."""
    result = []
    for domain, config in DOMAINS.items():
        case_url = bool(get_config_value(config.case_base_url_env))
        case_auth = bool(
            get_config_value(config.case_username_env)
            and get_config_value(config.case_password_env)
        )
        pe_url = bool(get_config_value(config.pe_base_url_env))
        pe_auth = bool(
            get_config_value(config.pe_username_env)
            and get_config_value(config.pe_password_env)
        )
        result.append({
            "domain": domain,
            "isDefault": domain == settings.default_domain,
            "caserestConfigured": case_url and case_auth,
            "p8bpmrestConfigured": pe_url and pe_auth,
        })
    return {"domains": result}


@mcp.tool
async def acm_resolve_domain(solution: str) -> dict:
    """Resolve a known ACM solution abbreviation or name to its configured domain."""
    normalized = solution.strip().casefold()
    if not normalized:
        raise ValueError("solution is required")
    mappings = SOLUTIONS_BY_DOMAIN
    domain = mappings.get(normalized)
    if domain is None:
        matches = [
            (name, mapped_domain)
            for name, mapped_domain in mappings.items()
            if normalized in name or name in normalized
        ]
        if len(matches) == 1:
            _, domain = matches[0]
        elif len(matches) > 1:
            raise ValueError(f"Solution {solution!r} is ambiguous; use an exact solution name")
    if domain is None:
        raise ValueError(
            f"No domain mapping is configured for solution {solution!r}. "
            "Add it to ACM_SOLUTIONS_BY_DOMAIN."
        )
    return {"solution": solution, "environment": domain}


@mcp.tool
async def acm_pick_domain_for_solution(solution: str) -> dict:
    """Resolve the backend domain that owns a solution."""
    return await acm_resolve_domain.fn(solution)


@mcp.tool
async def acm_get_domain_info(environment: Optional[str] = None) -> dict:
    """Get a domain's key and default status without exposing hostnames or credentials."""
    selected = _environment(environment)
    return {"domain": selected, "isDefault": selected == settings.default_domain}


@mcp.tool
async def acm_explore_case_type(
    case_type_name: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Inspect case types and their metadata."""
    return await case_client(environment).get(
        f"casetype/{case_id(case_type_name)}",
        _params(targetObjectStore=target_object_store),
    )


@mcp.tool
async def acm_get_case_summary(
    case_id_value: str,
    target_object_store: Optional[str] = None,
    environment: Optional[str] = None,
) -> dict:
    """Return a compact case summary from case details and tasks."""
    details, tasks = await asyncio.gather(
        acm_get_case_details.fn(case_id_value, target_object_store, environment),
        acm_get_case_tasks.fn(case_id_value, target_object_store, environment),
    )
    return {"caseId": case_id_value, "details": details, "tasks": tasks}


@mcp.prompt(name="getting_started")
def getting_started() -> str:
    return (
        "Start by calling acm_list_domains. Resolve a solution with "
        "acm_resolve_domain before querying it. Read operations do not mutate data; "
        "Process Engine writes require a dry-run preview and explicit confirmation."
    )


@mcp.prompt(name="case_lookup")
def case_lookup(
    case_id_value: str,
    target_object_store: str,
    environment: str = "cms",
) -> str:
    return (
        f"Investigate case {case_id_value} in object store {target_object_store} "
        f"on domain {environment}. Call acm_get_case_details, acm_get_case_history, "
        "acm_get_case_comments, and acm_get_case_tasks. Summarize evidence and "
        "distinguish observed facts from inferences."
    )


@mcp.prompt(name="browse_workbasket")
def browse_workbasket(
    queue_name: str,
    workbasket_name: str,
    connection_point: str,
    environment: str = "cms",
) -> str:
    return (
        f"Inspect queue {queue_name} and workbasket {workbasket_name} on "
        f"{connection_point} in {environment}. Use acm_get_queue_elements and "
        "acm_get_workbasket; summarize counts and oldest work items."
    )


@mcp.prompt(name="act_on_workitem")
def act_on_workitem(
    workitem_id: str,
    action: str,
    connection_point: str,
    environment: str = "cms",
) -> str:
    return (
        f"Prepare {action} for work item {workitem_id} on {connection_point} "
        f"in {environment}. First inspect the item. Run the matching write tool "
        "with confirm=false and present the preview. Do not execute until the user "
        "explicitly approves; then call again with confirm=true."
    )


@mcp.prompt(name="reassign_case")
def reassign_case(
    workitem_ids: list[str],
    participant: str,
    connection_point: str,
    environment: str = "cms",
) -> str:
    return (
        f"Prepare reassignment of {workitem_ids} to {participant} on "
        f"{connection_point} in {environment}. Call acm_reassign_workitem with "
        "confirm=false first. Show the complete preview and wait for explicit approval."
    )


@mcp.prompt(name="explore_case_type")
def explore_case_type(
    case_type_name: str,
    target_object_store: str,
    environment: str = "cms",
) -> str:
    return (
        f"Explore case type {case_type_name} in {target_object_store} "
        f"on {environment} using acm_explore_case_type. Summarize its properties "
        "and available task types."
    )


@mcp.prompt(name="explore_workclass")
def explore_workclass(
    connection_point: str,
    workclass_name: Optional[str] = None,
    environment: str = "cms",
) -> str:
    return (
        f"Explore work classes on {connection_point} in {environment}"
        + (f", focusing on {workclass_name}." if workclass_name else ".")
        + " Use acm_explore_workclass and explain launchable workflow metadata."
    )


@mcp.prompt(name="who_has_access")
def who_has_access(
    appspace: str,
    role_name: str,
    connection_point: str,
    environment: str = "cms",
) -> str:
    return (
        f"Check role {role_name} in app space {appspace} on {connection_point} "
        f"in {environment} using acm_who_has_access. Report member names and "
        "role attributes; do not infer missing permissions."
    )


@mcp.prompt(name="pick_domain_for_solution")
def pick_domain_for_solution(solution: str) -> str:
    return (
        f"Resolve the ACM solution {solution!r} with acm_resolve_domain first. "
        "Use the returned environment for all subsequent acm_* calls."
    )


def main() -> None:
    mcp.run(
        transport="streamable-http",
        host=settings.mcp_host,
        port=settings.mcp_port,
        path="/mcp",
    )


if __name__ == "__main__":
    main()
