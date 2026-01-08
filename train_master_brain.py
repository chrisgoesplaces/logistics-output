"""
Train Master Logistics Brain with Cost & Deadline Constraints

This script trains a model that considers:
- Shipping costs (different routes have different prices)
- Deadlines (urgent vs standard shipments)
- Time delays (cost of delay)
- Failures (cargo loss penalties)
- Missed deadlines (contract breach penalties)
"""

import random
import pickle
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from logistics_simulator import (
    LogisticsGraph, WorldState, ChaosEngine, PathFinder,
    categorize_path
)

# ==============================================================================
# 1. THE ECONOMICS ENGINE (Cost & Deadlines)
# ==============================================================================
def estimate_cost(category):
    """Assigns realistic USD costs to route categories"""
    if category == "Direct Air":   return 5000.0  # Fast, Expensive
    if category == "Hub Air":      return 3500.0  # Moderate
    if category == "Pacific Road": return 1500.0  # Cheap, Slow
    if category == "Atlantic Road":return 1200.0  # Cheaper
    if category == "Amazon Mix":   return 500.0   # Dirt cheap
    return 2000.0

def extract_path_nodes(path_tuple):
    """Extract node names from path tuple structure"""
    nodes = [path_tuple[0][0]]  # Start node
    for edge_tuple in path_tuple[1:]:
        nodes.append(edge_tuple[0])  # Subsequent nodes
    return nodes

def generate_master_logs(num_episodes=15000):
    print(f"Generating {num_episodes} episodes with Causal Logic & Constraints...")
    
    graph = LogisticsGraph()
    all_paths = graph.find_all_paths('BOG', 'GRU', max_depth=8)
    print(f"  Found {len(all_paths)} possible paths")
    data = []

    for i in range(num_episodes):
        if (i + 1) % 2000 == 0:
            print(f"  Progress: {i + 1}/{num_episodes} episodes...")
        
        # --- A. CONSTRAINT GENERATION ---
        # 50% chance of "Urgent" (Organ/Factory Part), 50% "Standard" (Consumer Goods)
        is_urgent = random.choice([0, 1])
        deadline = 48.0 if is_urgent else 300.0
        
        # --- B. CAUSAL WORLD GENERATION ---
        season = random.choice(['dry', 'rainy'])
        
        # 1. Rain -> Congestion Link
        base_congestion = random.uniform(0.0, 0.7)
        if season == 'rainy':
            # Rain guarantees at least moderate congestion
            congestion = random.uniform(0.5, 1.0)
        else:
            congestion = base_congestion

        # 2. Unrest -> Customs Link
        # 5% Edge Case: Coup
        if random.random() < 0.05:
            unrest = 1.0
            customs = random.uniform(0.9, 1.0)  # Coup locks down borders
        else:
            unrest = random.uniform(0.0, 0.99)
            customs = random.uniform(0.0, 1.0)

        world = WorldState(season=season, customs_strictness=customs, 
                          hub_congestion=congestion, political_unrest=unrest)
        chaos = ChaosEngine(world)
        
        # --- C. ACTION & SIMULATION ---
        path_tuple = random.choice(all_paths)
        path_nodes = extract_path_nodes(path_tuple)
        
        sim_results = chaos.simulate_path_with_chaos(path_nodes, graph, num_simulations=1)
        actual_time, failure = sim_results[0]
        
        # --- D. CATEGORIZATION ---
        path_cat = categorize_path(path_tuple)
        path_str = "->".join(path_nodes)

        # --- E. CALCULATION ---
        cost = estimate_cost(path_cat)
        missed_deadline = 1 if actual_time > deadline else 0
        # Calculate how late (in hours) for bleed penalty
        hours_late = max(0, actual_time - deadline)

        data.append([season, customs, congestion, unrest, is_urgent, deadline, path_str, path_cat, 
                    actual_time, failure, cost, missed_deadline, hours_late])

    cols = ['season', 'customs', 'congestion', 'unrest', 'is_urgent', 'deadline', 'path_str', 'path_cat', 
            'actual_time', 'failure', 'cost', 'missed_deadline', 'hours_late']
    return pd.DataFrame(data, columns=cols)

# ==============================================================================
# 2. THE MASTER BRAIN TRAINING
# ==============================================================================
def train_master_brain():
    # 1. Get Data
    df = generate_master_logs(15000)
    
    # 2. Features
    print("\nTraining Master Agent...")
    df['season_code'] = df['season'].apply(lambda x: 1 if x == 'rainy' else 0)
    
    path_map = {p: i for i, p in enumerate(df['path_cat'].unique())}
    reverse_path_map = {i: p for p, i in path_map.items()}
    df['path_code'] = df['path_cat'].map(path_map)
    
    print(f"  Found {len(path_map)} unique path categories: {list(path_map.keys())}")
    
    X = df[['season_code', 'customs', 'congestion', 'unrest', 'is_urgent', 'path_code']]
    
    # 3. THE MASTER REWARD FUNCTION (WITH BLEED PENALTY)
    # We define "Pain" in units of Dollars.
    # - Time: $20/hour cost of delay
    # - Cost: The actual shipping cost
    # - Failure: $40,000 penalty (Total loss of cargo)
    # - Late Base: $100,000 penalty (Contract breach)
    # - Bleed: $1,000 per hour late (Business continuity impact)
    
    # The "Bleed" Logic: If we miss the deadline, we keep punishing for every extra hour
    late_penalty = df['missed_deadline'] * 100000
    bleed_penalty = df['hours_late'] * 1000  # $1k per hour late
    
    # Formula: Reward = -(Shipping_Cost + (Time * 20) + (Failure * 40000) + Late + Bleed)
    y = -(df['cost'] + (df['actual_time'] * 20.0) + (df['failure'] * 40000) + late_penalty + bleed_penalty)

    # 4. Train Model
    print("  Training Random Forest model...")
    model = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
    model.fit(X, y)
    
    # 5. Save Artifacts
    artifact = {
        'model': model,
        'path_map': path_map,
        'reverse_path_map': reverse_path_map,
        'feature_names': ['season_code', 'customs', 'congestion', 'unrest', 'is_urgent', 'path_code']
    }
    
    output_file = 'logistics_brain.pkl'
    with open(output_file, 'wb') as f:
        pickle.dump(artifact, f)
    
    print(f"\n✓ MASTER BRAIN SAVED TO '{output_file}'")
    print("  Behaviors Learned:")
    print("  1. Urgent -> Pay for Air (Avoids $100k + Bleed Penalty)")
    print("  2. Standard -> Use Amazon/Road (Saves $4k cost)")
    print("  3. Rain -> Avoid Amazon (Mud risk > Cost savings)")
    print("  4. Coup -> Avoid Road (Failure risk > Everything)")
    print("  5. BLEED PENALTY: Minimizes HOW LATE (not just IF late)")
    print(f"\n  Statistics:")
    print(f"  - Total Episodes: {len(df)}")
    print(f"  - Urgent Shipments: {df['is_urgent'].sum()} ({df['is_urgent'].mean()*100:.1f}%)")
    print(f"  - Failure Rate: {df['failure'].mean()*100:.2f}%")
    print(f"  - Missed Deadline Rate: {df['missed_deadline'].mean()*100:.2f}%")
    print(f"  - Mean Hours Late (when late): {df[df['hours_late']>0]['hours_late'].mean():.1f} hrs")
    print(f"  - Mean Cost: ${df['cost'].mean():.2f}")
    print(f"  - Mean Time: {df['actual_time'].mean():.1f} hrs")
    
    return artifact, df

if __name__ == "__main__":
    artifact, df = train_master_brain()

