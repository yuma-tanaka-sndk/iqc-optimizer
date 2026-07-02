import math


def _euclidean(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)


def _min_distance_to_set(pos, point_set):
    if not point_set:
        return float("inf")
    return min(_euclidean(pos, p) for p in point_set)


def greedy_select(candidates, failure_rates, cdsem_positions, num_positions, weights):
    """Select optimal positions using greedy algorithm with recalculated coverage scores.

    Args:
        candidates: list of (x, y) positions eligible for selection
        failure_rates: dict from failure_analyzer with per-position metrics
        cdsem_positions: set of (x, y) currently measured by CDSEM
        num_positions: how many positions to select
        weights: dict with keys failure_rate, coverage, diversity

    Returns:
        list of dicts with selection details, ranked by priority
    """
    if not candidates:
        return []

    max_fail_rate = max(
        failure_rates[p]["overall_failure_rate"] for p in candidates
    )
    max_diversity = max(
        failure_rates[p]["category_diversity"] for p in candidates
    )
    if max_diversity == 0:
        max_diversity = 1

    all_positions = list(cdsem_positions) + list(set(failure_rates.keys()))
    max_distance = 0
    for p in candidates:
        d = _min_distance_to_set(p, cdsem_positions)
        if d > max_distance:
            max_distance = d
    if max_distance == 0:
        max_distance = 1

    existing = set(cdsem_positions)
    remaining = set(candidates)
    selected = []

    for rank in range(1, num_positions + 1):
        if not remaining:
            break

        current_max_dist = max(
            _min_distance_to_set(p, existing) for p in remaining
        )
        if current_max_dist == 0:
            current_max_dist = 1

        best_score = -1
        best_pos = None
        best_detail = None

        for pos in remaining:
            metrics = failure_rates[pos]

            s_fail = metrics["overall_failure_rate"] / max_fail_rate if max_fail_rate > 0 else 0
            dist = _min_distance_to_set(pos, existing)
            s_cov = dist / current_max_dist
            s_div = metrics["category_diversity"] / max_diversity

            total = (
                weights["failure_rate"] * s_fail
                + weights["coverage"] * s_cov
                + weights["diversity"] * s_div
            )

            if total > best_score:
                best_score = total
                best_pos = pos
                best_detail = {
                    "GLOBAL_X": pos[0],
                    "GLOBAL_Y": pos[1],
                    "priority_rank": rank,
                    "total_score": round(total, 4),
                    "failure_rate": round(metrics["overall_failure_rate"], 4),
                    "coverage_distance": round(dist, 2),
                    "diversity_score": metrics["category_diversity"],
                    "dominant_category": metrics["dominant_category"] or "",
                    "category_breakdown": _format_breakdown(metrics["category_rates"]),
                }

        if best_pos is None:
            break

        selected.append(best_detail)
        existing.add(best_pos)
        remaining.discard(best_pos)

    return selected


def _format_breakdown(cat_rates):
    parts = sorted(cat_rates.items(), key=lambda x: -x[1])
    return "|".join(f"{c}:{v:.3f}" for c, v in parts if v > 0)
