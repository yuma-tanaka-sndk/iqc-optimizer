from collections import Counter


def compute_failure_rates(ds_data, categories=None):
    """Compute per-position failure metrics.

    Returns dict keyed by (x, y) with:
      overall_failure_rate, category_rates, dominant_category, category_diversity
    """
    results = {}
    for pos, data in ds_data.items():
        total = data["total_count"]
        if total == 0:
            continue

        cat_counts = data["category_counts"]
        if categories:
            filtered = {c: cnt for c, cnt in cat_counts.items() if c in categories}
            fail_count = sum(filtered.values())
            cat_rates = {c: cnt / total for c, cnt in filtered.items()}
        else:
            fail_count = data["fail_count"]
            filtered = dict(cat_counts)
            cat_rates = {c: cnt / total for c, cnt in cat_counts.items()}

        dominant = max(filtered, key=filtered.get) if filtered else None
        diversity = len([c for c, cnt in filtered.items() if cnt > 0])

        results[pos] = {
            "overall_failure_rate": fail_count / total,
            "category_rates": cat_rates,
            "dominant_category": dominant,
            "category_diversity": diversity,
            "total_count": total,
            "fail_count": fail_count,
        }

    return results


def identify_coverage_gaps(failure_rates, cdsem_positions, min_failure_rate, exclude_edge=False, grid_bounds=None):
    """Find positions not measured by CDSEM with failure rate above threshold."""
    candidates = []
    for pos, metrics in failure_rates.items():
        if pos in cdsem_positions:
            continue
        if metrics["overall_failure_rate"] < min_failure_rate:
            continue
        if exclude_edge and grid_bounds:
            x, y = pos
            xmin, xmax = grid_bounds[0]
            ymin, ymax = grid_bounds[1]
            if x == xmin or x == xmax or y == ymin or y == ymax:
                continue
        candidates.append(pos)
    return candidates


def get_grid_bounds(ds_data):
    """Derive grid bounds from data."""
    xs = [p[0] for p in ds_data.keys()]
    ys = [p[1] for p in ds_data.keys()]
    return (min(xs), max(xs)), (min(ys), max(ys))


def summarize_failure_distribution(failure_rates, cdsem_positions):
    """Generate summary statistics for reporting."""
    total_positions = len(failure_rates)
    measured = len(cdsem_positions & set(failure_rates.keys()))
    unmeasured = total_positions - measured

    rates = [m["overall_failure_rate"] for m in failure_rates.values()]
    above_10 = sum(1 for r in rates if r >= 0.10)
    above_50 = sum(1 for r in rates if r >= 0.50)

    all_cats = Counter()
    for m in failure_rates.values():
        for cat, rate in m["category_rates"].items():
            if rate > 0:
                all_cats[cat] += 1

    return {
        "total_positions": total_positions,
        "measured_positions": measured,
        "unmeasured_positions": unmeasured,
        "coverage_pct": measured / total_positions * 100 if total_positions else 0,
        "positions_above_10pct_fail": above_10,
        "positions_above_50pct_fail": above_50,
        "category_position_counts": dict(all_cats.most_common()),
    }
