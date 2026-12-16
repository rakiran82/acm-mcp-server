# ACM MCP Server

An MCP server for IBM Case Manager (CASEREST) and Process Engine (P8BPMREST). It exposes case, queue, work-item, security, diagnostics, and domain operations to MCP clients through one Streamable HTTP endpoint.

The server supports four configurable backend domains (`col`, `ops`, `bko`, and `cms`) and provides 49 tools plus nine guided MCP prompts.

## Features

- Case details, history, comments, tasks, case types, object stores, search, and related-case lookup
- Process Engine work classes, queues, workbaskets, work items, and connection points
- Security and access lookups for users, roles, and app spaces
- Diagnostics and domain discovery
- Four independently configured backend domains
- All work-item writes default to dry-run and require `confirm=true`
- Reassignment fetches the current work-item ETag and sends `If-Match` to guard against concurrent changes
- Nine guided prompts covering the primary investigator and manager workflows

## Tools

### Case and object-store tools

`acm_get_case_details`, `acm_get_case_history`, `acm_get_case_comments`, `acm_get_case_tasks`, `acm_get_case_360_view`, `acm_search_case_details`, `acm_get_case_types_for_solution`, `acm_get_target_object_stores`, `acm_get_target_object_store`, `acm_find_related_cases_by_reference`, `acm_explore_case_type`, `acm_get_case_summary`

### Process Engine and work-item tools

`acm_get_queue_elements`, `acm_get_workbasket`, `acm_list_workbaskets`, `acm_list_queues`, `acm_get_queue_definition`, `acm_get_workclass`, `acm_list_workclasses`, `acm_get_workclass_properties`, `acm_get_workclass_steps`, `acm_explore_workclass`, `acm_get_workitem`, `acm_get_workitem_history`, `acm_lock_workitem`, `acm_unlock_workitem`, `acm_save_workitem`, `acm_dispatch_workitem`, `acm_reassign_workitem`, `acm_complete_workitem`, `acm_get_workitem_properties`, `acm_get_connection_points`, `acm_get_participant_workitems`

### Security, audit, diagnostics, and domain tools

`acm_list_users`, `acm_get_user_details`, `acm_list_roles`, `acm_get_role_details`, `acm_who_has_access`, `acm_list_appspaces`, `acm_get_appspace_roles`, `acm_get_security_policy`, `acm_get_audit_history`, `acm_get_server_status`, `acm_test_connection`, `acm_get_diagnostics`, `acm_list_domains`, `acm_resolve_domain`, `acm_pick_domain_for_solution`, `acm_get_domain_info`

## Guided prompts

The MCP prompt catalog contains:

1. `getting_started`
2. `case_lookup`
3. `browse_workbasket`
4. `act_on_workitem`
5. `reassign_case`
6. `explore_case_type`
7. `explore_workclass`
8. `who_has_access`
9. `pick_domain_for_solution`

Prompts include tool-selection guidance and require review and explicit approval before a write operation.

## Architecture

```mermaid
flowchart LR
    COPILOT["GitHub Copilot / MCP Client"] -->|"Streamable HTTP"| SERVER["FastMCP Server"]
    SERVER --> CASE["case_client.py<br/>CASEREST + CMIS query"]
    SERVER --> PE["pe_client.py<br/>P8BPMREST"]
    CONFIG["config.py<br/>domain URLs, credentials, solution map"] --> CASE
    CONFIG --> PE
    CASE --> COL["col"]
    CASE --> OPS["ops"]
    CASE --> BKO["bko"]
    CASE --> CMS["cms / default"]
    PE --> COL
    PE --> OPS
    PE --> BKO
    PE --> CMS
```

## Configuration

Copy `.env.example` to `.env` for local development. Use a secret manager or platform-bound credentials in deployed environments. Do not commit credentials, private endpoint URLs, or production configuration.

Each domain has separate CASEREST and P8BPMREST URLs and credentials:

| Domain key | Case URL | Process Engine URL | Credential suffix |
|---|---|---|---|
| `col` | `CASE_BASE_URL_COL` | `PE_BASE_URL_COL` | `_COL` |
| `ops` | `CASE_BASE_URL_OPS` | `PE_BASE_URL_OPS` | `_OPS` |
| `bko` | `CASE_BASE_URL_BKO` | `PE_BASE_URL_BKO` | `_BKO` |
| `cms` | `CASE_BASE_URL_CMS` | `PE_BASE_URL_CMS` | `_CMS` |

Credential variable names are `CASEREST_USER_<DOMAIN>`, `CASEREST_PASS_<DOMAIN>`, `P8BPMREST_USER_<DOMAIN>`, and `P8BPMREST_PASS_<DOMAIN>`. `PE_BASE_URL_<DOMAIN>` should be the full P8BPMREST service root expected by your deployment.

`DEFAULT_DOMAIN` defaults to `cms`. Set `CASE_VERIFY_TLS` and `PE_VERIFY_TLS` to `true`; do not disable certificate validation in production.

### Solution-to-domain mapping

`config.SOLUTIONS_BY_DOMAIN` contains the application-to-domain assignments. Optional entries in `ACM_SOLUTIONS_BY_DOMAIN` override or extend the built-in map using a JSON object whose values are one of `col`, `ops`, `bko`, or `cms`. The runtime rejects unknown domain keys and ambiguous partial matches.

Example override format:

```dotenv
ACM_SOLUTIONS_BY_DOMAIN={"EXAMPLE_SOLUTION":"cms"}
```

`acm_resolve_domain` returns the selected domain. `acm_list_domains` reports whether each backend has its endpoint and credential pair configured; it never returns secret values.

## Safe write behavior

Work-item lock, unlock, save, dispatch, completion, and reassignment tools return a dry-run preview unless called with `confirm=true`. For a confirmed write, the server first fetches the latest work item, reads its ETag, and includes `If-Match` in the write request. If the read response has no ETag, the write is refused. Obtain explicit user approval before confirming any mutation.

## Run locally

Requirements: Python 3.10 or later.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
python -m filenet_case_mcp.server
```

The MCP endpoint is `http://127.0.0.1:8080/mcp`.

## Deploy to PCF

Configure `MCP_HOST=0.0.0.0`, the platform-provided `PORT`/`MCP_PORT`, the four domains' backend URLs and credentials, and TLS validation through secure environment configuration. Do not put credentials in the manifest or source control. The included `manifest.yml` is a starting point and must be reviewed against the target platform's runtime and networking requirements.

## Docker

```powershell
docker build -t acm-mcp-server .
docker run --rm -p 8080:8080 --env-file .env acm-mcp-server
```

Do not pass a production `.env` file in a public image or commit it to source control.

## Tests

```powershell
python -m pip install -e ".[dev]"
python -m pytest
```

Tests use mocks and do not require access to backend systems.
