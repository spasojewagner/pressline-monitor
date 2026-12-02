# ADR 0001: Preserve separate medallion layers

Status: accepted.

Problem: a fault-injected demo needs trustworthy metrics without losing evidence.
Decision: preserve every delivery in bronze, store validated identities in silver,
and publish shift summaries in gold. Keep rejects and committed source watermarks.
Consequence: more storage and replay code, but transparent quality accounting,
idempotent accepted events and an inspectable path from KPI to original bytes.
