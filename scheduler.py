import time
import math
import random
from typing import Dict, List, Tuple, Any, Optional

def validate_assignment(
    tasks: List[str],
    conflicts: List[Tuple[int, int]],
    resources: List[List[float]],
    capacities: List[List[float]],
    windows: List[Tuple[int, int]],
    assignment: Dict[str, int],
    K: int
) -> Tuple[bool, str]:
    """
    Validates if the given assignment satisfies all feasibility constraints:
    F1: Conflict avoidance (no adjacent tasks in conflict graph run in the same slot).
    F2: Slot resource capacities (no slot exceeds capacity in any dimension).
    F3: SLA time windows (every task runs within its [lo, hi] window).
    
    Returns (feasible: bool, violation_reason: str).
    """
    n = len(tasks)
    
    # Check if all tasks are assigned
    for t in tasks:
        if t not in assignment:
            return False, f"Unassigned task: {t} is not assigned to any slot"
            
    # Check F3: SLA time windows
    for i, t in enumerate(tasks):
        slot = assignment[t]
        lo, hi = windows[i]
        if not (lo <= slot <= hi):
            return False, f"SLA window breach: Task {t} scheduled in slot {slot}, but SLA window is [{lo}, {hi}]"
            
    # Check F1: Conflict avoidance
    # Build maps from task ID to index and vice versa for easy conflict checking
    task_to_idx = {t: i for i, t in enumerate(tasks)}
    slot_to_tasks: Dict[int, List[str]] = {s: [] for s in range(K)}
    for t, s in assignment.items():
        slot_to_tasks[s].append(t)
        
    for u_idx, v_idx in conflicts:
        u_id, v_id = tasks[u_idx], tasks[v_idx]
        if u_id in assignment and v_id in assignment:
            if assignment[u_id] == assignment[v_id]:
                return False, f"Conflict violation: Task {u_id} and Task {v_id} both scheduled in slot {assignment[u_id]}"
                
    # Check F2: Resource capacity
    d_dim = len(capacities[0])
    for s in range(K):
        allocated = [0.0] * d_dim
        for t in slot_to_tasks[s]:
            idx = task_to_idx[t]
            for j in range(d_dim):
                allocated[j] += resources[idx][j]
        for j in range(d_dim):
            if allocated[j] > capacities[s][j] + 1e-9:
                return False, f"Capacity violation: Slot {s} exceeds capacity in dimension {j} (used {allocated[j]:.3f}, capacity {capacities[s][j]:.3f})"
                
    return True, ""

def calculate_penalty(
    tasks: List[str],
    windows: List[Tuple[int, int]],
    weights: List[float],
    resources: List[List[float]],
    capacities: List[List[float]],
    assignment: Dict[str, int],
    K: int,
    beta: float = 5.0,
    gamma: float = 10.0
) -> float:
    """
    Calculates the extended penalty function P(sigma) = P_base + P_risk + P_bal.
    
    P_base = Sum_i w(t_i) * sigma(t_i)
    P_risk = beta * Sum_i w(t_i) * ((sigma(t_i) - l_i) / (u_i - l_i))^2  [if u_i > l_i]
    P_bal = gamma * Sum_j Sum_s (Allocated_s,j / Capacity_s,j)^2
    
    Assumes assignment is complete (all tasks assigned).
    """
    n = len(tasks)
    task_to_idx = {t: i for i, t in enumerate(tasks)}
    
    # 1. Base Penalty (Delay Cost)
    p_base = sum(weights[i] * assignment[t] for i, t in enumerate(tasks) if t in assignment)
    
    # 2. SLA Breach Risk Penalty
    p_risk = 0.0
    for i, t in enumerate(tasks):
        if t in assignment:
            lo, hi = windows[i]
            slot = assignment[t]
            if hi > lo:
                fraction = (slot - lo) / (hi - lo)
                p_risk += weights[i] * (fraction ** 2)
            
    # 3. Load Balancing Penalty
    p_bal = 0.0
    d_dim = len(capacities[0])
    # Compute allocations per slot
    slot_allocations = [[0.0] * d_dim for _ in range(K)]
    for t, s in assignment.items():
        idx = task_to_idx[t]
        for j in range(d_dim):
            slot_allocations[s][j] += resources[idx][j]
            
    for s in range(K):
        for j in range(d_dim):
            if capacities[s][j] > 1e-9:
                util = slot_allocations[s][j] / capacities[s][j]
            else:
                util = slot_allocations[s][j] * 1000.0 # large penalty if allocated to zero capacity
            p_bal += (util ** 2)
            
    return p_base + beta * p_risk + gamma * p_bal

class BruteForceScheduler:
    """
    Exact backtracking solver to find the optimal assignment.
    Prunes branches violating SLA windows, conflicts, or capacities.
    """
    def __init__(self, instance: Dict[str, Any]):
        self.tasks = instance['tasks']
        self.conflicts = instance['conflicts']
        self.resources = instance['resources']
        self.capacities = instance['capacities']
        self.windows = instance['windows']
        self.weights = instance['weights']
        self.K = instance['K']
        self.n = len(self.tasks)
        self.d = len(self.resources[0])
        
        # Precompute conflicts for quick lookup
        self.conflict_adj = [set() for _ in range(self.n)]
        for u, v in self.conflicts:
            self.conflict_adj[u].add(v)
            self.conflict_adj[v].add(u)
            
        self.best_assignment: Optional[Dict[str, int]] = None
        self.best_penalty = float('inf')
        
    def solve(self) -> Tuple[bool, Dict[str, int], float, int]:
        """
        Runs backtracking. Returns (feasible, assignment, penalty, runtime_ms).
        """
        start_time = time.perf_counter()
        
        # State variables for backtracking
        current_assignment = [-1] * self.n
        # Resource allocation per slot: slot_alloc[s][j]
        slot_alloc = [[0.0] * self.d for _ in range(self.K)]
        # Slot assignments mapping slot to set of task indices assigned to it
        slot_tasks = [set() for _ in range(self.K)]
        
        def backtrack(task_idx: int):
            if task_idx == self.n:
                # All tasks assigned, evaluate penalty
                mapping = {self.tasks[i]: current_assignment[i] for i in range(self.n)}
                penalty = calculate_penalty(
                    self.tasks, self.windows, self.weights, self.resources,
                    self.capacities, mapping, self.K
                )
                if penalty < self.best_penalty:
                    self.best_penalty = penalty
                    self.best_assignment = mapping.copy()
                return

            lo, hi = self.windows[task_idx]
            
            # Branching: Try assigning task_idx to slot s in its window
            for s in range(lo, hi + 1):
                # Check conflict constraint F1
                conflict_found = False
                for neighbor in self.conflict_adj[task_idx]:
                    if current_assignment[neighbor] == s:
                        conflict_found = True
                        break
                if conflict_found:
                    continue
                    
                # Check resource capacity constraint F2
                capacity_ok = True
                for j in range(self.d):
                    if slot_alloc[s][j] + self.resources[task_idx][j] > self.capacities[s][j] + 1e-9:
                        capacity_ok = False
                        break
                if not capacity_ok:
                    continue
                    
                # Make choice
                current_assignment[task_idx] = s
                for j in range(self.d):
                    slot_alloc[s][j] += self.resources[task_idx][j]
                slot_tasks[s].add(task_idx)
                
                # Recurse
                backtrack(task_idx + 1)
                
                # Undo choice
                current_assignment[task_idx] = -1
                for j in range(self.d):
                    slot_alloc[s][j] -= self.resources[task_idx][j]
                slot_tasks[s].remove(task_idx)

        backtrack(0)
        
        elapsed_ms = int((time.perf_counter() - start_time) * 1000)
        if self.best_assignment is not None:
            return True, self.best_assignment, self.best_penalty, elapsed_ms
        else:
            return False, {}, 0.0, elapsed_ms

class HeuristicScheduler:
    """
    Hybrid solver: Constructive priority-greedy initialization followed by Simulated Annealing.
    """
    def __init__(self, instance: Dict[str, Any], seed: int = 42):
        self.tasks = instance['tasks']
        self.conflicts = instance['conflicts']
        self.resources = instance['resources']
        self.capacities = instance['capacities']
        self.windows = instance['windows']
        self.weights = instance['weights']
        self.K = instance['K']
        self.n = len(self.tasks)
        self.d = len(self.resources[0])
        self.seed = seed
        
        # Precompute conflicts
        self.conflict_adj = [set() for _ in range(self.n)]
        for u, v in self.conflicts:
            self.conflict_adj[u].add(v)
            self.conflict_adj[v].add(u)
            
    def _greedy_initialize(self) -> Dict[str, int]:
        """
        Creates an initial assignment using a priority-greedy heuristic.
        Tasks are sorted by a difficulty metric combining SLA tightness, conflicts, and resources.
        """
        # Calculate average capacities across slots for normalization
        avg_capacity = [0.0] * self.d
        for j in range(self.d):
            avg_capacity[j] = sum(self.capacities[s][j] for s in range(self.K)) / self.K
            
        difficulty = []
        for i in range(self.n):
            lo, hi = self.windows[i]
            sla_tightness = 1.0 / (hi - lo + 1)
            conflict_degree = len(self.conflict_adj[i])
            resource_ratio = sum(self.resources[i][j] / max(1e-5, avg_capacity[j]) for j in range(self.d))
            
            # Combine factors (weights: SLA=2.0, conflict=1.0, resource=1.5)
            diff_score = self.weights[i] * (2.0 * sla_tightness + 1.0 * conflict_degree + 1.5 * resource_ratio)
            difficulty.append((diff_score, i))
            
        # Sort tasks descending by difficulty
        difficulty.sort(key=lambda x: x[0], reverse=True)
        
        assignment: Dict[str, int] = {}
        slot_alloc = [[0.0] * self.d for _ in range(self.K)]
        
        for _, idx in difficulty:
            t = self.tasks[idx]
            lo, hi = self.windows[idx]
            
            best_slot = -1
            best_incr_penalty = float('inf')
            
            # Try to assign to a feasible slot that minimizes incremental penalty
            for s in range(lo, hi + 1):
                # F1 check
                has_conflict = False
                for neighbor in self.conflict_adj[idx]:
                    neighbor_id = self.tasks[neighbor]
                    if assignment.get(neighbor_id) == s:
                        has_conflict = True
                        break
                if has_conflict:
                    continue
                    
                # F2 check
                capacity_ok = True
                for j in range(self.d):
                    if slot_alloc[s][j] + self.resources[idx][j] > self.capacities[s][j] + 1e-9:
                        capacity_ok = False
                        break
                if not capacity_ok:
                    continue
                    
                # Evaluate incremental penalty
                temp_assign = assignment.copy()
                temp_assign[t] = s
                penalty = calculate_penalty(
                    self.tasks, self.windows, self.weights, self.resources,
                    self.capacities, temp_assign, self.K
                )
                if penalty < best_incr_penalty:
                    best_incr_penalty = penalty
                    best_slot = s
                    
            if best_slot != -1:
                assignment[t] = best_slot
                for j in range(self.d):
                    slot_alloc[best_slot][j] += self.resources[idx][j]
            else:
                # If no fully feasible slot exists, assign to the slot in window that has the least resource violation
                best_violation_slot = lo
                min_violation = float('inf')
                for s in range(lo, hi + 1):
                    violation = 0.0
                    for j in range(self.d):
                        over = (slot_alloc[s][j] + self.resources[idx][j]) - self.capacities[s][j]
                        if over > 0:
                            violation += over
                    # Add penalty for conflict
                    conf_count = sum(1 for neighbor in self.conflict_adj[idx] if assignment.get(self.tasks[neighbor]) == s)
                    violation += conf_count * 100.0
                    
                    if violation < min_violation:
                        min_violation = violation
                        best_violation_slot = s
                
                assignment[t] = best_violation_slot
                for j in range(self.d):
                    slot_alloc[best_violation_slot][j] += self.resources[idx][j]
                    
        return assignment

    def solve(self, sa_steps: int = 15000, init_temp: float = 100.0, cool_rate: float = 0.995) -> Tuple[bool, Dict[str, int], float, int]:
        """
        Solves using constructive greedy followed by Simulated Annealing.
        SA allows and penalizes constraint violations to traverse infeasible regions if needed.
        """
        random.seed(self.seed)
        start_time = time.perf_counter()
        
        # 1. Greedy initialization
        curr_assign = self._greedy_initialize()
        
        # Convert assignment to array format for fast indexing
        # state[i] is the slot for task i
        state = [curr_assign[t] for t in self.tasks]
        
        # Precompute task to index map
        task_to_idx = {t: i for i, t in enumerate(self.tasks)}
        
        # Evaluate current state cost
        def evaluate_state_cost(curr_state: List[int]) -> Tuple[float, float, int, float]:
            """
            Returns (total_cost, base_penalty, num_conflicts, total_cap_violation)
            """
            # Compute slot resources and count conflicts
            slot_alloc = [[0.0] * self.d for _ in range(self.K)]
            for i in range(self.n):
                s = curr_state[i]
                for j in range(self.d):
                    slot_alloc[s][j] += self.resources[i][j]
                    
            # Conflicts
            conflicts_count = 0
            for u, v in self.conflicts:
                if curr_state[u] == curr_state[v]:
                    conflicts_count += 1
                    
            # Capacity violations
            cap_violation = 0.0
            for s in range(self.K):
                for j in range(self.d):
                    over = slot_alloc[s][j] - self.capacities[s][j]
                    if over > 0:
                        cap_violation += over
                        
            # Assignment mapping for calculate_penalty
            mapping = {self.tasks[i]: curr_state[i] for i in range(self.n)}
            p = calculate_penalty(
                self.tasks, self.windows, self.weights, self.resources,
                self.capacities, mapping, self.K
            )
            
            # Search cost: P(sigma) + large penalties for violations
            # (Note that SLA windows are never violated because we restrict neighbors)
            search_cost = p + conflicts_count * 100000.0 + cap_violation * 10000.0
            return search_cost, p, conflicts_count, cap_violation

        curr_cost, curr_p, curr_conf, curr_cap = evaluate_state_cost(state)
        
        best_feasible_state = None
        best_feasible_p = float('inf')
        
        if curr_conf == 0 and curr_cap <= 1e-9:
            best_feasible_state = state[:]
            best_feasible_p = curr_p
            
        # 2. Simulated Annealing
        for step in range(sa_steps):
            # Geometric cooling from init_temp to 0.01
            temp = init_temp * ((0.01 / init_temp) ** (step / sa_steps))
            
            # Propose neighbor: select a random task and move it to a random slot in its SLA window
            task_idx = random.randint(0, self.n - 1)
            lo, hi = self.windows[task_idx]
            
            if hi == lo:
                continue # SLA window is size 1, cannot move this task
                
            old_slot = state[task_idx]
            new_slot = random.randint(lo, hi)
            while new_slot == old_slot:
                new_slot = random.randint(lo, hi)
                
            # Apply move
            state[task_idx] = new_slot
            
            # Evaluate new cost
            new_cost, new_p, new_conf, new_cap = evaluate_state_cost(state)
            
            # Acceptance criteria
            delta = new_cost - curr_cost
            accept = False
            if delta < 0:
                accept = True
            else:
                prob = math.exp(-delta / temp)
                if random.random() < prob:
                    accept = True
                    
            if accept:
                curr_cost, curr_p, curr_conf, curr_cap = new_cost, new_p, new_conf, new_cap
                # Check feasibility
                if curr_conf == 0 and curr_cap <= 1e-9:
                    if curr_p < best_feasible_p:
                        best_feasible_p = curr_p
                        best_feasible_state = state[:]
            else:
                # Revert move
                state[task_idx] = old_slot
                
        elapsed_ms = int((time.perf_counter() - start_time) * 1000)
        
        if best_feasible_state is not None:
            best_assignment = {self.tasks[i]: best_feasible_state[i] for i in range(self.n)}
            return True, best_assignment, best_feasible_p, elapsed_ms
        else:
            # Revert to best found state (even if infeasible) to return it
            # Run validate to get precise reason
            final_assign = {self.tasks[i]: state[i] for i in range(self.n)}
            feasible, reason = validate_assignment(
                self.tasks, self.conflicts, self.resources, self.capacities,
                self.windows, final_assign, self.K
            )
            penalty = calculate_penalty(
                self.tasks, self.windows, self.weights, self.resources,
                self.capacities, final_assign, self.K
            )
            return False, final_assign, penalty, elapsed_ms
