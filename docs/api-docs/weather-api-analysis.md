# Historic Weather Data APIs for Katabatic Wind Analysis

## Project Overview
We need historic weather data for Morrison, CO and Evergreen, CO to analyze weather patterns that may be causing katabatic wind phenomena. This document evaluates free and low-cost APIs for obtaining historical weather data.

## Morrison, CO and Evergreen, CO Coordinates
- **Morrison, CO**: ~39.6544° N, 105.1989° W (elevation ~5,675 ft)
- **Evergreen, CO**: ~39.6381° N, 105.3281° W (elevation ~7,220 ft)

## FREE Weather API Comparison

Let's compare the actual free tiers and limitations of each API:

## API Comparison Table

| Feature | Visual Crossing | OpenWeatherMap One Call 3.0 | WeatherAPI.com | NOAA |
|---------|----------------|------------------------------|----------------|------|
| **Free Daily Limit** | 1,000 records | 1,000 calls | 1M calls | Unlimited |
| **Historical Data Range** | 50+ years (1970s+) | 46+ years (1979+) | 2010+ only | Extensive |
| **Historical Data Cost** | ✅ FREE in tier | ❌ $0.0015/call | ❌ Limited to 7 days free | ✅ FREE |
| **Hourly Data** | ✅ Yes | ✅ Yes | ✅ Yes | ✅ Yes |
| **Setup Complexity** | 🟢 Easy | 🟢 Easy | 🟢 Easy | 🔴 Complex |
| **Documentation** | 🟢 Excellent | 🟢 Good | 🟢 Good | 🟡 Technical |
| **Wind Data Quality** | 🟢 Comprehensive | 🟢 Good | 🟢 Good | 🟢 High Quality |

## Detailed Analysis

### 1. Visual Crossing Weather API ⭐ **STILL RECOMMENDED**
**Website**: https://www.visualcrossing.com/weather-api

**Pros:**
- **FREE Tier**: 1,000 records per day
- **50+ years** of historical data (from 1970s onwards)
- Excellent for Morrison/Evergreen area coverage
- Hourly and daily data available
- JSON and CSV formats
- Single API call for historical, current, and forecast data
- Comprehensive weather elements including wind data
- **Pay-as-you-go**: $0.0001 per record after free tier

**Key Weather Elements for Katabatic Analysis:**
- Wind speed and direction at multiple levels
- Temperature gradients
- Pressure readings
- Humidity
- Solar radiation
- Cloud cover

**Sample API Call for Morrison, CO:**
```
https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/Morrison,CO/2023-01-01/2023-01-31?unitGroup=metric&key=YOUR_API_KEY
```

**Perfect for our use case** - specifically mentions wind energy analysis capabilities.

### 2. OpenWeatherMap One Call API 3.0 ⚠️ **LIMITED FOR HISTORICAL**
**Website**: https://openweathermap.org/api/one-call-3

**The Reality Check:**
- **FREE Tier**: 1,000 calls per day ✅
- **Historical Access**: ❌ **MAJOR LIMITATION** - Only current & forecasts are free
- **Historical Data Cost**: $0.0015 per call (expensive for bulk historical analysis)
- **Time Range**: 46+ years available, but NOT free

**Why It's Problematic for Our Use Case:**
- Historical data access requires paid subscription
- Even with 1,000 free calls, historical requests cost extra
- Would need Professional plan ($470/month) for meaningful historical access
- Not cost-effective for katabatic wind analysis

### 3. WeatherAPI.com ⚠️ **VERY LIMITED HISTORICAL**
**Website**: https://www.weatherapi.com/

**The Reality Check:**
- **FREE Tier**: 1 million calls per month sounds great, BUT...
- **Historical Limitation**: ❌ Only last 7 days on free plan
- **Historical Range**: 2010+ only (even on paid plans)
- **Missing Historical Data**: Can't analyze long-term katabatic patterns

**Why It's Not Suitable:**
- Free tier only gives 7 days of historical data
- Even paid plans start from 2010 (missing 40+ years of climate data)
- Insufficient for understanding long-term weather patterns

### 4. NOAA/National Weather Service API 🤔 **FREE BUT COMPLEX**
**Website**: https://api.weather.gov/ and https://www.ncdc.noaa.gov/cdo-web/webservices

**The Reality Check:**
- **Cost**: ✅ Completely FREE (government data)
- **Historical Range**: ✅ Extensive (decades of data)
- **Data Quality**: ✅ High-quality official weather stations
- **Complexity**: ❌ Much more complex to implement

**Why It's Challenging:**
- Requires understanding multiple API endpoints
- Need to identify relevant weather stations near Morrison/Evergreen  
- More complex data processing required
- Less user-friendly documentation
- May require multiple API calls to get complete picture

**Potential Benefits:**
- Unlimited free access
- Official government weather data
- Excellent for validation/cross-reference

## 🏆 **RECOMMENDATION AFTER ANALYSIS**

**Visual Crossing is still the best choice because:**

1. **✅ Actually FREE Historical Data**: Unlike OpenWeatherMap, historical data is included in free tier
2. **✅ Long Time Range**: 50+ years vs WeatherAPI's 2010+ limitation  
3. **✅ Perfect for Our Needs**: 1,000 records/day = 365,000 records/year is plenty for 2 locations
4. **✅ Easy Implementation**: Single API call, great documentation
5. **✅ Designed for Wind Analysis**: Specifically mentions wind energy capabilities

## Why I Still Recommend Visual Crossing

**For Morrison/Evergreen Katabatic Analysis:**
- 2 locations × 24 hours × 365 days = 17,520 records/year
- **Visual Crossing free tier**: 365,000 records/year
- **Result**: 20x more capacity than we need!

**What the others would cost for the same data:**
- **OpenWeatherMap**: $26+ per year for historical data
- **WeatherAPI.com**: Can't get long-term historical data even with payment
- **NOAA**: Free but 10x more development time

**The math works perfectly for Visual Crossing's free tier for serious katabatic wind analysis.**

## Geographic Considerations for Morrison/Evergreen Analysis

### Topographic Factors
- **Elevation Difference**: ~1,545 ft between Morrison and Evergreen
- **Mountain Geography**: Both locations in Colorado Front Range
- **Katabatic Potential**: Significant elevation gradients ideal for downslope winds

### Required Weather Parameters for Analysis
1. **Wind Speed & Direction** (primary)
2. **Temperature** (surface and gradient)
3. **Barometric Pressure** 
4. **Humidity**
5. **Solar Radiation** (for heating/cooling cycles)
6. **Cloud Cover**
7. **Precipitation**

## Implementation Recommendation

### Start with Visual Crossing, with NOAA as backup

**Phase 1: Quick Start (Visual Crossing)**
1. **Free Tier Testing**: Use 1,000 daily records for immediate results
2. **Data Range**: Start with recent 2-3 years, expand as needed  
3. **Locations**: Both Morrison and Evergreen coordinates
4. **Frequency**: Hourly data for detailed katabatic pattern analysis

**Phase 2: Validation & Enhancement**  
1. **Cross-reference** with NOAA data for validation
2. **Expand timeframe** to 10+ years if patterns emerge
3. **Consider NOAA integration** for unlimited historical access if needed

**Phase 3: Advanced Analysis**
1. **Correlate weather data** with your existing wind measurements
2. **Identify triggers** for katabatic events  
3. **Build predictive models** based on weather patterns

## Why Visual Crossing Wins Despite the Other Options

After researching all the major free weather APIs, Visual Crossing remains the best choice because:

1. **OpenWeatherMap** - Historical data costs extra money 💰
2. **WeatherAPI.com** - Free tier only gives 7 days of historical data 📅  
3. **NOAA** - Free but requires significant development time 🔧
4. **Visual Crossing** - Actually includes historical data in free tier ✅

For katabatic wind analysis, you need historical weather patterns, not just current conditions. Visual Crossing is the only API that gives you both ease of use AND free historical access.

## Sample Data Structure Needed

```json
{
  "datetime": "2024-01-01T00:00:00",
  "location": "Morrison, CO",
  "temp": 5.2,
  "humidity": 65,
  "pressure": 1013.2,
  "windspeed": 12.5,
  "winddir": 285,
  "windgust": 18.3,
  "visibility": 16.1,
  "cloudcover": 25,
  "solarradiation": 0,
  "conditions": "Clear"
}
```

## Next Steps

1. **Sign up** for Visual Crossing API free account
2. **Test API calls** for Morrison and Evergreen coordinates
3. **Create weather data collector** module in Python
4. **Design database schema** for historical weather storage
5. **Begin correlation analysis** with existing wind data

## Cost Estimation & Reality Check

**Visual Crossing API (Recommended):**
- Free tier: 1,000 records/day = 365,000 records/year
- For 2 locations × 24 hours × 365 days = 17,520 records/year
- **Result**: ✅ Completely free for our analysis needs
- If expansion needed: ~$1.75 per 1M additional records

**OpenWeatherMap (Historical Reality):**
- Free tier: 1,000 calls/day for current/forecast only
- Historical data: $0.0015 per call
- For our needs: 17,520 × $0.0015 = **$26+ per year**
- **Result**: ❌ Not actually free for historical analysis

**WeatherAPI.com (Historical Reality):**
- Free tier: Only 7 days of historical data
- For long-term analysis: Need paid plan
- **Result**: ❌ Insufficient for katabatic pattern analysis

**NOAA (Development Reality):**
- API cost: ✅ Free
- Development time: ❌ 5-10x more complex
- **Result**: 🤔 Free but expensive in developer time

This analysis shows Visual Crossing provides the best balance of functionality, ease of use, and true free access to historical weather data for katabatic wind analysis.
