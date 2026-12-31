# Architecture decisions

## ADR-001: Modular monolith
Start with a modular monolith. Split services only when scale or team ownership justifies it.

## ADR-002: Connector abstraction
Own a stable internal connector contract and capability manifest. Provider-specific behavior stays inside adapters.

## ADR-003: Model independence
RANI uses a provider interface. OpenAI is the initial implementation; Anthropic is a later provider adapter.

## ADR-004: Approval-first external actions
Drafting is allowed. Sending externally requires approval by default until a narrowly scoped automation rule is explicitly configured.

## ADR-005: Workspace isolation
All context retrieval and actions are scoped to an explicit active workspace. Personal and business data are isolated.

## ADR-006: Integration vendors are optional
Evaluate Nango, Composio and Pipedream for coverage and economics. Do not make the core product depend on a single integration vendor.
