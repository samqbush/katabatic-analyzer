# Katabatic Wind Analysis Documentation

## Overview
Analysis of weather patterns for Morrison, CO area to identify conditions that create good wind days for outdoor activities. Located between Morrison (5,675 ft) and Evergreen (7,220 ft) with 1,545 ft elevation difference.

## Key Findings from June 29 & July 2, 2025 Analysis

### Weather API Integration
- **Service**: Visual Crossing Weather API
- **Status**: ✅ Successfully integrated and tested
- **Usage**: 217 API calls for 11 days of data (Morrison + Evergreen)
- **Data Quality**: Hourly weather records with comprehensive parameters

### Wind Pattern Analysis Results

#### June 29, 2025 - "Good Wind Day"
- **Katabatic Score**: 3.3/10 (⚠️ MODERATE)
- **Wind Direction**: 174° (Southerly) - NOT katabatic signature
- **Temperature Range**: 16.7-27.5°C
- **Conditions**: Partly cloudy (38% cloud cover), dry air (33% humidity)
- **Cooling**: 7°C nighttime temperature drop
- **Verdict**: ❌ NOT true katabatic flow

#### July 2, 2025 - "Good Wind Day"  
- **Katabatic Score**: 3.3/10 (⚠️ MODERATE)
- **Wind Direction**: 164° (Southerly) - NOT katabatic signature
- **Temperature Range**: 15.5-33.3°C  
- **Conditions**: Clear skies (18% cloud cover), dry air (30% humidity)
- **Cooling**: 10°C nighttime temperature drop
- **Verdict**: ❌ NOT true katabatic flow

### Key Discovery: Good Winds Were NOT Katabatic
Both analyzed "good wind days" showed **synoptic weather patterns** rather than true katabatic (downslope) winds:
- Wind directions were southerly (164-174°) instead of westerly (225-315°)
- Pressure gradients were reversed (Evergreen higher than Morrison)
- Temperature inversions were weak or absent

## Katabatic Wind Scoring System

### Scoring Criteria (0-10 scale)
1. **Temperature Inversion** (0-3 pts): Evergreen cooler than Morrison
   - Strong inversion (< -2.0°C): 3 pts
   - Moderate inversion (-0.5 to -2.0°C): 2 pts  
   - Weak inversion (< -0.5°C): 1 pt

2. **Pressure Gradient** (0-2 pts): Morrison higher pressure than Evergreen
   - Strong gradient (> 1.0 mb): 2 pts
   - Moderate gradient (0.3-1.0 mb): 1 pt

3. **Clear Skies** (0-2 pts): Low cloud cover for radiative cooling
   - Very clear (< 15%): 2 pts
   - Mostly clear (15-30%): 1 pt

4. **Timing** (0-2 pts): Nighttime hours when katabatic is strongest
   - Night hours (9PM-5AM): 2 pts
   - Transition hours (6-8AM, 6-8PM): 1 pt

5. **Wind Activity** (0-1 pt): Active winds during scoring period
   - Wind speed > 8 km/h: 1 pt

### Score Interpretation
- **7-10**: Strong katabatic conditions
- **5-6**: Moderate katabatic conditions  
- **3-4**: Weak katabatic potential
- **0-2**: Poor katabatic conditions

## True Katabatic Wind Signatures
Based on ASCOT research (Colorado Front Range study):

### Required Conditions
1. **Clear sky radiative cooling**: < 20% cloud cover
2. **Temperature inversion**: Higher elevations 2°C+ cooler  
3. **Pressure gradient**: Higher pressure at elevated locations
4. **Wind direction**: Westerly flow (downslope from mountains)
5. **Timing**: Strongest 2-6 AM
6. **Atmospheric stability**: Low humidity, clear air

### Typical Pattern
- Evening: Westerly transition winds
- Night: Strong westerly/northwesterly downslope flow
- Morning: Gradual weakening, direction shift

## Alternative Wind Sources for Morrison Area

### Synoptic Weather Patterns ✅ (Your Good Wind Days)
- **Characteristics**: Regional weather systems, frontal activity
- **Wind Direction**: Variable, often southerly  
- **Speed**: Consistent 10-20 km/h
- **Duration**: Can last multiple days
- **Prediction**: Weather forecasts, pressure systems

### Topographic Channeling ✅
- **Characteristics**: Terrain-enhanced regional winds
- **Location Effect**: Morrison's foothill position funnels winds
- **Enhancement**: 20-50% speed increase through canyons
- **Direction**: Modified by local topography

### Thermal Gradient Flows
- **Characteristics**: Temperature-driven but not classic katabatic
- **Timing**: Afternoon/evening transitions
- **Strength**: Moderate, variable

## Data Collection Status

### Current Database
- **Locations**: Morrison, CO & Evergreen, CO
- **Date Range**: June 25 - July 5, 2025 (11 days)
- **Records**: 528 total (264 per location)
- **Resolution**: Hourly data
- **Parameters**: Temperature, humidity, pressure, wind speed/direction, cloud cover, solar radiation

### API Limits & Usage
- **Daily Limit**: 1,000 API calls
- **Current Usage**: ~20 calls per day for both locations
- **Efficiency**: Can collect ~50 days of data per day
- **Annual Capacity**: 365,000 calls (enough for 15+ years of data)

## Recommendations for Analysis Improvement

### 1. Expand Data Collection (Priority 1)
- **Winter Data**: Collect Oct-Feb data (stronger katabatic conditions)
- **Duration**: 90-day rolling analysis window
- **Seasonal**: Compare summer vs. winter patterns

### 2. Dual Wind Type Classification (Priority 2)  
- **Katabatic Model**: Westerly night winds, inversions, clear skies
- **Synoptic Model**: Regional patterns, your "good wind days"
- **Hybrid Model**: Combined effects

### 3. Enhanced Validation (Priority 3)
- **Confidence Scoring**: Prediction reliability metrics
- **Accuracy Tracking**: Compare predictions vs. actual wind measurements
- **Pattern Learning**: Refine scoring weights based on results

### 4. Dashboard Integration (Priority 4)
- **Real-time Scoring**: Current conditions analysis
- **Forecasting**: 3-day wind potential predictions
- **Historical Trends**: Pattern visualization
- **Alert System**: Notification for favorable conditions

## Technical Implementation

### Files Created
- `weather_collector.py`: Weather API integration
- `katabatic_scoring_analysis.py`: Hourly pattern analysis
- `enhanced_katabatic_analysis.py`: Advanced scoring system
- `analyze_katabatic_patterns.py`: Daily summary analysis

### Database Schema
```sql
CREATE TABLE weather_data (
    id INTEGER PRIMARY KEY,
    location_key TEXT,
    location_name TEXT,
    datetime TEXT,
    temp_c REAL,
    humidity REAL,
    pressure_mb REAL,
    windspeed_kph REAL,
    winddir REAL,
    cloudcover REAL,
    solarradiation REAL,
    -- ... additional fields
);
```

### Integration Points
- **Configuration**: `.env` file with API keys
- **Database**: SQLite storage in `./data/wind_data.db`
- **Logging**: Structured logging for debugging
- **Error Handling**: Graceful API failure handling

## Next Steps

### Immediate (Next 7 days)
1. Collect additional historical data (expand to 30+ days)
2. Identify true katabatic events in dataset
3. Create dashboard display of current analysis

### Short-term (Next 30 days)  
1. Implement dual wind type classification
2. Add real-time analysis to web dashboard
3. Validate against actual wind measurements

### Long-term (Next 90 days)
1. Seasonal pattern analysis
2. Predictive modeling implementation  
3. Alert system for favorable conditions
4. Historical climatology comparison

## References
- **ASCOT Study**: Atmospheric Studies in Complex Terrain (1993)
- **Research Paper**: "Interaction of Katabatic Flow and Mountain Waves"
- **API Documentation**: Visual Crossing Weather API
- **Location Data**: Morrison, CO (39.6544°N, 105.1989°W, 5,675 ft)
- **Location Data**: Evergreen, CO (39.6381°N, 105.3281°W, 7,220 ft)

---
*Last Updated: July 4, 2025*
*Analysis Period: June 25 - July 5, 2025*
*Next Update: After collecting additional winter data*
