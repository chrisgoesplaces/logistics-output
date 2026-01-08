"""
Generate Synthetic Logistics History for Offline RL Training

This script creates a dataset of (state, action, outcome) tuples by:
1. Randomizing world state (season, customs, congestion, unrest)
2. Selecting random paths
3. Running them through the ChaosEngine to get realistic outcomes
"""

import csv
import random
from tqdm import tqdm  # pip install tqdm
from logistics_simulator import (
    LogisticsGraph, WorldState, ChaosEngine, PathFinder,
    calculate_path_metrics, categorize_path
)

# 1. Setup
OUTPUT_FILE = "synthetic_logistics_history.csv"
NUM_EPISODES = 5000
graph = LogisticsGraph()
finder = PathFinder(graph)

# We want to force the agent to explore BAD paths too, not just optimal ones.
# So we will pre-calculate a few diverse paths to choose from randomly.
print("Loading all possible paths...")
all_paths = graph.find_all_paths('BOG', 'GRU', max_depth=8)
print(f"Loaded {len(all_paths)} possible paths to explore.")

print(f"Generating {NUM_EPISODES} synthetic episodes...")

def extract_path_nodes(path_tuple):
    """Extract node names from path tuple structure"""
    # Path structure: [(start_node, {}), (node, edge_info), ...]
    nodes = [path_tuple[0][0]]  # Start node
    for edge_tuple in path_tuple[1:]:
        nodes.append(edge_tuple[0])  # Subsequent nodes
    return nodes

def calculate_planned_time(path_tuple):
    """Calculate planned time from path tuple (without chaos)"""
    time, _ = calculate_path_metrics(path_tuple)
    return time

with open(OUTPUT_FILE, 'w', newline='') as f:
    writer = csv.writer(f)
    # Header: State Context + Action + Outcome
    writer.writerow([
        'season', 'customs_strictness', 'hub_congestion', 'political_unrest',  # THE STATE
        'path_id', 'path_category', 'planned_time',                            # THE ACTION
        'actual_time', 'failure', 'delay_penalty'                              # THE REWARD/RESULT
    ])

    for i in tqdm(range(NUM_EPISODES)):
        # A. Randomize the World (The Context)
        season = random.choice(['dry', 'rainy'])
        # We vary these parameters to create a rich dataset
        customs = random.uniform(0.0, 1.0)
        congestion = random.uniform(0.0, 1.0)
        unrest = random.uniform(0.0, 1.0)
        
        world = WorldState(season, customs, congestion, unrest)
        chaos = ChaosEngine(world)
        
        # B. Pick a Random Action (A Route)
        # We pick randomly because we need to see "what happens if we take the bad route?"
        path_tuple = random.choice(all_paths)
        path_nodes = extract_path_nodes(path_tuple)  # Extract node names
        
        # Calculate what the "Naive Map" thought would happen (baseline, no chaos)
        planned_time = calculate_planned_time(path_tuple)
        
        # C. Run Reality (The Chaos Engine)
        # Run 1 simulation per episode (stochastic outcome)
        sim_results = chaos.simulate_path_with_chaos(path_nodes, graph, num_simulations=1)
        actual_time, failure = sim_results[0]
        
        # D. Categorize for easier analysis later
        path_category = categorize_path(path_tuple)
        
        # Create path identifier
        path_str = "->".join(path_nodes)

        # Write to Log
        writer.writerow([
            season, f"{customs:.2f}", f"{congestion:.2f}", f"{unrest:.2f}",
            path_str, path_category, f"{planned_time:.1f}",
            f"{actual_time:.1f}", int(failure), f"{actual_time - planned_time:.1f}"
        ])

print(f"\n✓ Synthetic logs saved to {OUTPUT_FILE}")
print(f"  Total episodes: {NUM_EPISODES}")
print("  You now have the 'History' needed to train an Offline RL agent.")

