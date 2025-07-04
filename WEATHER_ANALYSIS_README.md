# 🌪️ Katabatic Wind Analysis - Quick Reference

## 📊 Dashboard Access

### View Your Weather Analysis
```bash
streamlit run app.py
```
Then open: http://localhost:8501

### Current Analysis Summary
```bash
python3 weather_analysis_summary.py
```

## 🎯 Key Information at a Glance

### Current Katabatic Score: **7/10** (Strong Potential!)
- **Wind Direction**: 230° (Westerly - ✅ True katabatic signature!)
- **Temperature Inversion**: -4.4°C (Evergreen cooler - ✅ Strong)
- **Sky Conditions**: 16% clouds (✅ Clear)
- **Status**: Strong katabatic potential detected

### Your "Good Wind Days" Analysis
- **June 29**: Score 3.3/10 - Synoptic weather pattern (Southerly winds)
- **July 2**: Score 3.3/10 - Synoptic weather pattern (Southerly winds)
- **Conclusion**: Your good winds were regional weather, NOT katabatic flows

## 🔍 What to Look For

### True Katabatic Conditions ✅
- **Wind Direction**: 225-315° (Westerly from mountains)
- **Score**: 7-10/10
- **Temperature**: Evergreen 2°C+ cooler than Morrison
- **Timing**: Strongest 2-6 AM
- **Sky**: Clear (< 20% clouds)

### Your Type of Good Winds (Synoptic) 🌬️
- **Wind Direction**: Variable, often southerly (164-174°)
- **Pattern**: Regional weather systems, frontal activity
- **Duration**: Can last multiple days
- **Enhancement**: Terrain channeling through Morrison canyons

## 📈 Documentation

### Full Analysis Report
- `docs/katabatic-analysis-documentation.md` - Complete findings
- `docs/weather-api-analysis.md` - API research and setup

### Technical Files
- `weather_analysis_summary.py` - Dashboard integration
- `katabatic_scoring_analysis.py` - Detailed hourly analysis
- `weather_collector.py` - Weather data collection

## 🎯 Quick Commands

### Check Current Conditions
```bash
python3 weather_analysis_summary.py | grep -A 5 "katabatic_analysis"
```

### Run Latest Analysis
```bash
python3 katabatic_scoring_analysis.py
```

### Collect More Data
```bash
python3 collect_katabatic_data.py
```

## 🔮 What This Means for You

### For True Katabatic Days (Score 7+)
- Expect westerly downslope winds from the mountains
- Strongest in early morning hours (2-6 AM)
- Clear, cold, stable conditions

### For Your "Good Wind Days" (Regional Patterns)
- Look for weather fronts and pressure systems
- Can occur any time of day
- Often enhanced by local terrain channeling
- Your Morrison location is excellent for catching these!

## 🚀 Next Steps

1. **Monitor Dashboard**: Check daily katabatic scores
2. **Compare Patterns**: Note difference between katabatic vs. synoptic good wind days
3. **Collect More Data**: Expand to 30+ days for better pattern recognition
4. **Validate Predictions**: Compare analysis with your actual wind measurements

---
*Real-time analysis available at: http://localhost:8501*
*Last updated: July 4, 2025*
