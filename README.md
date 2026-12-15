# ACM MCP Services

MCP (Model Context Protocol) server that exposes the **ACM Case Manager (CASEREST)** and
**Process Engine (PBPMREST)** REST services as tools that GitHub Copilot (or any MCP client)
can call directly from VS Code — no manual curl/Postman calls, no separate UI.

## What it does

| Tool | Endpoint | Purpose |
|---|---|---|
| `acm_get_case_details` | `GET /CaseManager/CASEREST/v1/case/{caseId}?TargetObjectStore={osName}` | Case details from the IBM Case Manager CASREST v1 API |
| `acm_get_case_history` | `GET /CaseManager/CASEREST/v1/case/{caseId}/history?TargetObjectStore={osName}` | Case audit/history log |
| `acm_get_case_comments` | `GET /CaseManager/CASEREST/v1/case/{caseId}/comments?TargetObjectStore={osName}` | Comments on a case |
| `acm_get_case_tasks` | `GET /CaseManager/CASEREST/v1/case/{caseId}/tasks?TargetObjectStore={osName}` | Tasks on a case |
| `acm_get_case_types_for_solution` | `GET /CaseManager/CASEREST/v1/solution/{solutionName}/casetypes` | Case types defined for a solution |
| `acm_get_target_object_store` | `GET /CaseManager/CASEREST/v1/targetobjectstore/{objectStoreName}` | Object-store metadata |
| `acm_search_case_details` | `GET /CaseManager/resources/{osName}/Query?skipCount=&maxItems=&q=` | Search cases via a P8 SQL query (⚠️ blocked at the network/gateway layer on the known host — see repo memory) |

Plus the full Process Engine (PBPMREST) tool set for work classes, queues/workbaskets, work items (reassign/lock/save/dispatch), and security/role lookups — see `server.py` for the complete list of 48 tools.

## Example prompts (MCP "prompts" capability)

Any MCP client can list and insert these reusable, templated prompts — they show up automatically (no need to remember tool names/args) and cover every tool category:

| Prompt | Args | Purpose |
|---|---|---|
| `acm_getting_started` | - | Multi-domain overview, credential setup, workflow |
| `acm_pick_domain_for_solution` | `solution` | Resolve a solution to its domain before calling anything else |
| `acm_case_lookup` | `case_id`, `target_object_store`, `environment` | Full case investigation: details + history + comments + tasks |
| `acm_browse_workbasket` | `queue_name`, `workbasket_name`, `connection_point`, `environment` | List a workbasket's definition, columns, and queued work items |
| `acm_act_on_workitem` | `queue_name`, `web_id`, `connection_point`, `environment` | Safe dry-run-first reassign/lock/save/dispatch workflow |
| `acm_reassign_case` | `queue_name`, `web_id`, `connection_point`, `participant`, `environment` | Dedicated dry-run-then-confirm workflow for reassigning a work item's owner |
| `acm_explore_case_type` | `case_type_name`, `target_object_store`, `environment` | Case type's full property catalog + discretionary task types |
| `acm_explore_workclass` | `connection_point`, `environment`, `workclass_name` (optional) | List/drill into work classes (launchable workflows) |
| `acm_who_has_access` | `appspace`, `role_name`, `connection_point`, `environment` | Role attributes + member list for an app space |

## Multi-domain support

Every tool takes an `environment` argument selecting which backend domain to call. Four domains are pre-configured in `config.py`:

| Domain key | Host | Credential env vars |
|---|---|---|
| `col` | `acmqacol-baw-1.app.syfbank.com` | `CASEREST_USER_COL` / `CASEREST_PASS_COL` |
| `ops` | `acmqaops-baw-2.app.syfbank.com` | `CASEREST_USER_OPS` / `CASEREST_PASS_OPS` |
| `bko` | `acmqabko-baw-3.app.syfbank.com` | `CASEREST_USER_BKO` / `CASEREST_PASS_BKO` |
| `cms` (also `default`) | `acmqa-baw-4.app.syfbank.com` | `CASEREST_USER_CMS` / `CASEREST_PASS_CMS` |

Each domain resolves its own credentials independently, falling back to the unprefixed `CASEREST_USER` / `CASEREST_PASS` if a domain-specific pair isn't set. Use `acm_list_domains` to verify which domains have credentials configured (never exposes the actual values). Add a fifth domain by adding an entry to `CASE_BASE_URLS` / `CASE_SEARCH_BASE_URLS` / `PE_BASE_URLS` in `config.py` (or via `CASE_BASE_URL_<ENV>` / `PE_BASE_URL_<ENV>` overrides) plus its `CASEREST_USER_<ENV>` / `CASEREST_PASS_<ENV>` pair.

## Auto-picking the right domain for a solution

`config.SOLUTIONS_BY_DOMAIN` maps every ACM solution (abbreviation + full name) to its domain, sourced from the Confluence [ACM Solutions](https://syf-agile.atlassian.net/wiki/spaces/ACM/pages/118329971/ACM+Solutions) page. Call `acm_resolve_domain("BSG")` (or a full name / case-type prefix like "BSG_AccountVerification") first to get the right `environment` value, then pass it to any other `acm_*` tool.
