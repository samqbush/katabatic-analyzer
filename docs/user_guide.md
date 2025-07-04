# Katabatic Wind Analyzer - User Guide

## Getting Started

### 1. Initial Setup

First, configure your API credentials:

```bash
# Run the setup script
python setup.py
```

This will:
- Create your `.env` file from the template
- Guide you through configuration
- Test your setup

### 2. Manual Configuration (Alternative)

If you prefer to configure manually:

```bash
# Copy the environment template
cp .env.example .env

# Edit with your credentials
nano .env  # or use your preferred editor
```

Required credentials (get from https://www.ecowitt.net/):
- `ECOWITT_APPLICATION_KEY` - Your application key
- `ECOWITT_API_KEY` - Your API key  
- `ECOWITT_DEVICE_MAC` - Your weather station's MAC address (format: FF:FF:FF:FF:FF:FF)

### 3. Launch the Dashboard

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## Dashboard Overview

### Main Sections

1. **Data Collection Controls** - Collect data from your weather station
2. **Data Status** - Visual overview of available data for the last 7 days
3. **Katabatic Events Summary** - Key metrics about detected events
4. **Morning Wind Charts** - Interactive visualizations
5. **Data Tables** - Detailed data views and export options

### Data Collection

#### Quick Collection Options

- **Collect Yesterday** - Get data for the previous day (recommended daily use)
- **Fill Missing Days** - Automatically collect any missing days from the last week

#### Custom Date Range

- Select start and end dates
- Useful for historical data collection
- Be mindful of API quotas for large date ranges

### Understanding Katabatic Events

**What are katabatic winds?**
Katabatic winds are downslope winds that occur when cold, dense air flows down mountainsides. In Morrison, CO, these typically occur during early morning hours.

**Detection Criteria:**
- **Time**: 6:00 AM - 8:00 AM (Morrison local time)
- **Wind Speed**: Greater than 15 mph sustained
- **Location**: Morrison, Colorado (America/Denver timezone)

### Data Analysis Features

#### Visual Analysis
- **Time Series Charts** - See wind speed patterns over time
- **Event Highlighting** - Strong wind events are marked with red stars
- **Daily Maximums** - Bar charts showing peak morning winds

#### Statistical Analysis
- **Event Frequency** - Count of strong wind events per period
- **Wind Speed Trends** - Track changes in wind patterns
- **Day-of-Week Patterns** - Identify weekly patterns

#### Data Export
- Export data as CSV files
- Filter by date range and event type
- Includes all measurements with timestamps

## Troubleshooting

### Common Issues

#### "Configuration error" Message
- Check that your `.env` file exists and has valid credentials
- Verify your API keys are correct
- Ensure your device MAC address is in the correct format

#### "No data collected" Warning
- Verify your weather station was online during the requested period
- Check your device MAC address
- Ensure your API credentials have the correct permissions
- Check your internet connection

#### Charts Not Loading
- Ensure you have collected some data first
- Check that data exists for your selected time period
- Try refreshing the page

#### API Quota Issues
- Ecowitt APIs have usage limits
- Avoid collecting large date ranges frequently
- Use "Fill Missing Days" instead of re-collecting existing data

### Error Messages

#### "Invalid wind speed" Warnings
- Some readings may be outside normal ranges (0-200 mph)
- These are automatically filtered out to maintain data quality

#### "Missing required fields" Warnings
- Indicates incomplete API responses
- Usually temporary and resolves on retry

### Getting Help

1. **Check the Logs**
   - Logs are stored in `./data/logs/wind_analyzer.log`
   - Contains detailed error information

2. **Validate Your Setup**
   ```bash
   python test_foundation.py
   ```

3. **Test API Connection**
   ```bash
   python setup.py
   ```

4. **Reset Database** (if schema issues occur)
   ```bash
   python reset_database.py
   ```
   This will recreate the database with the latest schema.

5. **Analyze Katabatic Detection** (if events seem wrong)
   ```bash
   python analyze_wind_events.py
   ```
   Shows detailed breakdown of what's being detected as strong wind events.

6. **Export Data Summary** (for sharing data without screenshots)
   ```bash
   python export_summary.py
   ```
   Creates text summaries you can copy/paste to share wind data.

7. **Test Chart Data** (if charts don't match expectations)
   ```bash
   python test_charts.py
   ```
   Shows exactly what data the dashboard charts are using.

## Data Management

### Storage Location
- All data is stored locally in `./data/wind_data.db`
- SQLite database - no cloud storage required
- Can be backed up by copying the file

### Data Retention
- No automatic data deletion
- You control all data retention
- Export functionality available for backups

### Performance Tips
- The database is optimized for typical usage patterns
- Large datasets (>100,000 records) may load slowly
- Consider exporting older data if performance becomes an issue

## Advanced Usage

### Understanding the Data

#### Database Schema
The collected data includes:
- **Wind Speed** - Sustained wind speed in mph
- **Wind Gust** - Peak gust speed in mph  
- **Wind Direction** - Direction in degrees (0-360°)
- **Temperature** - Air temperature in Fahrenheit
- **Humidity** - Relative humidity percentage
- **Timestamp** - Morrison, CO local time

#### Data Quality
- 5-minute resolution for recent data (last 90 days)
- Automatic validation and filtering
- Timezone conversion to Morrison, CO time
- Duplicate detection and handling

### Customization

#### Analysis Parameters
Edit `config.py` to modify:
- Katabatic wind speed threshold (default: 15 mph)
- Morning hours definition (default: 6-8 AM)
- Chart display settings

#### Time Zones
The system is designed specifically for Morrison, CO (America/Denver timezone). All timestamps are automatically converted to local time, accounting for daylight saving time.

## Best Practices

### Daily Usage
1. **Morning Routine** - Click "Collect Yesterday" each morning
2. **Weekly Check** - Use "Fill Missing Days" to catch any gaps
3. **Monitor Events** - Check the strong wind events summary regularly

### Data Collection Strategy
- Collect data daily rather than in large batches
- Use the data status indicator to identify gaps
- Export data periodically for backup

### Interpreting Results
- Focus on morning hours (6-8 AM) for katabatic analysis
- Look for patterns in wind direction and speed
- Consider weather conditions when analyzing events

## API Information

### Ecowitt API Details
- **Endpoint**: https://api.ecowitt.net/api/v3/device/history
- **Rate Limits**: Respectful usage (1 second between requests)
- **Data Resolution**: 5-minute intervals for recent data
- **Coverage**: Last 90 days at full resolution

### Data Usage
- Each day of data uses approximately one API call
- Large date ranges use multiple calls (one per day)
- Monitor your API usage through the Ecowitt dashboard

## Support

### Documentation
- Project specification: `docs/katabatic-wind-analyzer-spec.md`
- API documentation: `docs/api-docs/Get-Device-History.md`
- Code documentation: Inline comments and docstrings

### Community
This is a personal project for Morrison, CO wind analysis. The code is designed to be educational and extensible.

### Updates
- Check the GitHub repository for updates
- Run tests after any code changes: `pytest tests/`

---

*Last updated: July 4, 2025*
*Version: 1.0.0*
