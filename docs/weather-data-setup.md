# Weather Data Analysis Setup Guide

## Overview

This guide explains how to set up historical weather data collection for analyzing patterns that may cause katabatic wind events in the Morrison/Evergreen, CO area.

## Quick Start

### 1. Get a Free Weather API Key

1. Visit [Visual Crossing Weather API](https://www.visualcrossing.com/sign-up)
2. Sign up for a free account (no credit card required)
3. Get 1,000 weather records per day for free
4. Copy your API key from the dashboard

### 2. Configure Environment

Add your API key to your `.env` file:

```bash
# Copy .env.example to .env first
cp .env.example .env

# Edit .env and add your API key
VISUAL_CROSSING_API_KEY=your_actual_api_key_here
```

### 3. Test the Setup

Run the test script to verify everything is working:

```bash
python test_weather_api.py
```

This will:
- ✅ Verify your API key is configured
- 📡 Test API connection with sample data
- 💾 Test database storage
- 📊 Verify data retrieval

## Analysis Locations

The system is configured to analyze weather data for two key locations:

### Morrison, CO
- **Coordinates**: 39.6544° N, 105.1989° W
- **Elevation**: 5,675 ft
- **Role**: Lower elevation reference point

### Evergreen, CO  
- **Coordinates**: 39.6381° N, 105.3281° W
- **Elevation**: 7,220 ft
- **Role**: Higher elevation reference point

**Elevation Difference**: 1,545 ft - This significant gradient is ideal for katabatic wind analysis!

## Weather Data Collection

### Collect Historical Data

```python
from weather_collector import WeatherDataCollector
from datetime import datetime, timedelta

# Initialize collector
collector = WeatherDataCollector('your_api_key')

# Collect last 30 days
end_date = datetime.now().strftime('%Y-%m-%d')
start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')

# Collect for both locations
results = collector.collect_date_range(start_date, end_date)
print(f"Collected {sum(results.values())} total weather records")
```

### Weather Parameters Collected

For katabatic wind analysis, we collect:

- **Wind Speed & Direction** (primary indicators)
- **Temperature** (surface and gradients)
- **Barometric Pressure** (pressure gradients)
- **Humidity** (moisture content)
- **Solar Radiation** (heating/cooling cycles)
- **Cloud Cover** (affects radiative cooling)
- **Precipitation** (weather system context)

## Database Structure

Weather data is stored in the `weather_data` table with these key fields:

```sql
- location_key: 'morrison' or 'evergreen'
- datetime: ISO timestamp
- temp_c: Temperature in Celsius
- windspeed_kph: Wind speed in km/h
- winddir: Wind direction in degrees
- pressure_mb: Pressure in millibars
- humidity: Relative humidity %
- solarradiation: Solar radiation W/m²
```

## Analysis Workflow

### Phase 1: Initial Data Collection
1. **Test API setup** with `test_weather_api.py`
2. **Collect recent data** (last 1-3 months)
3. **Verify data quality** and coverage

### Phase 2: Pattern Identification
1. **Correlate weather data** with your existing wind measurements
2. **Identify trigger conditions** for katabatic events
3. **Look for patterns** like:
   - Temperature inversions
   - Pressure gradients
   - Clear sky cooling
   - Wind direction shifts

### Phase 3: Predictive Analysis
1. **Build models** based on identified patterns
2. **Test predictions** against known events
3. **Refine understanding** of local katabatic triggers

## API Usage and Limits

### Visual Crossing API (Recommended)
- **Free Tier**: 1,000 records/day
- **Coverage**: 50+ years of historical data
- **Cost**: $0.0001 per record after free tier
- **Perfect for our needs**: 2 locations × 24 hours × 30 days = 1,440 records/month

### Daily Usage Calculation
For both Morrison and Evergreen with hourly data:
- 2 locations × 24 hours = 48 records/day
- Monthly collection: ~1,440 records
- **Result**: Well within free tier limits!

## Integration with Existing System

The weather data collection integrates seamlessly with your existing wind analysis:

```python
# Your existing wind data analysis
from analyzer import WindAnalyzer
wind_analyzer = WindAnalyzer()

# New weather data analysis  
from weather_collector import WeatherDataCollector
weather_collector = WeatherDataCollector(api_key)

# Correlate the data for pattern analysis
# (Implementation coming in next phase)
```

## Troubleshooting

### Common Issues

**"API Key not found"**
- Ensure `VISUAL_CROSSING_API_KEY` is set in your `.env` file
- Check for typos in the key
- Verify the key is active in your Visual Crossing dashboard

**"No data returned"**
- Check your internet connection
- Verify the date range is valid
- Ensure you haven't exceeded daily API limits

**"Database errors"**
- Ensure the `./data/` directory exists
- Check file permissions for database write access
- Verify sufficient disk space

### Getting Help

1. Run `test_weather_api.py` for diagnostic information
2. Check the logs in `./data/logs/` for detailed error messages
3. Review the [Visual Crossing API documentation](https://www.visualcrossing.com/resources/documentation/weather-api/timeline-weather-api/)

## Next Steps

Once weather data collection is working:

1. **Expand time range** - Collect 1-2 years of historical data
2. **Analyze correlations** - Look for weather patterns that precede katabatic events
3. **Build prediction models** - Use weather forecasts to predict katabatic winds
4. **Enhance dashboard** - Add weather data visualization to your existing dashboard

This weather data analysis will significantly enhance your understanding of the atmospheric conditions that drive katabatic winds in your area!
