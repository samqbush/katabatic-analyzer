# Development Setup & Troubleshooting

## 🛠 **Development Setup**

### **Environment Setup**
```bash
# Clone repository
git clone <repository-url>
cd morrison-wind-analyzer

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On macOS/Linux
# venv\Scripts\activate   # On Windows

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env
# Edit .env with your Ecowitt credentials
```

### **Configuration Files**
- **`.env`**: API credentials and configuration
- **`config.py`**: Analysis settings and thresholds
- **`timezone_utils.py`**: Morrison timezone handling

### **Database Structure**
```sql
CREATE TABLE wind_data (
    id INTEGER PRIMARY KEY,
    datetime_utc TEXT,
    datetime_local TEXT,
    date TEXT,
    time TEXT,
    wind_speed REAL,
    wind_gust REAL,
    wind_direction REAL,
    temperature REAL,
    humidity REAL,
    pressure REAL,
    is_morning_hours INTEGER,
    is_strong_wind_event INTEGER,
    created_at TEXT
);
```

## 🚀 **Running the Application**

### **Start Dashboard**
```bash
streamlit run app.py
```

### **Data Collection Scripts**
```bash
# Test API connection
python test_api.py

# Analyze specific patterns
python analyze_wind_events.py

# Reset database (caution!)
python reset_database.py
```

## 🐛 **Common Issues & Fixes**

### **Dashboard Errors**

**AttributeError: Missing method**
```
# Fixed by ensuring all render methods are properly defined
# Check that class methods match the calls in _render_main_content()
```

**TypeError: Invalid parameter**
```
# Fixed by using correct method signatures
# get_wind_data() uses start_date/end_date, not limit parameter
```

**ImportError: Module not found**
```bash
# Ensure virtual environment is activated
source venv/bin/activate
pip install -r requirements.txt
```

### **Data Collection Issues**

**API Connection Failed**
```bash
# Check .env file credentials
# Test API with: python test_api.py
# Verify internet connection
```

**No Data Collected**
```bash
# Check date range (API has historical limits)
# Verify timezone calculations
# Check database permissions
```

**Missing Morning Data**
```bash
# Ensure data collection covers 6-8 AM Morrison time
# Check timezone_utils.py calculations
# Verify is_morning_hours logic in analyzer.py
```

### **Database Issues**

**Database Locked**
```bash
# Close any open connections
# Restart application
# Check file permissions on data/ directory
```

**Corrupt Database**
```bash
# Backup existing data if possible
# Run: python reset_database.py
# Re-collect data
```

## 🔧 **Development Tools**

### **Testing**
```bash
# Foundation tests
python test_foundation.py

# Chart functionality
python test_charts.py

# Database operations
python -m pytest tests/
```

### **Data Validation**
```bash
# Diagnose data issues
python diagnose_data.py

# Export for analysis
python export_summary.py
```

### **Code Quality**
- Follow PEP 8 style guidelines
- Use type hints where appropriate
- Add docstrings to new functions
- Test thoroughly before committing

## 📁 **File Structure**

```
morrison-wind-analyzer/
├── app.py                    # Main Streamlit dashboard
├── analyzer.py               # Wind pattern analysis
├── database.py               # SQLite database operations
├── data_collector.py         # Ecowitt API integration
├── config.py                # Configuration settings
├── timezone_utils.py        # Morrison timezone handling
├── requirements.txt         # Python dependencies
├── .env.example            # Environment template
├── data/                   # Database storage
│   └── wind_data.db        # SQLite database
├── docs/                   # Documentation
│   ├── wing-foiling-guide.md
│   ├── changelog.md
│   └── api-docs/           # API documentation
└── tests/                  # Unit tests
    ├── test_analyzer.py
    ├── test_collector.py
    └── test_database.py
```

## 🏗 **Architecture Notes**

### **Data Flow**
1. **Collection**: Ecowitt API → data_collector.py
2. **Storage**: database.py → SQLite
3. **Analysis**: analyzer.py → patterns & insights
4. **Display**: app.py → Streamlit dashboard

### **Key Components**
- **WindDatabase**: Data storage and retrieval
- **EcowittCollector**: API integration
- **WindAnalyzer**: Pattern analysis and insights
- **WindAnalyzerDashboard**: UI and visualization

### **Configuration**
- **ANALYSIS_CONFIG**: Wind thresholds and time windows
- **DISPLAY_CONFIG**: Chart heights and UI settings
- **API_CONFIG**: Ecowitt credentials and endpoints

This setup ensures reliable development and easy troubleshooting of the Morrison Wind Analyzer system.
