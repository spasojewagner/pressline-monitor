# ADR 0003: PostgreSQL serving store and Delta raw archive

Status: accepted.

Problem: support both application transactions and lakehouse evidence.
Decision: PostgreSQL owns medallion schemas and work-order transactions. A Delta
bronze mirror preserves payload bytes through lossless base64, partitioned by
date/line. A transactional outbox bit and Delta merge repair interrupted copies.
DuckDB executes SQL aggregation over typed Arrow data sourced from silver.
Consequence: two storage systems need reconciliation. There is no distributed
transaction and the worker is single-writer. Delta silver/gold is deferred rather
than implied. Free hosting needs either local lake retention or paid persistence.
