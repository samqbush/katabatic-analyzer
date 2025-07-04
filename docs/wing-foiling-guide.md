# Morrison Wind Analyzer - Wing Foiling Conditions

A comprehensive wind analysis dashboard for wing foiling conditions in Morrison, Colorado.

## 🪁 **Overview**

This system analyzes morning wind patterns (6-8 AM) to identify ideal wing foiling conditions. The focus is on **sustained average wind speeds** rather than brief gusts, as wing foiling requires consistent winds of 15+ mph.

## 🎯 **Wing Foiling Conditions**

### **Color Coding (Based on Average Wind)**
- 🟥 **Strong Gear Day** (≥20 mph avg): Use smaller wing/board - high wind gear
- 🟨 **Perfect Foiling** (15-19 mph avg): Ideal sustained winds for wing foiling  
- ⬜ **Too Light** (<15 mph avg): Below minimum for wing foiling

### **Why 15 mph Average?**
Wing foiling requires sustained winds to maintain lift and control. While gusts can help, consistent average winds of 15+ mph ensure:
- Reliable foil lift
- Consistent power delivery
- Better session quality
- Safer conditions

## 📊 **Dashboard Features**

### **Main Charts**
1. **Time Series**: 5-minute wind speed measurements with threshold line
2. **Daily Average Chart**: Bar chart showing daily average wind speeds
3. **Strong Wind Events**: Red stars marking individual 15+ mph readings

### **Analysis Sections**
1. **Wing Foiling Conditions Analysis**: Side-by-side comparison of best days
2. **Key Insights**: Statistics on foiling days and gear recommendations
3. **Wind Speed Distribution**: Breakdown of light/moderate/foiling conditions

### **Data Tables**
1. **Strong Wind Events**: All 15+ mph measurements
2. **Recent Measurements**: Last 50 wind readings
3. **Daily Summary**: Historical daily patterns
4. **Export Data**: Download functionality for analysis

## 🛠 **Configuration**

### **Analysis Settings**
- **Wind Threshold**: 15 mph (strong wind event detection)
- **Morning Hours**: 6:00 - 8:00 AM (Morrison local time)
- **Timezone**: America/Denver (Mountain Time)

### **Data Collection**
- **Source**: Ecowitt weather station API
- **Frequency**: 5-minute intervals
- **Storage**: SQLite database with automatic data validation

## 📈 **Understanding the Analysis**

### **Strong Wind Events**
Individual 5-minute readings ≥15 mph during morning hours. Each measurement is evaluated independently.

### **Daily Patterns**
- **Average Wind**: Mean of all morning measurements
- **Max Wind**: Highest single measurement
- **Event Count**: Number of 15+ mph readings
- **Consistency**: Ratio of average to maximum wind

### **Trend Analysis**
- 3-day moving averages
- Consecutive foiling day streaks
- Wind direction patterns for strong events

## 🚀 **Quick Start**

1. **Data Collection**: Use sidebar buttons to collect recent data
2. **View Conditions**: Check color-coded daily summary table
3. **Plan Sessions**: Look for yellow/red days with 15+ mph average
4. **Gear Selection**: Red days (20+ mph) require smaller wing/board

## 📋 **File Organization**

```
morrison-wind-analyzer/
├── app.py                 # Main dashboard application
├── analyzer.py            # Wind pattern analysis logic
├── database.py            # Data storage and retrieval
├── data_collector.py      # Ecowitt API integration
├── config.py             # Configuration settings
├── timezone_utils.py     # Morrison timezone handling
├── data/                 # SQLite database storage
├── docs/                 # Documentation
└── tests/               # Unit tests
```

## 🔧 **Maintenance**

### **Regular Tasks**
- Collect yesterday's data daily
- Fill missing days when gaps detected
- Monitor data quality in status section

### **Troubleshooting**
- Check API credentials in .env file
- Verify Morrison timezone calculations
- Review database connection status

This system provides comprehensive wind analysis specifically tailored for wing foiling planning in Morrison, Colorado.
