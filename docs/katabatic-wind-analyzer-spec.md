# Katabatic Wind Analyzer - Project Specification

**Project Start Date:** July 4, 2025  
**Location Focus:** Morrison, Colorado  
**Purpose:** Analyze wind patterns to detect katabatic winds (>15mph between 6-8am local time)

## Project Overview

This application will collect historical wind data from the Ecowitt API and analyze it to identify katabatic wind patterns in Morrison, CO. The system will run locally on a laptop, be operated manually, and provide both dashboard visualizations and raw data tables for analysis.

## Requirements Summary

### Functional Requirements
- **Data Collection**: Retrieve wind history from Ecowitt API starting with last 7 days
- **Manual Operation**: User-triggered data collection and analysis
- **Timezone Handling**: All data normalized to Morrison, CO local time (America/Denver)
- **Katabatic Detection**: Identify wind speeds >15mph between 6-8am local time
- **Gap Management**: Detect and fill missing data days
- **Dashboard**: Visual representation of wind patterns and strong wind events
- **Data Tables**: Human-readable tabular data display (not JSON)

### Non-Functional Requirements
- **Platform**: Local laptop application (macOS/Windows/Linux)
- **Storage**: Local SQLite database
- **Performance**: Near-instant dashboard loading
- **Reliability**: Handle API rate limits and network issues gracefully
- **Usability**: Simple one-click data collection interface

## Technical Architecture

### Technology Stack
- **Language**: Python 3.9+
- **Dashboard**: Streamlit
- **Database**: SQLite
- **Data Processing**: pandas, numpy
- **Timezone Handling**: pytz
- **API Integration**: requests
- **Visualization**: plotly, matplotlib

### Project Structure
```
katabatic-analyzer/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── config.py              # Configuration settings
├── app.py                 # Main Streamlit dashboard
├── data_collector.py      # Ecowitt API integration
├── analyzer.py           # Wind analysis and katabatic detection
├── database.py           # SQLite database operations
├── timezone_utils.py     # Morrison, CO timezone handling
├── data/
│   ├── wind_data.db      # SQLite database (git-ignored)
│   └── logs/             # Application logs
├── tests/
│   ├── test_collector.py
│   ├── test_analyzer.py
│   └── test_database.py
└── docs/
    ├── api_documentation.md
    └── user_guide.md
```

## Data Model

### Database Schema
```sql
CREATE TABLE wind_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,                    -- YYYY-MM-DD format
    time TEXT NOT NULL,                    -- HH:MM:SS format (Morrison local)
    datetime_local TEXT NOT NULL,          -- Full ISO timestamp (Morrison local)
    datetime_utc TEXT NOT NULL,            -- UTC timestamp for reference
    wind_speed REAL,                       -- Wind speed in mph
    wind_gust REAL,                        -- Wind gust in mph
    wind_direction INTEGER,                -- Wind direction in degrees (0-360)
    temperature REAL,                      -- Temperature in Fahrenheit
    humidity REAL,                         -- Humidity percentage (0-100)
    pressure REAL,                         -- Atmospheric pressure in inHg
    is_morning_hours INTEGER DEFAULT 0,    -- 1 if 6-8am, 0 otherwise
    is_strong_wind_event INTEGER DEFAULT 0,  -- 1 if katabatic conditions met
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(datetime_local) ON CONFLICT REPLACE
);

CREATE INDEX idx_date ON wind_data(date);
CREATE INDEX idx_morning_hours ON wind_data(is_morning_hours);
CREATE INDEX idx_strong_wind_events ON wind_data(is_strong_wind_event);
```

### Data Processing Rules
1. **Timezone Conversion**: All API timestamps converted to America/Denver timezone
2. **Morning Hours Flag**: Set for records between 6:00am - 7:59am Morrison time
3. **Katabatic Event Flag**: Set when wind_speed > 15mph during morning hours
4. **Data Validation**: Reject invalid wind speeds, directions, or timestamps
5. **Duplicate Handling**: Replace existing records with same datetime_local

## API Integration

### Ecowitt API Configuration
- **Endpoint**: `https://api.ecowitt.net/api/v3/device/history`
- **Authentication**: application_key + api_key
- **Device Identification**: MAC address
- **Data Resolution**: 5-minute intervals for recent data
- **Rate Limits**: Respect API guidelines for request frequency
- **Error Handling**: Retry logic with exponential backoff

### Required API Parameters
```python
API_PARAMS = {
    'application_key': 'YOUR_APPLICATION_KEY',
    'api_key': 'YOUR_API_KEY', 
    'mac': 'YOUR_DEVICE_MAC',
    'call_back': 'wind',  # Focus on wind data group
    'wind_speed_unitid': 9,  # mph
    'temp_unitid': 2,  # Fahrenheit
    'pressure_unitid': 4,  # inHg
    'cycle_type': '5min'  # 5-minute resolution
}
```

## Analysis Logic

### Katabatic Wind Detection Algorithm
```python
def detect_strong_wind_events(wind_data):
    """
    Detect strong wind events based on:
    1. Time: 6:00am - 8:00am Morrison local time
    2. Wind Speed: > 15 mph sustained
    3. Duration: Minimum event criteria (TBD)
    """
    morning_data = wind_data[
        (wind_data['hour'] >= 6) & 
        (wind_data['hour'] < 8)
    ]
    
    strong_wind_events = morning_data[
        morning_data['wind_speed'] > 15
    ]
    
    return strong_wind_events
```

### Statistical Analysis
- **Daily Summary**: Max, min, average wind speeds for morning hours
- **Event Frequency**: Count of strong wind events per day/week
- **Pattern Recognition**: Day-of-week and seasonal patterns
- **Trend Analysis**: Wind speed trends over time

## Dashboard Specifications

### Main Dashboard Layout
```
┌─────────────────────────────────────────────────────────────┐
│ 🌪️ Katabatic Wind Analyzer - Morrison, CO                 │
├─────────────────────────────────────────────────────────────┤
│ Data Collection Controls                                    │
│ [Collect Yesterday] [Fill Missing Days] [Collect Date Range]│
├─────────────────────────────────────────────────────────────┤
│ Data Status (Last 7 Days)                                  │
│ ✅ Jul 4  ✅ Jul 3  ❌ Jul 2  ✅ Jul 1  ✅ Jun 30           │
├─────────────────────────────────────────────────────────────┤
│ Katabatic Events Summary                                    │
│ This Week: 3 events | Strongest: 18.5 mph | Last: Jul 3   │
├─────────────────────────────────────────────────────────────┤
│ Morning Wind Speed Chart (6-8am)                           │
│ 📊 [Interactive line chart showing daily morning peaks]     │
├─────────────────────────────────────────────────────────────┤
│ Recent Katabatic Events                                     │
│ 📋 [Table of detected events with details]                 │
├─────────────────────────────────────────────────────────────┤
│ Raw Data Explorer                                           │
│ 📊 [Filterable, sortable table of all measurements]        │
└─────────────────────────────────────────────────────────────┘
```

### Dashboard Features
1. **Data Collection Panel**
   - One-click buttons for common operations
   - Status indicators for success/failure
   - Progress bars for long operations

2. **Visual Data Status**
   - Calendar-style view of available data
   - Clear indicators for missing days
   - Data quality metrics

3. **Interactive Charts**
   - Morning wind speed trends
   - Wind direction patterns
   - Temperature correlation plots

4. **Data Tables**
   - Sortable columns
   - Date/time filtering
   - Export to CSV option
   - Highlight strong wind events

## Configuration Management

### Environment Variables (.env)
```bash
# Ecowitt API Credentials
ECOWITT_APPLICATION_KEY=your_application_key_here
ECOWITT_API_KEY=your_api_key_here
ECOWITT_DEVICE_MAC=FF:FF:FF:FF:FF:FF

# Application Settings
MORRISON_TIMEZONE=America/Denver
DATABASE_PATH=./data/wind_data.db
LOG_LEVEL=INFO
```

### Configuration File (config.py)
```python
ANALYSIS_CONFIG = {
    'wind_threshold_mph': 15,
    'morning_start_hour': 6,
    'morning_end_hour': 8,
    'default_analysis_days': 7,
    'max_api_retries': 3,
    'api_timeout_seconds': 30
}

DISPLAY_CONFIG = {
    'chart_height': 400,
    'table_page_size': 50,
    'date_format': '%Y-%m-%d',
    'time_format': '%H:%M:%S'
}
```

## Development Phases

### Phase 1: Foundation (Days 1-3) ✅ COMPLETED
- [x] Set up project structure and virtual environment
- [x] Implement basic Ecowitt API integration
- [x] Create SQLite database and schema
- [x] Build timezone conversion utilities
- [x] Create basic data collection script

**Deliverables:** ✅ ALL COMPLETED
- Working data collector that can fetch one day of data
- SQLite database with proper schema
- Basic error handling and logging
- Comprehensive configuration management
- Unit test framework (13 passing tests)
- Complete Streamlit dashboard foundation

### Phase 2: Dashboard Core (Days 4-6) ✅ COMPLETED
- [x] Create Streamlit application framework
- [x] Implement data collection UI controls
- [x] Build data status display
- [x] Create basic data table view
- [x] Add missing data detection
- [x] Enhanced error handling and user feedback
- [x] Add data export functionality
- [x] Interactive setup and testing scripts

**Deliverables:** ✅ ALL COMPLETED
- Functional Streamlit dashboard
- Manual data collection interface with progress indicators
- Data gap identification and filling
- CSV export functionality
- Production-ready user experience

### Phase 3: Analysis & Visualization (Days 7-10) 📋 PLANNED
- [x] Implement strong wind detection algorithm ✅ (completed in Phase 2)
- [x] Create morning wind speed visualizations ✅ (completed in Phase 2)
- [x] Build event summary statistics ✅ (completed in Phase 2)
- [ ] Advanced data filtering and search capabilities
- [ ] Enhanced dashboard layout and styling
- [ ] Wind direction pattern analysis
- [ ] Seasonal trend identification
- [ ] Weather correlation features

**Deliverables:**
- ✅ Complete strong wind event detection (already delivered)
- ✅ Interactive charts and graphs (already delivered)
- 🎯 Advanced analysis features
- 🎯 Enhanced user interface

### Phase 4: Polish & Testing (Days 11-14) 📋 PLANNED
- [x] Add comprehensive error handling ✅ (completed in Phase 2)
- [x] Implement data validation ✅ (completed in Phase 2)
- [x] Create user documentation ✅ (completed in Phase 2)
- [x] Add unit tests ✅ (completed in Phase 2)
- [ ] Performance optimization for large datasets
- [ ] Advanced export formats (JSON, Parquet)
- [ ] Automated backup functionality
- [ ] Mobile-responsive dashboard design

**Deliverables:**
- ✅ Production-ready application (already delivered)
- ✅ User guide and documentation (already delivered)
- ✅ Test coverage (already delivered)
- 🎯 Performance and advanced features

## Success Criteria

### Minimum Viable Product (MVP) ✅ ACHIEVED
- [x] Collect and store wind data for last 7 days
- [x] Detect strong wind events (>15mph, 6-8am)
- [x] Display data in human-readable dashboard
- [x] Handle Morrison, CO timezone correctly
- [x] Identify and fill missing data gaps

**Status: MVP Complete and Production Ready**

### Extended Goals 🎯 NEXT PHASE
- [ ] Historical trend analysis (advanced algorithms)
- [ ] Wind pattern visualization (direction roses, 3D plots)
- [ ] Data export capabilities (additional formats)
- [ ] Performance metrics and insights
- [ ] Seasonal pattern recognition
- [ ] Weather correlation with NOAA data
- [ ] Predictive modeling capabilities

## Risk Mitigation

### Technical Risks
- **API Rate Limits**: Implement respectful request timing and caching
- **Data Loss**: Regular database backups and validation
- **Timezone Issues**: Comprehensive testing of timezone conversions
- **Performance**: Optimize database queries and data processing

### Operational Risks
- **Missing Data**: Automated gap detection and recovery procedures
- **API Changes**: Monitor Ecowitt API documentation for updates
- **Device Connectivity**: Handle offline periods gracefully

## Future Enhancements

### Phase 2 Features (Post-MVP)
- Weather correlation with Morrison, CO historical data
- Predictive modeling for strong wind events
- Advanced statistical analysis
- Data export and reporting features
- Real-time monitoring capabilities

### Integration Opportunities
- **NOAA Weather Data**: Historical weather correlation
- **Topographic Data**: Terrain influence analysis
- **Machine Learning**: Pattern prediction models
- **Mobile Interface**: Responsive dashboard design

## Getting Started

### Prerequisites
- Python 3.9 or higher
- Ecowitt weather station with API access
- Git for version control
- Text editor or IDE (VS Code recommended)

### Initial Setup Steps
1. Clone or create project repository
2. Set up Python virtual environment
3. Install required dependencies
4. Configure API credentials
5. Initialize database
6. Run initial data collection test
7. Launch Streamlit dashboard

### Development Environment
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env
# Edit .env with your API credentials

# Initialize database
python database.py

# Run application
streamlit run app.py
```

This specification document will guide the development process and ensure all requirements are met systematically. Each phase builds upon the previous one, creating a robust and useful tool for analyzing katabatic wind patterns in Morrison, CO.
