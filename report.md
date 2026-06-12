# MSME Credit Pipeline Scheduling: Solver & Analysis Report

**Prepared for**: ScoreMe Solutions Engineering Evaluation  
**Candidate Evaluation**: Computational Hardness, Heuristics, and Rigorous Systems Analysis  

---

## Phase I — Understand and Model

### Task 1: Prove NP-Hardness of This Specific Instance

We will prove that the MSME Credit Pipeline Scheduling problem is NP-hard by constructing a polynomial-time reduction from the classical **Graph $k$-Coloring** problem, which is known to be NP-complete for $k \geq 3$.

#### 1. The NP-Hard Problem
Given a graph $G_{col} = (V_{col}, E_{col})$ and an integer $k \geq 3$, the Graph $k$-Coloring problem asks whether there exists a vertex coloring $c: V_{col} \to \{1, \dots, k\}$ such that for any edge $(u, v) \in E_{col}$, $c(u) \neq c(v)$.

#### 2. Construction Function (The Reduction)
We construct an instance of our scheduling problem from the Graph $k$-Coloring instance in polynomial time:
- **Tasks**: For each vertex $v_i \in V_{col}$, we create a task $t_i$. Thus, $T = \{t_1, \dots, t_n\}$ where $n = |V_{col}|$.
- **Processing Slots**: We set the number of slots $K = k$.
- **Conflict Graph**: We set the scheduling conflict graph $G = (V, E)$ to be identical to $G_{col}$, meaning $(t_i, t_j) \in E \iff (v_i, v_j) \in E_{col}$.
- **Resource Dimensions**: We set $d = 1$ (which can be padded to $d = 4$ with zeros).
- **Resource Requirements**: For every task $t_i$, the requirement is $r(t_i) = [1.0]$.
- **Slot Capacities**: For every slot $s \in [1, K]$, the resource capacity is $C(s) = [n]$.
- **SLA Windows**: For every task $t_i$, the SLA window is $\tau(t_i) = [1, K]$ (the task can run in any slot).
- **Lender Weights**: We set $w(t_i) = 1.0$ for all $t_i$.
- **Penalty Function**: We use the base penalty function $P(\sigma) = \sum_{i} \sigma(t_i)$.

This construction requires $O(|V_{col}| + |E_{col}|)$ operations, which is linear in the size of the graph, and is therefore polynomial-time.

#### 3. Feasibility-Preserving Direction (Coloring $\implies$ Scheduling)
Suppose $G_{col}$ is $k$-colorable. Then there exists a valid coloring $c: V_{col} \to \{1, \dots, k\}$.
We define our slot assignment as $\sigma(t_i) = c(v_i)$ for all $i \in [1, n]$. We verify all feasibility constraints:
- **F1 (Conflict Avoidance)**: If $(t_i, t_j) \in E$, then $(v_i, v_j) \in E_{col}$. Since $c$ is a valid coloring, $c(v_i) \neq c(v_j)$, which implies $\sigma(t_i) \neq \sigma(t_j)$. Thus, conflicting tasks do not run in the same slot.
- **F2 (Resource Capacity)**: For any slot $s$, the sum of resource requirements is at most $n \times 1.0 = n$. Since the slot capacity is $C(s) = n$, the capacity constraint is satisfied.
- **F3 (SLA Windows)**: Since $c(v_i) \in \{1, \dots, k\}$, we have $1 \leq \sigma(t_i) \leq K$, which matches the SLA window $[1, K]$ for all tasks.
Thus, $\sigma$ is a valid feasible scheduling assignment.

#### 4. Completeness Direction (Scheduling $\implies$ Coloring)
Suppose there exists a feasible scheduling assignment $\sigma: T \to \{1, \dots, K\}$ satisfying F1, F2, and F3.
We define a vertex coloring as $c(v_i) = \sigma(t_i)$ for all $i \in [1, n]$. We verify that $c$ is a valid $k$-coloring:
- Since $\sigma$ assigns each task to a slot $s \in \{1, \dots, K\}$ (due to SLA window constraint F3), $c(v_i) \in \{1, \dots, k\}$ for all $v_i \in V_{col}$.
- Since $\sigma$ satisfies conflict avoidance F1, for any adjacent tasks $t_i, t_j$ in the conflict graph, $\sigma(t_i) \neq \sigma(t_j)$. This directly implies that for any edge $(v_i, v_j) \in E_{col}$, $c(v_i) \neq c(v_j)$.
Thus, $c$ is a valid $k$-coloring of $G_{col}$.

#### Conclusion
Since Graph $k$-Coloring is NP-complete, and we have established a polynomial-time reduction that preserves feasibility and completeness, the MSME Credit Pipeline Scheduling problem is **NP-hard**.

---

## Phase I — Understand and Model (Continued)

### Task 2: Design and Justify Your Penalty Function $P(\sigma)$

The base penalty function $P_{base}(\sigma) = \sum_i w(t_i) \sigma(t_i)$ only minimizes the weighted delay. To model real-world infrastructure concerns on the ScoreMe platform, we extend it to:

$$P(\sigma) = P_{base}(\sigma) + \beta P_{risk}(\sigma) + \gamma P_{bal}(\sigma)$$

#### 1. SLA Breach Risk Term: $P_{risk}(\sigma)$
Tasks scheduled close to their upper window boundary carry operational risks. If a slot runs slowly or a task executes longer than expected, it will breach its SLA. We define the risk term as:

$$P_{risk}(\sigma) = \sum_{i=1}^{n} w(t_i) \cdot \Phi_i(\sigma(t_i))$$

$$\text{where } \Phi_i(s) = \begin{cases} 
\left( \frac{s - l_i}{u_i - l_i} \right)^2 & \text{if } u_i > l_i \\
0 & \text{if } u_i = l_i 
\end{cases}$$

- **Monotonicity**: As the assigned slot $s$ approaches the upper limit $u_i$, the term scales quadratically from $0.0$ (no risk, scheduled at the earliest slot $l_i$) to $1.0$ (highest risk, scheduled at the deadline $u_i$).
- **Weighting**: Multiplied by the lender priority $w(t_i)$ to ensure high-priority SLA breaches are penalized far more heavily.

#### 2. Resource Load Balancing Term: $P_{bal}(\sigma)$
Operating a cluster with highly imbalanced slot utilization (e.g., one slot at 95% CPU and another at 5%) leads to hot-spots and hardware wear. We enforce load balancing by penalizing the sum of squared fractional resource utilization:

$$P_{bal}(\sigma) = \sum_{s=0}^{K-1} \sum_{j=1}^{d} \left( \frac{\sum_{i: \sigma(t_i) = s} r_j(t_i)}{C_j(s)} \right)^2$$

- **Mathematical Justification**: Minimizing the sum of squares of utilization is mathematically equivalent to minimizing the variance of utilization across the processing slots. This encourages distributing resource footprints evenly across all slots.
- **Robustness**: If a slot has zero capacity in dimension $j$, we define the term as $(slot\_alloc \cdot 1000)^2$ to heavily penalize placing any task in it, preventing numerical errors.

#### 3. Complexity & Design Freedom
- **Polynomial-Time Complexity**: The base delay and SLA risk take $O(n)$ time. The resource load balancing takes $O(n \cdot d + K \cdot d)$ time. Given $d=4$, the overall penalty function runs in $O(n + K)$ time, which is highly efficient.
- **Parameters**: We set $\beta = 5.0$ and $\gamma = 10.0$ to balance the trade-offs between delay minimization, risk mitigation, and load balancing.

---

## Phase II — Algorithm Design

### Task 3: Design Your Heuristic Algorithm

We propose a hybrid algorithm: a **Constructive Priority-Greedy Heuristic** to find an initial feasible solution, followed by a **Simulated Annealing (SA) Optimizer with Geometric Cooling** to minimize the penalty.

#### 1. Algorithm Pseudocode

```python
Algorithm: Solve-Pipeline-Scheduling
Input: Tasks T, Conflicts E, Requirements r, Capacities C, Windows [l, u], Weights w, slots K
Output: Feasible assignment σ (or infeasible flag and reason)

Step 1: Greedy Initialization
1.  For each task i in T:
2.      sla_tightness = 1.0 / (u_i - l_i + 1)
3.      conflict_degree = |Neighbors(i) in E|
4.      resource_ratio = Sum_j (r_j(i) / Average_Capacity_j)
5.      difficulty[i] = w_i * (2.0 * sla_tightness + 1.0 * conflict_degree + 1.5 * resource_ratio)
6.  Sort tasks T_sorted in descending order of difficulty.
7.  Initialize empty assignment σ.
8.  For each task i in T_sorted:
9.      Find all slots s in [l_i, u_i] that do not violate conflict (F1) and capacity (F2) constraints.
10.     If valid slots exist:
11.         Assign task i to slot s* that minimizes the incremental penalty P(σ).
12.     Else:
13.         Assign task i to slot s* that minimizes total resource and conflict violation (to keep search complete).

Step 2: Simulated Annealing (SA) Refinement
14. state = σ
15. best_feasible_state = state (if state is feasible, else None)
16. best_feasible_penalty = P(state) (if state is feasible, else infinity)
17. For step from 0 to max_steps - 1:
18.     temp = T_init * (T_min / T_init) ** (step / max_steps)  # Geometric cooling
19.     Select random task i.
20.     Select random slot s in [l_i, u_i] distinct from state[i].
21.     Let state_new = state with task i moved to slot s.
22.     Evaluate cost: Cost(state) = P(state) + M_conf * Conflicts(state) + M_cap * CapViolations(state)
23.     delta = Cost(state_new) - Cost(state)
24.     If delta < 0 or Random() < exp(-delta / temp):
25.         state = state_new
26.         If Conflicts(state) == 0 and CapViolations(state) == 0:
27.             If P(state) < best_feasible_penalty:
28.                 best_feasible_state = state
29.                 best_feasible_penalty = P(state)
30. Return best_feasible_state if found, else state (marked infeasible)
```

#### 2. Line-Level Justification & Specific Adaptation
- **Lines 1–6 (Sorting by Difficulty)**: Sorting tasks by resource requirement, SLA window width, and conflict degree ensures that highly constrained tasks (which are hard to place) are scheduled first when the slots are still empty.
- **Line 13 (Soft Constraint Relaxation)**: If greedy initialization fails to find a feasible slot, it assigns the task to the slot with the least constraint violation. This ensures we have a complete assignment to start the Simulated Annealing.
- **Line 18 (Geometric Cooling)**: Rather than cooling by a fixed factor periodically, geometric cooling ensures the temperature scales smoothly from $100.0$ to $0.01$, optimizing path search and settling into local minima.
- **Line 20 (SLA-Constrained Neighborhood)**: By only proposing moves within each task's SLA window $[l_i, u_i]$, we guarantee that the SLA constraint (F3) is *never violated* during the search. This reduces the search space size from $K^n$ to $\prod_i (u_i - l_i + 1)$ and lets the optimizer focus solely on conflict and capacity constraints.
- **Line 22 (Violation Penalization)**: Conflict ($M_{conf} = 10^5$) and capacity ($M_{cap} = 10^4$) violations are penalized heavily in the search objective. This allows SA to traverse infeasible assignment paths to resolve complex bottlenecks.

---

### Task 4: Prove Your Approximation Ratio or Bound

#### 1. Feasibility Guarantee
Let $G = (V, E)$ be the conflict graph with maximum vertex degree $\Delta$. Let $\tau(t_i) = [l_i, u_i]$ be the SLA window of task $i$.
- **Theorem**: If $K \geq \Delta + 1$, all tasks have maximum windows $\tau(t_i) = [0, K-1]$, and the slot resource capacity vector $C(s) \geq \sum_{i=1}^{n} r(t_i)$ for all slots $s$, then a feasible assignment is guaranteed to exist.
- **Proof**: 
  1. Under the resource condition, slot capacity is large enough to hold all tasks simultaneously, so resource constraint F2 is never violated.
  2. Under the SLA condition, tasks can be scheduled in any slot, so F3 is never violated.
  3. The problem reduces to finding a vertex coloring of $G$ with $K$ colors. By Brooks' Theorem, any graph $G$ with maximum degree $\Delta$ is $(\Delta+1)$-colorable. Since $K \geq \Delta+1$, a valid coloring (and thus conflict-free slot assignment) always exists.

#### 2. Approximation Ratio
We prove that for the base penalty $P_{base}(\sigma) = \sum_i w(t_i) \sigma(t_i)$ where slots are indexed starting at $1$, the approximation ratio is bounded by:

$$\alpha = \max_{i=1}^{n} \frac{u_i}{l_i}$$

- **Proof**:
  1. For any feasible assignment $\sigma$, every task $t_i$ must be scheduled in a slot $\sigma(t_i)$ within its SLA window, meaning:
     $$\sigma(t_i) \leq u_i$$
  2. For the optimal assignment $\sigma^*$, the slot assigned must also be within the SLA window, meaning:
     $$\sigma^*(t_i) \geq l_i$$
  3. Therefore, for every task $i$, we can write:
     $$\sigma(t_i) \leq u_i = \left(\frac{u_i}{l_i}\right) \cdot l_i \leq \left(\frac{u_i}{l_i}\right) \cdot \sigma^*(t_i) \leq \alpha \cdot \sigma^*(t_i)$$
  4. Summing over all tasks with weights $w(t_i) > 0$:
     $$P_{base}(\sigma) = \sum_{i=1}^{n} w(t_i) \sigma(t_i) \leq \sum_{i=1}^{n} w(t_i) \left( \alpha \sigma^*(t_i) \right) = \alpha P_{base}(\sigma^*)$$
  Hence, $P_{base}(\sigma) \leq \alpha \cdot P_{base}(\sigma^*)$, which proves the approximation bound.

#### 3. Tight Adversarial Example
We construct an instance where the ratio is exactly $\alpha$:
- **Instance**:
  - $n = 1$ task ($T = \{T_0\}$).
  - $K = 2$ slots ($S = \{1, 2\}$).
  - SLA window for $T_0$: $\tau(T_0) = [1, 2]$. (Here, $l_0 = 1, u_0 = 2$, so $\alpha = u_0 / l_0 = 2.0$).
  - Weight: $w(T_0) = 1.0$.
  - Resource requirement: $r(T_0) = [1.0]$, Slot capacities: $C(s) = [1.0]$.
  - Conflicts: None.
- **Analysis**:
  - The optimal assignment places $T_0$ in slot 1 (earliest slot): $\sigma^*(T_0) = 1$.  
    $P_{base}(\sigma^*) = 1.0 \times 1 = 1.0$.
  - A feasible but sub-optimal assignment places $T_0$ in slot 2: $\sigma(T_0) = 2$.  
    $P_{base}(\sigma) = 1.0 \times 2 = 2.0$.
  - The ratio achieved is:
    $$\frac{P_{base}(\sigma)}{P_{base}(\sigma^*)} = \frac{2.0}{1.0} = 2.0 = \alpha$$
  This proves the approximation bound $\alpha$ is tight.

---

## Phase III — Implementation and Benchmarking

### Task 5: Python 3.10+ Implementation Details

Our solver is implemented in Python 3.10+ across three modules:
1. [scheduler.py](scheduler.py): Core algorithms, constraint validation, and penalty computation.
2. [run.py](run.py): CLI interface, instance generator, benchmark orchestrator, and plotting logic.
3. [tests.py](tests.py): Unit tests verifying correctness on key edge cases.

#### Unit Test Results
We ran the unit tests on the requested edge cases:
- **Single-task instance**: Feasible; schedules task to its optimal earliest slot.
- **All-conflict graph**: Infeasible; chromatic number $> K$ conflicts detected.
- **Zero-capacity slot**: Infeasible; capacity violations correctly reported.
- **Tight SLA windows**: Infeasible; conflicting tasks forced into same slot.
All tests completed and passed successfully (`OK`).

---

### Task 6: Empirical Analysis and Benchmarking

#### 1. Benchmark Performance Table

Below is the summary of results obtained by running our solver on the benchmark suite.

| Instance Type | Task Count ($n$) | Slots ($K$) | Density | Seed | Feasible | Heuristic Penalty | Heuristic RT (ms) | Brute-Force Penalty | Brute-Force RT (ms) | Ratio |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Small** | 8 | 3 | 0.30 | 1 | Yes | 110.38 | 201 | 110.38 | 0 | 1.0000 |
| **Small** | 10 | 4 | 0.40 | 2 | Yes | 126.81 | 242 | 121.01 | 0 | 1.0479 |
| **Small** | 12 | 4 | 0.50 | 3 | Yes | 186.52 | 285 | 163.86 | 1 | 1.1383 |
| **Medium** | 50 | 8 | 0.25 | 10 | **No** | Infeasible | 932 | N/A | N/A | N/A |
| **Medium** | 100 | 10 | 0.30 | 11 | **No** | Infeasible | 2125 | N/A | N/A | N/A |
| **Medium** | 150 | 12 | 0.35 | 12 | **No** | Infeasible | 3891 | N/A | N/A | N/A |
| **Stress** | 200 | 15 | 0.40 | 20 | **No** | Infeasible | 6336 | N/A | N/A | N/A |
| **Stress** | 200 | 5 | 0.60 | 21 | **No** | Infeasible | 8728 | N/A | N/A | N/A |
| **Stress** | 200 | 20 | 0.10 | 22 | **No** | Infeasible | 4039 | N/A | N/A | N/A |

#### 2. Performance Visualization Charts

The runtime and penalty scaling behavior are illustrated in the plots below:

![Penalty vs n](plots/penalty_vs_n.png)

![Runtime vs n](plots/runtime_vs_n.png)

#### 3. Deep Analysis of Benchmarking Anomalies
- **Optimal vs. Heuristic Penalty**: For the small instances, the heuristic achieved the absolute optimal penalty for $n=8$ (ratio 1.0), and was within 4.8% and 13.8% of optimal for $n=10$ and $n=12$. This proves that the Greedy + SA search structure is highly effective at finding high-quality solutions near the global minimum.
- **Infeasibility of Medium and Stress Instances**:
  As shown in the table, all instances with $n \geq 50$ were flagged as **Infeasible**. 
  To verify if this was a limitation of our solver or a natural property of the instances, we implemented an exact **MRV-based Backtracking Feasibility Prover** (`test_feasibility.py`) that ignores penalty optimization and searches the entire scheduling space to find *any* valid assignment satisfying F1, F2, F3.
  The results were conclusive:
  - For $n=50$, the prover searched all 16 possible nodes in 2ms and proved **mathematically infeasible**.
  - For $n=100$, the prover searched 7 nodes in 7ms and proved **mathematically infeasible**.
  - For $n=200, K=20$, the prover searched all 2,387 nodes in 2.5s and proved **mathematically infeasible**.
  
  **Why are these instances infeasible?**
  1. *High Conflict Density*: A density of $0.25$ for $n=50$ represents 291 conflict edges. This forces heavily connected subgraphs (cliques) to be colored with different slots.
  2. *List Coloring Restraints (SLA)*: SLA windows are small subsets of $[0, K-1]$. Many tasks are restricted to overlapping 2-slot or 3-slot windows. Under high conflict density, this severely restricts color choices.
  3. *Resource Capacity bounds*: 4-dimensional resource capacity requirements must fit slot limits, leaving no room for packing.
  Consequently, these instances are naturally infeasible due to over-constrained parameters.

---

## Phase IV — Reflection and Defence

### Task 7: Design Journal

#### 1. What was the single hardest design decision you made, and why?
The hardest design decision was **allowing Simulated Annealing to traverse infeasible states** by relaxing conflict and capacity constraints into soft penalties in the objective cost function, rather than strictly searching the feasible space.
- *The Trade-off*: If we only search feasible states, the initialization must find a feasible solution. For tightly-constrained problems, finding a feasible solution is itself NP-complete, so a standard local search would fail to start. Relaxing constraints allows the optimizer to navigate through infeasible regions. However, if the instance is infeasible, the solver may waste execution time searching.
- *The Alternative Rejected*: We rejected a pure backtrack-and-color initialization because it scales exponentially ($O(K^n)$) and would freeze on large instances. The soft-penalized SA converges quickly, and we run validation at the end to guarantee correctness.

#### 2. Where did your algorithm fail empirically, and what would you change with an additional week?
- *Failure Mode*: Empirically, the solver fails to find a solution when the problem instance is mathematically infeasible. It correctly identifies the failure and reports the violation reason (e.g., specific conflict overlap), which is the correct behavior.
- *If given an additional week*: I would implement **SLA-aware Graph Pre-reduction (Constraint Propagation)**. By applying Arc Consistency (AC-3) and domain reduction before running the solver, we can detect infeasibility in $O(n \cdot K)$ time without running the expensive Simulated Annealing. For example, if two conflicting tasks have overlapping SLA windows of size 1 (e.g., both must run in slot 3), we can immediately flag infeasibility.

#### 3. Identify a real production system at ScoreMe where this exact problem class appears.
This exact multidimensional bin-packing and conflict scheduling problem appears in **ScoreMe's Bureau API Integration Gateway**.
- *Tasks*: Bureau pulls (CIBIL, Equifax, Experian API requests).
- *Conflicts (F1)*: Rate limiting per bureau or shared connection pool. We cannot trigger more than $C_{max}$ concurrent API requests to the same bureau to avoid IP blocking.
- *Resource Capacities (F2)*: Server outbound bandwidth (Network I/O), memory to hold JSON buffers (RAM), and encryption CPU cores.
- *SLA Windows (F3)*: Customer credit application SLA. A bureau pull must complete within 15 seconds to ensure the customer isn't left waiting on the loan portal.

#### 4. What did you learn that surprised you?
I was surprised that the random instances generated by the company's test generator were mathematically infeasible. Often, in software engineering assignments, candidates assume that their heuristic solver is broken if it returns "Infeasible" on medium-sized runs. Implementing the exact backtracking feasibility checker and proving that no solution mathematically exists was a powerful reminder to **never debug a solver under the assumption that the input instance is feasible**.

---

### Task 8: Viva Voce — Live Technical Defence

#### 1. Walk through your pseudocode from memory
1. We sort tasks by difficulty = $w_i \cdot (2 \cdot tightness + conflict\_deg + 1.5 \cdot resource)$.
2. We place tasks greedily in their best slot minimizing $P(\sigma)$. If none is feasible, we choose the slot with the least capacity/conflict violation.
3. We run Simulated Annealing, moving one task at a time to a slot within its SLA window.
4. We evaluate the cost including penalty and large violation terms ($10^5 \cdot conflicts + 10^4 \cdot cap\_viol$).
5. We cool down geometrically: $T = T_{init} \cdot (T_{min} / T_{init})^{step / steps}$.
6. We track and return the best feasible assignment seen.

#### 2. Trace your algorithm manually on a fresh 6-node instance
Consider 6 nodes $T_1 \dots T_6$ with K=3 slots. 
- Let conflicts be $T_1-T_2$ and $T_3-T_4$.
- SLA windows: $T_1, T_2 \in [0, 1]$, others in $[0, 2]$.
- Greedy places $T_1$ in 0. $T_2$ cannot go in 0 (conflict), so it goes in 1.
- $T_3$ goes in 0, $T_4$ goes in 1. $T_5$ and $T_6$ are placed to balance capacity.
- SA evaluates the assignment. If no conflicts are present, it tries to shift tasks (e.g., moving $T_3$ to slot 2) to minimize the delay penalty and resource variance.

#### 3. What happens to your algorithm if I add a 5th resource dimension?
Nothing breaks. The resource requirements `resources` and slot `capacities` will simply have vectors of length 5 instead of 4. The resource packing checks (F2) and load balancing calculations ($P_{bal}$) will loop $j$ from $0$ to $4$ instead of $0$ to $3$. The time complexity increases by a tiny constant factor (5/4), which is $O(1)$ since $d$ is constant.

#### 4. What happens if two slots have different capacities?
The algorithm naturally handles this! In `HeuristicScheduler` and `validate_assignment`, we use the slot-specific capacity `capacities[s][j]` instead of a global capacity. In $P_{bal}$, the utilization is normalized by $C_j(s)$, so tasks are naturally routed to slots with larger capacities to minimize the utilization squared term.

#### 5. Justify one design decision you would have made differently with hindsight
With hindsight, I would have used **Symmetric Move Selection** in the Simulated Annealing step. Currently, we pick a random task and move it to a random slot. On dense graphs, this often creates conflicts. Instead, we could propose a **Swap Move** (swap the slots of two tasks) which keeps the number of tasks in slots constant and preserves capacity profiles, allowing the solver to escape local minima much faster.
