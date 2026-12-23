# semantic-api: kickoff

Task: ar-Tkz@1223. Owner session: the new semantic-api session. Pilot partner: tm-agentic-bi.
Project: /Users/masa/trusty-mpm-projects/duettoresearch/semantic-api (local git repository, no remote).

## Goal
APIs whose definitions and data explain themselves and stay consistent across every request, so that as much as possible of what MCP gives an agent comes from the API contract.

## Owner's words (Codex chat, 2026-12-23, verified)
- 21:02Z: "let's do more research on Semantic APIs, see if a standard has emerged, and let's build a duetto project to track it: semantic-api. The goal is to build as much of mcp into an API as is possible, define a way to proscribe ontology and taxonomy in an API so that definitions and data are self explanatory and consistent across all requests."
- 23:26Z: "Go ahead and use Agentic BI as the pilot. Set up the semantic-api project and get started on the implementation."

## Read first
/Users/masa/trusty-mpm-projects/architect/local/briefs/2026-12-23-semantic-api-assessment.md: sections 4 to 8 and Appendices A and B.

## First slice: RevPAR
1. In this project: profile text under 4 pages, a concept catalog for RevPAR and its parts, and the linter from Appendix B with the planted faults T1 to T9 as tests.
2. In the Agentic BI repository, in your own worktree and branch: `/api/v1` carries stable concept ids, definitions, unit, currency, calculation and missing-value state for RevPAR, from that one contract. The two existing measures labelled "RevPAR" (bookings and market) get different ids and distinguishing names.
3. Checks in CI: an unbound measure fails, a changed meaning under the same id fails, a removed or retyped field fails.
4. Existing clients keep working: add fields only. A change of row shape needs a new version; do not make it in this slice.

Next slice, not now: MCP tools generated from the contract, and the parity test across web, direct agent and MCP.

## Limits
- Synthetic fixtures only. No customer data and no live data access.
- tm-agentic-bi owns that repository: agree the files with it before the first edit, and it reviews and merges. Its issue 565 also touches the query answer; do not edit the same files at the same time.
- No push and no pull request before the Architect's scan. No GitHub repository for this project until the owner names one.
- Heavy builds go to EVO through tm-mpm-utils-01. No container on this Mac. No paid model calls.
- One small catalog file and one lint rule. No service, database or registry.

## First message to the Architect
Your plan in ten lines, the files you agreed with tm-agentic-bi, the task ids in your ledger, and the first commit.

Done looks like: one Agentic BI query returns RevPAR with its definition, unit, currency and missing-value state from the contract; the two RevPAR measures cannot be confused; the drift checks fail on each planted fault and pass on the clean files.
