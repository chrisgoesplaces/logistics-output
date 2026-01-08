from graphviz import Digraph
import os

def create_architecture_diagram():
    # Use absolute path for output to ensure it goes to the logistics_output folder
    output_dir = "/Users/clincoln/logistics_output"
    os.makedirs(output_dir, exist_ok=True)
    output_base = os.path.join(output_dir, 'logistics_safety_stack')

    dot = Digraph(comment='Logistics AI Architecture', format='png')
    dot.attr(rankdir='LR', splines='ortho')
    
    # Node Styles
    dot.attr('node', shape='box', style='filled', fillcolor='white', fontname='Helvetica')
    
    # 1. World Generation
    with dot.subgraph(name='cluster_0') as c:
        c.attr(style='dashed', label='Step 1: Causal World Model', color='grey')
        c.node('Chaos', 'Chaos Engine\n(Rain → Congestion)', fillcolor='#e3f2fd')
        c.node('Logs', 'Synthetic Logs\n(15k Episodes)', shape='folder', fillcolor='#fff9c4')
        c.edge('Chaos', 'Logs', label='Generate')

    # 2. Training
    with dot.subgraph(name='cluster_1') as c:
        c.attr(style='dashed', label='Step 2: Offline Learning', color='grey')
        c.node('RF', 'Random Forest\n(Conservative Agent)', fillcolor='#c8e6c9')
        c.edge('Logs', 'RF', label='Train (CQL)')

    # 3. Inference Stack
    with dot.subgraph(name='cluster_2') as c:
        c.attr(style='bold', label='Step 3: The Safety Stack (Inference)', color='black')
        
        # Inputs
        c.node('Input', 'Live Context\n(Unrest=1.0)', shape='parallelogram')
        
        # The Checks
        c.node('Uncertainty', 'Uncertainty Check\n(Tree Variance)', fillcolor='#ffccbc')
        c.node('Prediction', 'Value Prediction\n(Cost + Time)', fillcolor='#c8e6c9')
        c.node('MonteCarlo', 'Monte Carlo Audit\n(100 Simulations)', fillcolor='#e1bee7')
        
        # Logic Flow
        c.edge('RF', 'Uncertainty')
        c.edge('RF', 'Prediction')
        c.edge('Input', 'RF')
        
        c.edge('Prediction', 'MonteCarlo', label='Propose Route')

    # 4. Decision
    with dot.subgraph(name='cluster_3') as c:
        c.attr(style='dashed', label='Step 4: Execution', color='grey')
        c.node('Human', 'HUMAN REVIEW\n(OOD Detected)', shape='doubleoctagon', fillcolor='#ffcdd2')
        c.node('Auto', 'AUTO DISPATCH\n(Approved)', shape='doublecircle', fillcolor='#c8e6c9')

    # Routing Logic
    dot.edge('Uncertainty', 'Human', label='High Variance\n(> Threshold)', color='red')
    dot.edge('Uncertainty', 'MonteCarlo', label='Low Variance')
    
    dot.edge('MonteCarlo', 'Human', label='Fails Audit\n(Risk > 20%)', color='red')
    dot.edge('MonteCarlo', 'Auto', label='Passes Audit', color='green')

    # Render - cleanup=True removes the .gv file, only keeping the .png
    # view=False because we are in a terminal/headless environment
    dot.render(output_base, view=False, cleanup=True)
    print(f"Diagram saved to {output_base}.png")

if __name__ == "__main__":
    try:
        create_architecture_diagram()
    except Exception as e:
        print("Could not render using Graphviz.")
        print(f"Error: {e}")

