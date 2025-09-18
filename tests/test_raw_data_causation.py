import os
import tempfile
import sqlite3
from datetime import datetime, timedelta
import pandas as pd

from raw_dashboard_analyzer import RawDataCausationAnalyzer, EXPECTED_MORNING_SLOTS


def _prepare_db():
    tmp = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
    path = tmp.name
    tmp.close()
    conn = sqlite3.connect(path)
    # Minimal schema subset
    conn.execute('''CREATE TABLE wind_data (
        datetime_local TEXT NOT NULL,
        datetime_utc TEXT,
        date TEXT NOT NULL,
        time TEXT,
        wind_speed REAL,
        wind_gust REAL,
        wind_direction INTEGER,
        temperature REAL,
        humidity REAL,
        pressure REAL,
        is_morning_hours INTEGER DEFAULT 0,
        is_strong_wind_event INTEGER DEFAULT 0,
        created_at TEXT
    )''')
    conn.execute('''CREATE TABLE wind_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        duration_minutes INTEGER NOT NULL,
        avg_speed REAL NOT NULL,
        max_speed REAL NOT NULL,
        min_speed REAL NOT NULL,
        consistency_score REAL NOT NULL,
        quality_rating TEXT NOT NULL,
        session_type TEXT NOT NULL,
        gear_recommendation TEXT,
        created_at TEXT
    )''')
    conn.execute('''CREATE TABLE weather_data (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        location_key TEXT,
        location_name TEXT,
        datetime TEXT,
        temp_c REAL,
        pressure_mb REAL,
        humidity REAL,
        windspeed_kph REAL,
        winddir REAL,
        cloudcover REAL,
        solarradiation REAL,
        conditions TEXT,
        is_forecast INTEGER,
        forecast_type TEXT,
        created_at TEXT
    )''')
    conn.commit()
    return path, conn


def _insert_rows(conn, table, rows, cols):
    placeholders = ','.join(['?'] * len(cols))
    conn.executemany(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({placeholders})", rows)
    conn.commit()


def test_happy_path_metrics():
    path, conn = _prepare_db()
    base_date = datetime(2025, 7, 10)
    date_str = base_date.strftime('%Y-%m-%d')
    prev_str = (base_date - timedelta(days=1)).strftime('%Y-%m-%d')
    # Insert complete morning 5-min slots (24 or 25 depending on hour window). Use threshold 06-08 => 25 slots.
    rows = []
    for i in range(EXPECTED_MORNING_SLOTS):
        ts = base_date.replace(hour=6, minute=0) + timedelta(minutes=5 * i)
        if ts.hour >= 8:
            break
        wind = 16.0 if i % 3 == 0 else 14.0
        rows.append((ts.isoformat(), ts.isoformat(), date_str, ts.strftime('%H:%M:%S'), wind, wind + 2, 180, None, None, None, 1, 1 if wind >= 15 else 0, datetime.utcnow().isoformat()))
    _insert_rows(conn, 'wind_data', rows, [
        'datetime_local','datetime_utc','date','time','wind_speed','wind_gust','wind_direction','temperature','humidity','pressure','is_morning_hours','is_strong_wind_event','created_at'
    ])
    # Session
    _insert_rows(conn, 'wind_sessions', [(
        date_str,'06:10:00','07:40:00',90,15.5,20.0,12.0,0.8,'good','morning','4m wing',datetime.utcnow().isoformat()
    )],[
        'date','start_time','end_time','duration_minutes','avg_speed','max_speed','min_speed','consistency_score','quality_rating','session_type','gear_recommendation','created_at'
    ])
    # Overnight weather (prev 23 + 0..6) both locations
    wrows = []
    hours = [23]+list(range(0,7))
    for h in hours:
        dt = (base_date - timedelta(days=1)).replace(hour=23) if h == 23 else base_date.replace(hour=h)
        for loc, base_temp in [('morrison', 12.0), ('evergreen', 9.5)]:
            wrows.append((loc, loc, dt.strftime('%Y-%m-%d %H:00:00'), base_temp - (h-23 if h>23 else 0)*0.2, 850.0 + h, 50.0, 5.0, 180.0, 20.0, 100.0, 'Clear', 0, None, datetime.utcnow().isoformat()))
    _insert_rows(conn, 'weather_data', wrows, [
        'location_key','location_name','datetime','temp_c','pressure_mb','humidity','windspeed_kph','winddir','cloudcover','solarradiation','conditions','is_forecast','forecast_type','created_at'
    ])

    analyzer = RawDataCausationAnalyzer(db_path=path)
    wind_metrics = analyzer.get_morning_wind_metrics(date_str, date_str)
    assert not wind_metrics.empty
    overnight = analyzer.get_overnight_metrics(date_str, date_str)
    merged = analyzer.merge_day_level(analyzer.classify_good_wind_days(wind_metrics), overnight)
    assert merged.iloc[0]['category'] in {'solid','epic','good','marginal','light'}
    assert merged.iloc[0]['strong_minutes'] > 0


def test_missing_evergreen_differential_null():
    path, conn = _prepare_db()
    base_date = datetime(2025, 7, 11)
    date_str = base_date.strftime('%Y-%m-%d')
    # Minimal wind row
    ts = base_date.replace(hour=6, minute=0)
    _insert_rows(conn, 'wind_data', [(
        ts.isoformat(), ts.isoformat(), date_str, ts.strftime('%H:%M:%S'), 10.0, 12.0, 170, None, None, None, 1, 0, datetime.utcnow().isoformat()
    )],[
        'datetime_local','datetime_utc','date','time','wind_speed','wind_gust','wind_direction','temperature','humidity','pressure','is_morning_hours','is_strong_wind_event','created_at'
    ])
    # Only Morrison overnight
    prev_str = (base_date - timedelta(days=1)).strftime('%Y-%m-%d')
    for h in [23,0,1]:
        dt = (base_date - timedelta(days=1)).replace(hour=23) if h == 23 else base_date.replace(hour=h)
        _insert_rows(conn, 'weather_data', [(
            'morrison','morrison', dt.strftime('%Y-%m-%d %H:00:00'), 11.0, 850.0, 40.0, 3.0, 190.0, 25.0, 90.0, 'Clear',0,None,datetime.utcnow().isoformat()
        )],[
            'location_key','location_name','datetime','temp_c','pressure_mb','humidity','windspeed_kph','winddir','cloudcover','solarradiation','conditions','is_forecast','forecast_type','created_at'
        ])
    analyzer = RawDataCausationAnalyzer(db_path=path)
    overnight = analyzer.get_overnight_metrics(date_str, date_str)
    assert pd.isna(overnight.iloc[0]['min_temp_differential_c'])


def test_incomplete_morning_quality_flag():
    path, conn = _prepare_db()
    base_date = datetime(2025, 7, 12)
    date_str = base_date.strftime('%Y-%m-%d')
    # Only a few slots
    for i in range(3):
        ts = base_date.replace(hour=6, minute=0) + timedelta(minutes=5 * i)
        _insert_rows(conn, 'wind_data', [(
            ts.isoformat(), ts.isoformat(), date_str, ts.strftime('%H:%M:%S'), 13.0, 15.0, 200, None, None, None, 1, 0, datetime.utcnow().isoformat()
        )],[
            'datetime_local','datetime_utc','date','time','wind_speed','wind_gust','wind_direction','temperature','humidity','pressure','is_morning_hours','is_strong_wind_event','created_at'
        ])
    analyzer = RawDataCausationAnalyzer(db_path=path)
    wind = analyzer.get_morning_wind_metrics(date_str, date_str)
    assert wind.iloc[0]['data_quality'] == 'incomplete'
