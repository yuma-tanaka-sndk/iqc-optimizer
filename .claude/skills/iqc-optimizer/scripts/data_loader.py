import csv
import sys
from collections import Counter

from config import PASS_BINS, get_category


def load_ds_data(filepath, bin_map):
    """Load DS CSV and aggregate per-position failure statistics.

    Returns dict keyed by (x, y) with:
      total_count, fail_count, bin_counts (Counter), category_counts (Counter)
    Also returns set of unmapped BIN codes encountered.
    """
    positions = {}
    unmapped_bins = Counter()

    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        next(reader)  # skip type-definition row

        ix = header.index("GLOBAL_X")
        iy = header.index("GLOBAL_Y")
        ib = header.index("BIN")

        for row in reader:
            try:
                x = int(row[ix])
                y = int(row[iy])
                bin_val = int(row[ib])
            except (ValueError, IndexError):
                continue

            key = (x, y)
            if key not in positions:
                positions[key] = {
                    "total_count": 0,
                    "fail_count": 0,
                    "bin_counts": Counter(),
                    "category_counts": Counter(),
                }

            pos = positions[key]
            pos["total_count"] += 1
            pos["bin_counts"][bin_val] += 1

            category = get_category(bin_val, bin_map)
            if category != "Pass":
                pos["fail_count"] += 1
                pos["category_counts"][category] += 1

            if bin_val not in bin_map:
                unmapped_bins[bin_val] += 1

    return positions, unmapped_bins


def load_cdsem_positions(filepath):
    """Load CDSEM CSV and return the set of unique (x, y) measurement positions."""
    positions = set()
    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        next(reader)  # skip type-definition row

        ix = header.index("GLOBAL_X")
        iy = header.index("GLOBAL_Y")

        for row in reader:
            try:
                x = int(row[ix])
                y = int(row[iy])
                positions.add((x, y))
            except (ValueError, IndexError):
                continue

    return positions


def validate_coordinate_alignment(ds_positions, cdsem_positions):
    """Check that all CDSEM positions exist in the DS grid."""
    missing = cdsem_positions - set(ds_positions.keys())
    if missing:
        print(f"WARNING: {len(missing)} CDSEM positions not found in DS data: {sorted(missing)}", file=sys.stderr)
        return False
    return True
