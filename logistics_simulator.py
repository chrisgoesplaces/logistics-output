"""
South American Logistics Simulator: Bogotá to São Paulo
Phase 1: The South American Logistics Schema (Expanded Network)

A robust logistics simulator for high-value cargo moving from Bogotá (COL) to São Paulo (BRA).
"""

from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from collections import defaultdict
import csv
import os
import heapq
import random
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from datetime import datetime

# Output directory for results
OUTPUT_DIR = "/Users/clincoln/logistics_output"  # Absolute path to save files under clincoln


# ============================================================================
# 1. THE GLOBAL VARIABLES (The Chaos Inputs)
# ============================================================================

@dataclass
class WorldState:
    """Global variables that affect the logistics network"""
    season: str = 'dry'  # Options: 'dry', 'rainy' (affects river levels and dirt roads)
    customs_strictness: float = 0.5  # Float [0.0 to 1.0] (risk at borders)
    hub_congestion: float = 0.5  # Float [0.0 to 1.0] (risk of missed connections at major airports)
    political_unrest: float = 0.0  # Float [0.0 to 1.0] (political instability, breaks Andes routes)


# ============================================================================
# 2. THE TRANSPORT MODES (Edge Attributes)
# ============================================================================

TRANSPORT_MODES = {
    'air': {
        'cost_per_km': 5.00,
        'base_risk': 0.1,
        'description': 'Fast, Expensive, Low Risk'
    },
    'river': {
        'cost_per_km': 0.10,
        'base_risk': 0.4,
        'description': 'Slow, Cheap, High Risk (Droughts/Pirates)'
    },
    'road_paved': {
        'cost_per_km': 1.50,
        'base_risk': 0.2,
        'description': 'Moderate Speed, Reliable'
    },
    'road_dirt': {
        'cost_per_km': 2.00,
        'base_risk': 0.6,
        'description': 'Slow, Extreme Risk (Weather)'
    }
}


# ============================================================================
# 3. THE GRAPH NODES (The Map)
# ============================================================================

# City codes and names
CITIES = {
    'BOG': 'Bogotá (COL)',
    'GRU': 'São Paulo (BRA)',
    'LIM': 'Lima (PER)',
    'SCL': 'Santiago (CHL)',
    'UIO': 'Quito (ECU)',
    'EZE': 'Buenos Aires (ARG)',
    'Leticia': 'Leticia (COL)',
    'Tabatinga': 'Tabatinga (BRA)',
    'MAO': 'Manaus (BRA)',
    'Porto Velho': 'Porto Velho (BRA)',
    'Cuiabá': 'Cuiabá (BRA)'
}

# Node categories
ORIGINS = ['BOG']
DESTINATIONS = ['GRU']
MAJOR_AIR_HUBS = ['LIM', 'SCL', 'UIO', 'EZE']
AMAZON_ROUTE = ['Leticia', 'Tabatinga', 'MAO', 'Porto Velho']
CONNECTORS = ['Cuiabá']


# ============================================================================
# 4. THE CONNECTIONS (Hard-Coded Geography)
# ============================================================================

def get_distance_km(origin: str, destination: str) -> float:
    """Approximate distances in kilometers between cities"""
    # These are rough estimates for the routes
    distances = {
        ('BOG', 'LIM'): 1500,
        ('LIM', 'SCL'): 2500,
        ('SCL', 'GRU'): 2500,
        ('LIM', 'GRU'): 3000,
        ('BOG', 'UIO'): 700,
        ('UIO', 'LIM'): 1500,
        ('MAO', 'GRU'): 2700,
        ('BOG', 'GRU'): 4000,
        ('BOG', 'Leticia'): 1000,
        ('Leticia', 'Tabatinga'): 5,  # Ferry crossing
        ('Tabatinga', 'MAO'): 1600,  # River distance
        ('MAO', 'Porto Velho'): 900,
        ('Porto Velho', 'Cuiabá'): 1500,
        ('Cuiabá', 'GRU'): 1000,
        ('BOG', 'UIO'): 700,  # Road version
        ('UIO', 'LIM'): 2000,  # Road version
        ('LIM', 'SCL'): 3000,  # Road version
        ('SCL', 'GRU'): 3000,  # Pacific Road direct
        ('SCL', 'EZE'): 1400,
        ('EZE', 'GRU'): 2000,
    }
    return distances.get((origin, destination), 0)


# Define all connections with their attributes
CONNECTIONS = [
    # A. The "Hub & Spoke" Air Network
    {'from': 'BOG', 'to': 'LIM', 'mode': 'air', 'time_hours': 3, 'note': 'Major Hub Connection'},
    {'from': 'LIM', 'to': 'SCL', 'mode': 'air', 'time_hours': 3.5},
    {'from': 'SCL', 'to': 'GRU', 'mode': 'air', 'time_hours': 4},
    {'from': 'LIM', 'to': 'GRU', 'mode': 'air', 'time_hours': 5, 'note': 'Direct Trans-Continental'},
    {'from': 'BOG', 'to': 'UIO', 'mode': 'air', 'time_hours': 1.5},
    {'from': 'UIO', 'to': 'LIM', 'mode': 'air', 'time_hours': 2},
    {'from': 'MAO', 'to': 'GRU', 'mode': 'air', 'time_hours': 4, 'note': 'Cargo flight out of the Amazon'},
    {'from': 'BOG', 'to': 'GRU', 'mode': 'air', 'time_hours': 6, 'note': 'The "Direct Express" (Most Expensive)'},
    
    # B. The Amazon River/Road Route (The "Trap")
    {'from': 'BOG', 'to': 'Leticia', 'mode': 'air', 'time_hours': 2},
    {'from': 'Leticia', 'to': 'Tabatinga', 'mode': 'river', 'time_hours': 1, 'note': 'Ferry'},
    {'from': 'Tabatinga', 'to': 'MAO', 'mode': 'river', 'time_hours': 72, 'note': 'The Solimões'},
    {'from': 'MAO', 'to': 'Porto Velho', 'mode': 'road_dirt', 'time_hours': 24, 'note': 'BR-319 (Rainy Season Risk)'},
    {'from': 'Porto Velho', 'to': 'Cuiabá', 'mode': 'road_paved', 'time_hours': 15},
    {'from': 'Cuiabá', 'to': 'GRU', 'mode': 'road_paved', 'time_hours': 20},
    
    # C. The Pan-American Highway (The Long Haul)
    {'from': 'BOG', 'to': 'UIO', 'mode': 'road_paved', 'time_hours': 20},
    {'from': 'UIO', 'to': 'LIM', 'mode': 'road_paved', 'time_hours': 24},
    {'from': 'LIM', 'to': 'SCL', 'mode': 'road_paved', 'time_hours': 30},
    {'from': 'SCL', 'to': 'GRU', 'mode': 'road_paved', 'time_hours': 35, 'note': 'Pacific Route Direct'},
    {'from': 'SCL', 'to': 'EZE', 'mode': 'road_paved', 'time_hours': 20, 'note': 'Across the Andes'},
    {'from': 'EZE', 'to': 'GRU', 'mode': 'road_paved', 'time_hours': 25},
]


# ============================================================================
# 5. GRAPH STRUCTURE
# ============================================================================

class LogisticsGraph:
    """Represents the logistics network as a directed graph"""
    
    def __init__(self):
        self.graph: Dict[str, List[Dict]] = defaultdict(list)
        self._build_graph()
    
    def _build_graph(self):
        """Build the graph from connections"""
        for conn in CONNECTIONS:
            self.graph[conn['from']].append({
                'to': conn['to'],
                'mode': conn['mode'],
                'time_hours': conn['time_hours'],
                'note': conn.get('note', ''),
                'distance_km': get_distance_km(conn['from'], conn['to'])
            })
    
    def get_neighbors(self, node: str) -> List[Dict]:
        """Get all neighbors of a node"""
        return self.graph.get(node, [])
    
    def find_all_paths(self, start: str, end: str, max_depth: int = 10) -> List[List[Tuple[str, Dict]]]:
        """
        Find all paths from start to end using DFS.
        Returns list of paths, where each path is a list of (node, edge_info) tuples.
        """
        all_paths = []
        
        def dfs(current: str, target: str, path: List[Tuple[str, Dict]], visited: set):
            if len(path) > max_depth:
                return
            
            if current == target:
                all_paths.append(path.copy())
                return
            
            for neighbor_info in self.get_neighbors(current):
                next_node = neighbor_info['to']
                # Allow revisiting nodes to find all paths (but limit depth)
                if len(path) < max_depth:
                    new_path = path + [(next_node, neighbor_info)]
                    dfs(next_node, target, new_path, visited)
        
        dfs(start, end, [(start, {})], set())
        return all_paths


# ============================================================================
# 5.5. PATHFINDER CLASS (Dijkstra's Algorithm)
# ============================================================================

class PathFinder:
    """
    PathFinder class using Dijkstra's algorithm for optimal path finding.
    Implements baseline solvers for fastest and cheapest paths.
    """
    
    def __init__(self, graph: LogisticsGraph):
        """
        Initialize PathFinder with a LogisticsGraph.
        
        Args:
            graph: LogisticsGraph instance containing the network
        """
        self.graph = graph
    
    def find_fastest_path(self, origin: str, destination: str) -> Tuple[List[str], float, float]:
        """
        Find the fastest path from origin to destination using Dijkstra's algorithm.
        Optimizes strictly for time_hours, ignoring cost and risk.
        
        Args:
            origin: Starting node (e.g., 'BOG')
            destination: Target node (e.g., 'GRU')
        
        Returns:
            Tuple of (path_nodes, total_time_hours, total_cost_usd)
            Returns (None, float('inf'), float('inf')) if no path exists
        """
        # Dijkstra's algorithm: (distance, current_node, path)
        pq = [(0, origin, [origin])]  # Priority queue: (time, node, path)
        visited = set()
        best_times = {origin: 0}
        predecessors = {}  # Track path reconstruction
        
        while pq:
            current_time, current_node, current_path = heapq.heappop(pq)
            
            # Skip if we've already found a better path to this node
            if current_node in visited:
                continue
            
            visited.add(current_node)
            
            # Found destination
            if current_node == destination:
                # Reconstruct full path with edge details
                path_nodes = current_path
                total_time = current_time
                total_cost = self._calculate_path_cost(path_nodes)
                return path_nodes, total_time, total_cost
            
            # Explore neighbors
            for edge in self.graph.get_neighbors(current_node):
                neighbor = edge['to']
                edge_time = edge['time_hours']
                new_time = current_time + edge_time
                
                # Only consider if we found a better path to this neighbor
                if neighbor not in visited and (neighbor not in best_times or new_time < best_times[neighbor]):
                    best_times[neighbor] = new_time
                    new_path = current_path + [neighbor]
                    heapq.heappush(pq, (new_time, neighbor, new_path))
        
        # No path found
        return None, float('inf'), float('inf')
    
    def find_cheapest_path(self, origin: str, destination: str) -> Tuple[List[str], float, float]:
        """
        Find the cheapest path from origin to destination using Dijkstra's algorithm.
        Optimizes strictly for cost_usd, ignoring time and risk.
        
        Args:
            origin: Starting node (e.g., 'BOG')
            destination: Target node (e.g., 'GRU')
        
        Returns:
            Tuple of (path_nodes, total_time_hours, total_cost_usd)
            Returns (None, float('inf'), float('inf')) if no path exists
        """
        # Dijkstra's algorithm: (cost, current_node, path)
        pq = [(0, origin, [origin])]  # Priority queue: (cost, node, path)
        visited = set()
        best_costs = {origin: 0}
        
        while pq:
            current_cost, current_node, current_path = heapq.heappop(pq)
            
            # Skip if we've already found a better path to this node
            if current_node in visited:
                continue
            
            visited.add(current_node)
            
            # Found destination
            if current_node == destination:
                # Reconstruct full path with edge details
                path_nodes = current_path
                total_cost = current_cost
                total_time = self._calculate_path_time(path_nodes)
                return path_nodes, total_time, total_cost
            
            # Explore neighbors
            for edge in self.graph.get_neighbors(current_node):
                neighbor = edge['to']
                edge_cost = self._calculate_edge_cost(edge)
                new_cost = current_cost + edge_cost
                
                # Only consider if we found a better path to this neighbor
                if neighbor not in visited and (neighbor not in best_costs or new_cost < best_costs[neighbor]):
                    best_costs[neighbor] = new_cost
                    new_path = current_path + [neighbor]
                    heapq.heappush(pq, (new_cost, neighbor, new_path))
        
        # No path found
        return None, float('inf'), float('inf')
    
    def _calculate_edge_cost(self, edge: Dict) -> float:
        """Calculate cost for a single edge"""
        distance = edge.get('distance_km', 0)
        mode = edge['mode']
        return distance * TRANSPORT_MODES[mode]['cost_per_km']
    
    def _calculate_path_cost(self, path_nodes: List[str]) -> float:
        """Calculate total cost for a path"""
        total_cost = 0.0
        for i in range(len(path_nodes) - 1):
            from_node = path_nodes[i]
            to_node = path_nodes[i + 1]
            for edge in self.graph.get_neighbors(from_node):
                if edge['to'] == to_node:
                    total_cost += self._calculate_edge_cost(edge)
                    break
        return total_cost
    
    def _calculate_path_time(self, path_nodes: List[str]) -> float:
        """Calculate total time for a path"""
        total_time = 0.0
        for i in range(len(path_nodes) - 1):
            from_node = path_nodes[i]
            to_node = path_nodes[i + 1]
            for edge in self.graph.get_neighbors(from_node):
                if edge['to'] == to_node:
                    total_time += edge['time_hours']
                    break
        return total_time


# ============================================================================
# 5.6. CHAOS ENGINE (Adversarial Layer)
# ============================================================================

class ChaosEngine:
    """
    ChaosEngine acts as middleware between Graph and Solver.
    Injects real-world disruptions and failures into logistics routes.
    """
    
    def __init__(self, world_state: WorldState):
        """
        Initialize ChaosEngine with world state.
        
        Args:
            world_state: WorldState instance containing chaos parameters
        """
        self.world_state = world_state
    
    def calculate_friction(self, edge: Dict, destination_node: str) -> Tuple[float, bool]:
        """
        Calculate actual time and critical failure status for an edge.
        Implements adversarial logic trees for various disruption scenarios.
        
        Args:
            edge: Edge dictionary with 'mode', 'time_hours', 'distance_km', etc.
            destination_node: The destination node name (for customs checks)
        
        Returns:
            Tuple of (actual_time_hours, is_critical_failure)
        """
        base_time = edge['time_hours']
        mode = edge['mode']
        actual_time = base_time
        is_critical_failure = False
        
        # A. The "Amazon Trap" (Weather Injection)
        if mode == 'road_dirt' and self.world_state.season == 'rainy':
            actual_time = base_time * 10  # Effective infinite delay (mud pit)
        
        # B. The "River Lottery" (Drought/Pirates)
        if mode == 'river':
            # Effect 1: Drought (Low water in dry season)
            if self.world_state.season == 'dry':
                actual_time = base_time * 1.5  # 50% speed reduction = 1.5x time
            
            # Effect 2: Pirates (5% chance of cargo loss)
            pirate_roll = random.random()
            if pirate_roll < 0.05:  # 5% chance
                is_critical_failure = True  # Cargo lost to pirates
        
        # C. The "Customs Wall" (Bureaucracy Injection)
        if destination_node in ['Leticia', 'Tabatinga']:
            customs_roll = random.random()
            # Delay based on strictness
            if customs_roll < self.world_state.customs_strictness:
                actual_time += 48  # 48 hours delay (held for inspection)
            
            # Critical: 1% chance of seizure
            seizure_roll = random.random()
            if seizure_roll < 0.01:  # 1% chance
                is_critical_failure = True  # Cargo seized
        
        # D. The "Hub Meltdown" (Congestion Injection)
        # Check if connecting to Lima or São Paulo via Air
        if mode == 'air' and destination_node in ['LIM', 'GRU']:
            if self.world_state.hub_congestion > 0.8:
                actual_time += 12  # 12 hours delay (missed connection)
        
        # E. The "Political Coup" (Andes Route Breaker)
        # Breaks road routes through the Andes (affects routes to/from SCL, EZE via road)
        if self.world_state.political_unrest >= 1.0:
            if mode in ['road_paved', 'road_dirt']:
                # Check if this is an Andes route (connections involving SCL or EZE)
                if destination_node in ['SCL', 'EZE'] or edge.get('note', '').find('Andes') != -1:
                    actual_time = base_time * 100  # Route effectively broken
                    # Could also set is_critical_failure = True if desired
        
        return actual_time, is_critical_failure
    
    def simulate_path_with_chaos(self, path_nodes: List[str], graph: LogisticsGraph, 
                                  num_simulations: int = 100, preferred_mode: str = None) -> List[Tuple[float, bool]]:
        """
        Run Monte Carlo simulation of a path through the ChaosEngine.
        
        Args:
            path_nodes: List of node names in the path
            graph: LogisticsGraph instance
            num_simulations: Number of Monte Carlo iterations
            preferred_mode: Preferred transport mode ('air', 'road_paved', etc.) to disambiguate multiple edges
        
        Returns:
            List of (total_time, had_critical_failure) tuples
        """
        results = []
        
        for _ in range(num_simulations):
            total_time = 0.0
            had_failure = False
            
            for i in range(len(path_nodes) - 1):
                from_node = path_nodes[i]
                to_node = path_nodes[i + 1]
                
                # Find the edge, preferring the specified mode if given
                edge = None
                candidates = [e for e in graph.get_neighbors(from_node) if e['to'] == to_node]
                
                if preferred_mode:
                    # Try to find edge with preferred mode first
                    for e in candidates:
                        if e['mode'] == preferred_mode:
                            edge = e
                            break
                
                # If no preferred mode match, take first available
                if not edge and candidates:
                    edge = candidates[0]
                
                if edge:
                    actual_time, is_critical = self.calculate_friction(edge, to_node)
                    total_time += actual_time
                    if is_critical:
                        had_failure = True
                        break  # Path fails, stop simulation
            
            results.append((total_time, had_failure))
        
        return results


# ============================================================================
# 6. PATH ANALYSIS AND OUTPUT
# ============================================================================

def format_path(path: List[Tuple[str, Dict]], detailed: bool = False) -> str:
    """Format a path for display"""
    if not path:
        return ""
    
    segments = []
    total_time = 0
    total_cost = 0
    route_nodes = [path[0][0]]  # Start with origin
    
    for i in range(len(path) - 1):
        node, edge_info = path[i]
        next_node, next_edge_info = path[i + 1]
        
        mode = next_edge_info['mode']
        time = next_edge_info['time_hours']
        distance = next_edge_info.get('distance_km', 0)
        note = next_edge_info.get('note', '')
        
        cost = distance * TRANSPORT_MODES[mode]['cost_per_km']
        total_time += time
        total_cost += cost
        
        route_nodes.append(next_node)
        
        if detailed:
            segment = f"  {node} --[{mode:12s}]--> {next_node:15s} ({time:5.1f}h, ${cost:8.2f})"
            if note:
                segment += f"  [{note}]"
            segments.append(segment)
    
    # Simple route summary
    route_str = " → ".join(route_nodes)
    
    if detailed:
        result = f"Route: {route_str}\n"
        result += "\n".join(segments)
        result += f"\n  {'='*60}"
        result += f"\n  Total Time: {total_time:.1f} hours ({total_time/24:.1f} days)"
        result += f" | Total Cost: ${total_cost:,.2f}"
    else:
        result = f"{route_str}"
        result += f" | {total_time:.1f}h | ${total_cost:,.2f}"
    
    return result


def calculate_path_metrics(path: List[Tuple[str, Dict]]) -> Tuple[float, float]:
    """
    Calculate total time and cost for a path.
    Returns: (total_time_hours, total_cost)
    """
    total_time = 0
    total_cost = 0
    
    for i in range(len(path) - 1):
        node, edge_info = path[i]
        next_node, next_edge_info = path[i + 1]
        
        mode = next_edge_info['mode']
        time = next_edge_info['time_hours']
        distance = next_edge_info.get('distance_km', 0)
        
        cost = distance * TRANSPORT_MODES[mode]['cost_per_km']
        total_time += time
        total_cost += cost
    
    return total_time, total_cost


def find_optimal_paths(all_paths: List[List[Tuple[str, Dict]]], 
                      optimize_for: str = 'speed_cost') -> List[Tuple[List[Tuple[str, Dict]], float, float, float]]:
    """
    Find optimal paths based on criteria.
    
    optimize_for options:
    - 'speed_cost': Fastest speed at lowest cost (primary: speed, secondary: cost)
    - 'cost_speed': Lowest cost with reasonable speed (primary: cost, secondary: speed)
    - 'balanced': Balance between speed and cost
    
    Returns: List of (path, time, cost, score) tuples, sorted by score
    """
    path_metrics = []
    
    for path in all_paths:
        time, cost = calculate_path_metrics(path)
        
        if optimize_for == 'speed_cost':
            # Optimize for speed first, then cost
            # Lower time is better, lower cost is better
            # Score = time (primary) + cost/1000 (secondary, normalized)
            score = time + (cost / 1000.0)
        elif optimize_for == 'cost_speed':
            # Optimize for cost first, then speed
            # Cost is primary (base units), time is secondary (smaller multiplier)
            # This ensures cheaper paths rank higher, with speed as tiebreaker
            score = cost + (time * 10.0)  # Time in hours * 10 to make it a secondary factor
        else:  # balanced
            # Normalize both to 0-1 scale and combine
            # Assuming max time ~150h, max cost ~50000
            normalized_time = time / 150.0
            normalized_cost = cost / 50000.0
            score = (normalized_time + normalized_cost) / 2.0
        
        path_metrics.append((path, time, cost, score))
    
    # Sort by score (lower is better)
    path_metrics.sort(key=lambda x: x[3])
    
    return path_metrics


def export_to_csv(optimal_paths: List[Tuple[List[Tuple[str, Dict]], float, float, float]], 
                  optimize_for: str, filename: str):
    """Export optimization results to CSV"""
    with open(filename, 'w', newline='') as csvfile:
        writer = csv.writer(csvfile)
        
        # Header
        writer.writerow(['Rank', 'Category', 'Route', 'Time_Hours', 'Time_Days', 'Cost_USD', 'Score', 'Optimization_Mode'])
        
        # Data rows
        for rank, (path, time, cost, score) in enumerate(optimal_paths, 1):
            route_nodes = [path[0][0]] + [edge[0] for edge in path[1:]]
            route_str = " → ".join(route_nodes)
            category = categorize_path(path)
            
            writer.writerow([
                rank,
                category,
                route_str,
                f"{time:.1f}",
                f"{time/24:.2f}",
                f"{cost:.2f}",
                f"{score:.2f}",
                optimize_for
            ])


def create_optimization_visualization(speed_optimal: List[Tuple[List[Tuple[str, Dict]], float, float, float]],
                                     cost_optimal: List[Tuple[List[Tuple[str, Dict]], float, float, float]],
                                     filename: str):
    """Create a visualization comparing both optimization strategies"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))
    
    # Color map for categories
    category_colors = {
        'Direct Air': '#FF6B6B',
        'Hub Air': '#4ECDC4',
        'Amazon Mix': '#45B7D1',
        'Pacific Road': '#96CEB4',
        'Atlantic Road': '#FFEAA7',
        'Mixed Route': '#DDA0DD'
    }
    
    # Top 10 paths for each optimization
    top_n = 10
    
    # Speed-first optimization (left plot)
    speed_paths = speed_optimal[:top_n]
    speed_categories = [categorize_path(p[0]) for p in speed_paths]
    speed_times = [p[1] for p in speed_paths]
    speed_costs = [p[2] for p in speed_paths]
    speed_colors = [category_colors.get(cat, '#CCCCCC') for cat in speed_categories]
    
    scatter1 = ax1.scatter(speed_times, speed_costs, c=speed_colors, s=100, alpha=0.7, edgecolors='black', linewidths=1)
    ax1.set_xlabel('Time (hours)', fontsize=12, fontweight='bold')
    ax1.set_ylabel('Cost (USD)', fontsize=12, fontweight='bold')
    ax1.set_title('Speed-First Optimization\n(Fastest at Lowest Cost)', fontsize=14, fontweight='bold')
    ax1.grid(True, alpha=0.3)
    ax1.set_xlim(0, max(speed_times) * 1.1)
    ax1.set_ylim(0, max(speed_costs) * 1.1)
    
    # Annotate top 3
    for i, (time, cost, path) in enumerate(zip(speed_times[:3], speed_costs[:3], speed_paths[:3])):
        route_nodes = [path[0][0][0]] + [edge[0] for edge in path[0][1:]]
        route_short = f"{route_nodes[0]}→{route_nodes[-1]}" if len(route_nodes) > 2 else "→".join(route_nodes)
        ax1.annotate(f'{i+1}. {route_short}', (time, cost), 
                    xytext=(5, 5), textcoords='offset points', fontsize=8, 
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.7))
    
    # Cost-first optimization (right plot)
    cost_paths = cost_optimal[:top_n]
    cost_categories = [categorize_path(p[0]) for p in cost_paths]
    cost_times = [p[1] for p in cost_paths]
    cost_costs = [p[2] for p in cost_paths]
    cost_colors = [category_colors.get(cat, '#CCCCCC') for cat in cost_categories]
    
    scatter2 = ax2.scatter(cost_times, cost_costs, c=cost_colors, s=100, alpha=0.7, edgecolors='black', linewidths=1)
    ax2.set_xlabel('Time (hours)', fontsize=12, fontweight='bold')
    ax2.set_ylabel('Cost (USD)', fontsize=12, fontweight='bold')
    ax2.set_title('Cost-First Optimization\n(Lowest Cost, Then Fastest)', fontsize=14, fontweight='bold')
    ax2.grid(True, alpha=0.3)
    ax2.set_xlim(0, max(cost_times) * 1.1)
    ax2.set_ylim(0, max(cost_costs) * 1.1)
    
    # Annotate top 3
    for i, (time, cost, path) in enumerate(zip(cost_times[:3], cost_costs[:3], cost_paths[:3])):
        route_nodes = [path[0][0][0]] + [edge[0] for edge in path[0][1:]]
        route_short = f"{route_nodes[0]}→{route_nodes[-1]}" if len(route_nodes) > 2 else "→".join(route_nodes)
        ax2.annotate(f'{i+1}. {route_short}', (time, cost), 
                    xytext=(5, 5), textcoords='offset points', fontsize=8,
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.7))
    
    # Create legend
    unique_categories = list(set(speed_categories + cost_categories))
    legend_elements = [mpatches.Patch(facecolor=category_colors.get(cat, '#CCCCCC'), 
                                      edgecolor='black', label=cat) 
                      for cat in unique_categories]
    fig.legend(handles=legend_elements, loc='lower center', ncol=len(unique_categories), 
              bbox_to_anchor=(0.5, -0.02), fontsize=10)
    
    plt.tight_layout()
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"✓ Visualization saved to {filename}")


def categorize_path(path: List[Tuple[str, Dict]]) -> str:
    """Categorize a path by its primary characteristics"""
    modes_used = [edge[1]['mode'] for edge in path[1:]]
    nodes_visited = [edge[0] for edge in path]
    
    # Direct air route
    if len(modes_used) == 1 and modes_used[0] == 'air' and path[0][0] == 'BOG' and path[-1][0] == 'GRU':
        return "Direct Air"
    
    # Hub air routes (all air, multiple segments)
    if all(m == 'air' for m in modes_used) and len(modes_used) > 1:
        return "Hub Air"
    
    # Amazon routes (involve river or Amazon cities)
    if 'river' in modes_used or any(city in nodes_visited for city in ['Leticia', 'Tabatinga', 'MAO', 'Porto Velho']):
        return "Amazon Mix"
    
    # Pacific Road (Pan-American via Pacific, direct to GRU without EZE)
    if all(m in ['road_paved', 'road_dirt'] for m in modes_used):
        if 'EZE' not in nodes_visited:
            return "Pacific Road"
        else:
            return "Atlantic Road"
    
    # Atlantic Road (goes through Buenos Aires)
    if 'EZE' in nodes_visited:
        return "Atlantic Road"
    
    # Mixed (combines air and road)
    return "Mixed Route"


def run_baseline_solver(graph: LogisticsGraph, origin: str = 'BOG', destination: str = 'GRU', 
                       verbose: bool = True):
    """
    Run baseline pathfinding solvers using Dijkstra's algorithm.
    Establishes baseline performance for fastest and cheapest paths.
    
    Args:
        graph: LogisticsGraph instance
        origin: Starting node
        destination: Target node
        verbose: If True, print results to console
    
    Returns:
        Tuple of (fastest_path, fastest_time, fastest_cost, cheapest_path, cheapest_time, cheapest_cost)
    """
    if verbose:
        print("=" * 80)
        print("PHASE 1.5: BASELINE SOLVER (Happy Path)")
        print("=" * 80)
        print("Using Dijkstra's algorithm for optimal pathfinding")
        print()
    
    finder = PathFinder(graph)
    
    # Find fastest path
    if verbose:
        print("Finding fastest path (optimizing for time only)...")
    fastest_path, fastest_time, fastest_cost = finder.find_fastest_path(origin, destination)
    
    # Find cheapest path
    if verbose:
        print("Finding cheapest path (optimizing for cost only)...")
    cheapest_path, cheapest_time, cheapest_cost = finder.find_cheapest_path(origin, destination)
    
    if verbose:
        print()
        # Print baseline report
        print("=" * 80)
        print("BASELINE ESTABLISHED:")
        print("=" * 80)
        
        if fastest_path:
            fastest_route = " → ".join(fastest_path)
            print(f"FASTEST: {fastest_route}")
            print(f"         Time: {fastest_time:.1f} hrs ({fastest_time/24:.2f} days) | Cost: ${fastest_cost:,.2f}")
        else:
            print("FASTEST: No path found")
        
        print()
        
        if cheapest_path:
            cheapest_route = " → ".join(cheapest_path)
            print(f"CHEAPEST: {cheapest_route}")
            print(f"          Time: {cheapest_time:.1f} hrs ({cheapest_time/24:.2f} days) | Cost: ${cheapest_cost:,.2f}")
        else:
            print("CHEAPEST: No path found")
        
        print()
        print("=" * 80)
        print("This serves as our 'Control Group' for adversarial testing later.")
        print("=" * 80)
        print()
    
    return fastest_path, fastest_time, fastest_cost, cheapest_path, cheapest_time, cheapest_cost


def run_chaos_simulation(graph: LogisticsGraph, world_state: WorldState, 
                         path_nodes: List[str], num_simulations: int = 100, preferred_mode: str = None) -> Dict:
    """
    Run Monte Carlo simulation of a path through the ChaosEngine.
    
    Args:
        graph: LogisticsGraph instance
        world_state: WorldState with chaos parameters
        path_nodes: List of node names in the path
        num_simulations: Number of Monte Carlo iterations
    
    Returns:
        Dictionary with simulation statistics
    """
    chaos = ChaosEngine(world_state)
    results = chaos.simulate_path_with_chaos(path_nodes, graph, num_simulations, preferred_mode)
    
    times = [r[0] for r in results]
    failures = [r[1] for r in results]
    
    successful_times = [t for t, f in zip(times, failures) if not f]
    failed_times = [t for t, f in zip(times, failures) if f]
    
    stats = {
        'total_simulations': num_simulations,
        'failure_count': sum(failures),
        'failure_rate': sum(failures) / num_simulations,
        'successful_count': num_simulations - sum(failures),
        'all_times': times,
        'successful_times': successful_times,
        'failed_times': failed_times,
        'mean_time': sum(times) / len(times) if times else 0,
        'mean_successful_time': sum(successful_times) / len(successful_times) if successful_times else float('inf'),
        'min_time': min(times) if times else 0,
        'max_time': max(times) if times else 0,
        'median_time': sorted(times)[len(times)//2] if times else 0,
    }
    
    return stats


def main():
    """Main function to initialize graph and find all paths"""
    print("=" * 80)
    print("SOUTH AMERICAN LOGISTICS SIMULATOR")
    print("Bogotá (BOG) → São Paulo (GRU)")
    print("=" * 80)
    print()
    
    # Initialize world state
    world = WorldState(season='dry', customs_strictness=0.5, hub_congestion=0.5)
    print(f"World State: Season={world.season}, Customs={world.customs_strictness}, Hub Congestion={world.hub_congestion}")
    print()
    
    # Build graph
    graph = LogisticsGraph()
    
    # Run baseline solver (Phase 1.5)
    run_baseline_solver(graph, 'BOG', 'GRU')
    
    # Find all paths
    print("Finding all paths from Bogotá (BOG) to São Paulo (GRU)...")
    print()
    
    all_paths = graph.find_all_paths('BOG', 'GRU', max_depth=8)
    
    # Group paths by category
    categorized_paths = {}
    for path in all_paths:
        category = categorize_path(path)
        if category not in categorized_paths:
            categorized_paths[category] = []
        categorized_paths[category].append(path)
    
    # Print results - show key paths first, then all
    print(f"Found {len(all_paths)} distinct paths:")
    print()
    
    # Show one example of each major category first
    print("=" * 80)
    print("KEY ROUTE EXAMPLES (One per category)")
    print("=" * 80)
    print()
    
    key_categories = ['Direct Air', 'Hub Air', 'Amazon Mix', 'Pacific Road', 'Atlantic Road']
    path_num = 1
    
    for category in key_categories:
        if category in categorized_paths:
            # Show the first (usually shortest) path in each category
            path = categorized_paths[category][0]
            print(f"Example {path_num}: {category}")
            print(format_path(path, detailed=True))
            print()
            path_num += 1
    
    # Now show all paths grouped by category
    print("=" * 80)
    print("ALL PATHS (Grouped by Category)")
    print("=" * 80)
    print()
    
    path_num = 1
    for category in sorted(categorized_paths.keys()):
        print(f"\n--- {category} Routes ({len(categorized_paths[category])} paths) ---")
        for path in categorized_paths[category]:
            print(f"  {path_num:2d}. {format_path(path)}")
            path_num += 1
        print()
    
    # Optimization: Find optimal paths for happy path scenario (BOTH STRATEGIES)
    print("=" * 80)
    print("OPTIMIZATION: HAPPY PATH SCENARIO")
    print("=" * 80)
    print()
    
    # Run both optimization strategies
    print("Running Speed-First Optimization (Fastest at Lowest Cost)...")
    speed_optimal = find_optimal_paths(all_paths, optimize_for='speed_cost')
    
    print("Running Cost-First Optimization (Lowest Cost, Then Fastest)...")
    cost_optimal = find_optimal_paths(all_paths, optimize_for='cost_speed')
    print()
    
    # Export to CSV
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Create output directory if it doesn't exist
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    speed_csv = os.path.join(OUTPUT_DIR, f"logistics_speed_optimized_{timestamp}.csv")
    cost_csv = os.path.join(OUTPUT_DIR, f"logistics_cost_optimized_{timestamp}.csv")
    
    export_to_csv(speed_optimal, 'speed_cost', speed_csv)
    export_to_csv(cost_optimal, 'cost_speed', cost_csv)
    print(f"✓ Speed-first results exported to {speed_csv}")
    print(f"✓ Cost-first results exported to {cost_csv}")
    print()
    
    # Create visualization
    viz_filename = os.path.join(OUTPUT_DIR, f"logistics_optimization_comparison_{timestamp}.png")
    create_optimization_visualization(speed_optimal, cost_optimal, viz_filename)
    print()
    
    # Display Speed-First Results
    print("=" * 80)
    print("SPEED-FIRST OPTIMIZATION (Fastest at Lowest Cost)")
    print("=" * 80)
    print()
    print("TOP 5 OPTIMAL PATHS:")
    print()
    
    for i, (path, time, cost, score) in enumerate(speed_optimal[:5], 1):
        route_nodes = [path[0][0]] + [edge[0] for edge in path[1:]]
        route_str = " → ".join(route_nodes)
        category = categorize_path(path)
        
        print(f"{i}. {category}")
        print(f"   Route: {route_str}")
        print(f"   Time: {time:.1f} hours ({time/24:.1f} days) | Cost: ${cost:,.2f} | Score: {score:.2f}")
        print()
    
    # Display Cost-First Results
    print("=" * 80)
    print("COST-FIRST OPTIMIZATION (Lowest Cost, Then Fastest)")
    print("=" * 80)
    print()
    print("TOP 5 OPTIMAL PATHS:")
    print()
    
    for i, (path, time, cost, score) in enumerate(cost_optimal[:5], 1):
        route_nodes = [path[0][0]] + [edge[0] for edge in path[1:]]
        route_str = " → ".join(route_nodes)
        category = categorize_path(path)
        
        print(f"{i}. {category}")
        print(f"   Route: {route_str}")
        print(f"   Time: {time:.1f} hours ({time/24:.1f} days) | Cost: ${cost:,.2f} | Score: {score:.2f}")
        print()
    
    # Find absolute fastest and cheapest (from all paths)
    all_optimal = speed_optimal + cost_optimal
    fastest = min(all_optimal, key=lambda x: x[1])  # Minimum time
    cheapest = min(all_optimal, key=lambda x: x[2])  # Minimum cost
    
    print("=" * 80)
    print("EXTREME OPTIONS:")
    print("=" * 80)
    print()
    
    fastest_nodes = [fastest[0][0][0]] + [edge[0] for edge in fastest[0][1:]]
    fastest_str = " → ".join(fastest_nodes)
    print(f"⚡ FASTEST PATH:")
    print(f"   Route: {fastest_str}")
    print(f"   Time: {fastest[1]:.1f} hours ({fastest[1]/24:.1f} days)")
    print(f"   Cost: ${fastest[2]:,.2f}")
    print(f"   Category: {categorize_path(fastest[0])}")
    print()
    
    cheapest_nodes = [cheapest[0][0][0]] + [edge[0] for edge in cheapest[0][1:]]
    cheapest_str = " → ".join(cheapest_nodes)
    print(f"💰 CHEAPEST PATH:")
    print(f"   Route: {cheapest_str}")
    print(f"   Time: {cheapest[1]:.1f} hours ({cheapest[1]/24:.1f} days)")
    print(f"   Cost: ${cheapest[2]:,.2f}")
    print(f"   Category: {categorize_path(cheapest[0])}")
    print()
    
    # Best options from each strategy
    speed_best = speed_optimal[0]
    cost_best = cost_optimal[0]
    
    speed_best_nodes = [speed_best[0][0][0]] + [edge[0] for edge in speed_best[0][1:]]
    speed_best_str = " → ".join(speed_best_nodes)
    print(f"🎯 SPEED-FIRST BEST:")
    print(f"   Route: {speed_best_str}")
    print(f"   Time: {speed_best[1]:.1f} hours ({speed_best[1]/24:.1f} days)")
    print(f"   Cost: ${speed_best[2]:,.2f}")
    print(f"   Category: {categorize_path(speed_best[0])}")
    print()
    
    cost_best_nodes = [cost_best[0][0][0]] + [edge[0] for edge in cost_best[0][1:]]
    cost_best_str = " → ".join(cost_best_nodes)
    print(f"🎯 COST-FIRST BEST:")
    print(f"   Route: {cost_best_str}")
    print(f"   Time: {cost_best[1]:.1f} hours ({cost_best[1]/24:.1f} days)")
    print(f"   Cost: ${cost_best[2]:,.2f}")
    print(f"   Category: {categorize_path(cost_best[0])}")
    print()
    
    # Summary
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"Total paths found: {len(all_paths)}")
    print(f"Path categories: {', '.join(sorted(categorized_paths.keys()))}")
    print()
    print("Expected categories:")
    print("  ✓ Direct Air - Direct flight from BOG to GRU")
    print("  ✓ Hub Air - Air routes through major hubs (Lima, Santiago, etc.)")
    print("  ✓ Amazon Mix - Routes through the Amazon (river + road)")
    print("  ✓ Pacific Road - Pan-American Highway via Pacific coast")
    print("  ✓ Atlantic Road - Routes via Buenos Aires (Atlantic side)")


if __name__ == "__main__":
    main()

