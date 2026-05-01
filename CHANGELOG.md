# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed
- JWT auth failed for accounts whose identifier includes a region or cloud
  segment (e.g. `myaccount.us-east-1`, `myaccount.ap-southeast-2.aws`).
  The JWT `iss` / `sub` now strip the region/cloud suffix to match Snowflake's
  account-locator convention; replication accounts (`*.global`) and the
  org-account form (`myorg-myaccount`) are handled the same way as in the
  official `snowflake-connector-python`. URL construction is unchanged.

## [0.1.4] - 2026-04-08

### Changed
- README restructured with table of contents and improved organization

## [0.1.3] - 2026-04-04

### Added
- PyPI and GitHub badges with cross-links in README

### Fixed
- CLI demo GIF now renders on PyPI (uses absolute GitHub URL)

## [0.1.2] - 2026-04-04

### Added
- Optional TLS warmup via `warmup` parameter for faster first query in serverless
- Benchmarks section in README with comparison against snowflake-connector-python
- Serverless usage example in README
- CLI demo GIF in README

## [0.1.1] - 2026-04-04

### Added
- CLI: spinner animation while queries run
- CLI: colored table output with box-drawing characters
- CLI: colored summary line showing row count and timing
- CLI: column width cap (40 chars) to prevent table blowout
- Configurable session timezone via `timezone` parameter (defaults to UTC)
- Configurable HTTP connection pool size via `pool_size` parameter
- Retry with exponential backoff on partition fetches for large result sets

### Fixed
- SQL injection: table and column names in `insert_many()` are now quoted
- SQL injection: procedure names in `call()` are now quoted
- SQL injection: `file_format` values in `export()` are now validated

### Changed
- Type coercion: `coerce_row()` now mutates in place instead of allocating a new list per row
- Type coercion: boolean parsing uses set lookup instead of `.lower()`
- Type coercion: timestamp parsing tries `fromisoformat` first (C-level fast) before strptime fallback
- CLI: all colors and spinner disabled when output is piped (TTY-aware)

## [0.1.0] - 2026-04-03

### Added
- `SnowflakeClient` with JWT keypair authentication via Snowflake SQL API
- Query methods: `query`, `query_one`, `query_scalar`, `query_column`, `query_df`, `query_stream`
- DML execution via `execute` with rows-affected return
- `insert_many` for efficient batch inserts with auto-chunking
- Transaction support via context manager with `SET` variable support
- Async query submission via `submit` returning `QueryHandle`
- Stored procedure calls via `call` with VARIANT result parsing
- Export via `export` (COPY INTO) with sync and async modes
- Automatic type coercion (Snowflake strings -> Python int, Decimal, datetime, bool, etc.)
- Transparent result pagination across partitions
- Result mapping to dataclasses and Pydantic models via `row_type`
- `from_env()` factory for environment variable configuration
- Automatic retry with exponential backoff on transient errors
- Query profiling hook via `on_query` callback
- CLI tool (`snowflake-rest query`) with table, CSV, JSON, JSONL output formats
- Context manager support for clean session lifecycle
