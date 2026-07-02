#!/usr/bin/env python3
"""IQC Measurement Location Optimizer.

Selects optimal additional CDSEM measurement coordinates by analyzing
DS failure patterns and CDSEM coverage gaps.
"""

import argparse
import csv
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import (
    DEFAULT_CDSEM_FILE,
    DEFAULT_DS_FILE,
    DEFAULT_MIN_FAILURE_RATE,
    DEFAULT_NUM_POSITIONS,
    DEFAULT_WEIGHTS,
    FAILURE_CATEGORIES,
    OUTPUT_DIR,
    load_bin_map,
)
from data_loader import load_cdsem_positions, load_ds_data, validate_coordinate_alignment
from failure_analyzer import (
    compute_failure_rates,
    get_grid_bounds,
    identify_coverage_gaps,
    summarize_failure_distribution,
)
from spatial_scorer import greedy_select


def parse_args():
    parser = argparse.ArgumentParser(description="IQC Measurement Location Optimizer")
    parser.add_argument("--num-positions", type=int, default=DEFAULT_NUM_POSITIONS,
                        help=f"Number of positions to recommend (default: {DEFAULT_NUM_POSITIONS})")
    parser.add_argument("--categories", type=str, default=None,
                        help="Comma-separated failure categories to focus on")
    parser.add_argument("--min-failure-rate", type=float, default=DEFAULT_MIN_FAILURE_RATE,
                        help=f"Minimum failure rate threshold (default: {DEFAULT_MIN_FAILURE_RATE})")
    parser.add_argument("--ds-file", type=str, default=DEFAULT_DS_FILE,
                        help="Path to DS CSV file")
    parser.add_argument("--cdsem-file", type=str, default=DEFAULT_CDSEM_FILE,
                        help="Path to CDSEM CSV file")
    parser.add_argument("--bin-map", type=str, default=None,
                        help="Path to JSON BIN-to-category mapping override")
    parser.add_argument("--weights", type=str, default=None,
                        help="Override scoring weights as failure,coverage,diversity (e.g. 0.4,0.35,0.25)")
    parser.add_argument("--exclude-edge", action="store_true",
                        help="Exclude wafer edge positions from candidates")
    parser.add_argument("--output", type=str, default=None,
                        help="Output CSV path (default: auto-generated in output/iqc-optimizer/)")
    return parser.parse_args()


def parse_weights(weights_str):
    if not weights_str:
        return dict(DEFAULT_WEIGHTS)
    parts = weights_str.split(",")
    if len(parts) != 3:
        print("ERROR: --weights must have 3 comma-separated values", file=sys.stderr)
        sys.exit(1)
    return {
        "failure_rate": float(parts[0]),
        "coverage": float(parts[1]),
        "diversity": float(parts[2]),
    }


def write_results(selected, output_path):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fieldnames = [
        "GLOBAL_X", "GLOBAL_Y", "priority_rank", "total_score",
        "failure_rate", "coverage_distance", "diversity_score",
        "dominant_category", "category_breakdown",
    ]
    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(selected)
    return output_path


def print_summary(summary, selected, cdsem_count, output_path, unmapped_bins, categories):
    print("=" * 70)
    print("IQC Measurement Location Optimizer - Results")
    print("=" * 70)
    print()

    print(f"Total chip positions:     {summary['total_positions']}")
    print(f"Current CDSEM positions:  {summary['measured_positions']} ({summary['coverage_pct']:.1f}%)")
    print(f"Positions >10% fail rate: {summary['positions_above_10pct_fail']}")
    print(f"Positions >50% fail rate: {summary['positions_above_50pct_fail']}")
    print()

    if categories:
        print(f"Focused categories: {', '.join(categories)}")
        print()

    print("Failure category distribution (positions with >0% rate):")
    for cat, count in summary["category_position_counts"].items():
        print(f"  {cat:20s}: {count} positions")
    print()

    if unmapped_bins:
        top_unmapped = sorted(unmapped_bins.items(), key=lambda x: -x[1])[:10]
        print(f"WARNING: {len(unmapped_bins)} unmapped BIN codes (top 10):")
        for bin_val, count in top_unmapped:
            print(f"  BIN {bin_val:4d}: {count:6d} occurrences")
        print()

    new_total = summary["measured_positions"] + len(selected)
    new_pct = new_total / summary["total_positions"] * 100 if summary["total_positions"] else 0

    print(f"Recommended {len(selected)} new positions:")
    print(f"  New CDSEM coverage: {new_total} ({new_pct:.1f}%)")
    print()

    print(f"{'Rank':>4}  {'X':>3}  {'Y':>3}  {'Score':>6}  {'FailRate':>8}  {'Dist':>5}  {'Div':>3}  {'Dominant Category'}")
    print("-" * 70)
    for r in selected:
        print(f"{r['priority_rank']:4d}  {r['GLOBAL_X']:3d}  {r['GLOBAL_Y']:3d}  "
              f"{r['total_score']:6.4f}  {r['failure_rate']:8.4f}  "
              f"{r['coverage_distance']:5.2f}  {r['diversity_score']:3d}  {r['dominant_category']}")
    print()
    print(f"Output saved to: {output_path}")


def main():
    args = parse_args()

    bin_map = load_bin_map(args.bin_map)
    weights = parse_weights(args.weights)
    categories = None
    if args.categories:
        categories = set(c.strip() for c in args.categories.split(","))
        invalid = categories - set(FAILURE_CATEGORIES) - {"Other"}
        if invalid:
            print(f"WARNING: Unknown categories: {invalid}", file=sys.stderr)
            print(f"Valid categories: {FAILURE_CATEGORIES}", file=sys.stderr)

    print("Loading DS data...", file=sys.stderr)
    ds_data, unmapped_bins = load_ds_data(args.ds_file, bin_map)
    print(f"  Loaded {sum(d['total_count'] for d in ds_data.values())} die records across {len(ds_data)} positions", file=sys.stderr)

    print("Loading CDSEM positions...", file=sys.stderr)
    cdsem_positions = load_cdsem_positions(args.cdsem_file)
    print(f"  Found {len(cdsem_positions)} CDSEM measurement positions", file=sys.stderr)

    validate_coordinate_alignment(ds_data, cdsem_positions)

    print("Computing failure rates...", file=sys.stderr)
    failure_rates = compute_failure_rates(ds_data, categories)
    grid_bounds = get_grid_bounds(ds_data)

    candidates = identify_coverage_gaps(
        failure_rates, cdsem_positions, args.min_failure_rate,
        exclude_edge=args.exclude_edge, grid_bounds=grid_bounds,
    )
    print(f"  {len(candidates)} candidate positions above {args.min_failure_rate:.0%} failure rate", file=sys.stderr)

    print("Running greedy optimization...", file=sys.stderr)
    selected = greedy_select(candidates, failure_rates, cdsem_positions, args.num_positions, weights)

    summary = summarize_failure_distribution(failure_rates, cdsem_positions)

    if args.output:
        output_path = args.output
    else:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(OUTPUT_DIR, f"recommended_positions_{ts}.csv")

    write_results(selected, output_path)
    print_summary(summary, selected, len(cdsem_positions), output_path, unmapped_bins, categories)


if __name__ == "__main__":
    main()
