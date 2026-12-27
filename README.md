# SnowTrust Analytics

![SnowTrust executive dashboard](docs/images/executive-dashboard.png)

A Snowflake analytics engineering portfolio project for reliable
GTM reporting with data quality checks and controlled dashboard access.

## Business problem

Duplicate invoices and broken customer references can distort business
reporting. Teams need consistent metrics and validation before publishing.

## Solution

SnowTrust transforms five synthetic datasets using SQL and dbt.
A Python workflow builds an isolated snapshot, tests it, and updates
both dashboard tables in one transaction after validation succeeds.

## Technology

Snowflake, SQL, Python, dbt Core, Streamlit, Plotly, and Git.

## Features

- Five staging views and two analytics tables.
- 22 data tests covering IDs, relationships, and fixture metric expectations.
- Isolated duplicate-invoice injection and repair.
- Validation-gated publishing.
- Restricted dashboard reader role with secondary roles disabled.
- Interactive reporting, CSV export, and local publishing status.

## Synthetic demo results

| Metric | Value |
|---|---:|
| Monthly recurring revenue | $9,500 |
| Open pipeline annual contract value | $90,000 |
| Closed-opportunity win rate | 60% |
| Pending invoices | $1,500 |

Reporting date: 2026-12-27.
These are synthetic fixture results, not real business performance.
MRR and invoicing are separate from recognized revenue.

## Run after configuring Snowflake

Source tables, permissions, local profiles.yml, and a private key
must already be configured. Credentials are excluded from Git.

    source .venv/bin/activate
    dbt debug --profiles-dir .
    python scripts/publish.py --source RAW
    streamlit run app.py

## Data quality demonstration

Inject a duplicate into the isolated demo schema:

    python scripts/quality_demo.py inject
    python scripts/publish.py --source DQ_DEMO

Validation should block publication. Repair and retry:

    python scripts/quality_demo.py repair
    python scripts/publish.py --source DQ_DEMO

## Current limitations

- Local prototype with synthetic data. A daily 9:00 AM cron job is installed on the development Mac; unattended execution is not yet verified.
- Publisher uses SYSADMIN; dashboard uses SNOWTRUST_READER.
- Both use the same login, which still holds administrative roles.
- Publish status is a local record, not a warehouse audit ledger.
- Each run attempts to remove its temporary schemas; local test logs remain.
- Direct dbt builds can bypass the publishing gate.

## Scheduled publishing

The local cron job runs scripts/run_pipeline.sh daily at 9:00 AM
in the Mac's local timezone. The Mac must be awake, online, and
have permission to access the project files.

Inspect the installed schedule:

    crontab -l

Inspect execution output:

    tail -n 50 logs/scheduled_publish.log

The cron registration belongs to the local machine and is not
automatically installed by cloning this repository.

## Publishing validation

![SnowTrust publish gate and test results](docs/images/data-quality.png)


## Video walkthroughs

- [Watch demo 1](docs/videos/snowtrust-demo-1.webm)
- [Watch demo 2](docs/videos/snowtrust-demo-2.webm)
