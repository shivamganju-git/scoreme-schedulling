import unittest
import sys
import os

# Add current folder to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scheduler import HeuristicScheduler, validate_assignment

class TestSchedulerEdgeCases(unittest.TestCase):
    
    def test_single_task_instance(self):
        """
        Single task: Should assign the task to its earliest slot in SLA window to minimize penalty.
        """
        instance = {
            'tasks': ['T0'],
            'conflicts': [],
            'resources': [[1.0, 1.0, 1.0, 1.0]],
            'capacities': [[10.0, 10.0, 10.0, 10.0] for _ in range(3)],
            'windows': [(1, 2)], # SLA window [1, 2]
            'weights': [5.0],
            'K': 3
        }
        
        # Instantiate scheduler
        scheduler = HeuristicScheduler(instance, seed=42)
        feasible, assignment, penalty, runtime = scheduler.solve()
        
        self.assertTrue(feasible)
        self.assertIn('T0', assignment)
        # To minimize base penalty (5.0 * slot), it should choose slot 1 (earliest)
        self.assertEqual(assignment['T0'], 1)
        
        # Verify with validator
        val_feasible, reason = validate_assignment(
            instance['tasks'], instance['conflicts'], instance['resources'],
            instance['capacities'], instance['windows'], assignment, instance['K']
        )
        self.assertTrue(val_feasible, f"Validation failed: {reason}")

    def test_all_conflict_graph(self):
        """
        All-conflict graph (K-clique or chromatic number > K):
        K = 2, tasks = 3, conflicts = all pairs.
        Should detect infeasibility.
        """
        instance = {
            'tasks': ['T0', 'T1', 'T2'],
            # K = 2 slots, but 3 tasks all conflict, which requires 3 colors. Impossible!
            'conflicts': [(0, 1), (0, 2), (1, 2)],
            'resources': [[1.0, 1.0, 1.0, 1.0] for _ in range(3)],
            'capacities': [[10.0, 10.0, 10.0, 10.0] for _ in range(2)],
            'windows': [(0, 1) for _ in range(3)],
            'weights': [1.0, 1.0, 1.0],
            'K': 2
        }
        
        scheduler = HeuristicScheduler(instance, seed=42)
        feasible, assignment, penalty, runtime = scheduler.solve()
        
        # Since chromatic number is 3 and K is 2, it must be infeasible
        self.assertFalse(feasible, "Should be infeasible due to chromatic number > K")
        
        # Validate assignment should also return False
        val_feasible, reason = validate_assignment(
            instance['tasks'], instance['conflicts'], instance['resources'],
            instance['capacities'], instance['windows'], assignment, instance['K']
        )
        self.assertFalse(val_feasible)
        self.assertIn("Conflict violation", reason)

    def test_zero_capacity_slot(self):
        """
        Zero capacity slot:
        If a slot capacity is 0 in some dimension, no task requiring that resource can run in it.
        We have 2 slots, slot 0 has capacity 0, slot 1 has capacity 10.
        We have 2 tasks both requiring resources, SLA windows are [0, 0] for both.
        Since they must run in slot 0, but slot 0 has 0 capacity, this is infeasible.
        """
        instance = {
            'tasks': ['T0', 'T1'],
            'conflicts': [],
            'resources': [[2.0, 2.0, 2.0, 2.0], [2.0, 2.0, 2.0, 2.0]],
            # Slot 0 has 0 capacity, Slot 1 has capacity 10.0
            'capacities': [[0.0, 0.0, 0.0, 0.0], [10.0, 10.0, 10.0, 10.0]],
            # Tasks are forced to run in slot 0
            'windows': [(0, 0), (0, 0)],
            'weights': [1.0, 1.0],
            'K': 2
        }
        
        scheduler = HeuristicScheduler(instance, seed=42)
        feasible, assignment, penalty, runtime = scheduler.solve()
        
        self.assertFalse(feasible, "Should be infeasible due to zero slot capacity")
        
        # Validate assignment should return False
        val_feasible, reason = validate_assignment(
            instance['tasks'], instance['conflicts'], instance['resources'],
            instance['capacities'], instance['windows'], assignment, instance['K']
        )
        self.assertFalse(val_feasible)
        self.assertIn("Capacity violation", reason)

    def test_tight_sla_windows(self):
        """
        Tight SLA windows:
        2 conflicting tasks, both forced to run in slot 1 (SLA window is [1, 1]).
        Should detect infeasibility.
        """
        instance = {
            'tasks': ['T0', 'T1'],
            'conflicts': [(0, 1)], # T0 and T1 conflict
            'resources': [[1.0, 1.0, 1.0, 1.0], [1.0, 1.0, 1.0, 1.0]],
            'capacities': [[10.0, 10.0, 10.0, 10.0] for _ in range(3)],
            # Both forced into slot 1
            'windows': [(1, 1), (1, 1)],
            'weights': [1.0, 1.0],
            'K': 3
        }
        
        scheduler = HeuristicScheduler(instance, seed=42)
        feasible, assignment, penalty, runtime = scheduler.solve()
        
        self.assertFalse(feasible, "Should be infeasible due to conflicting tasks forced into same slot")
        
        # Validate assignment should return False
        val_feasible, reason = validate_assignment(
            instance['tasks'], instance['conflicts'], instance['resources'],
            instance['capacities'], instance['windows'], assignment, instance['K']
        )
        self.assertFalse(val_feasible)
        self.assertIn("Conflict violation", reason)

if __name__ == '__main__':
    unittest.main()
