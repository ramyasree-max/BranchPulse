"""Regenerate the deterministic, fictional source files."""
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"

def main():
    randomizer = random.Random(360)
    branches = [
        ("B01", "Jubilee Hills", "Hyderabad"),
        ("B02", "Benz Circle", "Vijayawada"),
        ("B03", "Dwaraka Nagar", "Visakhapatnam"),
        ("B04", "Fort Road", "Warangal"),
        ("B05", "Leela Mahal", "Tirupati"),
    ]
    with (DATA / "branches.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["branch_id", "name", "city"])
        writer.writerows(branches)

    rows = []
    fields = ["transaction_id", "branch_id", "day", "channel", "status",
              "amount", "processing_seconds"]
    for i in range(1200):
        branch = randomizer.choice(branches)[0]
        channel = randomizer.choice(["UPI", "UPI", "ATM", "branch", "Mobile"])
        failed_weight = 17 if branch == "B03" and channel == "UPI" else 7
        status = randomizer.choices(["success", "failed", "pending"],
                                    [96 - failed_weight, failed_weight, 4])[0]
        day = date(2025, 10, 1) + timedelta(days=randomizer.randrange(60))
        seconds = randomizer.randrange(10, 200) if channel == "branch" else randomizer.randrange(1, 55)
        rows.append(dict(zip(fields, [
            f"TX{i + 1:05}", branch, day.isoformat(), channel,
            status, str(randomizer.randrange(50, 45000)), None if status == "pending" else seconds,
        ])))
    rows[0]["channel"] = " upi "
    rows.extend([
        rows[0].copy(),
        {**rows[1], "transaction_id": "BAD01", "amount": "-10"},
        {**rows[2], "transaction_id": "BAD02", "branch_id": "B99"},
        {**rows[3], "transaction_id": "BAD03", "day": "2025-02-31"},
        {**rows[4], "transaction_id": "BAD04", "processing_seconds": -2},
    ])
    (DATA / "transactions.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
