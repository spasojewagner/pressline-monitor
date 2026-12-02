# ADR 0005: Render assistant claims from allow-listed tools

Status: accepted.

Problem: a portfolio assistant must not invent manufacturing numbers or mutate data.
Decision: providers select a fixed read tool with no SQL arguments. The server
executes it over read views and renders the answer from its result. Return tool
results under every answer. Deterministic mock selection is the default.
Consequence: a narrow question set, but predictable provenance and no model-written
SQL or unverified numeric output. General conversational analysis is deferred.
