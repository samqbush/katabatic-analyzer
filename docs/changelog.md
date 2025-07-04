# Dashboard Updates & Changes

## 🔄 **Recent Updates**

### **Wing Foiling Focus (Latest)**
**Date**: July 4, 2025

**Changes Made**:
- ✅ **Color coding** now based on **average wind** (not max wind)
- ✅ **Wing foiling terminology** throughout dashboard
- ✅ **Gear recommendations** based on wind conditions
- ✅ **Analysis sections** focused on sustained wind patterns

**New Color Scheme**:
- 🟥 **Strong Gear Day** (≥20 mph avg): Use smaller wing/board
- 🟨 **Perfect Foiling** (15-19 mph avg): Ideal conditions  
- ⬜ **Too Light** (<15 mph avg): Below foiling minimum

### **Terminology Updates**
**Date**: July 4, 2025

**Changes Made**:
- ✅ Changed from "Katabatic Wind Analyzer" to "Morrison Wind Analyzer"
- ✅ Updated "Katabatic Events" to "Strong Wind Events"
- ✅ Replaced misleading katabatic wind claims with accurate wind analysis
- ✅ Updated file naming conventions (morrison_wind_data_ prefix)

### **UI Improvements**
**Date**: July 4, 2025

**Changes Made**:
- ✅ **Color legend** added to daily summary table
- ✅ **Better contrast** colors for readability (black text on light backgrounds)
- ✅ **Bold highlighting** for strong wind days
- ✅ **Wing foiling insights** and pattern analysis

### **Bug Fixes**
**Date**: July 4, 2025

**Issues Fixed**:
- ✅ **AttributeError**: Missing `_render_data_tables` method
- ✅ **TypeError**: Invalid `limit` parameter in `get_wind_data()`
- ✅ **Class naming**: Updated to `WindAnalyzerDashboard`

## 📊 **Dashboard Features**

### **Current Structure**
1. **Data Status**: 7-day availability overview
2. **Key Metrics**: Weekly wind event summary
3. **Time Series Chart**: 5-minute interval wind speeds
4. **Daily Average Chart**: Bar chart with wing foiling conditions
5. **Daily Summary Table**: Color-coded wind conditions
6. **Wing Foiling Analysis**: Detailed pattern comparison
7. **Data Tables**: Events, measurements, export functionality

### **Color Legend**
Based on **average morning wind speed**:
- 🟥 **≥20 mph**: Strong gear day (smaller wing/board)
- 🟨 **15-19 mph**: Perfect foiling conditions
- ⬜ **<15 mph**: Too light for wing foiling

### **Analysis Insights**
- **Foiling Day Percentage**: Days suitable for wing foiling
- **Gear Recommendations**: Based on average wind speeds
- **Consistency Metrics**: Most reliable wind days
- **Wind Direction Patterns**: Typical directions for strong events

## 🔧 **Technical Changes**

### **Method Updates**
- **`_render_wind_pattern_analysis()`**: Now focuses on wing foiling conditions
- **Color logic**: Changed from `row['Max Wind (mph)']` to `row['Avg Wind (mph)']`
- **Chart data**: Daily chart shows average wind instead of max wind
- **Insights calculation**: Based on sustained wind requirements

### **Database Integration**
- **Wind event detection**: Still uses 15 mph threshold for individual readings
- **Pattern analysis**: Focuses on average wind for daily conditions
- **Export functionality**: Updated file naming to morrison_wind_data_*

### **User Experience**
- **Immediate recognition**: Color coding shows foiling suitability at a glance
- **Gear guidance**: Clear recommendations for equipment selection
- **Session planning**: Easy identification of optimal wind days

This changelog tracks the evolution from a generic wind analyzer to a specialized wing foiling conditions dashboard.
