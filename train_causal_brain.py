"""
Train Causal-Aware Logistics Brain

This script generates causal logs (where events trigger other events) and trains
a Random Forest model to predict route performance under different world conditions.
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

def extract_path_nodes(path_tuple):
    """Extract node names from path tuple structure"""
    # Path structure: [(start_node, {}), (node, edge_info), ...]
    nodes = [path_tuple[0][0]]  # Start node
    for edge_tuple in path_tuple[1:]:
        nodes.append(edge_tuple[0])  # Subsequent nodes
    return nodes

def generate_causal_logs(num_episodes=10000):
    """
    Generates episodes with CAUSAL LOGIC (The Edwin Chen Life).
    We don't just roll dice; we simulate how one bad thing triggers another.
    """
    print(f"Generating {num_episodes} episodes with Causal Chains...")
    
    graph = LogisticsGraph()
    # Get all paths to force exploration
    all_paths = graph.find_all_paths('BOG', 'GRU', max_depth=8)
    print(f"  Found {len(all_paths)} possible paths")
    
    data = []

    for i in range(num_episodes):
        if (i + 1) % 1000 == 0:
            print(f"  Progress: {i + 1}/{num_episodes} episodes...")
        
        # 1. ROLL THE SEASON (The Root Cause)
        season = random.choice(['dry', 'rainy'])
        
        # 2. CALCULATE CONGESTION (The Domino Effect)
        # Baseline chaos
        congestion = random.uniform(0.0, 0.8)
        # CORRELATION: Rain causes flight delays
        if season == 'rainy':
            # Rain pushes congestion higher (min 0.5, max 1.0)
            congestion = random.uniform(0.5, 1.0)
            
        # 3. CALCULATE POLITICS & CUSTOMS (The Domino Effect)
        # 5% chance of a Coup (The Fix)
        if random.random() < 0.05:
            unrest = 1.0
            # CORRELATION: Coups always trigger strict border checks
            customs = random.uniform(0.9, 1.0) 
        else:
            unrest = random.uniform(0.0, 0.99)
            # Normal variance for customs
            customs = random.uniform(0.0, 1.0)

        world = WorldState(season=season, customs_strictness=customs, 
                          hub_congestion=congestion, political_unrest=unrest)
        chaos = ChaosEngine(world)
        
        # 4. PICK A PATH (The Action)
        path_tuple = random.choice(all_paths)
        path_nodes = extract_path_nodes(path_tuple)
        
        # 5. SIMULATE (The Reality)
        sim_results = chaos.simulate_path_with_chaos(path_nodes, graph, num_simulations=1)
        actual_time, failure = sim_results[0]
        
        # Categorize using the proper function
        path_cat = categorize_path(path_tuple)
        path_str = "->".join(path_nodes)

        data.append([season, customs, congestion, unrest, path_str, path_cat, actual_time, failure])

    return pd.DataFrame(data, columns=['season', 'customs', 'congestion', 'unrest', 
                                       'path_str', 'path_cat', 'actual_time', 'failure'])

def train_brain():
    # 1. Generate the Causal Data
    df = generate_causal_logs(10000)
    
    # 2. Feature Engineering
    print("\nTraining Causal-Aware Agent...")
    df['season_code'] = df['season'].apply(lambda x: 1 if x == 'rainy' else 0)
    
    # Create Strategy Map
    path_map = {p: i for i, p in enumerate(df['path_cat'].unique())}
    reverse_path_map = {i: p for p, i in path_map.items()}
    df['path_code'] = df['path_cat'].map(path_map)
    
    print(f"  Found {len(path_map)} unique path categories: {list(path_map.keys())}")
    
    # INPUTS: Context + Strategy
    X = df[['season_code', 'customs', 'congestion', 'unrest', 'path_code']]
    
    # OUTPUT: The "Pain" Function
    # We punish Failures harder now (2000 hrs penalty) to make it safer
    y = -(df['actual_time'] + (df['failure'] * 2000))

    # 3. Train Model
    # Random Forest is great at finding these non-linear interactions we just added
    print("  Training Random Forest model...")
    model = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
    model.fit(X, y)
    
    # 4. Save
    artifact = {
        'model': model,
        'path_map': path_map,
        'reverse_path_map': reverse_path_map,
        'feature_names': ['season_code', 'customs', 'congestion', 'unrest', 'path_code']
    }
    
    output_file = 'logistics_brain.pkl'
    with open(output_file, 'wb') as f:
        pickle.dump(artifact, f)
    
    print(f"\n✓ SUCCESS: '{output_file}' saved.")
    print(f"  - Data Size: {len(df)} Episodes")
    print(f"  - Features: {len(X.columns)} input features")
    print(f"  - Logic: Rain -> Congestion Link Established")
    print(f"  - Logic: Coup -> Customs Link Established")
    print(f"  - Failure Rate: {df['failure'].mean()*100:.2f}%")
    print(f"  - Mean Actual Time: {df['actual_time'].mean():.1f} hrs")
    
    return artifact, df

if __name__ == "__main__":
    artifact, df = train_brain()

