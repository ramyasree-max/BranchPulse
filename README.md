# BranchPulse — Banking Operations Data Engineering

**Purpose:** A student-friendly Python + PostgreSQL project for practicing ETL, cleaning, relational databases and simple SQL analytics in pgAdmin. All transactions and bank branches are fictional.

## Folder guide

- `data/branches.csv` — five fictional bank branches.
- `data/transactions.json` — 1,205 input records with intentional data-quality problems.
- `schema.sql` — PostgreSQL tables and relationships.
- `etl.py` — JSON/API extraction, cleaning, duplicate detection and upsert into PostgreSQL.
- `sql/analysis.sql` — 18 beginner-friendly business questions and SQL queries.
- `sql/practice.sql` — separate, safe INSERT/UPDATE/DELETE exercise.
- `source_api.py` — optional **backend-only** HTTP source for extraction demo.
- `evidence/` — selected previous ETL audit and clean CSV files, included as historical evidence (not proof of the improved code running).
- `generate.py` — recreates deterministic fictional sample data, overwriting the two source files in `data/`.

## Windows setup in pgAdmin + PowerShell

1. Install Python 3.10+ and PostgreSQL with pgAdmin.
2. Open pgAdmin and create database **branchpulse** (do not recreate if it already has important data).
3. Open its **Query Tool** and run **`schema.sql`** once. It creates `branch`, `calendar_day` and `bank_transaction`.
4. Open PowerShell in this project folder and run:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   Copy-Item .env.example .env
   ```
5. Open `.env` and replace the example PostgreSQL password with your actual credentials. Never upload `.env` to GitHub.
6. Run `py etl.py`. It generates a new `outputs/<timestamp>/` folder with counts, audit log, rejected and duplicated rows, and clean CSVs.
7. Run **`sql/analysis.sql`** in pgAdmin Query Tool, **one numbered query at a time** to understand the results.
8. Run `py etl.py` again to demonstrate that unchanged transactions are not added twice.

**Without Python ETL:** You can use the CSVs inside `evidence/` to practice pgAdmin imports. Import `branch.csv`, then `calendar_day.csv`, then `bank_transaction.csv` into the matching tables. Use a fresh/empty database when importing snapshots because reimporting identical primary keys directly raises an error.

## Optional HTTP extraction (still no frontend)

In one PowerShell terminal run `py source_api.py`; leave it open. In a second terminal run `py etl.py --api`. You can also inspect `http://127.0.0.1:8000/source/transactions?offset=0` in a browser or Postman. The API serves local *fictional* data only.

## Example SQL concepts and viva points

| Query | Concept | Meaning |
|---|---|---|
| 3 | `COUNT` | Count all banking transactions |
| 4–5 | `GROUP BY` | Compare transaction statuses and channels |
| 6–7 | `SUM`, `WHERE` | Successful value and high-value transactions |
| 8–9 | `JOIN`, `LEFT JOIN` | Link a transaction to its bank branch |
| 10–11 | Filtering and grouping | Failures and pending payments |
| 12 | `AVG` | Mean processing seconds; missing durations do not count |
| 13–14 | Date analysis | Day-wise and month-wise workload |
| 16 | `HAVING` | Filter groups only after aggregation |
| 17 | Conditional counting | Failure percentage includes pending transactions in denominator |
| 18 | `ORDER BY`, `LIMIT` | Find busiest days |

**Relationships:** Each `bank_transaction.branch_id` references `branch.branch_id`; each transaction `day` references `calendar_day.day`. Every transaction has one unique ID. `amount_paise` stores an integer number of paise: `100` paise = ₹1. A null `processing_seconds` means duration was not recorded.

**Original-data evidence:** Previous audit shows 1,205 extracted; 1,200 accepted, 1 duplicate, 4 rejected. A repeat run showed zero inserts and 1,200 unchanged. These results are historical files included with the upload; rerun locally to reproduce.

## Common problems

- `relation "bank_transaction" does not exist`: run `schema.sql` in **the same database** used by `.env`.
- `password authentication failed`: correct `DB_USER` and `DB_PASSWORD` in `.env`.
- `ModuleNotFoundError: psycopg2`: activate the venv and install requirements.
- `connection refused`: start PostgreSQL service and confirm its port.
- SQL fails in SQLite: these scripts target **PostgreSQL**, not SQLite.

## Scope and safety

The dashboard is optional. All bundled banking data is fictional. The uploaded `.venv/` and private `.env` were intentionally excluded from this lightweight package. The original upload was not modified.

## Visualization dashboard

Run `python dashboard_server.py` from the project folder and open
`http://localhost:8080`. The charts show branch transaction counts, monthly
counts and branch shares calculated with a SQL window function. The default
data source is the cleaned fictional ETL export in `evidence/`.

To query PostgreSQL, install the requirements and set `DATABASE_URL` in the
server environment to the existing BranchPulse database. Run the schema and
ETL before connecting the dashboard. Database credentials stay on the server.
Use a read-only database user where available.

For a standalone Render Python web service, use the project folder as the
service root. Set the build command to `pip install -r requirements.txt`, the
start command to `python dashboard_server.py`, and the health check path to
`/api/health`. Add `DATABASE_URL` in the Render environment for PostgreSQL
mode. With that variable omitted, the website serves the saved ETL export.
