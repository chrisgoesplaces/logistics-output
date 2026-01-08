import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import os

# Configuration
OUTPUT_DIR = "/Users/clincoln/logistics_output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def create_infographic():
    fig = plt.figure(figsize=(16, 10))
    fig.suptitle("Bogotá to São Paulo: AI Logistics Command Center", fontsize=24, fontweight='bold', y=0.98)
    
    # --------------------------------------------------------------------------
    # PANEL 1: THE LOGISTICS GRAPH (Left)
    # --------------------------------------------------------------------------
    ax1 = fig.add_subplot(1, 2, 1)
    G = nx.DiGraph()
    
    # Define Nodes with approximate coordinates
    nodes = {
        'BOG': (0, 10), 'UIO': (-1, 8), 'LIM': (-1, 5), 'SCL': (-1, 0),
        'EZE': (2, -1), 'Leticia': (2, 8), 'Tabatinga': (3, 8),
        'MAO': (5, 8), 'Porto Velho': (4, 5), 'Cuiabá': (6, 3), 'GRU': (10, 0)
    }
    
    for node, pos in nodes.items():
        G.add_node(node, pos=pos)
        
    # Define Edges (Subset for clarity)
    edges = [
        ('BOG', 'LIM', 'air'), ('LIM', 'SCL', 'air'), ('SCL', 'GRU', 'air'),
        ('BOG', 'GRU', 'air'), ('BOG', 'Leticia', 'air'), ('Leticia', 'Tabatinga', 'river'),
        ('Tabatinga', 'MAO', 'river'), ('MAO', 'Porto Velho', 'road_dirt'),
        ('Porto Velho', 'Cuiabá', 'road_paved'), ('Cuiabá', 'GRU', 'road_paved'),
        ('SCL', 'EZE', 'road_paved'), ('EZE', 'GRU', 'road_paved')
    ]
    
    colors = {'air': 'skyblue', 'river': 'blue', 'road_paved': 'gray', 'road_dirt': 'brown'}
    
    pos = nx.get_node_attributes(G, 'pos')
    
    # Draw Nodes
    nx.draw_networkx_nodes(G, pos, node_size=800, node_color='lightgray', ax=ax1)
    nx.draw_networkx_labels(G, pos, font_size=10, font_weight='bold', ax=ax1)
    
    # Draw Edges by mode
    for mode, color in colors.items():
        mode_edges = [ (u,v) for u,v,m in edges if m == mode ]
        nx.draw_networkx_edges(G, pos, edgelist=mode_edges, edge_color=color, 
                               width=2, arrowsize=20, label=mode, ax=ax1)
    
    ax1.set_title("The Global Network: 38 Possible Paths", fontsize=16)
    ax1.legend(loc='upper right')
    ax1.axis('off')
    
    # --------------------------------------------------------------------------
    # PANEL 2: THE CHAOS ENGINE (Top Right)
    # --------------------------------------------------------------------------
    ax2 = fig.add_subplot(2, 2, 2)
    ax2.set_title("The Chaos Engine: Causal Disruptions", fontsize=16)
    
    # Drawing a simple causal chain
    ax2.text(0.1, 0.8, "⛈️ Rainy Season", fontsize=12, bbox=dict(facecolor='lightblue', alpha=0.5))
    ax2.annotate("", xy=(0.3, 0.65), xytext=(0.2, 0.75), arrowprops=dict(arrowstyle="->"))
    ax2.text(0.3, 0.5, "🛫 Airport Congestion (100%)", fontsize=12, bbox=dict(facecolor='orange', alpha=0.5))
    
    ax2.text(0.6, 0.8, "🚨 Political Coup", fontsize=12, bbox=dict(facecolor='pink', alpha=0.5))
    ax2.annotate("", xy=(0.8, 0.65), xytext=(0.7, 0.75), arrowprops=dict(arrowstyle="->"))
    ax2.text(0.8, 0.5, "🚧 Andes Roads Blocked", fontsize=12, bbox=dict(facecolor='red', alpha=0.5))
    
    ax2.text(0.1, 0.2, "RESULT:", fontsize=14, fontweight='bold')
    ax2.text(0.3, 0.15, "Traditional solvers fail.\nAI detects 'The Perfect Storm'.", fontsize=11)
    ax2.set_xlim(0, 1.2)
    ax2.set_ylim(0, 1)
    ax2.axis('off')
    
    # --------------------------------------------------------------------------
    # PANEL 3: THE BLEED PENALTY FIX (Bottom Right)
    # --------------------------------------------------------------------------
    ax3 = fig.add_subplot(2, 2, 4)
    ax3.set_title("Economic Solution: The Bleed Penalty", fontsize=16)
    
    categories = ['Direct Air', 'Pacific Road']
    # Scenario: 24h deadline, 100% congestion
    # Direct Air (6h) vs Pacific Road (109h)
    shipping_costs = [5000, 1500]
    late_penalties = [0, 100000]
    bleed_penalties = [0, 85000] # (109-24) * 1000
    
    x = np.arange(len(categories))
    width = 0.35
    
    ax3.bar(x, shipping_costs, width, label='Shipping Cost', color='gray')
    ax3.bar(x, late_penalties, width, bottom=shipping_costs, label='Base Late Penalty ($100k)', color='orange')
    ax3.bar(x, bleed_penalties, width, bottom=np.array(shipping_costs)+np.array(late_penalties), 
            label='Bleed Penalty ($1k/hr)', color='red')
    
    ax3.set_ylabel('Total Cost (USD)')
    ax3.set_xticks(x)
    ax3.set_xticklabels(categories)
    ax3.legend()
    
    ax3.text(0.5, -0.25, "The AI now respects business continuity,\nminimizing 'How Late' instead of just 'If Late'.", 
             ha='center', va='top', transform=ax3.transAxes, fontsize=12, style='italic')

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    
    save_path = os.path.join(OUTPUT_DIR, "logistics_ai_concept.png")
    plt.savefig(save_path, dpi=150)
    print(f"✓ Infographic saved to {save_path}")

if __name__ == "__main__":
    create_infographic()

