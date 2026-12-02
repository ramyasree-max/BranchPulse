
"""Extract, clean, validate and load BranchPulse banking transactions."""

import argparse
import csv
import hashlib
import json
import os
import re

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.request import urlopen

import psycopg2
from dotenv import load_dotenv


# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

load_dotenv(ROOT / ".env")

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", 5432)),
    "dbname": os.getenv("DB_NAME", "branchpulse"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD"),
}

API_URL = "http://127.0.0.1:8000/source/transactions"

PAGE_SIZE = 250
MAX_ROWS = 100000

CHANNELS = {
    "upi": "UPI",
    "atm": "ATM",
    "branch": "Branch",
    "mobile": "Mobile",
}

VALID_STATUSES = {
    "success": "Success",
    "failed": "Failed",
    "pending": "Pending",
}


# --------------------------------------------------
# 2. BRANCH DATA CLEANING
# --------------------------------------------------

def load_branches():

    branch_file = DATA / "branches.csv"

    if not branch_file.exists():
        raise FileNotFoundError("branches.csv not found")

    branches = {}

    with branch_file.open(
        newline="", encoding="utf-8-sig"
    ) as file:

        reader = csv.DictReader(file)

        required_columns = {"branch_id", "name", "city"}

        if not reader.fieldnames or not required_columns.issubset(
            reader.fieldnames
        ):
            raise ValueError(
                "branches.csv must contain branch_id, name and city"
            )

        for line, row in enumerate(reader, 2):

            branch_id = str(
                row.get("branch_id") or ""
            ).strip().upper()

            name = " ".join(
                str(row.get("name") or "").split()
            )

            city = " ".join(
                str(row.get("city") or "").split()
            )

            if not branch_id:
                raise ValueError(
                    f"Missing branch ID at CSV row {line}"
                )

            if not re.fullmatch(r"[A-Z0-9-]{1,40}", branch_id):
                raise ValueError(
                    f"Invalid branch ID at CSV row {line}"
                )

            if not name or not city:
                raise ValueError(
                    f"Missing branch name or city at CSV row {line}"
                )

            if branch_id in branches:
                raise ValueError(
                    f"Duplicate branch ID in branches.csv: {branch_id}"
                )

            branches[branch_id] = (name, city)

    if not branches:
        raise ValueError("branches.csv contains no branch records")

    return branches


# --------------------------------------------------
# 3. TRANSACTION DATA CLEANING
# --------------------------------------------------

def clean(row, branches):

    if not isinstance(row, dict):
        raise ValueError("invalid transaction record")

    # Transaction ID cleaning
    key = str(row.get("transaction_id") or "").strip().upper()

    if not re.fullmatch(r"[A-Z0-9-]{1,40}", key):
        raise ValueError("invalid transaction ID")

    # Branch ID cleaning and validation
    branch = str(row.get("branch_id") or "").strip().upper()

    if branch not in branches:
        raise ValueError("unknown branch")

    # Date validation
    day_text = str(row.get("day") or "").strip()

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day_text):
        raise ValueError("invalid date")

    try:
        day = date.fromisoformat(day_text)
    except ValueError as error:
        raise ValueError("invalid date") from error

    # Channel standardization
    channel_text = str(row.get("channel") or "").strip().lower()

    channel = CHANNELS.get(channel_text)

    if channel is None:
        raise ValueError("invalid channel")

    # Transaction status standardization
    status_text = str(row.get("status") or "").strip().lower()

    status = VALID_STATUSES.get(status_text)

    if status is None:
        raise ValueError("invalid status")

    # Amount validation and conversion
    amount_text = str(row.get("amount") or "").strip()

    if not re.fullmatch(
        r"[0-9]{1,8}(\.[0-9]{1,2})?",
        amount_text
    ):
        raise ValueError("invalid amount")

    try:
        amount = Decimal(amount_text)
    except InvalidOperation as error:
        raise ValueError("invalid amount") from error

    if not amount.is_finite() or amount <= 0:
        raise ValueError("invalid amount")

    amount_paise = int(amount * 100)

    # Processing duration validation
    duration = row.get("processing_seconds")

    if duration is not None:

        if type(duration) is not int:
            raise ValueError("invalid processing duration")

        if not 0 <= duration <= 86400:
            raise ValueError("invalid processing duration")

    return (
        key,
        branch,
        day,
        channel,
        status,
        amount_paise,
        duration,
    )


# --------------------------------------------------
# 4. DATA EXTRACTION
# --------------------------------------------------

def extract(api=False):

    # Extract from supplied JSON file
    if not api:

        source_file = DATA / "transactions.json"

        if not source_file.exists():
            raise FileNotFoundError("transactions.json not found")

        return source_file.read_bytes()

    # Extract from paginated local HTTP API
    pages = []
    total = None

    for offset in range(0, MAX_ROWS, PAGE_SIZE):

        url = f"{API_URL}?offset={offset}"

        with urlopen(url, timeout=10) as response:
            page = json.load(response)

        if not isinstance(page, dict):
            raise ValueError("Invalid API response")

        if "items" not in page or "total" not in page:
            raise ValueError("API response is missing required fields")

        if not isinstance(page["items"], list):
            raise ValueError("Invalid API items")

        if type(page["total"]) is not int or page["total"] < 0:
            raise ValueError("Invalid API total")

        if total is None:
            total = page["total"]

            if total > MAX_ROWS:
                raise ValueError("API extract exceeded the row limit")

        elif page["total"] != total:
            raise ValueError("API total changed during extraction")

        pages.extend(page["items"])

        if len(pages) >= total:
            if len(pages) != total:
                raise ValueError("API returned more records than expected")

            return json.dumps(pages).encode("utf-8")

        if not page["items"]:
            raise ValueError("API returned an incomplete extract")

    raise ValueError("API extract exceeded the row limit")


# --------------------------------------------------
# 5. ETL PIPELINE
# --------------------------------------------------

def run(api=False):

    if not DB_CONFIG["password"]:
        raise ValueError("Set DB_PASSWORD in your .env file before running ETL")

    print("\nStarting BranchPulse ETL pipeline...")

    # Extraction
    raw = extract(api)

    snapshot = json.loads(raw)

    if not isinstance(snapshot, list):
        raise ValueError("Transaction data must be a JSON list")

    if len(snapshot) > MAX_ROWS:
        raise ValueError("Transaction data exceeded the row limit")

    # Load and clean branch reference data
    branches = load_branches()

    # Initialize counters
    counters = dict(
        extracted=len(snapshot),
        accepted=0,
        inserted=0,
        updated=0,
        unchanged=0,
        duplicate=0,
        rejected=0,
    )

    clean_rows = {}
    rejects = []
    duplicates = []

    # Transformation and validation
    for line, row in enumerate(snapshot, 1):

        try:
            record = clean(row, branches)

        except ValueError as error:

            rejects.append((line, str(error)))
            continue

        transaction_id = record[0]

        # Duplicate detection
        if transaction_id in clean_rows:

            counters["duplicate"] += 1

            duplicates.append(
                (line, transaction_id)
            )

            continue

        clean_rows[transaction_id] = record

    counters["accepted"] = len(clean_rows)
    counters["rejected"] = len(rejects)

    print("\nData cleaning completed.")
    print(f"Accepted: {counters['accepted']}")
    print(f"Rejected: {counters['rejected']}")
    print(f"Duplicates: {counters['duplicate']}")

    # --------------------------------------------------
    # 6. LOAD DATA INTO POSTGRESQL
    # --------------------------------------------------

    with psycopg2.connect(**DB_CONFIG) as conn:

        with conn.cursor() as cursor:

            # Insert or update branches
            cursor.executemany(
                """
                INSERT INTO branch (branch_id, name, city)
                VALUES (%s, %s, %s)
                ON CONFLICT (branch_id)
                DO UPDATE SET
                    name = EXCLUDED.name,
                    city = EXCLUDED.city
                WHERE (branch.name, branch.city) IS DISTINCT FROM
                      (EXCLUDED.name, EXCLUDED.city)
                """,
                [
                    (key, *value)
                    for key, value in branches.items()
                ],
            )

            # Insert calendar dates
            cursor.executemany(
                """
                INSERT INTO calendar_day (day)
                VALUES (%s)
                ON CONFLICT (day) DO NOTHING
                """,
                [
                    (day,)
                    for day in sorted(
                        {row[2] for row in clean_rows.values()}
                    )
                ],
            )

            # Insert or update transactions
            for key, record in clean_rows.items():

                cursor.execute(
                    """
                    SELECT transaction_id, branch_id, day,
                           channel, status, amount_paise,
                           processing_seconds
                    FROM bank_transaction
                    WHERE transaction_id = %s
                    """,
                    (key,),
                )

                old = cursor.fetchone()

                # Skip unchanged records
                if old == record:

                    counters["unchanged"] += 1
                    continue

                # Insert new or update existing transaction
                cursor.execute(
                    """
                    INSERT INTO bank_transaction (
                        transaction_id,
                        branch_id,
                        day,
                        channel,
                        status,
                        amount_paise,
                        processing_seconds
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)

                    ON CONFLICT (transaction_id)
                    DO UPDATE SET
                        branch_id = EXCLUDED.branch_id,
                        day = EXCLUDED.day,
                        channel = EXCLUDED.channel,
                        status = EXCLUDED.status,
                        amount_paise = EXCLUDED.amount_paise,
                        processing_seconds =
                            EXCLUDED.processing_seconds
                    """,
                    record,
                )

                if old is None:
                    counters["inserted"] += 1
                else:
                    counters["updated"] += 1

    # --------------------------------------------------
    # 7. SAVE AUDIT AND EVIDENCE FILES
    # --------------------------------------------------

    run_time = datetime.now(timezone.utc)

    output = (
        ROOT / "outputs" /
        run_time.strftime("%Y%m%dT%H%M%S%fZ")
    )

    output.mkdir(parents=True, exist_ok=True)

    # Save original extracted data
    (output / "raw.json").write_bytes(raw)

    # Save audit report
    audit = dict(
        counters,
        source="local HTTP API" if api else "JSON file",
        sha256=hashlib.sha256(raw).hexdigest(),
        extracted_at=run_time.isoformat(),
    )

    (output / "audit.json").write_text(
        json.dumps(audit, indent=2),
        encoding="utf-8",
    )

    # Save rejected records
    with (output / "rejected.csv").open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow(["row_number", "reason"])
        writer.writerows(rejects)

    # Save duplicate records separately
    with (output / "duplicates.csv").open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "row_number",
            "transaction_id",
            "reason",
        ])

        writer.writerows(
            (line, key, "duplicate transaction ID")
            for line, key in duplicates
        )

    # Prepare clean database exports
    exports = {
        "branch": (
            ["branch_id", "name", "city"],
            [
                (key, *value)
                for key, value in branches.items()
            ],
        ),

        "calendar_day": (
            ["day"],
            [
                (day,)
                for day in sorted(
                    {row[2] for row in clean_rows.values()}
                )
            ],
        ),

        "bank_transaction": (
            [
                "transaction_id",
                "branch_id",
                "day",
                "channel",
                "status",
                "amount_paise",
                "processing_seconds",
            ],
            clean_rows.values(),
        ),
    }

    # Save clean CSV files
    for name, (headers, records) in exports.items():

        with (output / f"{name}.csv").open(
            "w", newline="", encoding="utf-8"
        ) as file:

            writer = csv.writer(file)

            writer.writerow(headers)
            writer.writerows(records)

    # Final report
    print("\nBranchPulse ETL completed successfully.")

    print(json.dumps(audit, indent=2))

    print(
        f"\nEvidence saved in {output.relative_to(ROOT)}"
    )


# --------------------------------------------------
# 8. PROGRAM ENTRY POINT
# --------------------------------------------------

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="BranchPulse ETL Pipeline"
    )

    parser.add_argument(
        "--api",
        action="store_true",
        help="Extract from the local paginated API",
    )

    args = parser.parse_args()

    run(args.api)
