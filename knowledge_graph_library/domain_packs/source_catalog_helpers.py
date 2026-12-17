"""
source_catalog_helpers.py

Small helpers shared by the domain pack source catalogs: the column specification
builder, the two classification tags every pack uses, and a CSV writer.

EXPECTED INPUTS
    None.

EXPECTED OUTPUTS
    column(), write_csv(), PERSONAL_DATA_TAG, CONFIDENTIAL_TAG.

HOW TO RUN
    Imported by the domain packs. Not run directly.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from __future__ import annotations

import csv
from pathlib import Path

PERSONAL_DATA_TAG = ("DATA_CLASSIFICATION", "PERSONAL_DATA")
CONFIDENTIAL_TAG = ("DATA_CLASSIFICATION", "CONFIDENTIAL")


def column(name, data_type, comment, tags=(), nullable="YES"):
    return {"name": name, "data_type": data_type, "comment": comment, "tags": list(tags), "nullable": nullable}


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))
