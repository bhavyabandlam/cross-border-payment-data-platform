# Cross-Border Payment Settlement & Reconciliation Data Platform

## Overview

An enterprise-style data engineering platform designed to process, validate, reconcile and govern synthetic cross-border payment data.

The project demonstrates an end-to-end local data engineering workflow, from synthetic data generation to business analytics and data governance.

## Business Problem

International payments generate financial records across multiple independent systems. Differences in transaction amounts, exchange rates, fees and settlement records can result in financial discrepancies.

This platform aims to integrate these datasets and produce reliable, traceable and validated financial reports.

## Architecture

Source Systems → Data Ingestion → Bronze → Silver → Data Warehouse → Gold → Business Analytics

Data quality, audit logging, metadata, lineage and governance controls apply throughout the pipeline.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Pipeline development |
| SQL | Data transformation and analytics |
| Faker | Synthetic data generation |
| NumPy | Numerical processing |
| Pandas | Data transformation |
| PyArrow | Parquet storage |
| DuckDB | Analytical data warehouse |
| SQLite | Audit database |
| Pandera | Data validation |
| YAML | Configuration management |
| Pytest | Automated testing |
| Ruff | Code quality |
| Git | Version control |

## Planned Features

- Synthetic relational data generation
- Batch data ingestion
- Medallion architecture
- Data quality and quarantine management
- Star schema data modeling
- Financial reconciliation
- Incremental data loading
- Audit and logging
- Metadata management
- Data catalog
- Data lineage
- Data privacy and masking
- Data governance
- Business intelligence dashboard

## Local Setup

Create a virtual environment:

```bash
python -m venv .venv
```

Activate using Git Bash on Windows:

```bash
source .venv/Scripts/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Verify the environment:

```bash
python -m pip check
python check_setup.py
```

## Configuration

Project settings are maintained in `config/pipeline.yaml`.

## Business Requirements

See `docs/business_requirements.md`.

## Project Status

Phase 1: Local environment setup and business requirements.

Subsequent pipeline and governance features are planned and will be implemented incrementally.

## Disclaimer

All financial records used in this project are synthetic. This project is intended for educational and portfolio purposes and is not a production banking system.

## Day 2 — Synthetic Data Generation and Source Quality

### Implementation

- Generated 10 interconnected synthetic payment datasets containing 39,546 records.
- Implemented CSV, Parquet and JSONL file handling.
- Implemented schema validation using Pandera.
- Validated primary keys, foreign keys and relational integrity.
- Implemented currency conversion and financial consistency checks using Decimal and integer minor units.
- Simulated payment authorizations, settlements, refunds, disputes and chargebacks.
- Introduced controlled settlement discrepancies for downstream reconciliation.
- Implemented SHA-256 file integrity verification.
- Generated dataset-level and column-level profiling reports.
- Implemented source manifest generation and verification.
- Verified byte-for-byte reproducibility of all ten source datasets in the tested environment.

### Verified Results

| Metric | Result |
|---|---:|
| Source datasets | 10 |
| Total records | 39,546 |
| Column profiles | 107 |
| Failed profiling datasets | 0 |
| Source integrity checks | 10/10 passed |
| Reproducibility checks | 10/10 matched |

### Generated Reports

- `data/reports/source_quality_report.csv`
- `data/reports/column_profile_report.csv`
- `data/reports/source_manifest.json`

### Technology Stack

Python, Pandas, NumPy, Faker, PyArrow, Pandera, Pytest, Ruff, YAML, JSON, Hashlib and Git.

### Next Phase

Bronze layer ingestion with batch identification, ingestion metadata, source integrity gates and raw data preservation.

All datasets are synthetic and intended for educational and engineering demonstration purposes.