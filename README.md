# MSME Credit Pipeline Task Scheduler

A hybrid heuristic optimization solver designed to schedule credit evaluation pipeline tasks across multiple execution slots while satisfying hard resource, conflict, and SLA constraints.

## Problem Overview

Given a set of tasks $T$ and a set of execution slots $S$, the goal is to assign each task $t_i \in T$ to a slot $s \in S$ such that:
1. **F1 (Conflict Avoidance)**: Conflicting tasks (e.g., sharing database partitions or network pipes) do not execute in the same slot.
2. **F2 (Resource Constraints)**: Total task resource footprint (CPU, RAM, GPU, Network) allocated to a slot does not exceed the slot's capacity.
3. **F3 (SLA Windows)**: Every task executes within its strict time-window boundaries $[l_i, u_i]$.
4. **Objective**: Minimize a weighted penalty function representing processing delays, SLA breach risk, and slot utilization imbalance.

A rigorous computational proof showing that this problem class is NP-hard is detailed in the accompanying [Report](report.md).

---

## Project Structure

- **[scheduler.py](scheduler.py)**: Contains the core algorithm logic:
  - `validate_assignment`: Checks F1, F2, and F3 constraints.
  - `calculate_penalty`: Evaluates the extended multi-objective cost function.
  - `BruteForceScheduler`: An exact backtracking recursive solver for validation.
  - `HeuristicScheduler`: A hybrid constructive greedy initializer followed by Simulated Annealing (SA) with geometric cooling.
- **[run.py](run.py)**: Command-line benchmark runner and data instance generator.
- **[tests.py](tests.py)**: Suite of unit tests covering boundary edge cases.
- **[report.md](report.md)**: Formal technical report detailing NP-hardness, penalty function design, heuristic strategy, complexity analysis, and empirical findings.
- **`plots/`**: Subdirectory where generated performance charts and benchmark results are saved.

---

## Getting Started

### Prerequisites

Make sure Python 3.10+ is installed. The benchmark runner requires `matplotlib` to generate runtime and penalty charts:
```bash
pip install matplotlib
```

### Running Tests

To run the automated test suite verifying correctness on edge cases:
```bash
python3 tests.py
```

### Running Benchmarks

To run the benchmark suite and generate the performance charts:
```bash
python3 run.py --benchmark
```
This runs the scheduler across small, medium, and stress-test instances, outputs a comparison table to the console, and generates the comparison plots in the `plots/` directory.

### Running Single Instances

To run a custom single instance, you can use the command-line flags:
```bash
python3 run.py --n 10 --K 4 --density 0.3 --seed 42 --method heuristic
```

---
For detailed analysis, proofs, and design logs, see the [Full Technical Report](report.md).
