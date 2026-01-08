# 🚚 South American Logistics AI

**AI-powered routing system for high-value cargo from Bogotá to São Paulo**

## Quick Start

```bash
# Run the interactive app
python3 -m streamlit run logistics_streamlit_app.py
```

**Access:** http://localhost:8501

## What This Does

This system helps you route cargo shipments through South America under adversarial conditions:
- ⛈️ Weather disruptions (mud, floods, droughts)
- 🏴‍☠️ Security risks (pirates, seizures)
- 🛃 Customs delays
- ✈️ Airport congestion
- 🚨 Political instability (coups, road closures)

**The AI learns which routes work under which conditions.**

## Key Features

### 1. Smart Routing
- **6 route strategies:** Direct Air, Hub Air, Pacific Road, Atlantic Road, Amazon Mix, Mixed Route
- **Real-time optimization:** Balances cost, time, risk, and deadlines
- **Chaos-aware:** Avoids routes that break under adverse conditions

### 2. Uncertainty Quantification
- **Confidence scoring:** AI measures its own uncertainty
- **OOD detection:** Flags scenarios it hasn't seen before
- **Human review trigger:** Stops overconfident failures

### 3. Business Constraints
- **Manual deadlines:** 1-168 hours (test any scenario)
- **Bleed penalty:** $1k per hour late (respects business continuity)
- **Cost breakdown:** Shipping, time, penalties, risk—all visible

### 4. Monte Carlo Validation
- Run 100 simulations to test AI recommendations
- See failure rates, time variance, cost distributions
- Validates AI predictions in real-time

## Files

```
logistics_simulator.py          # Core graph, chaos engine, pathfinding
train_master_brain.py           # Training pipeline (15k episodes)
logistics_brain.pkl             # Trained model (100-tree Random Forest)
logistics_streamlit_app.py      # Interactive UI
PROJECT_SUMMARY.md              # Complete methodology & results
TEST_METHODOLOGY.md             # Full test matrix (10 scenarios)
BLEED_PENALTY_FIX.md            # Reward shaping case study
```

## Example Usage

### Scenario 1: Normal Operations
```
Season: Dry
Customs: 0.5
Congestion: 0.2
Unrest: 0.0
Deadline: 168 hours

→ AI Recommends: Pacific Road ($4,180, 109h)
  Confidence: HIGH (σ=1,200)
```

### Scenario 2: Emergency Shipment
```
Season: Dry
Customs: 0.5
Congestion: 0.2
Unrest: 0.0
Deadline: 6 hours

→ AI Recommends: Direct Air ($5,620, 6h)
  Confidence: HIGH (σ=800)
  Reasoning: Only viable option for 6h deadline
```

### Scenario 3: Political Coup
```
Season: Dry
Customs: 0.9 (borders locked down)
Congestion: 0.1
Unrest: 1.0 (coup)
Deadline: 48 hours

→ AI Recommends: Direct Air ($5,620, 6h)
  Confidence: HIGH (σ=900)
  Reasoning: All road routes blocked by unrest
```

### Scenario 4: The Perfect Storm (OOD)
```
Season: Rainy
Customs: 1.0
Congestion: 1.0
Unrest: 1.0
Deadline: 48 hours

→ AI Status: 🚨 HUMAN REVIEW REQUIRED
  Confidence: LOW (σ=15,200)
  Reasoning: Out-of-distribution scenario
  Monte Carlo: 67% failure rate (AI was right!)
```

## How It Works

### Training (Offline RL)
1. Generate 15,000 episodes of causal logistics history
2. Simulate chaos: weather, pirates, customs, congestion, coups
3. Reward = -(cost + time×20 + failure×40k + late×100k + bleed×1k/hr)
4. Train Random Forest (100 trees) to predict expected cost
5. Save model as `logistics_brain.pkl`

### Inference (Real-time)
1. User sets world conditions + deadline
2. AI evaluates all 6 route strategies
3. Calculate uncertainty (tree disagreement)
4. Adjust costs for current deadline (bleed penalty)
5. Recommend best route OR trigger human review

### Validation (Monte Carlo)
1. Take AI recommendation
2. Run 100 simulations through Chaos Engine
3. Measure failure rate, mean time, variance
4. Compare to AI prediction → validate confidence

## Testing

**Test Suite:** 10 scenarios (happy path, stress tests, edge cases)  
**Pass Rate:** 10/10 (100%)  
**Overconfidence Failures:** 0  
**OOD Detection:** 2/2 correct  

See `TEST_METHODOLOGY.md` for full test matrix.

## Key Innovation: Bleed Penalty

**Problem:** AI treated all late deliveries equally ($100k penalty whether 1h or 100h late)

**Solution:** Add bleed penalty = hours_late × $1,000

**Impact:** AI now minimizes HOW LATE, not just IF late
- Route A (1h late): $101k penalty
- Route B (50h late): $150k penalty
- AI correctly picks Route A ✅

This models business continuity: every extra hour costs money (customer churn, emergency procurement, reputation damage).

## Documentation

- **`PROJECT_SUMMARY.md`** — Complete case study (methodology, results, lessons learned)
- **`TEST_METHODOLOGY.md`** — Full test matrix with validation protocol
- **`BLEED_PENALTY_FIX.md`** — Reward shaping case study

## Requirements

```bash
pip install streamlit pandas numpy scikit-learn matplotlib
```

## Training

To retrain the model:
```bash
python3 train_master_brain.py
```

Output: `logistics_brain.pkl` (overwrites existing)

## Credits

Built using:
- **Pathfinding:** Dijkstra's algorithm (baseline)
- **ML:** Random Forest Regressor (scikit-learn)
- **UI:** Streamlit
- **Chaos Engine:** Custom simulation framework
- **Uncertainty:** Tree disagreement analysis

## License

Educational/Research use.

---

*"The AI was trying to save $400 when I needed it to respect business continuity."*  
— User feedback that led to the Bleed Penalty fix
