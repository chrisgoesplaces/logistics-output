"""
Master Logistics Commander - Streamlit App with Uncertainty Quantification
Shows AI confidence by measuring tree disagreement in Random Forest
"""

import streamlit as st
import pandas as pd
import numpy as np
import pickle
from logistics_simulator import (
    LogisticsGraph, PathFinder, ChaosEngine, WorldState,
    run_baseline_solver, run_chaos_simulation
)

# CONFIG
st.set_page_config(page_title="Master Logistics Commander", layout="wide", page_icon="🚚")

# STYLE
st.markdown("""
<style>
    .metric-card {background-color: #f0f2f6; padding: 15px; border-radius: 10px; border-left: 5px solid #4CAF50;}
    .warning-card {background-color: #fff3e0; padding: 15px; border-radius: 10px; border-left: 5px solid #FF9800;}
    .danger-card {background-color: #ffebee; padding: 15px; border-radius: 10px; border-left: 5px solid #FF5252;}
</style>
""", unsafe_allow_html=True)

# LOAD BRAIN
@st.cache_resource
def load_brain():
    try:
        with open('logistics_brain.pkl', 'rb') as f:
            brain = pickle.load(f)
            # Debug: log what we loaded
            if 'feature_names' in brain:
                st.sidebar.caption(f"🧠 Model: {len(brain['feature_names'])} features")
            return brain
    except FileNotFoundError:
        return None

brain = load_brain()

# Add cache clear button in sidebar (at the top)
if st.sidebar.button("🔄 Clear Cache & Reload"):
    st.cache_resource.clear()
    st.rerun()

# STATE
if 'graph' not in st.session_state:
    st.session_state.graph = LogisticsGraph()

# Helper functions for cost/time estimation
def estimate_cost(category):
    if category == "Direct Air":   return 5000.0
    if category == "Hub Air":      return 3500.0
    if category == "Pacific Road": return 1500.0
    if category == "Atlantic Road":return 1200.0
    if category == "Amazon Mix":   return 500.0
    if category == "Mixed Route":  return 3800.0
    return 2000.0

def get_baseline_time(category):
    times = {
        "Direct Air": 6.0,
        "Hub Air": 8.0,
        "Amazon Mix": 134.0,
        "Pacific Road": 109.0,
        "Atlantic Road": 119.0,
        "Mixed Route": 10.5
    }
    return times.get(category, 50.0)

def estimate_expected_time(baseline_time, category, world_state):
    """Estimate expected time considering world conditions"""
    expected = baseline_time
    
    # Amazon routes get delayed in rain AND customs
    if category == "Amazon Mix":
        if world_state.season == 'rainy':
            expected *= 2.0  # Mud delays
        expected += 5.0  # River risk buffer
        expected += world_state.customs_strictness * 48.0  # Customs delay
    
    # Road routes affected by political instability
    if category in ["Pacific Road", "Atlantic Road"]:
        if world_state.political_unrest >= 1.0:
            expected *= 100  # Route broken (coup)
        elif world_state.political_unrest > 0.7:
            expected *= 1.5  # Moderate instability
    
    # Air routes affected by congestion (per hub)
    if world_state.hub_congestion > 0.8:
        if category == "Direct Air":
            expected += 12.0
        elif category == "Hub Air":
            expected += 24.0  # Two hubs
        elif category == "Mixed Route":
            expected += 24.0  # Two hubs
        elif "Air" in category:
            expected += 12.0
    
    return expected

# ============================================================================
# SIDEBAR
# ============================================================================
st.sidebar.title("🎛️ Control Tower")

st.sidebar.subheader("📦 Shipment Constraints")

# Manual deadline slider (the interesting part!)
deadline = st.sidebar.slider(
    "⏱️ Delivery Deadline (hours)", 
    min_value=1.0, 
    max_value=168.0,  # 1 week
    value=48.0,
    step=1.0,
    help="How many hours until the shipment must arrive?"
)

# Display deadline in human-readable format
deadline_days = deadline / 24
if deadline < 24:
    st.sidebar.caption(f"⚡ **{deadline:.0f} hours** (Ultra-urgent)")
elif deadline < 48:
    st.sidebar.caption(f"🚨 **{deadline:.0f} hours** ({deadline_days:.1f} days - Urgent)")
elif deadline < 72:
    st.sidebar.caption(f"⚠️ **{deadline:.0f} hours** ({deadline_days:.1f} days - Priority)")
else:
    st.sidebar.caption(f"📦 **{deadline:.0f} hours** ({deadline_days:.1f} days - Standard)")

# Determine if urgent for model (< 48 hours = urgent)
is_urgent = 1 if deadline < 48.0 else 0

st.sidebar.markdown("---")
st.sidebar.subheader("🌍 Real-Time Conditions")

season_choice = st.sidebar.select_slider("Season", options=["Dry", "Rainy"])
season = season_choice.lower()

# OOD TESTING: Allow users to push sliders to "Impossible" values
unrest = st.sidebar.slider("🏛️ Political Instability", 0.0, 1.0, 0.0)
congestion = st.sidebar.slider("✈️ Airport Congestion", 0.0, 1.0, 0.1)
strictness = st.sidebar.slider("🛂 Customs Strictness", 0.0, 1.0, 0.5)

st.session_state.world_state = WorldState(season=season, customs_strictness=strictness, 
                                          hub_congestion=congestion, political_unrest=unrest)

st.sidebar.markdown("---")
st.sidebar.caption("💡 **Tips:**")
st.sidebar.caption("• Try 6 hours → Only Direct Air works")
st.sidebar.caption("• Try 110 hours → Cost vs Time tradeoff")
st.sidebar.caption("• Unrest=1.0 + Congestion=0.0 = OOD test")

# ============================================================================
# MAIN PANEL
# ============================================================================
st.title("🚚 Logistics AI: Uncertainty-Aware Command")

if not brain:
    st.error("🚨 Brain not found! Run `train_master_brain.py` first.")
    st.stop()

# 1. AI INFERENCE WITH UNCERTAINTY
feature_names = brain['feature_names']
model = brain['model']  # This is the RandomForestRegressor
path_map = brain['path_map']
season_code = 1 if season == 'rainy' else 0

# Check if model has is_urgent feature
has_is_urgent = 'is_urgent' in feature_names
expected_features = len(feature_names)

predictions = []

for strategy, code in path_map.items():
    # Build input vector based on what model expects
    if has_is_urgent:
        # New model: ['season_code', 'customs', 'congestion', 'unrest', 'is_urgent', 'path_code']
        input_values = [season_code, strictness, congestion, unrest, is_urgent, code]
    else:
        # Old model: ['season_code', 'customs', 'congestion', 'unrest', 'path_code']
        input_values = [season_code, strictness, congestion, unrest, code]
    
    # Verify we have the right number
    if len(input_values) != expected_features:
        st.error(f"⚠️ Feature mismatch: {len(input_values)} values vs {expected_features} features")
        st.write(f"Model expects: {feature_names}")
        st.write(f"Providing: {input_values}")
        st.info("Try clearing Streamlit cache (refresh browser with Ctrl+Shift+R)")
        st.stop()
    
    vector = pd.DataFrame([input_values], columns=feature_names)
    
    # --- THE MAGIC: PEEK INSIDE THE FOREST ---
    # Instead of just .predict(), we get predictions from ALL 100 TREES
    tree_predictions = [tree.predict(vector)[0] for tree in model.estimators_]
    
    avg_score = np.mean(tree_predictions)
    uncertainty = np.std(tree_predictions)  # Standard Deviation = DISAGREEMENT
    
    # Get route metrics
    cost = estimate_cost(strategy)
    baseline_time = get_baseline_time(strategy)
    expected_time = estimate_expected_time(baseline_time, strategy, st.session_state.world_state)
    
    # CRITICAL: Recalculate cost with current deadline (not model's fixed 48h/300h)
    time_cost = expected_time * 20.0
    late_penalty = 100000.0 if expected_time > deadline else 0.0
    # BLEED PENALTY: Punish for HOW LATE, not just IF late
    hours_late = max(0, expected_time - deadline)
    bleed_penalty = hours_late * 1000.0  # $1k per hour late
    failure_risk = 500.0
    actual_total_cost = cost + time_cost + late_penalty + bleed_penalty + failure_risk
    
    # Override model score with deadline-aware cost
    adjusted_score = -actual_total_cost
    
    predictions.append({
        'Strategy': strategy,
        'Score': adjusted_score,  # Use adjusted score with deadline penalty
        'Uncertainty': uncertainty,
        'Cost': cost,
        'Time': baseline_time,
        'Expected_Time': expected_time,
        'Hours_Late': hours_late,
        'Late_Penalty': late_penalty,
        'Bleed_Penalty': bleed_penalty
    })

# Sort by Score (higher is better, remember it's negative cost)
pred_df = pd.DataFrame(predictions).sort_values('Score', ascending=False)
best_strategy = pred_df.iloc[0]['Strategy']
best_uncertainty = pred_df.iloc[0]['Uncertainty']
best_score = pred_df.iloc[0]['Score']

# ============================================================================
# 2. THE HUMAN-IN-THE-LOOP TRIGGER
# ============================================================================
# We define an arbitrary threshold for "Confusion"
# If standard deviation is high, the trees are fighting.
CONFUSION_THRESHOLD = 5000

col1, col2 = st.columns([3, 2])

with col1:
    st.subheader("🤖 AI Dispatcher Status")
    
    # LOGIC: Check Uncertainty First
    if best_uncertainty > CONFUSION_THRESHOLD:
        # AI IS CONFUSED -> HUMAN TAKEOVER
        st.markdown(f"""
        <div class="danger-card">
            <h2 style="margin:0; color:#D32F2F;">⚠️ AI UNCERTAIN (σ={best_uncertainty:.0f})</h2>
            <p style="margin:0; font-weight:bold;">🚨 HUMAN REVIEW REQUIRED</p>
            <p>The models disagree significantly on the outcome. This scenario is likely <strong>Out-of-Distribution (OOD)</strong>.</p>
            <p>The AI has not seen similar conditions during training.</p>
        </div>
        """, unsafe_allow_html=True)
        
        st.warning(f"⚠️ Tentative Suggestion (Low Confidence): {best_strategy}")
        
    else:
        # AI IS CONFIDENT -> SHOW RECOMMENDATION
        st.markdown(f"""
        <div class="metric-card">
            <h2 style="margin:0; color:#2E7D32;">✅ Recommendation: {best_strategy}</h2>
            <p style="margin:0;">Confidence: <strong>High</strong> (σ={best_uncertainty:.0f})</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Show metrics
        mcol1, mcol2, mcol3, mcol4, mcol5 = st.columns(5)
        with mcol1:
            st.metric("Expected Time", f"{pred_df.iloc[0]['Expected_Time']:.1f}h")
        with mcol2:
            hours_late = pred_df.iloc[0]['Hours_Late']
            st.metric("Hours Late", f"{hours_late:.1f}h" if hours_late > 0 else "ON TIME",
                     delta=f"+{hours_late:.0f}h" if hours_late > 0 else "✓",
                     delta_color="inverse" if hours_late > 0 else "normal")
        with mcol3:
            st.metric("Shipping Cost", f"${pred_df.iloc[0]['Cost']:,.0f}")
        with mcol4:
            late_pen = pred_df.iloc[0]['Late_Penalty']
            st.metric("Base Penalty", f"${late_pen/1000:.0f}k",
                     delta="Breach" if late_pen > 0 else "None",
                     delta_color="inverse" if late_pen > 0 else "normal")
        with mcol5:
            bleed = pred_df.iloc[0]['Bleed_Penalty']
            st.metric("Bleed Penalty", f"${bleed/1000:.1f}k",
                     delta=f"${bleed:.0f}" if bleed > 0 else "None",
                     delta_color="inverse" if bleed > 0 else "normal")

    st.write("#### Strategy Analysis: Score vs Uncertainty")
    
    # Show chart with scores
    chart_data = pred_df.set_index('Strategy')[['Score']]
    st.bar_chart(chart_data, color="#4CAF50")
    
    with st.expander("📊 See Detailed Uncertainty Metrics"):
        display_df = pred_df[['Strategy', 'Score', 'Uncertainty', 'Cost', 'Expected_Time', 'Hours_Late', 'Late_Penalty', 'Bleed_Penalty']].copy()
        display_df['Total Cost'] = display_df['Score'].apply(lambda x: f"${-x:,.0f}")
        display_df['Score'] = display_df['Score'].apply(lambda x: f"{x:.0f}")
        display_df['Uncertainty'] = display_df['Uncertainty'].apply(lambda x: f"{x:.0f}")
        display_df['Cost'] = display_df['Cost'].apply(lambda x: f"${x:,.0f}")
        display_df['Expected_Time'] = display_df['Expected_Time'].apply(lambda x: f"{x:.1f}h")
        display_df['Hours_Late'] = display_df['Hours_Late'].apply(lambda x: f"{x:.1f}h" if x > 0 else "-")
        display_df['Late_Penalty'] = display_df['Late_Penalty'].apply(lambda x: f"${x/1000:.0f}k")
        display_df['Bleed_Penalty'] = display_df['Bleed_Penalty'].apply(lambda x: f"${x/1000:.1f}k" if x > 0 else "-")
        display_df = display_df[['Strategy', 'Total Cost', 'Cost', 'Expected_Time', 'Hours_Late', 'Late_Penalty', 'Bleed_Penalty', 'Uncertainty']]
        st.dataframe(display_df, use_container_width=True)
        
        st.info("""
        **Uncertainty Interpretation:**
        - σ < 1,000: Trees strongly agree → High confidence
        - σ 1,000-5,000: Moderate disagreement → Some uncertainty
        - σ > 5,000: Trees strongly disagree → OOD scenario, human review needed
        """)

with col2:
    st.subheader("🧪 Reality Check")
    st.write("Does the AI's confidence match reality?")
    
    # Map strategy to path
    strategy_configs = {
        "Direct Air": (['BOG', 'GRU'], 'air'),
        "Hub Air": (['BOG', 'LIM', 'GRU'], 'air'),
        "Amazon Mix": (['BOG', 'Leticia', 'Tabatinga', 'MAO', 'Porto Velho', 'Cuiabá', 'GRU'], None),
        "Pacific Road": (['BOG', 'UIO', 'LIM', 'SCL', 'GRU'], 'road_paved'),
        "Atlantic Road": (['BOG', 'UIO', 'LIM', 'SCL', 'EZE', 'GRU'], 'road_paved'),
        "Mixed Route": (['BOG', 'LIM', 'SCL', 'GRU'], None)
    }
    
    if st.button("Run Monte Carlo (100x)", type="primary"):
        path_nodes, preferred_mode = strategy_configs.get(best_strategy, (['BOG', 'GRU'], 'air'))
        
        with st.spinner('Running 100 simulations...'):
            stats = run_chaos_simulation(
                st.session_state.graph,
                st.session_state.world_state,
                path_nodes,
                num_simulations=100,
                preferred_mode=preferred_mode
            )
            
        fail_rate = stats['failure_rate'] * 100
        avg_time = stats['mean_successful_time'] if stats['mean_successful_time'] != float('inf') else 0
        time_std = stats.get('std_dev_time', 0)
        
        col_a, col_b, col_c = st.columns(3)
        col_a.metric("Real Failure Rate", f"{fail_rate:.1f}%")
        col_b.metric("Avg Time", f"{avg_time:.1f}h")
        col_c.metric("Time Std Dev", f"{time_std:.1f}h")
        
        # Calculate Monte Carlo costs with BLEED PENALTY
        mc_shipping_cost = estimate_cost(best_strategy)
        mc_time_cost = avg_time * 20.0
        mc_late_penalty = 100000.0 if avg_time > deadline else 0.0
        # BLEED PENALTY for Monte Carlo
        mc_hours_late = max(0, avg_time - deadline)
        mc_bleed_penalty = mc_hours_late * 1000.0  # $1k per hour late
        mc_failure_cost = fail_rate / 100.0 * 40000.0  # Expected cost of failures
        mc_risk_buffer = 500.0  # Base buffer
        mc_total_cost = mc_shipping_cost + mc_time_cost + mc_late_penalty + mc_bleed_penalty + mc_failure_cost + mc_risk_buffer
        
        st.markdown("---")
        st.write("#### 📊 Monte Carlo Cost Breakdown")
        mc_cost_data = {
            "Cost Component": ["Shipping Cost", "Time Cost", "Late Base Penalty", "Bleed Penalty", "Expected Failure Cost", "Risk Buffer", "TOTAL"],
            "Amount": [
                mc_shipping_cost,
                mc_time_cost,
                mc_late_penalty,
                mc_bleed_penalty,
                mc_failure_cost,
                mc_risk_buffer,
                mc_total_cost
            ]
        }
        mc_cost_df = pd.DataFrame(mc_cost_data)
        mc_cost_df['Amount'] = mc_cost_df['Amount'].apply(lambda x: f"${x:,.2f}")
        st.dataframe(mc_cost_df, hide_index=True, use_container_width=True)
        
        st.markdown("---")
        st.write("**Validation Results:**")
        
        # Validation Logic
        if best_uncertainty > CONFUSION_THRESHOLD:
            # AI was uncertain
            if fail_rate > 20 or time_std > 50:
                st.success("✅ **SYSTEM VALIDATED:** AI was rightly confused! The real world was chaotic.")
                st.write("The high uncertainty correctly predicted high variance in outcomes.")
            else:
                st.warning("⚠️ **FALSE ALARM:** AI was confused, but the route was actually stable.")
                st.write("The AI may be overly cautious for this scenario.")
        else:
            # AI was confident
            if fail_rate > 20 or time_std > 50:
                st.error("❌ **OVERCONFIDENCE FAILURE:** AI was sure, but reality was chaotic!")
                st.write("This is a dangerous case - the AI didn't detect the uncertainty.")
            else:
                st.success("✅ **SYSTEM VALIDATED:** AI was confident and correct.")
                st.write("Low uncertainty matched low real-world variance.")

# ============================================================================
# DEBUG: THE "EDWIN CHEN" OOD TESTER
# ============================================================================
with st.expander("🕵️ OOD Stress Test (Adversarial Examples)"):
    st.write("### Test Out-of-Distribution Detection")
    st.write("Inject unusual value combinations to see if Uncertainty spikes.")
    
    st.markdown("""
    **Try these adversarial scenarios:**
    
    1. **Peaceful Coup** (Never in training):
       - Political Unrest: 1.0
       - Airport Congestion: 0.0
       - (Coup happens but airports are empty - unlikely!)
    
    2. **Perfect Storm** (Rare combination):
       - Season: Rainy
       - Customs: 1.0
       - Congestion: 1.0
       - Unrest: 1.0
    
    3. **Impossible Scenario**:
       - Season: Dry
       - Customs: 0.0
       - Congestion: 0.0
       - Unrest: 0.0
       - Urgent: Yes
       - (Everything perfect but still urgent - edge case!)
    
    **Expected:** Uncertainty should spike (σ > 5,000) for truly OOD scenarios.
    """)
    
    st.info("💡 **Key Insight:** If uncertainty is low but Monte Carlo shows chaos, the AI is overconfident (dangerous!)")
