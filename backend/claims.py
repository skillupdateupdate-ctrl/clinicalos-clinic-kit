"""Read-only worklist transformations for the staff Claims tab."""

import csv
from collections.abc import Iterable
from datetime import date
from io import StringIO
from typing import Any

from backend.database import SCHEMES

AGES = ("All pending", "Over 45 days", "Day 45 only", "Up to 45 days")
ORDERS = ("Oldest first", "Largest amount first", "Reference A–Z")


def worklist(
    rows: Iterable[Any], payer: str, age: str, query: str, order: str
) -> list[Any]:
    term = query.strip().upper()
    age_filters = {
        AGES[0]: lambda days: True,
        AGES[1]: lambda days: days > 45,
        AGES[2]: lambda days: days == 45,
        AGES[3]: lambda days: days <= 45,
    }
    sort_keys = {
        ORDERS[0]: lambda r: (-r["days"], -r["rupees"], r["ref"]),
        ORDERS[1]: lambda r: (-r["rupees"], -r["days"], r["ref"]),
        ORDERS[2]: lambda r: r["ref"],
    }
    matches = (
        r
        for r in rows
        if (payer == "All payers" or r["scheme"] == payer)
        and term in r["ref"].upper()
        and age_filters[age](r["days"])
    )
    return sorted(matches, key=sort_keys[order])


def payer_summary(rows: Iterable[Any]) -> list[dict[str, int | str]]:
    totals = {}
    for r in rows:
        payer = r["scheme"]
        if payer not in SCHEMES:
            payer = "Other"
        group = totals.setdefault(
            payer,
            {
                "Payer": payer,
                "Open": 0,
                "INR": 0,
                "Day 45": 0,
                "Overdue": 0,
                "Overdue INR": 0,
            },
        )
        group["Open"] += 1
        group["INR"] += r["rupees"]
        if r["days"] == 45:
            group["Day 45"] += 1
        elif r["days"] > 45:
            group["Overdue"] += 1
            group["Overdue INR"] += r["rupees"]
    return sorted(totals.values(), key=lambda g: (-g["Overdue INR"], g["Payer"]))


def handover_csv(summary: list[dict[str, int | str]], as_of: date) -> bytes:
    output = StringIO(newline="")
    writer = csv.writer(output)
    fields = ("Payer", "Open", "INR", "Day 45", "Overdue", "Overdue INR")
    writer.writerow(("As of IST", *fields))
    for row in summary:
        writer.writerow((as_of.isoformat(), *(row[k] for k in fields)))
    return output.getvalue().encode("utf-8-sig")
