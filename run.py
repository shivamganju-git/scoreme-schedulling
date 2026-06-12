import argparse
import json
import sys
import os
import random
import time
from typing import Dict, Any, List

# Add current folder to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scheduler import HeuristicScheduler, BruteForceScheduler, validate_assignment, calculate_penalty

def generate_instance(n, K, d=4, conflict_density=0.3, seed=42):
    """ Generate a random MSME Credit Pipeline Scheduling instance. """
    random.seed(seed)
    tasks = [f'T{i}' for i in range(n)]
    conflicts = [(i,j) for i in range(n) for j in range(i+1,n)
                 if random.random() < conflict_density]
    cap = [32, 128, 8, 6.0]  # CPU, RAM, GPU, Network
    resources = [[random.uniform(1, cap[d_idx]//(n//K+1))
                  for d_idx in range(4)] for _ in range(n)]
    capacities = [cap[:] for _ in range(K)]
    windows = [(lo := random.randint(0,K-2),
                random.randint(lo+1, K-1)) for _ in range(n)]
    weights = [random.uniform(1, 10) for _ in range(n)]
    return dict(tasks=tasks, conflicts=conflicts,
                resources=resources, capacities=capacities,
                windows=windows, weights=weights, K=K)

def run_single(args) -> Dict[str, Any]:
    instance = generate_instance(args.n, args.K, conflict_density=args.density, seed=args.seed)
    
    if args.method == 'brute':
        solver = BruteForceScheduler(instance)
        feasible, assignment, penalty, runtime_ms = solver.solve()
    else:
        solver = HeuristicScheduler(instance, seed=args.seed)
        feasible, assignment, penalty, runtime_ms = solver.solve()
        
    # Verify assignment
    actual_feasible, reason = validate_assignment(
        instance['tasks'], instance['conflicts'], instance['resources'],
        instance['capacities'], instance['windows'], assignment, instance['K']
    )
    
    # If the solver claimed feasible but validator says no, flag it
    if feasible and not actual_feasible:
        feasible = False
        
    result = {
        "assignment": assignment,
        "penalty": penalty if feasible else float('inf'),
        "runtime_ms": runtime_ms,
        "feasible": feasible,
        "violation_reason": reason if not feasible else ""
    }
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(result, f, indent=2)
            
    # Print JSON output to console
    print(json.dumps(result, indent=2))
    return result

def run_benchmarks(artifacts_dir: str):
    import matplotlib.pyplot as plt
    
    if not os.path.exists(artifacts_dir):
        os.makedirs(artifacts_dir)
    
    # Benchmark suite definition
    benchmarks = [
        # Small instances
        {"type": "Small", "n": 8, "K": 3, "density": 0.3, "seed": 1},
        {"type": "Small", "n": 10, "K": 4, "density": 0.4, "seed": 2},
        {"type": "Small", "n": 12, "K": 4, "density": 0.5, "seed": 3},
        # Medium instances
        {"type": "Medium", "n": 50, "K": 8, "density": 0.25, "seed": 10},
        {"type": "Medium", "n": 100, "K": 10, "density": 0.30, "seed": 11},
        {"type": "Medium", "n": 150, "K": 12, "density": 0.35, "seed": 12},
        # Stress instances
        {"type": "Stress", "n": 200, "K": 15, "density": 0.40, "seed": 20},
        {"type": "Stress", "n": 200, "K": 5, "density": 0.60, "seed": 21}, # tight K
        {"type": "Stress", "n": 200, "K": 20, "density": 0.10, "seed": 22}  # sparse conflicts
    ]
    
    results = []
    
    print("=" * 110)
    print(f"{'Type':<8} | {'n':<4} | {'K':<3} | {'Density':<7} | {'Seed':<4} | {'Feasible':<8} | {'Heur Penalty':<12} | {'Heur RT(ms)':<11} | {'Opt Penalty':<11} | {'Opt RT(ms)':<10} | {'Ratio':<6}")
    print("=" * 110)
    
    for bm in benchmarks:
        instance = generate_instance(bm["n"], bm["K"], conflict_density=bm["density"], seed=bm["seed"])
        
        # Run heuristic
        h_solver = HeuristicScheduler(instance, seed=bm["seed"])
        h_feasible, h_assign, h_penalty, h_runtime = h_solver.solve()
        
        # Validate heuristic
        actual_h_feasible, h_reason = validate_assignment(
            instance['tasks'], instance['conflicts'], instance['resources'],
            instance['capacities'], instance['windows'], h_assign, instance['K']
        )
        if h_feasible and not actual_h_feasible:
            h_feasible = False
            h_penalty = float('inf')
            
        # Run brute-force if n <= 12
        opt_penalty = "N/A"
        opt_runtime = "N/A"
        ratio = "N/A"
        
        if bm["n"] <= 12:
            b_solver = BruteForceScheduler(instance)
            b_feasible, b_assign, b_penalty, b_runtime = b_solver.solve()
            if b_feasible:
                opt_penalty = f"{b_penalty:.2f}"
                opt_runtime = f"{b_runtime}"
                if h_feasible:
                    ratio = f"{h_penalty / b_penalty:.4f}"
            else:
                opt_penalty = "Infeasible"
                opt_runtime = f"{b_runtime}"
                
        h_penalty_str = f"{h_penalty:.2f}" if h_feasible else "Infeasible"
        h_feasible_str = "Yes" if h_feasible else f"No ({h_reason[:15]})"
        
        print(f"{bm['type']:<8} | {bm['n']:<4} | {bm['K']:<3} | {bm['density']:<7.2f} | {bm['seed']:<4} | {h_feasible_str:<8} | {h_penalty_str:<12} | {h_runtime:<11} | {opt_penalty:<11} | {opt_runtime:<10} | {ratio:<6}")
        
        results.append({
            "type": bm["type"],
            "n": bm["n"],
            "K": bm["K"],
            "density": bm["density"],
            "seed": bm["seed"],
            "feasible": h_feasible,
            "penalty": h_penalty if h_feasible else None,
            "runtime_ms": h_runtime,
            "opt_penalty": float(opt_penalty) if opt_penalty not in ["N/A", "Infeasible"] else None,
            "opt_runtime_ms": int(opt_runtime) if opt_runtime not in ["N/A", "Infeasible"] else None,
            "ratio": float(ratio) if ratio != "N/A" else None,
            "reason": h_reason
        })
        
    print("=" * 110)
    
    # Save results to JSON file in artifacts
    with open(os.path.join(artifacts_dir, 'benchmark_results.json'), 'w') as f:
        json.dump(results, f, indent=2)
        
    # Generate Charts
    # Chart 1: Penalty vs n (Small + Medium + Stress)
    plt.figure(figsize=(10, 6))
    # Filter out infeasible runs and group by instance type
    # For n=200, we have 3 runs with different K and densities. Let's plot n as the x-axis, and penalty as y-axis.
    # To handle multiple points for same n, we'll plot them as individual points/bars or lines sorted by n.
    sorted_res = sorted([r for r in results if r["feasible"]], key=lambda x: x["n"])
    ns = [r["n"] for r in sorted_res]
    penalties = [r["penalty"] for r in sorted_res]
    
    # We can also plot the optimal penalties for small n
    ns_small = [r["n"] for r in sorted_res if r["n"] <= 12 and r["opt_penalty"] is not None]
    opts = [r["opt_penalty"] for r in sorted_res if r["n"] <= 12 and r["opt_penalty"] is not None]
    
    plt.plot(ns, penalties, marker='o', color='#3b82f6', linewidth=2, label='Heuristic Penalty')
    if ns_small:
        plt.plot(ns_small, opts, marker='s', color='#ef4444', linestyle='--', linewidth=1.5, label='Optimal (Brute Force)')
        
    # Annotation of data labels
    for r in sorted_res:
        plt.annotate(f"{r['penalty']:.1f}", (r['n'], r['penalty']), textcoords="offset points", xytext=(0,10), ha='center', fontsize=8)
        
    plt.title('Penalty vs Task Count (n)', fontsize=14, fontweight='bold', pad=15)
    plt.xlabel('Number of Tasks (n)', fontsize=12)
    plt.ylabel('Penalty P(σ)', fontsize=12)
    plt.grid(True, linestyle=':', alpha=0.6)
    plt.legend()
    plt.tight_layout()
    chart1_path = os.path.join(artifacts_dir, 'penalty_vs_n.png')
    plt.savefig(chart1_path, dpi=300)
    plt.close()
    
    # Chart 2: Runtime vs n (Log scale for y-axis is highly appropriate here)
    plt.figure(figsize=(10, 6))
    sorted_res_all = sorted(results, key=lambda x: x["n"])
    ns_all = [r["n"] for r in sorted_res_all]
    runtimes = [r["runtime_ms"] for r in sorted_res_all]
    
    plt.plot(ns_all, runtimes, marker='^', color='#10b981', linewidth=2, label='Heuristic Execution Time')
    
    # Add brute force runtimes if any
    ns_b = [r["n"] for r in sorted_res_all if r["n"] <= 12 and r["opt_runtime_ms"] is not None]
    runtimes_b = [r["opt_runtime_ms"] for r in sorted_res_all if r["n"] <= 12 and r["opt_runtime_ms"] is not None]
    if ns_b:
        plt.plot(ns_b, runtimes_b, marker='x', color='#8b5cf6', linestyle='--', linewidth=1.5, label='Brute Force (Exact)')
        
    for r in sorted_res_all:
        plt.annotate(f"{r['runtime_ms']}ms", (r['n'], r['runtime_ms']), textcoords="offset points", xytext=(0,10), ha='center', fontsize=8)
        
    plt.title('Runtime vs Task Count (n)', fontsize=14, fontweight='bold', pad=15)
    plt.xlabel('Number of Tasks (n)', fontsize=12)
    plt.ylabel('Runtime (ms)', fontsize=12)
    plt.yscale('log')
    plt.grid(True, which="both", linestyle=':', alpha=0.6)
    plt.legend()
    plt.tight_layout()
    chart2_path = os.path.join(artifacts_dir, 'runtime_vs_n.png')
    plt.savefig(chart2_path, dpi=300)
    plt.close()
    
    print(f"\n[Success] Benchmark results saved to benchmark_results.json")
    print(f"[Success] Charts generated:\n  - {chart1_path}\n  - {chart2_path}")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="ScoreMe Scheduling Assignment Benchmark Runner")
    parser.add_argument('--n', type=int, default=10, help="Number of tasks")
    parser.add_argument('--K', type=int, default=4, help="Number of slots")
    parser.add_argument('--density', type=float, default=0.3, help="Conflict density")
    parser.add_argument('--seed', type=int, default=42, help="Random seed")
    parser.add_argument('--method', type=str, choices=['heuristic', 'brute'], default='heuristic', help="Solver method")
    parser.add_argument('--output', type=str, help="Output file path (JSON)")
    parser.add_argument('--benchmark', action='store_true', help="Run the full benchmark suite and generate charts")
    parser.add_argument('--artifacts-dir', type=str, default="plots", help="Artifacts directory path")
    
    args = parser.parse_args()
    
    if args.benchmark:
        run_benchmarks(args.artifacts_dir)
    else:
        run_single(args)
