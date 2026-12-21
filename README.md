# Paraguay Public Procurement Pipeline

An end-to-end data pipeline over **Paraguay's public procurement open data** (DNCP, OCDS format) for 2025: raw CSVs → PostgreSQL (raw / staging / marts) → Metabase dashboard, orchestrated by a Python pipeline with row-count validation.

It answers three questions about how the State spends money:

1. **Who wins the most?** Top suppliers by awarded amount.
2. **Who spends the most?** Top buyers (public entities) by awarded amount.
3. **Is there real competition?** Share of tenders with a single bidder, by procurement method.

![Dashboard](docs/images/dashboard.png)

## Key findings (2025)

- **Health dominates public spending.** After the Ministry of Public Works (MOPC, ~17.5 trillion PYG), the next two buyers are the Social Security Institute (IPS) and the Ministry of Health (MSPBS). Consistently, **7 of the top 10 suppliers are health-sector companies** (medicines, medical equipment).
- **Few giant contracts vs. many medium ones.** Some top suppliers won only 2–3 processes (e.g. a foreign fuel trader, a medical consortium), while others reached the top through volume (60–80 processes each).
- **Competition is weak in the most used methods.** *Menor Cuantía* (small purchases, 6,559 tenders, the most common method) had **a single bidder in 45%** of cases. Exceptional direct contracting reaches **88%**. Open national tenders sit around 28%.

## Architecture

```
DNCP open data (CSV, OCDS flattened)
        │   pipeline/run.py (Python + psycopg) orchestrates every step
        ▼
  raw      → 4 tables loaded as-is (all TEXT) with COPY FROM STDIN;
        │     DDL generated from CSV headers
        │
        ▼
  staging  → typed, renamed, cleaned (timestamps, numeric amounts, trimmed names,
        │     derived status, role flags), primary keys enforced
        ▼
  marts    → one table per dashboard question
        │
        ▼
  validate → row counts checked against expected values; the run fails on mismatch
        │
        ▼
  Metabase → dashboard (reads only the marts schema)
```

| Layer | Tables | Rows |
|---|---|---|
| raw / staging | `main` (tenders) | 10,876 |
| | `awards` | 16,545 |
| | `awards_suppliers` | 16,549 |
| | `parties` | 59,128 |
| marts | `top_suppliers` | 3,113 |
| | `top_buyers` | 332 |
| | `competition_by_method` | 34 |

**Stack:** Python (psycopg 3), PostgreSQL 16, SQL, Docker Compose, Bash, Metabase.

## Business rules

- **Awarded amount** = awards that are not `cancelled`, with `amount > 0`, in **PYG only**.
- Awards with no status but status detail *"Vencida Orden de Compra"* are mapped to a new status `expired` and **do** count.
- **Estimated amount** (tender) ≠ **awarded amount** (award). Only awarded amounts are used for spending.
- `number_of_tenderers` NULL means "no data", not zero; single-bidder % is computed only over tenders with data.
- Contact data of parties (names, emails, phones) is **excluded** from staging (PII).

## Known data issues

- **Currency mislabeling:** 87 awards are tagged USD, but many are clearly PYG amounts with the wrong currency (e.g. an ANDE 220 kV line tender whose public estimate is ~USD 120M shows hundreds of billions "USD"). Decision: kept in staging, **excluded from totals**.
- **Duplicate award IDs:** `awards.id` is not unique across tenders; the real key is `(award_id, ocid)`.
- **Inconsistent casing** in procurement methods (normalized with `initcap`).
- **Consortiums:** 4 awards have more than one supplier; joining awards to suppliers can double count those amounts.
- Timestamps come with `-04:00` although Paraguay uses UTC-3 year-round since Oct 2024.

Column-level details for each staging table are in [`docs/`](docs/).

## How to run

Requirements: Docker and Python 3.10+.

```bash
# 1. Configure credentials
cp .env.example .env

# 2. Download the DNCP 2025 CSVs into data/2025/
#    (main.csv, awards.csv, awards_suppliers.csv, parties.csv)

# 3. Start Postgres and Metabase
docker compose up -d

# 4. Install dependencies
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 5. Run the pipeline: create raw → load CSVs → staging → marts → validate
python pipeline/run.py
```

The pipeline is idempotent: every step drops/truncates before recreating, so it can be re-run safely.

Metabase runs at http://localhost:3000 (connect to host `db`, port `5432`, schema `marts`).

Optional:
- `scripts/create_raw_tables.sh <year> > sql/raw/03_raw_schema_generated.sql` regenerates the raw DDL from the CSV headers.
- `sql/raw/05_raw_check.sql` holds the exploratory data quality checks on raw (keys, orphans, amounts by status).

## Repository structure

```
├── pipeline/run.py      Python orchestrator (load, transform, validate)
├── requirements.txt     Python dependencies
├── docker-compose.yml   Postgres + Metabase
├── .env.example         credentials template
├── scripts/             Bash generator for raw DDL
├── sql/
│   ├── raw/             schema + quality checks
│   ├── staging/         typed and cleaned tables
│   └── marts/           one table per dashboard question
├── docs/                staging table docs + dashboard screenshot
└── data/                CSVs (git-ignored)
```

## Future improvements

- Automatic download of the CSVs and support for multiple years.
- Unit tests with pytest.
- Public dashboard in Streamlit.
- Spending by category (goods / services / works) and estimated vs. awarded amount ("savings").
- Split consortium amounts equally among members.
