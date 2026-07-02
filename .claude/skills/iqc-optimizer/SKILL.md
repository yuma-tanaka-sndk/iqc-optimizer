---
name: iqc-optimizer
description: "Select optimal additional CDSEM (IQC) measurement coordinates by analyzing DS failure patterns and CDSEM coverage gaps. Use when the user asks to optimize IQC measurement locations, find CDSEM coverage gaps, recommend new measurement points, or correlate DS failures with IQC positions."
argument-hint: <natural language request, e.g. "recommend 10 new CDSEM positions focusing on Leakage failures">
allowed-tools: [Read, Bash, AskUserQuestion]
---

# IQC Measurement Location Optimizer

## Overview

Analyzes DS (Die Sort) chip-level failure data and current CDSEM (IQC) measurement positions to recommend optimal additional CDSEM measurement coordinates that maximize failure-mode coverage and spatial insight.

## Execution Flow

### Step 1: Parse User Request

Extract parameters from `$ARGUMENTS`:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `num_positions` | 10 | Number of new measurement positions to recommend |
| `categories` | all | Failure categories to focus on: Leakage, OpenFail, RetentionFail, ShortFail, PGM_Fail, ERS_Fail, InterfaceFail, IDDQ, BitFail, ClusterFail, Marginal |
| `min_failure_rate` | 0.10 | Minimum per-position failure rate to consider |
| `exclude_edge` | false | Exclude wafer edge positions (structural non-yield) |
| `ds_file` | (workspace default) | Path to DS CSV file |
| `cdsem_file` | (workspace default) | Path to CDSEM CSV file |
| `bin_map` | (built-in) | Path to JSON BIN-to-category mapping override |
| `weights` | 0.4,0.35,0.25 | Scoring weights: failure_rate, coverage, diversity |

### Step 2: Run Optimization

```bash
cd "$WORKSPACE_ROOT"
python3 .claude/skills/iqc-optimizer/scripts/optimize.py \
  --num-positions <N> \
  [--categories <cat1,cat2,...>] \
  [--min-failure-rate <R>] \
  [--exclude-edge] \
  [--ds-file <path>] \
  [--cdsem-file <path>] \
  [--bin-map <path>] \
  [--weights <w1,w2,w3>] \
  [--output <path>]
```

### Step 3: Report Results

Display the output summary to the user, including:
1. Current coverage statistics
2. The ranked table of recommended positions
3. Failure category breakdown
4. Path to the output CSV file

If there are unmapped BIN codes, show them and ask the user if they want to provide a custom mapping.

## Scoring Algorithm

Each candidate position receives a composite score from three factors:

- **Failure Rate (40%)**: Higher failure rate = higher priority
- **Spatial Coverage (35%)**: Farther from existing CDSEM points = higher priority (recalculated after each selection)
- **Failure Diversity (25%)**: More distinct failure categories = higher diagnostic value

Positions are selected greedily — after each selection, the "existing" set expands and coverage scores are recalculated to ensure spatial spread.

## BIN-to-Category Mapping

The built-in mapping groups 120+ DS BIN codes into categories. Users can override with a JSON file:

```json
{
  "200": "Pass",
  "180": "Pass",
  "3": "Leakage",
  "27": "PGM_Fail"
}
```

## Example Invocations

- "Recommend 10 new CDSEM positions" → default parameters
- "Find 5 positions focusing on Leakage and ShortFail" → `--num-positions 5 --categories Leakage,ShortFail`
- "Recommend positions excluding edge die with >20% failure rate" → `--exclude-edge --min-failure-rate 0.20`
- "Optimize with custom BIN mapping from bin_map.json" → `--bin-map bin_map.json`
