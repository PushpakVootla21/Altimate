# DevOps as Data Engineering

This repository is a teaching-first `dbt + DuckDB + GitHub Actions` demo that treats the repo like a database. Every code change is scored like a transaction, CI acts like guardrails, and the audit output ends with a "Transaction Receipt" plus an ASCII repo-grade dashboard.

## What This Demo Shows

- A modular dbt project over a small ecommerce dataset.
- Local audit logic for transaction quality, blast radius, lineage depth, and legacy-debt penalties.
- A pluggable Altimate path that upgrades impact analysis from model-level to column-level output.
- Runtime regression and idempotency verification.
- Training patches for a blocking failure and a clean success scenario.

## Quickstart

```bash
make setup
make build
make audit
make report
```

`make setup` prefers a managed Python `3.12` runtime through `uv` when `uv` is installed, which keeps dbt on a supported interpreter even on machines whose default `python3` is newer.

## Scenario Commands

Apply the failure patch:

```bash
make scenario-failure
```

Apply the success patch:

```bash
make scenario-success
```

Both commands use `git apply`. Reverse a scenario with:

```bash
git apply -R --unsafe-paths training/failure.patch
git apply -R --unsafe-paths training/success.patch
```

## Audit Modes

- Default mode uses a local fallback and reports model-level impact only.
- Setting `ALTIMATE_API_KEY` switches the audit to Altimate mode and enables column-level impact output.

## Optional Baseline Refresh

After a healthy build, refresh the checked-in runtime baseline:

```bash
make baseline
```
