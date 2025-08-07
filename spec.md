# Morrison Wind Analyzer - Application Specification

## Project Overview

The Morrison Wind Analyzer is a specialized wind data analysis application designed for wing foiling enthusiasts in Morrison, Colorado. It collects historical wind data from Ecowitt weather stations and provides analysis focused on morning wind patterns (6-8 AM) to identify optimal wing foiling conditions.

### Core Purpose
- **Primary Goal**: Analyze morning wind patterns to identify ideal wing foiling conditions
- **Target Users**: Wing foiling enthusiasts and wind sports practitioners
- **Geographic Focus**: Morrison, Colorado (elevation 5,675 ft)
- **Time Focus**: Morning hours (6:00 AM - 8:00 AM local time)

### Project Evolution and Key Discoveries
**Project Start Date**: July 4, 2025

**Important Discovery**: Through analysis of actual "good wind days" (June 29 & July 2, 2025), the application determined that the strong wind events in Morrison are **NOT true katabatic winds** but rather **synoptic weather patterns** (regional winds). Key findings:

- **Wind Direction**: Good wind days showed southerly winds (164-174°) instead of the westerly winds (225-315°) characteristic of katabatic flows
- **Weather Patterns**: The strong winds were caused by regional weather systems rather than local mountain/valley temperature differentials
- **Application Focus Shift**: Evolved from "Katabatic Wind Analyzer" to "Morrison Wind Analyzer" focused on wing foiling conditions regardless of wind type

**Terminology Evolution**:
- Changed from "Katabatic Events" → "Strong Wind Events"
- Replaced misleading katabatic wind claims with accurate wind analysis
- Focus shifted to practical wing foiling condition detection

## Technical Architecture

### Technology Stack
- **Language**: Python 3.9+
- **Web Framework**: Streamlit for dashboard UI
- **Database**: SQLite for local data storage
- **Data Processing**: pandas, numpy for data manipulation
- **Visualization**: Plotly for interactive charts
- **API Integration**: requests for HTTP communication
- **Timezone Handling**: pytz for accurate timezone conversions
- **Environment Management**: python-dotenv for configuration

### Dependencies
```python
streamlit>=1.28.0          # Web dashboard framework
pandas>=2.0.0              # Data processing
numpy>=1.24.0              # Numerical computing
requests>=2.31.0           # API communication
pytz>=2023.3               # Timezone handling
plotly>=5.17.0             # Interactive visualizations
python-dotenv>=1.0.0       # Environment configuration
pytest>=7.4.0             # Testing framework
```

### Application Architecture
```
┌─────────────────────────────────────────────────────────┐
│                    app.py (Streamlit Dashboard)         │
├─────────────────────────────────────────────────────────┤
│  WindAnalyzerDashboard                                  │
│  ├── Data Collection Controls                           │
│  ├── Data Status Display                                │
│  ├── Wind Pattern Visualizations                        │
│  ├── Wing Foiling Analysis                              │
│  └── Data Export Functions                              │
└─────────────────────────────────────────────────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│  data_collector │  │    analyzer     │  │    database     │
│                 │  │                 │  │                 │
│ EcowittCollector│  │  WindAnalyzer   │  │  WindDatabase   │
│ - API requests  │  │ - Pattern detect│  │ - SQLite ops    │
│ - Data parsing  │  │ - Statistics    │  │ - Data storage  │
│ - Timezone conv │  │ - Categorization│  │ - Queries       │
└─────────────────┘  └─────────────────┘  └─────────────────┘
         │                    │                    │
         └──────────────────────────────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │     config      │
                    │                 │
                    │ - API settings  │
                    │ - Analysis cfg  │
                    │ - Display cfg   │
                    │ - Validation    │
                    └─────────────────┘
```

## Core Components

### 1. Configuration Management (`config.py`)
**Purpose**: Centralized configuration for all application settings

**Key Configurations**:
- **ECOWITT_CONFIG**: API credentials and endpoint settings
- **ANALYSIS_CONFIG**: Wind thresholds and time windows
- **DISPLAY_CONFIG**: Chart dimensions and formatting
- **LOCATION_CONFIG**: Geographic coordinates for weather correlation
- **DATABASE_CONFIG**: SQLite database settings

**Critical Settings**:
```python
ANALYSIS_CONFIG = {
    'wind_threshold_mph': 15,        # Strong wind event threshold
    'morning_start_hour': 6,         # 6:00 AM
    'morning_end_hour': 8,           # 8:00 AM (exclusive)
    'max_wind_speed_mph': 200,       # Validation limit
    'min_wind_speed_mph': 0,         # Validation limit
}
```

### 2. Data Collection (`data_collector.py`)
**Purpose**: Interface with Ecowitt API to retrieve historical wind data

**Class**: `EcowittCollector`

**Key Features**:
- API authentication and request management
- 5-minute resolution data retrieval
- Timezone conversion (UTC → Morrison local time)
- Error handling and retry logic
- Rate limiting compliance

**API Integration**:
- **Endpoint**: Ecowitt Device History API v3
- **Data Groups**: outdoor, wind
- **Resolution**: 5-minute intervals
- **Units**: mph (wind), Fahrenheit (temp), inHg (pressure)

**Data Processing Pipeline**:
1. Build API URL with parameters
2. Make authenticated HTTP request
3. Parse JSON response
4. Convert timestamps to Morrison timezone
5. Extract wind, temperature, and atmospheric data
6. Flag morning hours (6-8 AM)
7. Return structured data records

### 3. Database Management (`database.py`)
**Purpose**: Local SQLite storage and retrieval of wind measurements

**Class**: `WindDatabase`

**Database Schema**:
```sql
CREATE TABLE wind_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    datetime_utc TEXT NOT NULL,              -- UTC timestamp
    datetime_local TEXT NOT NULL,            -- Morrison local time
    date TEXT NOT NULL,                      -- YYYY-MM-DD
    time TEXT NOT NULL,                      -- HH:MM:SS
    wind_speed REAL,                         -- mph
    wind_gust REAL,                          -- mph
    wind_direction INTEGER,                  -- degrees (0-360)
    temperature REAL,                        -- Fahrenheit
    humidity REAL,                           -- percentage
    pressure REAL,                           -- inHg
    is_morning_hours INTEGER DEFAULT 0,      -- Boolean flag
    is_strong_wind_event INTEGER DEFAULT 0,  -- Boolean flag
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(datetime_local) ON CONFLICT REPLACE
);
```

**Key Operations**:
- `insert_wind_data()`: Store wind measurements with automatic flagging
- `get_wind_data()`: Retrieve data with filtering options
- `get_missing_dates()`: Identify data gaps
- `get_strong_wind_events()`: Query for strong wind events
- `get_data_summary()`: Generate statistics

**Data Processing Rules**:
1. Convert all timestamps to Morrison local time (America/Denver)
2. Flag records occurring during morning hours (6-8 AM)
3. Flag strong wind events (>15 mph during morning hours)
4. Validate wind speed ranges (0-200 mph)
5. Handle duplicate timestamps with replacement strategy

### 4. Wind Analysis (`analyzer.py`)
**Purpose**: Analyze wind patterns and identify wing foiling conditions

**Class**: `WindAnalyzer`

**Core Analysis Functions**:
- `detect_strong_wind_events()`: Identify qualifying wind events
- `analyze_daily_patterns()`: Calculate daily statistics
- `_categorize_event_strength()`: Classify wind intensity
- `get_event_summary()`: Generate summary metrics

**Wing Foiling Condition Categories**:
- **Strong Gear Day** (≥20 mph avg): Use smaller wing/board
- **Perfect Foiling** (15-19 mph avg): Ideal sustained winds
- **Too Light** (<15 mph avg): Below foiling minimum

**Event Strength Classification**:
- **Moderate**: 15-19 mph
- **Strong**: 20-29 mph  
- **Very Strong**: 30-39 mph
- **Extreme**: ≥40 mph

### 5. Dashboard Application (`app.py`)
**Purpose**: Streamlit web interface for data visualization and interaction

**Class**: `WindAnalyzerDashboard`

**Dashboard Layout**:
```
┌─────────────────────────────────────────────────────────┐
│ 🌪️ Morrison Wind Analyzer - Morrison, CO               │
├─────────────────────────────────────────────────────────┤
│ Data Collection Controls                                │
│ [Collect Yesterday] [Fill Missing Days] [Date Range]    │
├─────────────────────────────────────────────────────────┤
│ Data Status (Last 7 Days)                              │
│ ✅ Aug 6  ✅ Aug 5  ❌ Aug 4  ✅ Aug 3  ✅ Aug 2        │
├─────────────────────────────────────────────────────────┤
│ Key Metrics                                             │
│ Events: 5 | Strongest: 22.1 mph | Last: Aug 6          │
├─────────────────────────────────────────────────────────┤
│ Morning Wind Charts (6-8am)                            │
│ [Time Series] [Daily Averages] [Pattern Analysis]      │
├─────────────────────────────────────────────────────────┤
│ Wing Foiling Analysis                                   │
│ [Best Days] [Consistency] [Gear Recommendations]       │
├─────────────────────────────────────────────────────────┤
│ Data Tables                                             │
│ [Strong Events] [Recent Data] [Daily Summary] [Export] │
└─────────────────────────────────────────────────────────┘
```

**Key Dashboard Features**:

#### Data Collection Panel
- **Collect Yesterday**: Single-click data retrieval for previous day
- **Fill Missing Days**: Automatic gap detection and filling
- **Custom Date Range**: Manual date selection for historical data
- **Progress Indicators**: Real-time collection status

#### Visual Data Status
- **7-Day Calendar**: Color-coded data availability
- **Gap Detection**: Missing days highlighted in red
- **Data Coverage**: Percentage of complete days

#### Interactive Visualizations
- **Time Series Chart**: 5-minute wind speed measurements
- **Daily Average Chart**: Bar chart with wing foiling color coding
- **Strong Wind Events**: Red star markers for ≥15 mph events
- **Threshold Lines**: Visual reference for 15 mph foiling minimum

#### Wing Foiling Analysis
- **Best Average Day**: Highest sustained wind speeds
- **Most Consistent Day**: Best average-to-max wind ratio
- **Wind Speed Distribution**: Light/moderate/foiling breakdowns
- **Gear Recommendations**: Based on average wind conditions
- **Pattern Insights**: Foiling day frequency and trends

#### Data Tables
- **Strong Wind Events**: All ≥15 mph morning measurements
- **Recent Measurements**: Latest 50 wind readings
- **Daily Summary**: Historical patterns with color coding
- **Export Functions**: CSV downloads with filtering

### 6. Weather Correlation (Optional Enhancement)
**Purpose**: Advanced katabatic wind analysis using regional weather data

**Components**:
- `weather_collector.py`: Visual Crossing API integration
- `weather_analysis_summary.py`: Pattern correlation analysis
- Multi-location comparison (Morrison vs. Evergreen)
- Katabatic scoring system (0-10 scale)

**Katabatic Factors Analyzed**:
- Temperature inversion (Evergreen cooler than Morrison)
- Pressure gradient (Morrison higher pressure)
- Clear sky conditions (low cloud cover)
- Timing (peak katabatic hours)
- Wind activity levels

**Weather API Integration**:
- **Service**: Visual Crossing Weather API (recommended after analysis)
- **Coverage**: Morrison, CO (5,675 ft) and Evergreen, CO (7,220 ft)
- **Data Quality**: Hourly weather records with comprehensive parameters
- **Usage**: ~217 API calls for 11 days of dual-location data
- **Free Tier**: 1,000 records/day, 50+ years historical data

**Katabatic Scoring Methodology (0-10 scale)**:
1. **Temperature Inversion (0-3 pts)**: Evergreen cooler than Morrison
   - Strong inversion (< -2.0°C): 3 pts
   - Moderate inversion (-0.5 to -2.0°C): 2 pts
   - Weak inversion (< -0.5°C): 1 pt

2. **Pressure Gradient (0-2 pts)**: Morrison higher pressure than Evergreen
   - Strong gradient (> 1.0 mb): 2 pts
   - Moderate gradient (0.3-1.0 mb): 1 pt

3. **Clear Skies (0-2 pts)**: Low cloud cover for radiative cooling
   - Very clear (< 15%): 2 pts
   - Mostly clear (15-30%): 1 pt

4. **Timing (0-2 pts)**: Peak katabatic hours
   - Night hours (9PM-5AM): 2 pts
   - Transition hours: 1 pt

5. **Wind Activity (0-1 pt)**: Active winds (> 8 km/h)

**Key Discovery from Analysis**: Actual "good wind days" analyzed (June 29 & July 2, 2025) scored only 3.3/10 for katabatic potential, confirming they were synoptic weather patterns rather than true katabatic flows.

### 7. Timezone Management (`timezone_utils.py`)
**Purpose**: Accurate timezone handling for Morrison, Colorado

**Key Functions**:
- Morrison timezone handling (America/Denver with DST)
- UTC to local time conversion
- Morning hours detection (6-8 AM local)
- Date string formatting
- ISO8601 timestamp parsing

### 8. Data Export and Debugging
**Purpose**: Comprehensive data export for analysis and troubleshooting

**Export Types**:
- **Quick Export**: Standard CSV files with date filtering
- **Debug Export**: Multi-file comprehensive system state
- **Summary Export**: Text-based analysis reports

**Debug Export Files**:
- `*_raw_measurements.csv`: All wind data
- `*_morning_hours.csv`: 6-8 AM data only
- `*_strong_wind_events.csv`: ≥15 mph events
- `*_daily_summaries.csv`: Daily statistics
- `*_data_quality.csv`: Coverage analysis
- `*_config.json`: System configuration
- `*_database_stats.json`: Database metrics
- `*_summary.json`: Export overview

## Data Flow

### Collection Workflow
1. **User Trigger**: Dashboard button click or manual script execution
2. **API Request**: EcowittCollector builds and sends API request
3. **Data Processing**: Parse JSON, convert timezones, validate data
4. **Database Storage**: WindDatabase inserts records with automatic flagging
5. **Analysis**: WindAnalyzer processes patterns and generates insights
6. **Visualization**: Dashboard updates charts and tables

### Analysis Pipeline
1. **Data Retrieval**: Query database for date range and filters
2. **Morning Filtering**: Focus on 6-8 AM measurements
3. **Event Detection**: Identify ≥15 mph wind speeds
4. **Statistical Analysis**: Calculate daily averages, maximums, trends
5. **Categorization**: Classify wing foiling conditions
6. **Visualization**: Generate interactive charts and summaries

## Installation and Setup

### Prerequisites
- Python 3.9 or higher
- Ecowitt weather station with API access
- Valid API credentials (application key, API key, device MAC)

### Environment Configuration
```bash
# .env file requirements
ECOWITT_APPLICATION_KEY=your_app_key_here
ECOWITT_API_KEY=your_api_key_here  
ECOWITT_DEVICE_MAC=XX:XX:XX:XX:XX:XX
DATABASE_PATH=./data/wind_data.db
LOG_LEVEL=INFO
```

### Installation Steps
1. **Clone Repository**: Download application files
2. **Install Dependencies**: `pip install -r requirements.txt`
3. **Configure Environment**: Create `.env` file with API credentials
4. **Initialize Database**: Automatic on first run
5. **Test Setup**: Run `python setup.py` for validation
6. **Launch Dashboard**: `streamlit run app.py`

## Usage Patterns

### Daily Workflow
1. **Morning Routine**: Click "Collect Yesterday" to get previous day's data
2. **Review Dashboard**: Check data status and wind metrics
3. **Analyze Patterns**: Review charts for wing foiling conditions
4. **Plan Sessions**: Use gear recommendations for equipment selection

### Data Management
- **Weekly Maintenance**: Use "Fill Missing Days" to catch gaps
- **Export for Backup**: Regular CSV exports for data preservation
- **Quality Monitoring**: Review data status indicators

### Analysis Features
- **Wing Foiling Conditions**: Focus on average wind speeds
- **Event Tracking**: Monitor strong wind frequency
- **Trend Analysis**: Identify patterns over time
- **Gear Planning**: Equipment recommendations based on conditions

## Performance Characteristics

### Response Times
- **Dashboard Load**: < 2 seconds for 14 days of data
- **Data Collection**: 30-60 seconds per day of historical data
- **Chart Rendering**: < 1 second for interactive plots
- **Database Queries**: < 100ms for typical operations

### Data Capacity
- **Storage Efficiency**: ~2KB per day of 5-minute resolution data
- **Recommended Retention**: 90 days for pattern analysis
- **Database Size**: ~180KB for 3 months of data
- **Memory Usage**: ~50MB typical dashboard operation

### Scalability Limits
- **Single Station**: Designed for one weather station
- **Local Operation**: No cloud storage or multi-user support
- **Manual Triggers**: No automated data collection
- **Geographic Scope**: Morrison, CO timezone only

## Error Handling and Validation

### Data Validation
- **Wind Speed Range**: 0-200 mph validation
- **Timestamp Validation**: ISO8601 format checking
- **Required Fields**: datetime_utc, datetime_local, date
- **Duplicate Handling**: Replace existing records

### Error Recovery
- **API Failures**: Retry logic with exponential backoff
- **Database Corruption**: Automatic schema migration
- **Missing Data**: Gap detection and recovery procedures
- **Invalid Records**: Skip with warning log messages

### User Feedback
- **Success Messages**: Green status for successful operations
- **Warning Alerts**: Yellow indicators for data gaps
- **Error Notifications**: Red alerts for critical failures
- **Progress Indicators**: Real-time collection status

## Testing Framework

### Unit Tests
- **Database Operations**: 13 passing tests for WindDatabase
- **Data Collection**: API integration and parsing tests
- **Analysis Functions**: Wind pattern detection validation
- **Timezone Conversion**: Accuracy verification

### Integration Tests
- **End-to-End Workflow**: Full data collection to analysis
- **Dashboard Functionality**: UI component testing
- **API Integration**: Live API response handling
- **Export Functions**: File generation validation

### Test Execution
```bash
# Run all tests
pytest tests/

# Run specific test categories
pytest tests/test_database.py
pytest tests/test_collector.py
pytest tests/test_analyzer.py
```

## Security Considerations

### API Security
- **Credential Storage**: Environment variables only
- **Rate Limiting**: Respectful API usage patterns
- **HTTPS Enforcement**: Secure API communications
- **Key Rotation**: Support for credential updates

### Data Privacy
- **Local Storage**: No cloud data transmission
- **Personal Data**: Weather measurements only
- **Access Control**: Single-user local application
- **Data Retention**: User-controlled storage

## Future Enhancement Opportunities

### Phase 2 Features
- **Predictive Modeling**: Machine learning for wind forecasting
- **Weather Correlation**: NOAA data integration
- **Mobile Interface**: Responsive design for mobile devices
- **Real-time Monitoring**: Live wind condition alerts

### Advanced Analytics
- **Seasonal Patterns**: Long-term trend analysis
- **Wind Direction Analysis**: Directional pattern detection
- **Atmospheric Correlation**: Pressure and temperature relationships
- **Equipment Optimization**: Gear selection algorithms

### Integration Possibilities
- **Weather APIs**: Multiple data source correlation
- **Geographic Expansion**: Multi-location support
- **Cloud Storage**: Optional backup and sharing
- **Community Features**: Shared analysis and insights

## Development Guidelines

### Code Organization
- **Modular Design**: Separate concerns into focused modules
- **Configuration Management**: Centralized settings in config.py
- **Error Handling**: Comprehensive exception management
- **Logging**: Structured logging for debugging

### Best Practices
- **Type Hints**: Comprehensive function annotations
- **Documentation**: Inline comments and docstrings
- **Testing**: Unit test coverage for core functions
- **Validation**: Input sanitization and range checking

### Maintenance Requirements
- **Dependency Updates**: Regular package updates for security
- **API Monitoring**: Watch for Ecowitt API changes
- **Database Backup**: Regular SQLite file preservation
- **Log Management**: Periodic log file cleanup

### Development Environment Setup
```bash
# Clone repository
git clone <repository-url>
cd morrison-wind-analyzer

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env
# Edit .env with your Ecowitt credentials

# Test setup
python setup.py

# Launch dashboard
streamlit run app.py
```

### Recent Changes and Updates
**Latest Update**: July 4, 2025

**Major Changes**:
- ✅ **Wing Foiling Focus**: Color coding now based on average wind (not max wind)
- ✅ **Terminology Updates**: "Katabatic Events" → "Strong Wind Events" 
- ✅ **Gear Recommendations**: Based on sustained wind conditions
- ✅ **UI Improvements**: Color legend, better contrast, bold highlighting
- ✅ **Bug Fixes**: Method naming, parameter validation, class structure

**Color Scheme Evolution**:
- 🟥 **Strong Gear Day** (≥20 mph avg): Use smaller wing/board
- 🟨 **Perfect Foiling** (15-19 mph avg): Ideal conditions  
- ⬜ **Too Light** (<15 mph avg): Below foiling minimum

This specification provides a complete technical overview of the Morrison Wind Analyzer application as currently implemented, covering all major components, data flows, and operational characteristics necessary for understanding or rebuilding the system from scratch.
