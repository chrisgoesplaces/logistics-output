# Causal-Aware Logistics Brain Training Summary

**Date:** January 4, 2025  
**Model File:** `logistics_brain.pkl` (31 MB)  
**Training Log:** `train_causal_brain_output.log`

## Training Results

### Dataset
- **Total Episodes:** 10,000
- **Path Categories Found:** 6 unique categories
  - Atlantic Road
  - Mixed Route
  - Direct Air
  - Hub Air
  - Amazon Mix
  - Pacific Road
- **Total Possible Paths:** 38 routes explored

### Model Architecture
- **Algorithm:** Random Forest Regressor
- **Estimators:** 100 trees
- **Input Features:** 5 features
  1. `season_code` (0=dry, 1=rainy)
  2. `customs` (0.0-1.0)
  3. `congestion` (0.0-1.0)
  4. `unrest` (0.0-1.0)
  5. `path_code` (categorical path type)

### Causal Logic Implemented
1. **Rain → Congestion Correlation**
   - When season = 'rainy', congestion forced to 0.5-1.0
   - Simulates flight delays during bad weather

2. **Coup → Customs Correlation**
   - 5% chance of political unrest = 1.0 (coup)
   - When coup occurs, customs strictness forced to 0.9-1.0
   - Simulates strict border checks during political instability

### Performance Metrics
- **Failure Rate:** 0.59% (59 failures out of 10,000 episodes)
- **Mean Actual Time:** 59.6 hours
- **Target Function:** `-(actual_time + failure * 2000)`
  - Heavily penalizes failures (2000 hour penalty)

## Model Artifact Structure

The `logistics_brain.pkl` file contains:
```python
{
    'model': RandomForestRegressor,
    'path_map': {category_name: code},
    'reverse_path_map': {code: category_name},
    'feature_names': ['season_code', 'customs', 'congestion', 'unrest', 'path_code']
}
```

## Usage

### Load the Model
```python
import pickle

with open('logistics_brain.pkl', 'rb') as f:
    artifact = pickle.load(f)

model = artifact['model']
path_map = artifact['path_map']
reverse_path_map = artifact['reverse_path_map']
```

### Make Predictions
```python
# Example: Predict for rainy season, high customs, high congestion, no unrest, Direct Air
features = [[
    1,      # season_code (1=rainy)
    0.9,    # customs
    0.8,    # congestion
    0.0,    # unrest
    2       # path_code (Direct Air = 2, check path_map)
]]

prediction = model.predict(features)
# Negative value = better (less pain)
# Higher (less negative) = worse route choice
```

## Files Generated

1. **logistics_brain.pkl** - Trained model (31 MB)
2. **train_causal_brain_output.log** - Training output log
3. **synthetic_logistics_history.csv** - Raw training data (if generated separately)

## Next Steps

- Use the model to predict optimal routes under different conditions
- Test the model on new scenarios
- Compare predictions with actual chaos engine results
- Fine-tune hyperparameters if needed

