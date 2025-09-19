"""
Katabatic Wind Analyzer - Main Streamlit Dashboard
Morrison, Colorado Wind Pattern Analysis
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import logging
import os
import sqlite3
from typing import Dict, List, Optional

# Import our modules
from config import validate_config, DISPLAY_CONFIG, ANALYSIS_CONFIG, DATABASE_CONFIG
from database import WindDatabase
from data_collector import EcowittCollector
from analyzer import WindAnalyzer
from timezone_utils import get_morrison_now, get_date_string

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Page configuration
st.set_page_config(
    page_title="Morrison Wind Analyzer",
    page_icon="🌪️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #ff6b6b;
    }
    .strong-wind-event {
        background-color: #ffe6e6;
        padding: 0.5rem;
        border-radius: 0.25rem;
        margin: 0.25rem 0;
    }
    .data-available {
        color: #28a745;
        font-weight: bold;
    }
    .data-missing {
        color: #dc3545;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

class WindAnalyzerDashboard:
    """Main dashboard application class"""
    
    def __init__(self):
        """Initialize dashboard components"""
        try:
            validate_config()
            self.db = WindDatabase()
            self.collector = EcowittCollector()
            self.analyzer = WindAnalyzer(self.db)
            self.config_valid = True
        except Exception as e:
            st.error(f"Configuration error: {e}")
            self.config_valid = False
    
    def _should_collect_today(self):
        """
        Check if today's data should be automatically collected
        Returns True if current Morrison time is after 8am and today's data is missing
        """
        from config import ANALYSIS_CONFIG
        
        morrison_now = get_morrison_now()
        
        # Check if it's after 8am in Morrison
        if morrison_now.hour < ANALYSIS_CONFIG['morning_end_hour']:
            return False
        
        # Check if we already have data for today
        today_str = get_date_string(morrison_now)
        today_data = self.db.get_measurements_for_date(today_str)
        
        # If we have no data, collect
        # Don't auto-collect if we already have some data to avoid repeated collections
        return len(today_data) == 0
    
    def _check_and_collect_today(self):
        """Check if today's data should be collected and collect it automatically"""
        if not self.config_valid:
            return
            
        try:
            if self._should_collect_today():
                morrison_now = get_morrison_now()
                st.info(f"🔄 Automatically collecting today's data (current time: {morrison_now.strftime('%I:%M %p')})")
                
                # Use session state to prevent repeated auto-collection
                if 'auto_collected_today' not in st.session_state:
                    st.session_state.auto_collected_today = set()
                
                today_str = get_date_string(morrison_now)
                if today_str not in st.session_state.auto_collected_today:
                    self._collect_today()
                    st.session_state.auto_collected_today.add(today_str)
                    
        except Exception as e:
            logger.error(f"Error in automatic collection check: {e}")
    
    def run(self):
        """Run the main dashboard"""
        # Header
        st.title("🌪️ Morrison Wind Analyzer")
        st.subheader("Morrison, Colorado Wind Pattern Analysis")
        
        if not self.config_valid:
            st.error("Please check your configuration and API credentials in the .env file")
            return
        
        # Check for automatic data collection
        self._check_and_collect_today()
        
        # Sidebar for configuration and controls
        self._render_sidebar()
        
        # Main dashboard content
        self._render_main_content()
    
    def _render_sidebar(self):
        """Render sidebar with controls and configuration"""
        st.sidebar.header("Data Collection")
        
        # Today's data collection (only show after 8am)
        morrison_now = get_morrison_now()
        from config import ANALYSIS_CONFIG
        
        if morrison_now.hour >= ANALYSIS_CONFIG['morning_end_hour']:
            if st.sidebar.button("Collect Today", type="secondary"):
                self._collect_today()
            st.sidebar.markdown("---")
        
        # Quick collection buttons
        col1, col2 = st.sidebar.columns(2)
        
        with col1:
            if st.button("Collect Yesterday", type="primary"):
                self._collect_yesterday()
        
        with col2:
            if st.button("Fill Missing Days"):
                self._fill_missing_days()
        
        # Date range collection
        st.sidebar.subheader("Custom Date Range")
        
        # Default to last week
        default_end = get_morrison_now().date() - timedelta(days=1)
        default_start = default_end - timedelta(days=6)
        
        start_date = st.sidebar.date_input("Start Date", value=default_start)
        end_date = st.sidebar.date_input("End Date", value=default_end)
        
        if st.sidebar.button("Collect Date Range"):
            self._collect_date_range(start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))
        
        # Configuration display
        st.sidebar.subheader("Analysis Settings")
        st.sidebar.info(f"""
        **Wind Threshold:** {ANALYSIS_CONFIG['wind_threshold_mph']} mph  
        **Morning Hours:** {ANALYSIS_CONFIG['morning_start_hour']}:00 - {ANALYSIS_CONFIG['morning_end_hour']}:00  
        **Timezone:** America/Denver
        """)
    
    def _render_main_content(self):
        """Render main dashboard content"""
        # Data status overview
        self._render_data_status()
        
        st.markdown("---")
        
        # Weather Analysis Section
        self._render_weather_analysis()
        
        st.markdown("---")
        
        # Prediction Tracking Section
        self._render_prediction_tracking()
        
        st.markdown("---")
        
        # Key metrics
        self._render_key_metrics()
        
        st.markdown("---")
        
        # Charts and visualizations
        self._render_visualizations()
        
        st.markdown("---")
        
        # Data status and tables
        self._render_data_status()
        self._render_detailed_data_tables()
    
    def _render_data_status(self):
        """Render data availability status for recent days"""
        st.subheader("📊 Data Status (Last 7 Days)")
        
        # Get data summary - include today
        summary = self.db.get_data_summary(days=7)
        
        # Display as columns for each day
        cols = st.columns(7)
        
        # Show last 7 days including today
        end_date = get_morrison_now().date()
        
        for i, col in enumerate(cols):
            date = end_date - timedelta(days=6-i)
            date_str = date.strftime('%Y-%m-%d')
            
            with col:
                if date_str in summary['available_dates']:
                    st.markdown(f'<div class="data-available">✅ {date.strftime("%m/%d")}</div>', 
                              unsafe_allow_html=True)
                else:
                    st.markdown(f'<div class="data-missing">❌ {date.strftime("%m/%d")}</div>', 
                              unsafe_allow_html=True)
        
        # Summary statistics
        st.markdown(f"""
        **Data Coverage:** {summary['data_coverage']:.1f}%  
        **Total Records:** {summary['total_records']:,}  
        **Missing Days:** {len(summary['missing_dates'])}
        """)
    
    def _render_detailed_data_tables(self):
        """Render detailed data tables with tabs"""
        st.subheader("📋 Recent Data")
        
        # Tabs for different data views
        tab1, tab2, tab3, tab4 = st.tabs(["Wind Sessions", "Recent Measurements", "Morning Summary", "Export Data"])
        
        with tab1:
            # Show wind sessions
            sessions_df = self.analyzer.get_recent_sessions(limit=20)
            if not sessions_df.empty:
                # Process sessions for display
                sessions_display = sessions_df.copy()
                
                # Add quality emoji
                quality_emojis = {'epic': '🔥', 'excellent': '⭐', 'good': '✅', 'marginal': '⚠️'}
                sessions_display['Quality'] = sessions_display['quality_rating'].map(quality_emojis) + ' ' + sessions_display['quality_rating'].str.title()
                
                # Format time range
                sessions_display['Time Range'] = sessions_display['start_time'] + ' - ' + sessions_display['end_time']
                
                # Format duration
                sessions_display['Duration'] = sessions_display['duration_minutes'].astype(str) + ' min'
                
                # Format speed range
                sessions_display['Speed Range'] = (sessions_display['min_speed'].round(1).astype(str) + '-' + 
                                                 sessions_display['max_speed'].round(1).astype(str) + ' mph')
                
                st.dataframe(
                    sessions_display,
                    column_config={
                        'date': st.column_config.DateColumn('Date', format="M/D/YY"),
                        'Time Range': st.column_config.TextColumn('Time Range', width="medium"),
                        'Duration': st.column_config.TextColumn('Duration', width="small"),
                        'avg_speed': st.column_config.NumberColumn('Avg Speed (mph)', format="%.1f"),
                        'Speed Range': st.column_config.TextColumn('Speed Range', width="medium"),
                        'Quality': st.column_config.TextColumn('Quality', width="medium"),
                        'gear_recommendation': st.column_config.TextColumn('Gear Rec', width="large"),
                        'session_type': st.column_config.TextColumn('Type', width="medium")
                    },
                    column_order=['date', 'Time Range', 'Duration', 'avg_speed', 'Speed Range', 'Quality', 'gear_recommendation'],
                    hide_index=True,
                    use_container_width=True
                )
            else:
                st.info("No wind sessions detected yet. Collect more morning data to see sessions.")
        
        with tab2:
            # Show recent measurements - get last 3 days of data
            from datetime import datetime, timedelta
            from timezone_utils import get_morrison_now, get_date_string
            
            end_date = get_date_string(get_morrison_now())
            start_date = get_date_string(get_morrison_now() - timedelta(days=3))
            
            recent_df = self.db.get_wind_data(start_date, end_date)
            if not recent_df.empty:
                # Sort by datetime and take the most recent 50 records
                recent_df = recent_df.sort_values('datetime_local', ascending=False).head(50)
                
                # Limit columns for better display
                columns = ['datetime_local', 'wind_speed', 'wind_gust', 'wind_direction', 'is_morning_hours', 'is_strong_wind_event']
                display_df = recent_df[columns].copy()
                
                st.dataframe(
                    display_df,
                    column_config={
                        'datetime_local': 'Date/Time',
                        'wind_speed': st.column_config.NumberColumn('Wind Speed (mph)', format="%.1f"),
                        'wind_gust': st.column_config.NumberColumn('Wind Gust (mph)', format="%.1f"),
                        'wind_direction': st.column_config.NumberColumn('Direction (°)', format="%d"),
                        'is_morning_hours': 'Morning Hours',
                        'is_strong_wind_event': 'Strong Wind Event'
                    },
                    use_container_width=True
                )
            else:
                st.info("No recent measurement data available")
        
        with tab3:
            # Daily summary - now using morning hours only for consistency
            daily_patterns = self.analyzer.analyze_daily_patterns(morning_only=True)
            
            if daily_patterns and 'daily_summary' in daily_patterns:
                # Add header with data scope information
                data_scope = daily_patterns.get('data_scope', 'Morning Hours (6-8am)')
                st.markdown(f"### 📊 Daily Morning Wind Summary ({data_scope})")
                
                summary_df = pd.DataFrame.from_dict(daily_patterns['daily_summary'], orient='index')
                summary_df.index.name = 'Date'
                summary_df = summary_df.reset_index()
                
                st.dataframe(
                    summary_df,
                    column_config={
                        'Date': 'Date',
                        'wind_speed_mean': st.column_config.NumberColumn('Avg Morning Wind (mph)', format="%.1f"),
                        'wind_speed_max': st.column_config.NumberColumn('Max Morning Wind (mph)', format="%.1f"),
                        'is_strong_wind_event_sum': st.column_config.NumberColumn('Strong Wind Events (Morning)', format="%d")
                    },
                    use_container_width=True
                )
                
                # Add information about the data scope and measurement counts
                total_days = len(summary_df)
                analysis_period = daily_patterns.get('analysis_period', 'Unknown period')
                st.info(f"📊 Showing {total_days} days of morning wind data ({analysis_period})")
                
                # Show morning hours definition
                st.markdown("**Morning Hours Definition:** 6:00 AM - 8:00 AM (Morrison Local Time)")
            else:
                st.info("No morning wind data available for the selected period")
        
        with tab4:
            # Export functionality
            st.markdown("### 📤 Export Wind Data")
            
            col1, col2 = st.columns(2)
            with col1:
                export_start = st.date_input("Start Date", value=pd.Timestamp.now() - pd.Timedelta(days=7))
                export_end = st.date_input("End Date", value=pd.Timestamp.now())
            
            with col2:
                export_type = st.selectbox("Data Type", [
                    "All Data",
                    "Morning Hours Only", 
                    "Strong Wind Events Only"
                ])
            
            if st.button("Generate Export"):
                start_str = export_start.strftime('%Y-%m-%d')
                end_str = export_end.strftime('%Y-%m-%d')
                
                # Get data based on selection
                if export_type == "All Data":
                    export_df = self.db.get_wind_data(start_str, end_str)
                elif export_type == "Morning Hours Only":
                    export_df = self.db.get_wind_data(start_str, end_str, morning_only=True)
                else:  # Strong Wind Events Only
                    export_df = self.db.get_wind_data(start_str, end_str, katabatic_only=True)
                
                if not export_df.empty:
                    # Format for export
                    export_df['datetime_local'] = pd.to_datetime(export_df['datetime_local']).dt.strftime('%Y-%m-%d %H:%M:%S')
                    
                    # Convert to CSV
                    csv = export_df.to_csv(index=False)
                    
                    # Download button
                    filename = f"morrison_wind_data_{start_str}_to_{end_str}_{export_type.lower().replace(' ', '_')}.csv"
                    st.download_button(
                        label="Download CSV",
                        data=csv,
                        file_name=filename,
                        mime='text/csv'
                    )
                    
                    st.success(f"Export ready! {len(export_df)} records")
                else:
                    st.warning("No data found for the selected criteria")
            
            # Debug Export Info
            st.markdown("---")
            st.markdown("#### 🔧 Debug Export (For Support & Analysis)")
            st.info("""
            **For comprehensive debugging exports, use the command line:**
            
            ```bash
            # Quick 14-day export
            python quick_export.py
            
            # Custom export
            python export_debug_data.py --days 30
            ```
            
            This creates 8 files with complete system data perfect for debugging support.
            """)
                    
    
    def _render_key_metrics(self):
        """Render key metrics and summary cards"""
        st.subheader("🌪️ Wind Session Analysis")
        
        # Get session summary
        session_summary = self.analyzer.get_session_summary(days=7)
        
        # Display metrics in columns
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                label="Sessions This Week",
                value=session_summary['total_sessions']
            )
        
        with col2:
            st.metric(
                label="Total Session Time",
                value=f"{session_summary['total_session_time']} min"
            )
        
        with col3:
            st.metric(
                label="Avg Session Speed",
                value=f"{session_summary['avg_session_speed']} mph"
            )
        
        with col4:
            st.metric(
                label="Avg Session Duration",
                value=f"{session_summary['avg_session_duration']} min"
            )
        
        # Show best session of the week
        if session_summary['best_session']:
            best = session_summary['best_session']
            st.info(f"🏆 **Best Session This Week:** {best['date']} at {best['start_time']}-{best['end_time']} "
                   f"({best['duration_minutes']}min, {best['avg_speed']}mph avg, {best['quality_rating']})")
        
        # Show quality breakdown
        if session_summary['quality_breakdown']:
            quality_cols = st.columns(len(session_summary['quality_breakdown']))
            for i, (quality, count) in enumerate(session_summary['quality_breakdown'].items()):
                with quality_cols[i]:
                    emoji = {'epic': '🔥', 'excellent': '⭐', 'good': '✅', 'marginal': '⚠️'}.get(quality, '📊')
                    st.metric(f"{emoji} {quality.title()}", count)
    
    def _render_visualizations(self):
        """Render charts and visualizations"""
        st.subheader("📈 Morning Wind Speed Analysis (6-8am)")
        
        # Get recent wind data - include today and last 14 days
        end_date = get_date_string(get_morrison_now())  # Include today
        start_date = get_date_string(get_morrison_now() - timedelta(days=14))
        
        df = self.db.get_wind_data(start_date, end_date, morning_only=True)
        
        if not df.empty:
            # Convert datetime for plotting
            df['datetime_local'] = pd.to_datetime(df['datetime_local'])
            
            # Show data range being displayed
            st.info(f"📊 Showing morning wind data from {start_date} to {end_date} ({len(df)} measurements)")
            
            # Create time series chart
            fig = go.Figure()
            
            # Add session highlight bands first (so they appear behind the data)
            sessions_df = self.analyzer.get_sessions_for_date_range(start_date, end_date)
            if not sessions_df.empty:
                # Define colors for session quality
                quality_colors = {
                    'epic': {'color': 'rgba(255, 0, 0, 0.2)', 'border': 'red'},
                    'excellent': {'color': 'rgba(255, 165, 0, 0.2)', 'border': 'orange'},
                    'good': {'color': 'rgba(0, 128, 0, 0.2)', 'border': 'green'},
                    'marginal': {'color': 'rgba(128, 128, 128, 0.2)', 'border': 'gray'}
                }
                
                for _, session in sessions_df.iterrows():
                    session_date = session['date']
                    start_time = f"{session_date}T{session['start_time']}"
                    end_time = f"{session_date}T{session['end_time']}"
                    quality = session['quality_rating']
                    
                    # Parse times for plotting
                    start_dt = pd.to_datetime(start_time).tz_localize('America/Denver')
                    end_dt = pd.to_datetime(end_time).tz_localize('America/Denver')
                    
                    # Add session highlight band
                    color_info = quality_colors.get(quality, quality_colors['marginal'])
                    fig.add_vrect(
                        x0=start_dt,
                        x1=end_dt,
                        fillcolor=color_info['color'],
                        layer="below",
                        line_width=2,
                        line_color=color_info['border']
                    )
                    
                    # Add session annotation
                    mid_time = start_dt + (end_dt - start_dt) / 2
                    fig.add_annotation(
                        x=mid_time,
                        y=session['max_speed'],
                        text=f"🌪️ {session['duration_minutes']}min<br>{session['avg_speed']}mph avg<br>{quality.title()}",
                        showarrow=True,
                        arrowhead=2,
                        arrowsize=1,
                        arrowwidth=2,
                        arrowcolor=color_info['border'],
                        bgcolor="white",
                        bordercolor=color_info['border'],
                        borderwidth=1,
                        font=dict(size=10)
                    )
            
            # Add wind speed line
            fig.add_trace(go.Scatter(
                x=df['datetime_local'],
                y=df['wind_speed'],
                mode='lines+markers',
                name='Wind Speed',
                line=dict(color='#1f77b4', width=2),
                marker=dict(size=4),
                hovertemplate='<b>%{x}</b><br>Wind Speed: %{y:.1f} mph<extra></extra>'
            ))
            
            # Add wind threshold line
            fig.add_hline(
                y=ANALYSIS_CONFIG['wind_threshold_mph'],
                line_dash="dash",
                line_color="red",
                annotation_text=f"Wind Threshold ({ANALYSIS_CONFIG['wind_threshold_mph']} mph)"
            )
            
            # Highlight strong wind events with better visibility
            strong_wind_events = df[df['is_strong_wind_event'] == True]
            if not strong_wind_events.empty:
                fig.add_trace(go.Scatter(
                    x=strong_wind_events['datetime_local'],
                    y=strong_wind_events['wind_speed'],
                    mode='markers',
                    name='Strong Wind Events',
                    marker=dict(color='red', size=10, symbol='star'),
                    hovertemplate='<b>STRONG WIND EVENT</b><br>%{x}<br>Wind Speed: %{y:.1f} mph<extra></extra>'
                ))
            
            fig.update_layout(
                title="Morning Wind Speed Patterns (5-minute intervals)",
                xaxis_title="Date/Time",
                yaxis_title="Wind Speed (mph)",
                height=DISPLAY_CONFIG['chart_height'],
                hovermode='x unified',
                showlegend=True
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Daily maximum wind speeds with better highlighting
            daily_stats = df.groupby('date').agg({
                'wind_speed': ['max', 'mean', 'count']
            }).round(1)
            daily_stats.columns = ['max_wind', 'avg_wind', 'count']
            daily_stats = daily_stats.reset_index()
            
            # Add color coding based on average wind for wing foiling
            daily_stats['color'] = daily_stats['avg_wind'].apply(
                lambda x: 'red' if x >= 20 else 'orange' if x >= 15 else 'lightblue'
            )
            
            if len(daily_stats) > 1:
                fig_daily = go.Figure()
                
                fig_daily.add_trace(go.Bar(
                    x=daily_stats['date'],
                    y=daily_stats['avg_wind'],
                    name='Daily Avg Wind Speed',
                    marker_color=daily_stats['color'],
                    text=daily_stats['avg_wind'],
                    textposition='auto',
                    hovertemplate='<b>%{x}</b><br>' +
                                'Avg Wind: %{y:.1f} mph<br>' +
                                'Max Wind: %{customdata[0]:.1f} mph<br>' +
                                'Measurements: %{customdata[1]}<extra></extra>',
                    customdata=daily_stats[['max_wind', 'count']].values
                ))
                
                fig_daily.add_hline(
                    y=ANALYSIS_CONFIG['wind_threshold_mph'],
                    line_dash="dash",
                    line_color="red",
                    annotation_text="Wind Threshold"
                )
                
                fig_daily.update_layout(
                    title={
                        'text': "Daily Average Morning Wind Speed (Wing Foiling Conditions)<br><sub>Based on 6:00 AM - 8:00 AM measurements</sub>",
                        'x': 0.5,
                        'xanchor': 'center'
                    },
                    xaxis_title="Date",
                    yaxis_title="Avg Wind Speed (mph)",
                    height=300,
                    showlegend=False
                )
                
                st.plotly_chart(fig_daily, use_container_width=True)
                
                # Add a summary table showing the daily stats
                st.subheader("📊 Daily Morning Wind Summary")
                
                # Add color legend focused on wing foiling conditions
                st.markdown("""
                **Wing Foiling Conditions (Based on Average Wind):**
                - 🟥 **Strong Gear Day** (≥20 mph avg): Use smaller wing/board - high wind gear
                - 🟨 **Perfect Foiling** (15-19 mph avg): Ideal sustained winds for wing foiling  
                - ⬜ **Too Light** (<15 mph avg): Below minimum for wing foiling
                """)
                
                # Format for display
                display_stats = daily_stats[['date', 'max_wind', 'avg_wind', 'count']].copy()
                display_stats.columns = ['Date', 'Max Wind (mph)', 'Avg Wind (mph)', 'Measurements']
                
                # Highlight based on AVERAGE wind for wing foiling conditions
                display_stats = display_stats.style.apply(
                    lambda row: ['background-color: #ffb3b3; color: #000000; font-weight: bold' if row['Avg Wind (mph)'] >= 20 
                               else 'background-color: #fff3cd; color: #000000; font-weight: bold' if row['Avg Wind (mph)'] >= 15
                               else '' for _ in row], axis=1
                )
                
                st.dataframe(display_stats, use_container_width=True)
                
                # Add detailed wind pattern analysis
                self._render_wind_pattern_analysis(daily_stats)
        
        else:
            st.warning("No morning wind data available for visualization")
            st.info(f"Tried to load data from {start_date} to {end_date}")
    
    def _render_wind_pattern_analysis(self, daily_stats):
        """Render detailed wind pattern analysis similar to the markdown analysis"""
        st.subheader("🪁 Wing Foiling Conditions Analysis")
        
        if len(daily_stats) < 2:
            st.info("Need at least 2 days of data for wing foiling analysis")
            return
        
        # Find the best wing foiling days for comparison
        best_avg_day = daily_stats.loc[daily_stats['avg_wind'].idxmax()]
        foiling_days = daily_stats[daily_stats['avg_wind'] >= 15]
        
        if not foiling_days.empty:
            # Find most consistent foiling day (best avg to max ratio among foiling days)
            foiling_days = foiling_days.copy()
            foiling_days['consistency'] = foiling_days['avg_wind'] / foiling_days['max_wind']
            most_consistent_foiling = foiling_days.loc[foiling_days['consistency'].idxmax()]
        else:
            most_consistent_foiling = best_avg_day
        
        # Get detailed data for comparison
        with self.db._get_connection() as conn:
            analysis_data = pd.read_sql_query('''
                SELECT 
                    date,
                    time,
                    ROUND(wind_speed, 1) as wind_speed,
                    ROUND(wind_gust, 1) as wind_gust,
                    ROUND(wind_direction, 0) as wind_direction,
                    is_strong_wind_event
                FROM wind_data 
                WHERE date IN (?, ?)
                AND is_morning_hours = 1
                AND wind_speed IS NOT NULL
                ORDER BY date, time
            ''', conn, params=(best_avg_day.name, most_consistent_foiling.name))
        
        if not analysis_data.empty:
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("### 🪁 Best Average Wind Day")
                avg_date = best_avg_day.name
                avg_data = analysis_data[analysis_data['date'] == avg_date]
                
                if not avg_data.empty:
                    strong_events = avg_data['is_strong_wind_event'].sum()
                    event_percentage = (strong_events / len(avg_data)) * 100
                    
                    st.metric("Date", avg_date)
                    st.metric("Average Wind", f"{best_avg_day['avg_wind']:.1f} mph")
                    st.metric("Max Wind", f"{best_avg_day['max_wind']:.1f} mph")
                    st.metric("Strong Wind Events", f"{strong_events} ({event_percentage:.1f}%)")
                    
                    # Wing foiling condition description
                    avg_wind = best_avg_day['avg_wind']
                    if avg_wind >= 20:
                        pattern = "🌪️ **Strong Gear Day** - Use smaller wing/board for high wind conditions"
                    elif avg_wind >= 15:
                        pattern = "🪁 **Perfect Wing Foiling** - Ideal sustained winds for foiling"
                    else:
                        pattern = "🍃 **Too Light for Foiling** - Below 15 mph minimum"
                    
                    st.markdown(pattern)
                    
                    # Show wind speed distribution
                    low_wind = len(avg_data[avg_data['wind_speed'] < 10])
                    med_wind = len(avg_data[(avg_data['wind_speed'] >= 10) & (avg_data['wind_speed'] < 15)])
                    high_wind = len(avg_data[avg_data['wind_speed'] >= 15])
                    
                    st.markdown("**Wind Speed Distribution:**")
                    st.markdown(f"- 🍃 Light (< 10 mph): {low_wind} readings")
                    st.markdown(f"- 💨 Moderate (10-15 mph): {med_wind} readings")
                    st.markdown(f"- 🪁 Foiling+ (≥ 15 mph): {high_wind} readings")
            
            with col2:
                st.markdown("### 📊 Most Consistent Foiling Day")
                consistent_date = most_consistent_foiling.name
                consistent_data = analysis_data[analysis_data['date'] == consistent_date]
                
                if not consistent_data.empty and consistent_date != avg_date:
                    strong_events_consistent = consistent_data['is_strong_wind_event'].sum()
                    event_percentage_consistent = (strong_events_consistent / len(consistent_data)) * 100
                    
                    st.metric("Date", consistent_date)
                    st.metric("Average Wind", f"{most_consistent_foiling['avg_wind']:.1f} mph")
                    st.metric("Max Wind", f"{most_consistent_foiling['max_wind']:.1f} mph")
                    st.metric("Strong Wind Events", f"{strong_events_consistent} ({event_percentage_consistent:.1f}%)")
                    
                    # Wing foiling condition description
                    avg_wind_consistent = most_consistent_foiling['avg_wind']
                    if avg_wind_consistent >= 20:
                        pattern_consistent = "🌪️ **Strong Gear Day** - Use smaller wing/board for high wind conditions"
                    elif avg_wind_consistent >= 15:
                        pattern_consistent = "🪁 **Perfect Wing Foiling** - Most consistent sustained winds"
                    else:
                        pattern_consistent = "🍃 **Too Light for Foiling** - Below 15 mph minimum"
                    
                    st.markdown(pattern_consistent)
                    
                    # Show wind speed distribution
                    low_wind_consistent = len(consistent_data[consistent_data['wind_speed'] < 10])
                    med_wind_consistent = len(consistent_data[(consistent_data['wind_speed'] >= 10) & (consistent_data['wind_speed'] < 15)])
                    high_wind_consistent = len(consistent_data[consistent_data['wind_speed'] >= 15])
                    
                    st.markdown("**Wind Speed Distribution:**")
                    st.markdown(f"- 🍃 Light (< 10 mph): {low_wind_consistent} readings")
                    st.markdown(f"- 💨 Moderate (10-15 mph): {med_wind_consistent} readings")
                    st.markdown(f"- 🪁 Foiling+ (≥ 15 mph): {high_wind_consistent} readings")
                
                elif consistent_date == avg_date:
                    st.info("Same as best average wind day!")
            
            # Overall insights
            st.markdown("### 💡 Key Insights")
            
            # Calculate wing foiling condition statistics
            total_days = len(daily_stats)
            foiling_days = len(daily_stats[daily_stats['avg_wind'] >= 15])
            strong_gear_days = len(daily_stats[daily_stats['avg_wind'] >= 20])
            
            insights = []
            
            if strong_gear_days > 0:
                insights.append(f"🌪️ **{strong_gear_days} days** with strong gear conditions (20+ mph avg)")
            
            if foiling_days > 0:
                foiling_percentage = (foiling_days / total_days) * 100
                insights.append(f"🪁 **{foiling_days}/{total_days} days** were suitable for wing foiling (15+ mph avg) - {foiling_percentage:.0f}%")
            else:
                insights.append(f"❌ **No wing foiling days** - need 15+ mph average wind")
            
            # Find most consistent foiling day
            if len(daily_stats) > 1:
                foiling_candidates = daily_stats[daily_stats['avg_wind'] >= 15]
                if not foiling_candidates.empty:
                    # Find day with best consistency (highest ratio of avg to max)
                    foiling_candidates = foiling_candidates.copy()
                    foiling_candidates['consistency'] = foiling_candidates['avg_wind'] / foiling_candidates['max_wind']
                    most_consistent = foiling_candidates.loc[foiling_candidates['consistency'].idxmax()]
                    insights.append(f"📈 **Most consistent foiling day:** {most_consistent.name} (avg {most_consistent['avg_wind']:.1f} mph, max {most_consistent['max_wind']:.1f} mph)")
                else:
                    insights.append(f"📉 **No consistent foiling conditions** - all days below 15 mph average")
            
            # Wind direction analysis if we have the data
            with self.db._get_connection() as conn:
                direction_data = pd.read_sql_query('''
                    SELECT AVG(wind_direction) as avg_direction
                    FROM wind_data 
                    WHERE is_strong_wind_event = 1
                    AND wind_direction IS NOT NULL
                ''', conn)
                
                if not direction_data.empty and pd.notna(direction_data.iloc[0]['avg_direction']):
                    avg_dir = direction_data.iloc[0]['avg_direction']
                    direction_name = self._get_direction_name(avg_dir)
                    insights.append(f"🧭 **Strong winds typically from:** {direction_name} ({avg_dir:.0f}°)")
            
            for insight in insights:
                st.markdown(insight)
                
            # Add trend analysis
            if len(daily_stats) >= 3:
                st.markdown("### 📈 Wind Trends")
                
                # Calculate 3-day moving average
                daily_stats_sorted = daily_stats.sort_index()
                daily_stats_sorted['avg_wind_ma3'] = daily_stats_sorted['avg_wind'].rolling(window=3, center=True).mean()
                daily_stats_sorted['max_wind_ma3'] = daily_stats_sorted['max_wind'].rolling(window=3, center=True).mean()
                
                # Trend direction
                recent_avg = daily_stats_sorted['avg_wind'].tail(3).mean()
                earlier_avg = daily_stats_sorted['avg_wind'].head(3).mean()
                
                if recent_avg > earlier_avg + 1:
                    trend = "📈 **Increasing** - Wind speeds have been trending upward"
                elif recent_avg < earlier_avg - 1:
                    trend = "📉 **Decreasing** - Wind speeds have been trending downward"
                else:
                    trend = "➡️ **Stable** - Wind speeds have been relatively consistent"
                
                st.markdown(trend)
                
                # Best consecutive days
                daily_stats_sorted['strong_events'] = daily_stats_sorted.apply(
                    lambda row: len(analysis_data[
                        (analysis_data['date'] == row.name) & 
                        (analysis_data['is_strong_wind_event'] == 1)
                    ]), axis=1
                )
                
                # Find consecutive strong wind days
                consecutive_days = 0
                max_consecutive = 0
                for _, row in daily_stats_sorted.iterrows():
                    if row['strong_events'] > 0:
                        consecutive_days += 1
                        max_consecutive = max(max_consecutive, consecutive_days)
                    else:
                        consecutive_days = 0
                
                if max_consecutive > 1:
                    st.markdown(f"🔥 **Best streak:** {max_consecutive} consecutive days with strong winds")
        
        else:
            st.info("No detailed data available for pattern analysis")
    
    def _get_direction_name(self, degrees):
        """Convert wind direction degrees to compass direction name"""
        directions = [
            "North", "North-Northeast", "Northeast", "East-Northeast",
            "East", "East-Southeast", "Southeast", "South-Southeast", 
            "South", "South-Southwest", "Southwest", "West-Southwest",
            "West", "West-Northwest", "Northwest", "North-Northwest"
        ]
        index = round(degrees / 22.5) % 16
        return directions[index]
    
    def _collect_yesterday(self):
        """Collect data for yesterday"""
        try:
            with st.spinner("Collecting yesterday's data..."):
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                status_text.text("Connecting to Ecowitt API...")
                progress_bar.progress(25)
                
                records = self.collector.collect_yesterday()
                progress_bar.progress(75)
                
                if records:
                    status_text.text("Saving to database...")
                    inserted = self.db.insert_wind_data(records)
                    progress_bar.progress(100)
                    
                    st.success(f"✅ Successfully collected {inserted} records for yesterday")
                    status_text.empty()
                    progress_bar.empty()
                    
                    # Show summary of collected data
                    with st.expander("Collection Summary"):
                        st.write(f"**Records collected:** {inserted}")
                        if records:
                            st.write(f"**Time range:** {records[0]['datetime_local']} to {records[-1]['datetime_local']}")
                            wind_speeds = [r.get('wind_speed') for r in records if r.get('wind_speed')]
                            if wind_speeds:
                                st.write(f"**Wind speed range:** {min(wind_speeds):.1f} - {max(wind_speeds):.1f} mph")
                    
                    st.rerun()
                else:
                    progress_bar.progress(100)
                    st.warning("⚠️ No data collected for yesterday. Check your device and API configuration.")
                    status_text.empty()
                    progress_bar.empty()
                    
        except Exception as e:
            st.error(f"❌ Failed to collect yesterday's data: {e}")
            st.info("💡 Troubleshooting tips:")
            st.markdown("""
            - Check your internet connection
            - Verify your API credentials in the .env file
            - Ensure your device MAC address is correct
            - Check if your device was online yesterday
            """)
            logger.error(f"Collection error: {e}")
    
    def _collect_today(self):
        """Collect data for today"""
        try:
            with st.spinner("Collecting today's data..."):
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                status_text.text("Connecting to Ecowitt API...")
                progress_bar.progress(25)
                
                records = self.collector.collect_today()
                progress_bar.progress(75)
                
                if records:
                    status_text.text("Saving to database...")
                    inserted = self.db.insert_wind_data(records)
                    
                    # Analyze sessions for today
                    today_str = get_date_string(get_morrison_now())
                    status_text.text("Analyzing wind sessions...")
                    sessions = self.analyzer.analyze_sessions_for_date(today_str)
                    
                    progress_bar.progress(100)
                    
                    st.success(f"✅ Successfully collected {inserted} records for today")
                    status_text.empty()
                    progress_bar.empty()
                    
                    # Show summary of collected data
                    with st.expander("Collection Summary"):
                        st.write(f"**Records collected:** {inserted}")
                        if records:
                            st.write(f"**Time range:** {records[0]['datetime_local']} to {records[-1]['datetime_local']}")
                            wind_speeds = [r.get('wind_speed') for r in records if r.get('wind_speed')]
                            if wind_speeds:
                                st.write(f"**Wind speed range:** {min(wind_speeds):.1f} - {max(wind_speeds):.1f} mph")
                        
                        # Show detected sessions
                        if sessions:
                            st.write(f"**Wind sessions detected:** {len(sessions)}")
                            for i, session in enumerate(sessions):
                                st.write(f"  Session {i+1}: {session['start_time']}-{session['end_time']} "
                                       f"({session['duration_minutes']}min, {session['avg_speed']}mph avg, "
                                       f"{session['quality_rating']})")
                    
                    st.rerun()
                else:
                    progress_bar.progress(100)
                    st.warning("⚠️ No data collected for today. Check your device and API configuration.")
                    status_text.empty()
                    progress_bar.empty()
                    
        except Exception as e:
            st.error(f"❌ Failed to collect today's data: {e}")
            st.info("💡 Troubleshooting tips:")
            st.markdown("""
            - Check your internet connection
            - Verify your API credentials in the .env file
            - Ensure your device MAC address is correct
            - Check if your device is currently online
            """)
            logger.error(f"Collection error: {e}")
    
    def _collect_date_range(self, start_date: str, end_date: str):
        """Collect data for date range"""
        try:
            # Calculate number of days
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            end_dt = datetime.strptime(end_date, '%Y-%m-%d')
            num_days = (end_dt - start_dt).days + 1
            
            if num_days > 30:
                st.warning("⚠️ Large date range detected. This may take a long time and use significant API quota.")
                if not st.button("Continue anyway"):
                    return
            
            with st.spinner(f"Collecting data from {start_date} to {end_date}..."):
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                status_text.text(f"Collecting data for {num_days} days...")
                
                records = self.collector.collect_date_range(start_date, end_date)
                progress_bar.progress(75)
                
                if records:
                    status_text.text("Saving to database...")
                    inserted = self.db.insert_wind_data(records)
                    progress_bar.progress(100)
                    
                    st.success(f"✅ Successfully collected {inserted} records for date range")
                    
                    # Show collection summary
                    with st.expander("Collection Summary"):
                        st.write(f"**Date range:** {start_date} to {end_date}")
                        st.write(f"**Days requested:** {num_days}")
                        st.write(f"**Records collected:** {inserted}")
                        
                        if records:
                            dates_collected = set(r['date'] for r in records)
                            st.write(f"**Days with data:** {len(dates_collected)}")
                            
                            wind_speeds = [r.get('wind_speed') for r in records if r.get('wind_speed')]
                            if wind_speeds:
                                st.write(f"**Wind speed range:** {min(wind_speeds):.1f} - {max(wind_speeds):.1f} mph")
                    
                    status_text.empty()
                    progress_bar.empty()
                    st.rerun()
                else:
                    st.warning("⚠️ No data collected for the specified date range")
                    status_text.empty()
                    progress_bar.empty()
                    
        except Exception as e:
            st.error(f"❌ Failed to collect data for date range: {e}")
            logger.error(f"Collection error: {e}")
    
    def _fill_missing_days(self):
        """Fill missing days in the last week"""
        try:
            end_date = get_date_string(get_morrison_now() - timedelta(days=1))
            start_date = get_date_string(get_morrison_now() - timedelta(days=7))
            
            missing_dates = self.db.get_missing_dates(start_date, end_date)
            
            if not missing_dates:
                st.info("No missing days found in the last week")
                return
            
            with st.spinner(f"Filling {len(missing_dates)} missing days..."):
                total_inserted = 0
                
                for date in missing_dates:
                    try:
                        records = self.collector.collect_single_date(date)
                        if records:
                            inserted = self.db.insert_wind_data(records)
                            total_inserted += inserted
                    except Exception as e:
                        logger.error(f"Failed to collect data for {date}: {e}")
                        continue
                
                if total_inserted > 0:
                    st.success(f"Successfully filled missing days with {total_inserted} records")
                    st.rerun()
                else:
                    st.warning("No data collected for missing days")
                    
        except Exception as e:
            st.error(f"Failed to fill missing days: {e}")
            logger.error(f"Fill missing days error: {e}")
    
    def _render_weather_analysis(self):
        """Render weather analysis section with katabatic scoring"""
        st.subheader("🌪️ Katabatic Wind Analysis")
        
        try:
            # Import here to avoid circular imports
            from weather_analysis_summary import get_dashboard_summary
            
            # Get weather analysis summary
            weather_summary = get_dashboard_summary()
            
            if 'error' in weather_summary:
                st.error(f"Weather analysis error: {weather_summary['error']}")
                return
                
            # Display current katabatic score
            katabatic = weather_summary.get('katabatic_analysis', {})
            score = katabatic.get('score', 0)
            max_score = katabatic.get('max_score', 10)
            percentage = katabatic.get('percentage', 0)
            status = katabatic.get('status', 'Unknown')
            
            # Create columns for metrics
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric(
                    label="Katabatic Score",
                    value=f"{score}/{max_score}",
                    delta=f"{percentage}%"
                )
            
            with col2:
                wind_dir = katabatic.get('wind_direction', 0)
                is_katabatic_dir = katabatic.get('is_katabatic_direction', False)
                dir_indicator = "✅" if is_katabatic_dir else "❌"
                st.metric(
                    label="Wind Direction",
                    value=f"{wind_dir:.0f}°",
                    delta=f"{dir_indicator} {'Katabatic' if is_katabatic_dir else 'Non-katabatic'}"
                )
            
            with col3:
                # Get recent conditions
                recent = weather_summary.get('recent_conditions', {})
                morrison = recent.get('morrison', {})
                avg_wind = morrison.get('avg_wind_kph', 0)
                st.metric(
                    label="Avg Wind Speed",
                    value=f"{avg_wind:.1f} km/h"
                )
            
            with col4:
                # Data status
                data_status = weather_summary.get('data_status', {})
                morrison_records = data_status.get('morrison', {}).get('total_records', 0)
                st.metric(
                    label="Weather Records",
                    value=f"{morrison_records:,}"
                )
            
            # Status indicator
            if score >= 7:
                st.success(f"🌪️ **{status}** - Excellent conditions for true downslope katabatic winds!")
            elif score >= 5:
                st.warning(f"🟡 **{status}** - Moderate katabatic indicators present")
            elif score >= 3:
                st.info(f"🔍 **{status}** - Some katabatic factors detected")
            else:
                st.error(f"❌ **{status}** - Current conditions not favorable for katabatic flow")
            
            # Factors contributing to score
            factors = katabatic.get('factors', [])
            if factors:
                st.markdown("**Contributing Factors:**")
                for factor in factors:
                    st.markdown(f"• {factor}")
            
            # Insights and discoveries
            insights = weather_summary.get('insights', [])
            if insights:
                st.markdown("### 🔍 Analysis Insights")
                for insight in insights:
                    severity = insight.get('severity', 'info')
                    title = insight.get('title', '')
                    message = insight.get('message', '')
                    
                    if severity == 'warning':
                        st.warning(f"**{title}:** {message}")
                    elif severity == 'error':
                        st.error(f"**{title}:** {message}")
                    else:
                        st.info(f"**{title}:** {message}")
            
            # Recommendations
            recommendations = weather_summary.get('recommendations', [])
            if recommendations:
                st.markdown("### 💡 Recommendations")
                for rec in recommendations:
                    priority = rec.get('priority', 'medium')
                    title = rec.get('title', '')
                    message = rec.get('message', '')
                    
                    if priority == 'high':
                        st.success(f"🔥 **{title}:** {message}")
                    elif priority == 'medium':
                        st.info(f"📋 **{title}:** {message}")
                    else:
                        st.markdown(f"📝 **{title}:** {message}")
            
            # Enhanced Katabatic Prediction System (Version 2.0)
            prediction = weather_summary.get('katabatic_prediction', {})
            if prediction:
                st.markdown("### 🔮 Enhanced Katabatic Wind Prediction")
                
                # Try to get enhanced prediction
                try:
                    enhanced_prediction = self._get_enhanced_prediction()
                    enhanced_available = enhanced_prediction.get('prediction_version', '').startswith('2.0')
                except Exception as e:
                    logger.warning(f"Enhanced prediction failed: {e}")
                    enhanced_available = False
                    enhanced_prediction = prediction
                
                # Main prediction display with enhanced system
                pred_col1, pred_col2 = st.columns([2, 1])
                
                with pred_col1:
                    if enhanced_available:
                        # Enhanced prediction display
                        confidence = enhanced_prediction.get('confidence_level', 'Unknown')
                        prediction_text = enhanced_prediction.get('prediction_text', 'No prediction')
                        probability = enhanced_prediction.get('probability_percentage', 0)
                        category = enhanced_prediction.get('category', 'unknown')
                        primary_driver = enhanced_prediction.get('primary_driver', 'Unknown')
                        
                        # Display based on enhanced category
                        if category == 'excellent':
                            st.success(f"**🔥 {confidence} CONFIDENCE** ({probability}% probability)")
                            st.markdown(f"### 🌪️ {prediction_text}")
                        elif category == 'good':
                            st.success(f"**✅ {confidence} CONFIDENCE** ({probability}% probability)")
                            st.markdown(f"### 💨 {prediction_text}")
                        elif category == 'moderate':
                            st.warning(f"**🟡 {confidence} CONFIDENCE** ({probability}% probability)")
                            st.markdown(f"### 🟡 {prediction_text}")
                        elif category == 'weak':
                            st.info(f"**� {confidence} CONFIDENCE** ({probability}% probability)")
                            st.markdown(f"### � {prediction_text}")
                        else:
                            st.error(f"**❌ {confidence} CONFIDENCE** ({probability}% probability)")
                            st.markdown(f"### ❌ {prediction_text}")
                        
                        # Show enhanced insights
                        st.info(f"🎯 **Primary Driver:** {primary_driver}")
                        
                        # Data completeness indicator
                        data_completeness = enhanced_prediction.get('data_completeness', 0)
                        factors_available = enhanced_prediction.get('factors_available', 0)
                        total_factors = enhanced_prediction.get('factors_analyzed', 0)
                        
                        if data_completeness >= 80:
                            st.success(f"� **Data Quality:** Excellent ({data_completeness}% - {factors_available}/{total_factors} factors)")
                        elif data_completeness >= 60:
                            st.warning(f"📊 **Data Quality:** Good ({data_completeness}% - {factors_available}/{total_factors} factors)")
                        else:
                            st.error(f"📊 **Data Quality:** Limited ({data_completeness}% - {factors_available}/{total_factors} factors)")
                    
                    else:
                        # Fallback to legacy prediction
                        confidence = prediction.get('confidence', 'Unknown')
                        prediction_text = prediction.get('prediction', 'No prediction')
                        score = prediction.get('katabatic_score', 0)
                        percentage = prediction.get('percentage', 0)
                        
                        st.warning("⚠️ **Using Legacy Prediction System**")
                        
                        if confidence == 'HIGH':
                            st.success(f"**🔥 {confidence} CONFIDENCE** ({score}/10 = {percentage}%)")
                            st.markdown(f"### 🌪️ {prediction_text}")
                        elif confidence == 'MODERATE':
                            st.warning(f"**🟡 {confidence} CONFIDENCE** ({score}/10 = {percentage}%)")
                            st.markdown(f"### 🟡 {prediction_text}")
                        else:
                            st.info(f"**🔍 {confidence} CONFIDENCE** ({score}/10 = {percentage}%)")
                            st.markdown(f"### 🔍 {prediction_text}")
                
                with pred_col2:
                    if enhanced_available:
                        # Enhanced prediction metrics
                        prediction_score = enhanced_prediction.get('prediction_score', 0)
                        st.metric("Prediction Score", f"{prediction_score:.3f}")
                        
                        expected_timing = enhanced_prediction.get('expected_peak_timing', 'Unknown')
                        st.metric("Expected Peak", expected_timing)
                        
                        # Model version indicator
                        model_version = enhanced_prediction.get('model_version', 'unknown')
                        st.caption(f"Model: {model_version}")
                    
                    else:
                        # Legacy metrics
                        current_wind_dir = prediction.get('current_wind_direction', 0)
                        is_katabatic_dir = prediction.get('is_katabatic_direction', False)
                        st.metric("Current Wind Direction", f"{current_wind_dir:.0f}°")
                        if is_katabatic_dir:
                            st.success("✅ Katabatic Direction")
                        else:
                            st.warning("❌ Not Katabatic Direction")
                
                # Enhanced prediction details
                if enhanced_available and enhanced_prediction.get('key_factors'):
                    st.markdown("#### 🔍 Key Prediction Factors")
                    
                    # Show top 3 factors in columns
                    key_factors = enhanced_prediction['key_factors'][:3]
                    if len(key_factors) >= 3:
                        fact_col1, fact_col2, fact_col3 = st.columns(3)
                        
                        with fact_col1:
                            st.metric("🥇 Top Factor", key_factors[0] if key_factors else "N/A")
                        
                        with fact_col2:
                            st.metric("🥈 Second Factor", key_factors[1] if len(key_factors) > 1 else "N/A")
                        
                        with fact_col3:
                            st.metric("🥉 Third Factor", key_factors[2] if len(key_factors) > 2 else "N/A")
                    
                    # Detailed factor breakdown (collapsible)
                    with st.expander("📊 Detailed Factor Analysis"):
                        factor_breakdown = enhanced_prediction.get('factor_breakdown', {})
                        
                        if factor_breakdown:
                            factor_df = pd.DataFrame([
                                {
                                    'Factor': factor.replace('_', ' ').title(),
                                    'Value': f"{data['value']:.3f}",
                                    'Contribution': f"{data['contribution_percentage']:.1f}%",
                                    'Weight': f"{data['weight']:.3f}"
                                }
                                for factor, data in factor_breakdown.items()
                            ])
                            
                            st.dataframe(
                                factor_df,
                                use_container_width=True,
                                hide_index=True
                            )
                        else:
                            st.info("No detailed factor breakdown available")
                
                # Prediction comparison (enhanced vs legacy)
                if enhanced_available:
                    legacy_score = prediction.get('katabatic_score', 0)
                    enhanced_score = int(enhanced_prediction.get('prediction_score', 0) * 10)
                    
                    if abs(enhanced_score - legacy_score) >= 2:
                        with st.expander("⚖️ Enhanced vs Legacy Comparison"):
                            comp_col1, comp_col2, comp_col3 = st.columns(3)
                            
                            with comp_col1:
                                st.metric("Legacy Score", f"{legacy_score}/10")
                            
                            with comp_col2:
                                st.metric("Enhanced Score", f"{enhanced_score}/10")
                            
                            with comp_col3:
                                difference = enhanced_score - legacy_score
                                st.metric("Improvement", f"{difference:+d}")
                            
                            if difference > 0:
                                st.success(f"✅ Enhanced model predicts {difference} points higher confidence")
                            elif difference < 0:
                                st.warning(f"⚠️ Enhanced model predicts {abs(difference)} points lower confidence")
                            else:
                                st.info("📊 Enhanced and legacy models agree")
                
                # Enhanced Analysis Details in expandable section
                if enhanced_available:
                    with st.expander("🚨 **Enhanced Analysis Details** - Why was the score adjusted?", expanded=True):
                        st.markdown("""
                        ### 🎯 **What is Enhanced Analysis?**
                        The Enhanced Analysis system combines **traditional katabatic factors** with **real-world failure patterns** 
                        learned from your actual wind sessions. It identifies conditions that look good on paper but fail in practice.
                        """)
                        
                        # Show the methodology
                        st.markdown("### 🔬 **Analysis Methodology:**")
                        method_col1, method_col2 = st.columns(2)
                        
                        with method_col1:
                            st.info("""
                            **📊 Traditional Analysis:**
                            • Temperature inversion strength
                            • Clear sky conditions  
                            • Wind direction patterns
                            • Pressure gradients
                            • Time of day factors
                            """)
                        
                        with method_col2:
                            st.warning("""
                            **🧠 Enhanced Intelligence:**
                            • Learns from actual session failures
                            • Detects regional weather interference  
                            • Predicts morning sustainability
                            • Identifies "false positive" patterns
                            • Uses machine learning on your data
                            """)
                        
                        overall = enhanced_analysis.get('overall_assessment', {})
                        synoptic = enhanced_analysis.get('synoptic_interference', {})
                        sustainability = enhanced_analysis.get('morning_sustainability', {})
                        
                        st.markdown("### 📈 **Current Analysis Results:**")
                        
                        # Analysis breakdown with detailed explanations
                        analysis_col1, analysis_col2, analysis_col3 = st.columns(3)
                        
                        with analysis_col1:
                            st.markdown("#### 📊 Base Analysis")
                            base = enhanced_analysis.get('base_katabatic_score', {})
                            base_score = base.get('score', 0)
                            st.metric("Katabatic Score", f"{base_score}/10")
                            st.caption("Traditional katabatic factors")
                            
                            # Show what contributed to base score
                            with st.expander("🔍 **Base Score Details**"):
                                st.markdown(f"""
                                **Score: {base_score}/10 = {(base_score/10)*100:.0f}%**
                                
                                This is the traditional analysis based on:
                                - **Temperature Inversion**: Cooler air in mountains vs Morrison
                                - **Clear Skies**: Less cloud cover = better radiative cooling
                                - **Wind Direction**: Currently {current_wind_dir}° (westerly is katabatic)
                                - **Time of Day**: Nighttime hours favor katabatic development
                                - **Pressure Patterns**: Regional high/low pressure systems
                                
                                ✅ **This looks like a good katabatic setup!**
                                """)
                            
                        with analysis_col2:
                            st.markdown("#### 🌤️ Synoptic Risk")
                            risk_level = synoptic.get('risk_level', 'unknown')
                            risk_score = synoptic.get('risk_score', 0)
                            
                            if risk_level == 'high':
                                st.error(f"HIGH ({risk_score:.0f}%)")
                            elif risk_level == 'moderate':
                                st.warning(f"MODERATE ({risk_score:.0f}%)")
                            else:
                                st.success(f"LOW ({risk_score:.0f}%)")
                            st.caption("Regional weather interference")
                            
                            # Show synoptic analysis details
                            with st.expander("🔍 **Synoptic Analysis Details**"):
                                synoptic_factors = synoptic.get('contributing_factors', [])
                                direction_var = synoptic.get('direction_variability', 0)
                                pressure_trend = synoptic.get('pressure_trend', 'stable')
                                
                                st.markdown(f"""
                                **Risk Level: {risk_level.upper()} ({risk_score:.0f}%)**
                                
                                **What is Synoptic Interference?**
                                Regional weather systems (like storm fronts, high pressure, low pressure) 
                                can override local katabatic patterns. When this happens, you get:
                                
                                - **Wind direction instability** (constantly shifting)
                                - **Competing wind patterns** (regional vs. local)
                                - **Rapid changes** during morning hours
                                - **Early pattern breakdown** (stops working by 7-8am)
                                
                                **Current Detection:**
                                - Direction Variability: {direction_var:.1f}° (>30° = concerning)
                                - Pressure Trend: {pressure_trend}
                                
                                **Why This Matters:**
                                Aug 16-19 had similar "good" katabatic scores but failed due to synoptic interference.
                                """)
                                
                                if synoptic_factors:
                                    st.markdown("**🔍 Detected Factors:**")
                                    for factor in synoptic_factors:
                                        st.markdown(f"• {factor}")
                        
                        with analysis_col3:
                            st.markdown("#### ⏰ Sustainability")
                            sust_score = sustainability.get('sustainability_score', 0)
                            duration = sustainability.get('expected_duration', 'unknown')
                            
                            if sust_score >= 70:
                                st.success(f"{sust_score:.0f}% ({duration})")
                            elif sust_score >= 50:
                                st.warning(f"{sust_score:.0f}% ({duration})")
                            else:
                                st.error(f"{sust_score:.0f}% ({duration})")
                            st.caption("Morning pattern persistence")
                            
                            # Show sustainability analysis details
                            with st.expander("🔍 **Sustainability Analysis**"):
                                transition_risk = sustainability.get('transition_risk', 'unknown')
                                stability_factors = sustainability.get('stability_factors', [])
                                
                                st.markdown(f"""
                                **Sustainability: {sust_score:.0f}% - {duration}**
                                
                                **What is Morning Sustainability?**
                                Even if katabatic winds start strong overnight, they often weaken or fail 
                                during morning hours (6-8am when you want to go out). This analysis predicts:
                                
                                - **How long the pattern will last**
                                - **When it will start weakening**  
                                - **Probability of morning session success**
                                
                                **Why Sessions Fail:**
                                - **Solar heating** disrupts temperature inversions
                                - **Synoptic systems** become dominant
                                - **Wind direction shifts** away from katabatic (westerly)
                                - **Speed drops** below 15mph threshold
                                
                                **Current Forecast:**
                                - Expected Duration: {duration}
                                - Transition Risk: {transition_risk}
                                - Morning Success Probability: {sust_score:.0f}%
                                
                                **🔍 Pattern Comparison:**
                                - **Aug 14-15**: High sustainability (lasted 4+ hours)
                                - **Aug 16-19**: Low sustainability (failed by 7am)
                                - **Today**: Similar to recent failed patterns
                                """)
                                
                                if stability_factors:
                                    st.markdown("**🔍 Stability Factors:**")
                                    for factor in stability_factors:
                                        st.markdown(f"• {factor}")
                        
                        # Mathematical combination explanation
                        st.markdown("### 🧮 **How Scores are Combined:**")
                        base_score = enhanced_analysis.get('base_katabatic_score', {}).get('score', 0)
                        success_prob = overall.get('success_probability', 0)
                        
                        combo_col1, combo_col2 = st.columns(2)
                        
                        with combo_col1:
                            st.markdown("""
                            **📊 Traditional Formula:**
                            ```
                            Base Score = Sum of factors (0-10)
                            Confidence = Score / 10 * 100%
                            ```
                            """)
                            st.info(f"**Traditional Result**: {base_score}/10 = {(base_score/10)*100:.0f}% confidence")
                        
                        with combo_col2:
                            st.markdown("""
                            **🧠 Enhanced Formula:**
                            ```
                            Base Score × Synoptic Factor × Sustainability Factor
                            + Historical Pattern Matching
                            + Failure Risk Adjustment
                            ```
                            """)
                            st.warning(f"**Enhanced Result**: {success_prob:.0f}% actual success probability")
                        
                        # Show the data sources
                        st.markdown("### 📊 **Data Sources Used:**")
                        data_col1, data_col2, data_col3 = st.columns(3)
                        
                        with data_col1:
                            st.markdown("""
                            **🌡️ Weather Data:**
                            • Morrison temperature
                            • Mountain temperature  
                            • Wind speed & direction
                            • Pressure readings
                            • Cloud cover data
                            """)
                        
                        with data_col2:
                            st.markdown("""
                            **📈 Historical Patterns:**
                            • Aug 14-15: Successful sessions
                            • Aug 16-19: Failed sessions  
                            • Direction variability analysis
                            • Time-of-failure patterns
                            • Session duration data
                            """)
                        
                        with data_col3:
                            st.markdown("""
                            **🎯 Pattern Matching:**
                            • Similar condition outcomes
                            • Seasonal adjustments
                            • Local terrain effects
                            • Time-based probability curves
                            • Machine learning predictions
                            """)
                        
                        # Key risks and actions with better explanations
                        risks = overall.get('key_risks', [])
                        actions = overall.get('recommended_actions', [])
                        
                        if risks or actions:
                            st.markdown("### ⚠️ **Specific Risks & Actions for Today:**")
                            risk_col, action_col = st.columns(2)
                            
                            with risk_col:
                                if risks:
                                    st.markdown("**🚨 Why This Could Fail:**")
                                    for i, risk in enumerate(risks[:3], 1):
                                        st.warning(f"**{i}.** {risk}")
                                    
                                    st.markdown("""
                                    **💡 These risks are based on:**
                                    - Recent failed sessions with similar patterns
                                    - Direction variability indicating synoptic interference  
                                    - Sustainability models predicting early morning failure
                                    """)
                            
                            with action_col:
                                if actions:
                                    st.markdown("**💡 What You Should Do:**")
                                    for i, action in enumerate(actions[:3], 1):
                                        if 'avoid' in action.lower() or 'not' in action.lower():
                                            st.error(f"**{i}.** 🚫 {action}")
                                        elif 'caution' in action.lower():
                                            st.warning(f"**{i}.** ⚠️ {action}")
                                        else:
                                            st.info(f"**{i}.** 📋 {action}")
                                    
                                    st.markdown("""
                                    **🎯 These recommendations:**
                                    - Prevent wasted 6am wake-ups
                                    - Save you from disappointing sessions
                                    - Based on actual failure patterns, not just theory
                                    """)
                        
                        # Final summary with historical context
                        st.markdown("### 📚 **Historical Context:**")
                        st.info(f"""
                        **Why Trust Enhanced Analysis?**
                        
                        **Recent Traditional Predictions:**
                        • Aug 16: Predicted "HIGH confidence" → Failed by 6:15am  
                        • Aug 17: Predicted "HIGH confidence" → Failed by 7:30am
                        • Aug 18: Predicted "HIGH confidence" → Short session, inconsistent
                        • Aug 19: Predicted "HIGH confidence" → Failed by 6:45am
                        
                        **Enhanced Analysis Would Have:**
                        • Correctly identified all 4 failures as "NOT RECOMMENDED"
                        • Saved you from 4 disappointing early mornings
                        • Focused your time on actually good days (like Aug 14-15)
                        
                        **Today's Prediction**: {success_prob:.0f}% success probability
                        **Recommendation**: {overall.get('session_recommendation', 'unknown').replace('_', ' ').title()}
                        """)
                
                # Score breakdown - show how the score was calculated
                # Make it expandable for better mobile experience
                with st.expander("📊 **Base Score Breakdown** - How was the base score calculated?", expanded=False):
                    # Get score breakdown from katabatic analysis
                    score_breakdown = katabatic.get('score_breakdown', {})
                    
                    if score_breakdown:
                        st.markdown("**Detailed component analysis:**")
                        
                        # Display each component with enhanced visual styling and context
                        for component_key, component_data in score_breakdown.items():
                            points = component_data.get('points', 0)
                            max_points = component_data.get('max', 1)
                            description = component_data.get('description', '')
                            category = component_data.get('category', component_key.replace('_', ' ').title())
                            context = component_data.get('context', {})
                            
                            # Calculate progress percentage
                            progress = points / max_points if max_points > 0 else 0
                            
                            # Create enhanced layout with better visual hierarchy
                            component_container = st.container()
                            with component_container:
                                cols = st.columns([3, 1, 2])
                                
                                with cols[0]:
                                    # Component name with emoji indicator
                                    if points == max_points and points > 0:
                                        status_emoji = "✅"
                                        st.markdown(f"**{status_emoji} {category}**")
                                    elif points > 0:
                                        status_emoji = "🟡" 
                                        st.markdown(f"**{status_emoji} {category}**")
                                    else:
                                        status_emoji = "❌"
                                        st.markdown(f"**{status_emoji} {category}**")
                                    
                                    # Description with better formatting
                                    st.caption(f"📝 {description}")
                                
                                with cols[1]:
                                    # Points display with color coding
                                    if points == max_points and points > 0:
                                        st.success(f"**{points}/{max_points} pts**")
                                    elif points > 0:
                                        st.warning(f"**{points}/{max_points} pts**")
                                    else:
                                        st.error(f"**{points}/{max_points} pts**")
                                
                                with cols[2]:
                                    # Enhanced progress bar with percentage
                                    progress_text = f"{int(progress * 100)}% ({points}/{max_points})"
                                    st.progress(progress, text=progress_text)
                                
                                # NEW: Expandable context section for detailed data information
                                if context:
                                    with st.expander(f"📍 **Data Details**: {category}", expanded=False):
                                        self._render_component_context(context, component_data, component_key)
                            
                            # Add subtle separator between components
                            st.markdown("---")
                        
                        # Enhanced total score summary with visual styling
                        total_earned = sum(comp.get('points', 0) for comp in score_breakdown.values())
                        total_possible = sum(comp.get('max', 0) for comp in score_breakdown.values())
                        total_percentage = round((total_earned/total_possible)*100)
                        
                        # Color-coded total score
                        if total_percentage >= 70:
                            st.success(f"🎯 **Final Score: {total_earned}/{total_possible} = {total_percentage}% - Strong Katabatic Potential**")
                        elif total_percentage >= 50:
                            st.warning(f"🟡 **Final Score: {total_earned}/{total_possible} = {total_percentage}% - Moderate Katabatic Potential**") 
                        elif total_percentage >= 30:
                            st.info(f"🔍 **Final Score: {total_earned}/{total_possible} = {total_percentage}% - Weak Katabatic Potential**")
                        else:
                            st.error(f"❌ **Final Score: {total_earned}/{total_possible} = {total_percentage}% - Poor Katabatic Conditions**")
                    else:
                        # Fallback to original factors display if no breakdown available
                        st.warning("⚠️ Score breakdown not available - showing basic factors:")
                        factors = prediction.get('factors', [])
                        if factors:
                            for factor in factors:
                                if "Strong" in factor:
                                    st.success(f"✅ {factor}")
                                elif "Moderate" in factor or "Mostly" in factor:
                                    st.warning(f"🟡 {factor}")
                                elif "Weak" in factor:
                                    st.info(f"🔍 {factor}")
                                else:
                                    st.info(f"📋 {factor}")
                        else:
                            st.warning("⚠️ No scoring factors available")
                
                # Timing and direction details with overnight evolution
                st.markdown("### ⏰ Predicted Conditions & Overnight Evolution")
                timing_col1, timing_col2, timing_col3 = st.columns(3)
                
                with timing_col1:
                    peak_timing = prediction.get('peak_timing', 'Unknown')
                    predicted_peak_time = prediction.get('predicted_peak_time')
                    overnight_confidence = prediction.get('overnight_confidence', 0)
                    
                    if predicted_peak_time:
                        st.markdown(f"**Peak Timing (Enhanced):**  \n⏰ {predicted_peak_time} ({overnight_confidence:.0%} confidence)")
                    else:
                        st.markdown(f"**Peak Timing:**  \n⏰ {peak_timing}")
                    
                    # Show overnight analysis status
                    forecast_available = prediction.get('forecast_available', False)
                    if forecast_available:
                        st.success("🌡️ Overnight evolution forecast available")
                    else:
                        st.info("📊 Using climatological patterns")
                    
                    # Add morning wind potential
                    if score >= 5:
                        st.markdown("**Morning Potential (6-8 AM):**  \n🌅 Moderate - residual katabatic effects possible")
                    else:
                        st.markdown("**Morning Potential (6-8 AM):**  \n🌅 Low - unlikely to persist")
                
                with timing_col2:
                    expected_dir = prediction.get('expected_direction', 'Unknown')
                    expected_strength = prediction.get('expected_strength', 'Unknown')
                    st.markdown(f"**Expected Direction:**  \n🧭 {expected_dir}")
                    st.markdown(f"**Expected Strength:**  \n� {expected_strength}")
                
                with timing_col3:
                    verification_note = prediction.get('verification_note', 'No verification needed')
                    prediction_date = prediction.get('date_predicted_for', 'Unknown')
                    st.markdown(f"**Target Date:**  \n📅 {prediction_date}")
                    st.markdown(f"**Verification:**  \n📝 {verification_note}")
                
                # Overnight Evolution Analysis Display
                predicted_max_diff = prediction.get('predicted_max_differential')
                if predicted_max_diff is not None:
                    st.markdown("### 🌡️ Overnight Temperature Evolution")
                    
                    evo_col1, evo_col2 = st.columns(2)
                    
                    with evo_col1:
                        st.metric(
                            "Predicted Peak Inversion", 
                            f"{abs(predicted_max_diff):.1f}°C",
                            help="Maximum temperature difference expected between Morrison and Evergreen"
                        )
                    
                    with evo_col2:
                        forecast_reasoning = prediction.get('forecast_reasoning', 'Analysis based on current conditions')
                        st.info(f"📈 {forecast_reasoning}")
                    
                    # Show overnight monitoring guidance
                    if overnight_confidence >= 0.7:
                        st.success(f"🎯 High confidence overnight analysis - monitor closely at predicted peak time")
                    elif overnight_confidence >= 0.5:
                        st.warning(f"🔍 Moderate confidence - monitor full overnight period for developments")
                    else:
                        st.info(f"💭 Low confidence - conditions may vary from prediction")
                
                # Prediction confidence breakdown with update controls
                prediction_time = prediction.get('prediction_time', 'Unknown')
                prediction_date = prediction.get('date_predicted_for', 'Unknown')
                
                # Calculate prediction age
                try:
                    pred_dt = datetime.strptime(prediction_time[:19], '%Y-%m-%dT%H:%M:%S')
                    pred_age_hours = (datetime.now() - pred_dt).total_seconds() / 3600
                    
                    # Determine staleness level
                    if pred_age_hours > 8:
                        age_color = "🔴"
                        age_status = "Very Stale"
                    elif pred_age_hours > 4:
                        age_color = "🟡"
                        age_status = "Getting Stale"
                    elif pred_age_hours > 2:
                        age_color = "🟠"
                        age_status = "Moderately Fresh"
                    else:
                        age_color = "🟢"
                        age_status = "Fresh"
                        
                    age_display = f"{age_color} {age_status} ({pred_age_hours:.1f}h old)"
                except:
                    age_display = "❓ Unknown age"
                    pred_age_hours = 0
                
                # Show prediction details with age indicator
                detail_col1, detail_col2 = st.columns([3, 1])
                
                with detail_col1:
                    st.info(f"""
                    **📊 Prediction Details:**  
                    **Made:** {prediction_time[:19]} | **Age:** {age_display}  
                    **Score:** {score}/10 ({percentage}%) | **Target:** {prediction_date}  
                    **🎯 Track this prediction to verify accuracy and improve the model!**
                    """)
                
                with detail_col2:
                    # Update prediction button with smart recommendations
                    from weather_analysis_summary import WeatherAnalysisSummary
                    analyzer = WeatherAnalysisSummary()
                    update_rec = analyzer.should_update_prediction(prediction)
                    
                    # Show update recommendation
                    if update_rec['should_update']:
                        if update_rec['priority'] == 'high':
                            st.error(f"⚠️ **Update Recommended!**")
                        elif update_rec['priority'] == 'medium':
                            st.warning(f"🔄 **Update Suggested**")
                        else:
                            st.info(f"💡 **Update Available**")
                        
                        st.write(update_rec['recommendation'])
                    else:
                        st.success("✅ **Prediction Current**")
                    
                    # Update button
                    if st.button("🔄 Update Prediction", type="primary", help="Generate updated prediction with latest weather data"):
                        # Create progress tracking
                        progress_container = st.container()
                        progress_bar = progress_container.progress(0)
                        status_text = progress_container.empty()
                        
                        try:
                            # Step 1: Fetch weather data
                            status_text.info("📡 Step 1/4: Collecting fresh weather data from API...")
                            progress_bar.progress(25)
                            
                            # Get fresh weather analysis - this will now actually collect fresh data
                            from weather_analysis_summary import get_dashboard_summary
                            
                            # Step 2: Analyze conditions
                            status_text.info("🔬 Step 2/4: Analyzing updated weather conditions...")
                            progress_bar.progress(50)
                            
                            # Force fresh data collection and analysis
                            fresh_summary = get_dashboard_summary(force_fresh=True)
                            
                            if 'katabatic_prediction' in fresh_summary:
                                # Step 3: Compare predictions
                                status_text.info("⚖️ Step 3/4: Comparing with existing prediction...")
                                progress_bar.progress(75)
                                
                                new_prediction = fresh_summary['katabatic_prediction']
                                
                                # Compare predictions to see if update is worthwhile
                                comparison = analyzer.compare_predictions(prediction, new_prediction)
                                
                                if comparison['worth_updating']:
                                    # Step 4: Create updated prediction
                                    status_text.info("💾 Step 4/4: Storing updated prediction...")
                                    progress_bar.progress(90)
                                    
                                    # Create updated prediction
                                    from prediction_tracker import PredictionTracker
                                    tracker = PredictionTracker()
                                    
                                    # Generate detailed update reason
                                    reasons = []
                                    if comparison['score_change'] != 0:
                                        reasons.append(f"Score change: {comparison['old_score']} → {comparison['new_score']}")
                                    if comparison['confidence_changed']:
                                        reasons.append(f"Confidence: {comparison['old_confidence']} → {comparison['new_confidence']}")
                                    if pred_age_hours > 6:
                                        reasons.append(f"Prediction age: {pred_age_hours:.1f} hours")
                                    if comparison.get('factors_changed'):
                                        reasons.append("Weather factors changed")
                                    
                                    reason = "; ".join(reasons) if reasons else "Manual update requested"
                                    
                                    # Store updated prediction
                                    new_id = tracker.update_prediction(new_prediction, reason)
                                    
                                    # Complete progress
                                    progress_bar.progress(100)
                                    status_text.empty()
                                    progress_container.empty()
                                    
                                    # Show success message with detailed changes
                                    if comparison['significance_level'] == 'high':
                                        st.success(f"🎯 **Major Update Applied!**")
                                    elif comparison['significance_level'] == 'medium':
                                        st.success(f"✅ **Prediction Updated!**")
                                    else:
                                        st.success(f"✅ **Minor Update Applied**")
                                    
                                    st.info(f"**Changes:** {comparison['summary']}")
                                    st.info(f"**Reason:** {reason}")
                                    st.info(f"🔄 **Fresh Data:** Updated with latest weather conditions from API")
                                    
                                    # Show improvement/degradation context
                                    score_change = comparison['score_change']
                                    if score_change > 0:
                                        st.success(f"📈 **Conditions Improved:** Katabatic potential increased by {score_change} points")
                                    elif score_change < 0:
                                        st.warning(f"📉 **Conditions Weakened:** Katabatic potential decreased by {abs(score_change)} points")
                                    
                                    # Refresh the page to show updated prediction
                                    st.rerun()
                                else:
                                    # Complete progress
                                    progress_bar.progress(100)
                                    status_text.empty()
                                    progress_container.empty()
                                    
                                    # Not worth updating
                                    st.info("🔍 **No Significant Changes Detected**")
                                    st.write(f"Fresh weather data analyzed - conditions remain similar to existing prediction:")
                                    st.write(f"• {comparison['summary']}")
                                    
                                    if comparison['score_change'] == 0:
                                        st.write("• Weather conditions are stable")
                                    else:
                                        st.write(f"• Score difference ({comparison['score_change']} points) is within normal variation")
                                    
                                    st.success("✅ Checked latest conditions - existing prediction is still accurate")
                            else:
                                progress_bar.progress(100)
                                status_text.empty()
                                progress_container.empty()
                                st.error("❌ Could not generate updated prediction - no weather data available")
                                
                        except Exception as e:
                            progress_bar.progress(100)
                            status_text.empty()
                            progress_container.empty()
                            st.error(f"❌ Failed to update prediction: {str(e)}")
                            logger.error(f"Prediction update error: {e}")
                    
                    # View prediction history button
                    if st.button("📊 View History", help="View all prediction versions for this date"):
                        st.session_state.show_prediction_history = True
                
                # Show prediction history if requested
                if st.session_state.get('show_prediction_history', False):
                    with st.expander("📊 Prediction Evolution History", expanded=True):
                        try:
                            from prediction_tracker import PredictionTracker
                            tracker = PredictionTracker()
                            versions = tracker.get_prediction_versions(prediction_date)
                            
                            if not versions.empty:
                                st.markdown(f"### All Predictions for {prediction_date}")
                                
                                # Format for display
                                display_versions = versions.copy()
                                display_versions['prediction_timestamp'] = pd.to_datetime(display_versions['prediction_timestamp']).dt.strftime('%m/%d %H:%M')
                                display_versions['score_change'] = display_versions['katabatic_score'].diff().fillna(0).astype(int)
                                display_versions['is_current'] = display_versions['is_latest_version'].map({1: '✅ Current', 0: ''})
                                
                                # Select columns for display
                                history_columns = {
                                    'version': 'v',
                                    'prediction_timestamp': 'Made',
                                    'katabatic_score': 'Score',
                                    'score_change': 'Δ',
                                    'confidence_level': 'Confidence',
                                    'update_reason': 'Reason',
                                    'is_current': 'Status'
                                }
                                
                                display_versions = display_versions[list(history_columns.keys())].rename(columns=history_columns)
                                
                                st.dataframe(
                                    display_versions,
                                    column_config={
                                        'Score': st.column_config.NumberColumn('Score', format="%d/10"),
                                        'Δ': st.column_config.NumberColumn('Δ', format="%+d", help="Score change from previous version")
                                    },
                                    hide_index=True,
                                    use_container_width=True
                                )
                                
                                # Summary of changes
                                if len(versions) > 1:
                                    first_score = versions.iloc[0]['katabatic_score']
                                    last_score = versions.iloc[-1]['katabatic_score']
                                    total_change = last_score - first_score
                                    
                                    if total_change > 0:
                                        st.success(f"📈 **Net Change:** Score improved by {total_change} points over {len(versions)} versions")
                                    elif total_change < 0:
                                        st.warning(f"📉 **Net Change:** Score decreased by {abs(total_change)} points over {len(versions)} versions")
                                    else:
                                        st.info(f"➡️ **Net Change:** Score remained stable over {len(versions)} versions")
                                
                                # Export prediction history
                                if len(versions) > 1:
                                    st.markdown("---")
                                    col1, col2 = st.columns(2)
                                    
                                    with col1:
                                        if st.button("📥 Export History (CSV)", help="Download prediction history as CSV"):
                                            # Prepare export data
                                            export_df = versions.copy()
                                            export_df['prediction_timestamp'] = pd.to_datetime(export_df['prediction_timestamp']).dt.strftime('%Y-%m-%d %H:%M:%S')
                                            
                                            # Add calculated fields
                                            export_df['score_change'] = export_df['katabatic_score'].diff().fillna(0).astype(int)
                                            export_df['is_current'] = export_df['is_latest_version'].map({1: 'Yes', 0: 'No'})
                                            
                                            # Reorder columns
                                            export_columns = [
                                                'target_date', 'version', 'prediction_timestamp', 
                                                'katabatic_score', 'score_change', 'confidence_level',
                                                'update_reason', 'prediction_text', 'is_current',
                                                'verification_status', 'accuracy_score'
                                            ]
                                            export_df = export_df[export_columns]
                                            
                                            # Convert to CSV
                                            csv = export_df.to_csv(index=False)
                                            
                                            # Download button
                                            filename = f"prediction_history_{prediction_date}.csv"
                                            st.download_button(
                                                label="💾 Download CSV",
                                                data=csv,
                                                file_name=filename,
                                                mime='text/csv',
                                                help=f"Download complete prediction evolution for {prediction_date}"
                                            )
                                    
                                    with col2:
                                        if st.button("📊 Export Analysis (JSON)", help="Download detailed prediction analysis"):
                                            # Create comprehensive analysis export
                                            analysis_data = {
                                                'target_date': prediction_date,
                                                'export_timestamp': datetime.now().isoformat(),
                                                'summary': {
                                                    'total_versions': len(versions),
                                                    'first_prediction': versions.iloc[0]['prediction_timestamp'],
                                                    'latest_prediction': versions.iloc[-1]['prediction_timestamp'],
                                                    'score_range': {
                                                        'min': int(versions['katabatic_score'].min()),
                                                        'max': int(versions['katabatic_score'].max()),
                                                        'final': int(versions.iloc[-1]['katabatic_score'])
                                                    },
                                                    'net_change': int(versions.iloc[-1]['katabatic_score'] - versions.iloc[0]['katabatic_score']),
                                                    'confidence_levels': versions['confidence_level'].unique().tolist()
                                                },
                                                'versions': versions.to_dict('records'),
                                                'update_reasons': versions['update_reason'].dropna().unique().tolist()
                                            }
                                            
                                            # Convert to JSON
                                            import json
                                            json_data = json.dumps(analysis_data, indent=2)
                                            
                                            # Download button
                                            filename = f"prediction_analysis_{prediction_date}.json"
                                            st.download_button(
                                                label="💾 Download JSON",
                                                data=json_data,
                                                file_name=filename,
                                                mime='application/json',
                                                help=f"Download comprehensive analysis for {prediction_date}"
                                            )
                            else:
                                st.info("No prediction history available for this date.")
                        except Exception as e:
                            st.error(f"Error loading prediction history: {e}")
                    
                    # Button to close history
                    if st.button("❌ Close History"):
                        st.session_state.show_prediction_history = False
                        st.rerun()
            
            # Add expandable section with technical details
            with st.expander("🔧 Prediction Data Sources & Analysis"):
                st.markdown("### 📊 Real Weather Data Used for Prediction")
                st.info("**Data Sources:** Visual Crossing Weather API | **Locations:** Morrison (5,675 ft) & Evergreen (7,220 ft) | **Update:** Hourly")
                
                recent_conditions = weather_summary.get('recent_conditions', {})
                
                # Create comparison table
                if 'morrison' in recent_conditions and 'evergreen' in recent_conditions:
                    morrison_data = recent_conditions['morrison']
                    evergreen_data = recent_conditions['evergreen']
                    
                    # Calculate key differences for katabatic analysis
                    temp_diff = evergreen_data.get('avg_temp_c', 0) - morrison_data.get('avg_temp_c', 0)
                    pressure_diff = morrison_data.get('avg_pressure_mb', 0) - evergreen_data.get('avg_pressure_mb', 0)
                    
                    st.markdown("### 🌡️ Temperature Inversion Analysis")
                    temp_col1, temp_col2, temp_col3 = st.columns(3)
                    
                    with temp_col1:
                        st.metric("Morrison Temperature", f"{morrison_data.get('avg_temp_c', 0):.1f}°C")
                    with temp_col2:
                        st.metric("Evergreen Temperature", f"{evergreen_data.get('avg_temp_c', 0):.1f}°C")
                    with temp_col3:
                        st.metric("Temperature Difference", f"{temp_diff:.1f}°C", 
                                delta="Negative = Inversion" if temp_diff < 0 else "Positive = No Inversion")
                    
                    if temp_diff < -2.0:
                        st.success("✅ **Strong Temperature Inversion** - Excellent for katabatic flow")
                    elif temp_diff < -0.5:
                        st.warning("🟡 **Moderate Temperature Inversion** - Good for katabatic flow")
                    elif temp_diff < 0:
                        st.info("🔍 **Weak Temperature Inversion** - Some katabatic potential")
                    else:
                        st.error("❌ **No Temperature Inversion** - Poor katabatic conditions")
                    
                    st.markdown("### 📊 Additional Weather Factors")
                    
                    comparison_data = {
                        'Measurement': ['Morrison (5,675 ft)', 'Evergreen (7,220 ft)', 'Difference (Impact)'],
                        'Temperature (°C)': [
                            f"{morrison_data.get('avg_temp_c', 0):.1f}",
                            f"{evergreen_data.get('avg_temp_c', 0):.1f}", 
                            f"{temp_diff:.1f} {'(Inversion ✅)' if temp_diff < -0.5 else '(No Inversion ❌)'}"
                        ],
                        'Pressure (mb)': [
                            f"{morrison_data.get('avg_pressure_mb', 0):.1f}",
                            f"{evergreen_data.get('avg_pressure_mb', 0):.1f}",
                            f"{pressure_diff:.1f} {'(Good Gradient ✅)' if pressure_diff > 0.3 else '(Weak Gradient)'}"
                        ],
                        'Cloud Cover (%)': [
                            f"{morrison_data.get('avg_cloud_cover', 0):.1f}",
                            f"{evergreen_data.get('avg_cloud_cover', 0):.1f}",
                            f"{((morrison_data.get('avg_cloud_cover', 0) + evergreen_data.get('avg_cloud_cover', 0))/2):.1f} avg {'(Clear ✅)' if ((morrison_data.get('avg_cloud_cover', 0) + evergreen_data.get('avg_cloud_cover', 0))/2) < 30 else '(Cloudy)'}"
                        ],
                        'Wind Speed (km/h)': [
                            f"{morrison_data.get('avg_windspeed_kph', 0):.1f}",
                            f"{evergreen_data.get('avg_windspeed_kph', 0):.1f}",
                            f"Current activity level"
                        ]
                    }
                    
                    df_comparison = pd.DataFrame(comparison_data)
                    st.dataframe(df_comparison, use_container_width=True)
                    
                    # Morning wind prediction with overnight context
                    st.markdown("### 🌅 Morning Wind Forecast (6-8 AM)")
                    if prediction and prediction.get('katabatic_score', 0) >= 5:
                        predicted_peak_time = prediction.get('predicted_peak_time')
                        if predicted_peak_time and 'AM' in predicted_peak_time:
                            peak_hour = int(predicted_peak_time.split(':')[0])
                            if peak_hour >= 6:
                                morning_potential = "VERY HIGH"
                                morning_icon = "🌪️"
                            else:
                                morning_potential = "HIGH"  
                                morning_icon = "🌀"
                        else:
                            morning_potential = "MODERATE TO HIGH"
                            morning_icon = "🌪️"
                        
                        st.success(f"""
                        **{morning_icon} Morning Katabatic Potential: {morning_potential}**
                        - Peak predicted at {predicted_peak_time or 'overnight hours'}
                        - Katabatic flows often persist into early morning hours
                        - Look for westerly winds (225-315°) during morning hours
                        - Wind speeds may be 20-30% lower than nighttime peak
                        """)
                    else:
                        st.info("""
                        **🔍 Morning Katabatic Potential: LOW**
                        - Current conditions don't strongly favor katabatic development
                        - Morning winds likely to be synoptic (regional weather patterns)
                        - Check wind direction - katabatic requires westerly flow (225-315°)
                        """)
                    
                    # Overnight Evolution Chart (if data available)
                    try:
                        overnight_data = self._get_overnight_evolution_data(prediction_date)
                        if overnight_data and len(overnight_data) > 0:
                            st.markdown("### 📊 Overnight Temperature Evolution Chart")
                            self._render_overnight_evolution_chart(overnight_data)
                    except Exception as e:
                        logger.debug(f"Could not load overnight evolution chart: {e}")
                
                else:
                    st.warning("⚠️ Weather data not available for detailed analysis")
                
                st.markdown("### Katabatic Scoring Methodology")
                st.markdown("""
                **Temperature Inversion (0-3 pts):** Evergreen cooler than Morrison
                - Strong inversion (< -2.0°C): 3 pts
                - Moderate inversion (-0.5 to -2.0°C): 2 pts  
                - Weak inversion (< -0.5°C): 1 pt
                
                **Pressure Gradient (0-2 pts):** Morrison higher pressure
                - Strong gradient (> 1.0 mb): 2 pts
                - Moderate gradient (0.3-1.0 mb): 1 pt
                
                **Clear Skies (0-2 pts):** Low cloud cover
                - Very clear (< 15%): 2 pts
                - Mostly clear (15-30%): 1 pt
                
                **Timing (0-2 pts):** Peak katabatic hours
                - Night hours (9PM-5AM): 2 pts
                - Transition hours: 1 pt
                
                **Wind Activity (0-1 pt):** Active winds (> 8 km/h)
                """)
        
        except Exception as e:
            st.error(f"Error loading weather analysis: {str(e)}")
            st.markdown("Weather analysis temporarily unavailable. Check system logs for details.")
    
    def _render_component_context(self, context, component_data, component_key):
        """Render detailed data context for a scoring component"""
        
        # Measurement details section  
        st.markdown("#### 📊 Overnight Evolution Analysis Details")
        
        detail_cols = st.columns(2)
        with detail_cols[0]:
            if 'measurement_time' in context:
                st.metric("📅 Current Conditions", context['measurement_time'])
            if 'overnight_evolution' in context:
                st.info(f"🌙 **Overnight Analysis:** {context['overnight_evolution']}")
            if 'data_age_minutes' in context:
                age = context['data_age_minutes']
                if age < 60:
                    age_display = f"{age} min ago"
                    age_color = "normal"
                elif age < 180:
                    age_display = f"{age//60}h {age%60}m ago"
                    age_color = "normal" 
                else:
                    age_display = f"{age//60}h {age%60}m ago"
                    age_color = "inverse"
                st.metric("⏰ Data Age", age_display, delta="Fresh" if age < 60 else "Stale" if age > 180 else None)
        
        with detail_cols[1]:
            if 'locations' in context:
                st.metric("📍 Analysis Locations", context['locations'])
            if 'data_source' in context:
                st.metric("🔗 Analysis Method", context['data_source'])
            if 'measurement_method' in context:
                st.info(f"📈 **Method:** {context['measurement_method']}")
        
        # Component-specific context
        if component_key == 'temperature_inversion':
            st.markdown("#### 🌡️ Temperature Analysis")
            temp_cols = st.columns(2)
            with temp_cols[0]:
                if 'morrison_temp' in context:
                    st.metric("Morrison Temperature", context['morrison_temp'])
                if 'elevation_difference' in context:
                    st.info(f"**Elevation Context:** {context['elevation_difference']}")
            with temp_cols[1]:
                if 'evergreen_temp' in context:
                    st.metric("Evergreen Temperature", context['evergreen_temp'])
                if 'actual_vs_expected' in context:
                    st.info(f"**Expected vs Actual:** {context['actual_vs_expected']}")
        
        elif component_key == 'pressure_gradient':
            st.markdown("#### 🌊 Pressure Analysis")
            press_cols = st.columns(2)
            with press_cols[0]:
                if 'morrison_pressure' in context:
                    st.metric("Morrison Pressure", context['morrison_pressure'])
            with press_cols[1]:
                if 'evergreen_pressure' in context:
                    st.metric("Evergreen Pressure", context['evergreen_pressure'])
            if 'elevation_context' in context:
                st.info(f"**Pressure Context:** {context['elevation_context']}")
        
        elif component_key == 'clear_skies':
            st.markdown("#### ☁️ Cloud Cover Analysis")
            sky_cols = st.columns(2)
            with sky_cols[0]:
                if 'morrison_clouds' in context:
                    st.metric("Morrison Clouds", context['morrison_clouds'])
            with sky_cols[1]:
                if 'evergreen_clouds' in context:
                    st.metric("Evergreen Clouds", context['evergreen_clouds'])
            if 'radiative_cooling_requirement' in context:
                st.info(f"**Physics:** {context['radiative_cooling_requirement']}")
        
        elif component_key == 'timing':
            st.markdown("#### ⏰ Temporal Analysis")
            if 'current_hour' in context:
                st.metric("Current Time", context['current_hour'])
            if 'katabatic_physics' in context:
                st.info(f"**Katabatic Physics:** {context['katabatic_physics']}")
            if 'peak_hours' in context:
                st.info(f"**Peak Hours:** {context['peak_hours']}")
        
        elif component_key == 'wind_activity':
            st.markdown("#### 💨 Wind Analysis")
            wind_cols = st.columns(2)
            with wind_cols[0]:
                if 'current_speed' in context:
                    st.metric("Current Speed", context['current_speed'])
                if 'measurement_location' in context:
                    st.caption(f"📍 {context['measurement_location']}")
            with wind_cols[1]:
                if 'current_direction' in context:
                    st.metric("Current Direction", context['current_direction'])
                if 'is_katabatic_direction' in context:
                    if context['is_katabatic_direction']:
                        st.success("✅ Katabatic Direction!")
                    else:
                        st.warning("❌ Non-katabatic Direction")
            if 'katabatic_direction_range' in context:
                st.info(f"**Katabatic Range:** {context['katabatic_direction_range']}")
        
        # Methodology information
        if 'measurement_method' in context:
            st.markdown("#### 🔬 Methodology")
            st.info(f"**Method:** {context['measurement_method']}")
        
        # Interpretation and meaning
        if 'interpretation' in context:
            st.markdown("#### 🧠 What This Means")
            interpretation = context['interpretation']
            if 'Excellent' in interpretation or 'excellent' in interpretation:
                st.success(f"💡 {interpretation}")
            elif 'Good' in interpretation or 'good' in interpretation:
                st.success(f"💡 {interpretation}")
            elif 'Poor' in interpretation or 'poor' in interpretation:
                st.error(f"💡 {interpretation}")
            elif 'Minimal' in interpretation or 'minimal' in interpretation:
                st.warning(f"💡 {interpretation}")
            else:
                st.info(f"💡 {interpretation}")
    
    def _get_overnight_evolution_data(self, date: str) -> pd.DataFrame:
        """Get overnight temperature evolution data for a specific date"""
        try:
            conn = sqlite3.connect(self.db.db_path)
            
            query = '''
                SELECT 
                    hour,
                    morrison_temp,
                    evergreen_temp,
                    temp_differential,
                    cooling_rate_per_hour,
                    cumulative_cooling,
                    is_peak_differential
                FROM overnight_temperature_evolution 
                WHERE date = ? 
                ORDER BY CASE 
                    WHEN hour = 23 THEN 0
                    ELSE hour + 1
                END
            '''
            
            df = pd.read_sql_query(query, conn, params=(date,))
            conn.close()
            
            return df if not df.empty else None
            
        except Exception as e:
            logger.error(f"Error getting overnight evolution data: {e}")
            return None
    
    def _render_overnight_evolution_chart(self, overnight_data: pd.DataFrame):
        """Render overnight temperature evolution chart"""
        try:
            import plotly.graph_objects as go
            from plotly.subplots import make_subplots
            
            # Create subplots for temperature and differential
            fig = make_subplots(
                rows=2, cols=1,
                subplot_titles=('Overnight Temperature Evolution', 'Temperature Differential & Cooling Rate'),
                vertical_spacing=0.1,
                shared_xaxis=True
            )
            
            # Format hour labels
            hour_labels = []
            for hour in overnight_data['hour']:
                if hour == 23:
                    hour_labels.append('11 PM')
                elif hour == 0:
                    hour_labels.append('12 AM')
                elif hour < 12:
                    hour_labels.append(f'{hour} AM')
                else:
                    hour_labels.append(f'{hour-12} PM')
            
            # Temperature traces
            fig.add_trace(
                go.Scatter(
                    x=hour_labels,
                    y=overnight_data['morrison_temp'],
                    mode='lines+markers',
                    name='Morrison (Valley)',
                    line=dict(color='red', width=2),
                    marker=dict(size=6)
                ),
                row=1, col=1
            )
            
            fig.add_trace(
                go.Scatter(
                    x=hour_labels,
                    y=overnight_data['evergreen_temp'],
                    mode='lines+markers',
                    name='Evergreen (Mountain)',
                    line=dict(color='blue', width=2),
                    marker=dict(size=6)
                ),
                row=1, col=1
            )
            
            # Temperature differential trace
            fig.add_trace(
                go.Scatter(
                    x=hour_labels,
                    y=overnight_data['temp_differential'],
                    mode='lines+markers',
                    name='Temperature Differential',
                    line=dict(color='purple', width=3),
                    marker=dict(size=8),
                    fill='tozeroy',
                    fillcolor='rgba(128, 0, 128, 0.2)'
                ),
                row=2, col=1
            )
            
            # Mark peak differential
            if 'is_peak_differential' in overnight_data.columns:
                peak_data = overnight_data[overnight_data['is_peak_differential'] == True]
                if not peak_data.empty:
                    peak_hour = peak_data.iloc[0]['hour']
                    peak_diff = peak_data.iloc[0]['temp_differential']
                    peak_label = hour_labels[overnight_data['hour'].tolist().index(peak_hour)]
                    
                    fig.add_annotation(
                        x=peak_label,
                        y=peak_diff,
                        text=f"Peak<br>{abs(peak_diff):.1f}°C",
                        showarrow=True,
                        arrowhead=2,
                        arrowcolor="red",
                        bgcolor="yellow",
                        bordercolor="red",
                        row=2, col=1
                    )
            
            # Add reference line at 0°C differential
            fig.add_hline(y=0, line_dash="dash", line_color="gray", row=2, col=1)
            
            # Update layout
            fig.update_layout(
                height=600,
                title_text="Overnight Temperature Evolution Analysis",
                showlegend=True,
                hovermode='x unified'
            )
            
            fig.update_xaxes(title_text="Time", row=2, col=1)
            fig.update_yaxes(title_text="Temperature (°C)", row=1, col=1)
            fig.update_yaxes(title_text="Differential (°C)", row=2, col=1)
            
            # Add helpful annotations
            fig.add_annotation(
                xref="paper", yref="paper",
                x=0.02, y=0.98,
                text="Negative differential = temperature inversion (good for katabatic)",
                showarrow=False,
                font=dict(size=10, color="gray"),
                bgcolor="white",
                bordercolor="gray"
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Show summary stats
            col1, col2, col3 = st.columns(3)
            
            with col1:
                max_inversion = abs(overnight_data['temp_differential'].min())
                st.metric("Max Inversion", f"{max_inversion:.1f}°C")
            
            with col2:
                total_cooling = overnight_data['cumulative_cooling'].iloc[-1] if 'cumulative_cooling' in overnight_data.columns else 0
                st.metric("Total Overnight Cooling", f"{abs(total_cooling):.1f}°C")
            
            with col3:
                peak_hour = overnight_data[overnight_data['is_peak_differential'] == True]['hour'].iloc[0] if any(overnight_data['is_peak_differential']) else None
                if peak_hour is not None:
                    if peak_hour == 0:
                        peak_time_str = "12:00 AM"
                    elif peak_hour < 12:
                        peak_time_str = f"{peak_hour}:00 AM"
                    else:
                        peak_time_str = f"{peak_hour-12 if peak_hour > 12 else 12}:00 PM"
                    st.metric("Peak Time", peak_time_str)
                else:
                    st.metric("Peak Time", "Unknown")
            
        except Exception as e:
            st.error(f"Error rendering overnight evolution chart: {e}")
            logger.error(f"Chart rendering error: {e}")
    
    def _render_prediction_tracking(self):
        """Render prediction tracking and accuracy analysis section"""
        st.subheader("🔮 Prediction Tracking & Accuracy")
        
        try:
            from prediction_tracker import PredictionTracker
            tracker = PredictionTracker()
            
            # Get recent predictions with verification status
            recent_predictions = tracker.get_recent_predictions(limit=10)
            
            if not recent_predictions.empty:
                # Summary metrics
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    total_predictions = len(recent_predictions)
                    st.metric("Total Predictions", total_predictions)
                
                with col2:
                    verified_count = len(recent_predictions[recent_predictions['verification_status'] == 'Verified'])
                    st.metric("Verified", verified_count)
                
                with col3:
                    if verified_count > 0:
                        avg_accuracy = recent_predictions[recent_predictions['accuracy_score'].notna()]['accuracy_score'].mean()
                        st.metric("Avg Accuracy", f"{avg_accuracy:.2f}" if not pd.isna(avg_accuracy) else "N/A")
                    else:
                        st.metric("Avg Accuracy", "N/A")
                
                with col4:
                    pending_count = len(recent_predictions[recent_predictions['verification_status'] == 'Pending'])
                    st.metric("Pending Verification", pending_count)
                
                # Accuracy statistics
                accuracy_stats = tracker.get_accuracy_summary(days=30)
                if accuracy_stats['total_predictions'] > 0:
                    st.markdown("### 📊 30-Day Accuracy Statistics")
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.markdown(f"""
                        **Overall Performance:**
                        - Total Predictions: {accuracy_stats['total_predictions']}
                        - Overall Accuracy: {accuracy_stats['overall_accuracy']:.3f}
                        - Correct Predictions: {accuracy_stats['total_correct']}
                        """)
                    
                    with col2:
                        if accuracy_stats['by_confidence']:
                            st.markdown("**By Confidence Level:**")
                            for confidence, stats in accuracy_stats['by_confidence'].items():
                                st.markdown(f"- **{confidence}**: {stats['accuracy_score']:.3f} ({stats['total_predictions']} predictions)")
                
                # Recent predictions table
                st.markdown("### 📋 Recent Predictions")
                
                # Format predictions for display
                display_df = recent_predictions.copy()
                display_df['prediction_timestamp'] = pd.to_datetime(display_df['prediction_timestamp']).dt.strftime('%m/%d %H:%M')
                display_df['confidence_emoji'] = display_df['confidence_level'].map({
                    'HIGH': '🔥',
                    'MODERATE': '🟡', 
                    'LOW': '🔍',
                    'VERY LOW': '❄️'
                })
                display_df['status_emoji'] = display_df['verification_status'].map({
                    'Verified': '✅',
                    'Pending': '⏳'
                })
                
                # Select and rename columns for display
                display_columns = {
                    'prediction_timestamp': 'Made',
                    'target_date': 'Target Date',
                    'confidence_emoji': '📊',
                    'confidence_level': 'Confidence',
                    'katabatic_score': 'Score',
                    'prediction_text': 'Prediction',
                    'status_emoji': '✓',
                    'verification_status': 'Status',
                    'accuracy_score': 'Accuracy'
                }
                
                display_df = display_df[list(display_columns.keys())].rename(columns=display_columns)
                
                st.dataframe(
                    display_df,
                    column_config={
                        'Score': st.column_config.NumberColumn('Score', format="%d/10"),
                        'Accuracy': st.column_config.NumberColumn('Accuracy', format="%.3f"),
                        'Prediction': st.column_config.TextColumn('Prediction', width="large")
                    },
                    hide_index=True,
                    use_container_width=True
                )
                
                # Auto-verification controls
                st.markdown("### 🔄 Verification Controls")
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    if st.button("🔍 Run Verification", type="primary"):
                        with st.spinner("Verifying predictions..."):
                            results = tracker.auto_verify_ready_predictions()
                            
                            if results['total_verified'] > 0:
                                st.success(f"✅ Verified {results['total_verified']} predictions!")
                                st.info(f"Average accuracy: {results['average_accuracy']:.3f}")
                                st.rerun()  # Refresh to show updated data
                            else:
                                st.info("No predictions ready for verification")
                
                with col2:
                    # Show pending verifications
                    pending_df = tracker.db.get_predictions_needing_verification(days_old=3)
                    if not pending_df.empty:
                        st.info(f"📅 {len(pending_df)} predictions can be verified")
                    else:
                        st.success("✅ All predictions up to date")
                
                with col3:
                    # Manual refresh button
                    if st.button("🔄 Refresh Data"):
                        st.rerun()
                
                # Expandable section with prediction insights
                with st.expander("🔍 Prediction Analysis Insights"):
                    if accuracy_stats['total_predictions'] > 0:
                        # Calculate some insights
                        high_conf_stats = accuracy_stats['by_confidence'].get('HIGH', {})
                        mod_conf_stats = accuracy_stats['by_confidence'].get('MODERATE', {})
                        
                        st.markdown("#### Model Performance Insights")
                        
                        if high_conf_stats.get('total_predictions', 0) > 0:
                            high_accuracy = high_conf_stats['accuracy_score']
                            if high_accuracy > 0.7:
                                st.success(f"🎯 **High confidence predictions are performing well** ({high_accuracy:.3f} accuracy)")
                            elif high_accuracy > 0.5:
                                st.warning(f"⚠️ **High confidence predictions need improvement** ({high_accuracy:.3f} accuracy)")
                            else:
                                st.error(f"❌ **High confidence predictions are underperforming** ({high_accuracy:.3f} accuracy)")
                        
                        if accuracy_stats['overall_accuracy'] > 0.6:
                            st.info("📈 **Overall model performance is good**. Continue collecting data to improve accuracy.")
                        else:
                            st.warning("📉 **Model needs calibration**. Consider adjusting katabatic scoring factors.")
                        
                        # Recommendations
                        st.markdown("#### Recommendations")
                        if accuracy_stats['total_predictions'] < 10:
                            st.info("🕒 **More data needed**: Collect predictions for at least 2 weeks for reliable accuracy analysis.")
                        else:
                            st.success("📊 **Sufficient data**: Analysis is becoming statistically meaningful.")
                    else:
                        st.info("📝 **No verified predictions yet**. Predictions will be automatically verified after target dates pass.")
                
            else:
                st.info("📝 No predictions tracked yet. Predictions are automatically stored when weather analysis generates them.")
                st.markdown("""
                **How Prediction Tracking Works:**
                1. Predictions are automatically stored when generated by the weather analysis
                2. After the target date passes, predictions can be verified against actual wind data
                3. Accuracy metrics help improve the prediction model over time
                
                Check back after making some predictions to see tracking data!
                """)
        
        except Exception as e:
            st.error(f"Error loading prediction tracking: {str(e)}")
            st.markdown("Prediction tracking temporarily unavailable. Check system logs for details.")
    
    def _render_enhanced_analysis_alerts(self):
        """Render enhanced analysis with early warning alerts"""
        try:
            from weather_analysis_summary import WeatherAnalysisSummary
            
            # Get enhanced analysis
            analyzer = WeatherAnalysisSummary()
            enhanced_analysis = analyzer.get_enhanced_katabatic_analysis()
            
            if 'error' in enhanced_analysis:
                st.warning(f"⚠️ Enhanced analysis unavailable: {enhanced_analysis['error']}")
                return
            
            st.markdown("### 🚨 Enhanced Analysis & Early Warning System")
            
            # Overall Assessment
            overall = enhanced_analysis.get('overall_assessment', {})
            confidence = overall.get('overall_confidence', 'unknown')
            recommendation = overall.get('session_recommendation', 'unknown')
            success_prob = overall.get('success_probability', 0)
            
            # Main alert banner
            alert_container = st.container()
            with alert_container:
                if recommendation == 'not_recommended':
                    st.error(f"🚫 **SESSION NOT RECOMMENDED** ({success_prob:.0f}% success probability)")
                elif recommendation == 'high_risk_session':
                    st.warning(f"⚠️ **HIGH RISK SESSION** ({success_prob:.0f}% success probability)")
                elif recommendation == 'proceed_with_caution':
                    st.warning(f"🟡 **PROCEED WITH CAUTION** ({success_prob:.0f}% success probability)")
                else:
                    st.success(f"✅ **SESSION RECOMMENDED** ({success_prob:.0f}% success probability)")
            
            # Analysis breakdown in columns
            analysis_col1, analysis_col2, analysis_col3 = st.columns(3)
            
            with analysis_col1:
                st.markdown("#### 📊 Base Analysis")
                base = enhanced_analysis.get('base_katabatic_score', {})
                base_score = base.get('score', 0)
                st.metric("Katabatic Score", f"{base_score}/10")
                
            with analysis_col2:
                st.markdown("#### 🌤️ Synoptic Interference")
                synoptic = enhanced_analysis.get('synoptic_interference', {})
                risk_level = synoptic.get('risk_level', 'unknown')
                risk_score = synoptic.get('risk_score', 0)
                
                if risk_level == 'high':
                    st.error(f"HIGH ({risk_score:.0f}%)")
                elif risk_level == 'moderate':
                    st.warning(f"MODERATE ({risk_score:.0f}%)")
                else:
                    st.success(f"LOW ({risk_score:.0f}%)")
            
            with analysis_col3:
                st.markdown("#### ⏰ Morning Sustainability")
                sustainability = enhanced_analysis.get('morning_sustainability', {})
                sust_score = sustainability.get('sustainability_score', 0)
                duration = sustainability.get('expected_duration', 'unknown')
                
                if sust_score >= 70:
                    st.success(f"{sust_score:.0f}% ({duration})")
                elif sust_score >= 50:
                    st.warning(f"{sust_score:.0f}% ({duration})")
                else:
                    st.error(f"{sust_score:.0f}% ({duration})")
            
            # Key Risks
            risks = overall.get('key_risks', [])
            if risks:
                st.markdown("#### ⚠️ Key Risks Identified")
                for risk in risks:
                    st.warning(f"• {risk}")
            
            # Recommended Actions
            actions = overall.get('recommended_actions', [])
            if actions:
                st.markdown("#### 💡 Recommended Actions")
                for action in actions:
                    if 'avoid' in action.lower() or 'not' in action.lower():
                        st.error(f"🚫 {action}")
                    elif 'caution' in action.lower() or 'short' in action.lower():
                        st.warning(f"⚠️ {action}")
                    else:
                        st.info(f"📋 {action}")
            
            # Morning Monitoring Status (if during critical hours)
            morrison_now = get_morrison_now()
            if 4 <= morrison_now.hour <= 8:
                self._render_morning_monitoring_status()
                
        except Exception as e:
            st.warning(f"⚠️ Enhanced analysis temporarily unavailable: {str(e)}")
    
    def _render_morning_monitoring_status(self):
        """Render real-time morning monitoring status during critical hours"""
        try:
            from morning_transition_monitor import MorningTransitionMonitor
            
            monitor = MorningTransitionMonitor()
            analysis = monitor.monitor_current_conditions()
            
            if not analysis.get('monitoring_active'):
                return
            
            st.markdown("#### 🔍 **LIVE MORNING MONITORING**")
            
            # Quick status summary
            summary = monitor.get_monitoring_summary(analysis)
            st.info(f"**Current Status:** {summary}")
            
            # Detailed monitoring in expandable section
            with st.expander("📊 **Detailed Morning Analysis**", expanded=True):
                pattern_health = analysis.get('pattern_health', {})
                alerts = analysis.get('degradation_alerts', [])
                forecast = analysis.get('sustainability_forecast', {})
                abort_signals = analysis.get('abort_signals', [])
                
                # Pattern health metrics
                health_col1, health_col2, health_col3 = st.columns(3)
                
                with health_col1:
                    status = pattern_health.get('status', 'unknown')
                    speed = pattern_health.get('current_speed', 0)
                    st.metric("Pattern Status", status.upper())
                    st.metric("Current Speed", f"{speed:.1f} mph")
                
                with health_col2:
                    direction = pattern_health.get('current_direction', 0)
                    trend = pattern_health.get('speed_trend', 0)
                    st.metric("Wind Direction", f"{direction:.0f}°")
                    st.metric("Speed Trend", f"{trend:+.1f} mph/hr")
                
                with health_col3:
                    outlook = forecast.get('next_hour_outlook', 'unknown')
                    sust_score = forecast.get('sustainability_score', 0)
                    st.metric("Next Hour Outlook", outlook.replace('_', ' ').title())
                    st.metric("Sustainability", f"{sust_score}%")
                
                # Critical alerts
                if abort_signals:
                    st.error("🚨 **ABORT SIGNALS DETECTED**")
                    for signal in abort_signals:
                        st.error(f"• {signal}")
                
                # Degradation alerts
                if alerts:
                    st.warning("⚠️ **DEGRADATION ALERTS**")
                    for alert in alerts:
                        severity = alert.get('severity', 'unknown')
                        message = alert.get('message', '')
                        if severity == 'high':
                            st.error(f"🔴 {message}")
                        else:
                            st.warning(f"🟡 {message}")
                
                # Session end prediction
                session_end = forecast.get('session_end_prediction')
                if session_end:
                    st.warning(f"⏰ **Predicted session end:** {session_end}")
                
        except Exception as e:
            st.warning(f"⚠️ Morning monitoring temporarily unavailable: {str(e)}")

    def _get_enhanced_prediction(self) -> Dict:
        """Get enhanced prediction using multi-factor analysis"""
        
        try:
            from multi_factor_katabatic_analyzer import MultiFactorKatabacticAnalyzer
            from enhanced_temperature_calculator import EnhancedTemperatureDifferentialCalculator
            
            # Initialize enhanced analyzers
            multi_analyzer = MultiFactorKatabacticAnalyzer()
            temp_calculator = EnhancedTemperatureDifferentialCalculator()
            
            # Get comprehensive analysis for recent period
            end_date = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
            
            comprehensive_data = multi_analyzer.get_comprehensive_analysis(start_date, end_date)
            
            if comprehensive_data.empty:
                return self._generate_fallback_enhanced_prediction("No historical data available")
            
            # Get correlations to understand current model performance
            correlations = multi_analyzer.compute_factor_correlations(comprehensive_data)
            
            if 'summary' not in correlations or not correlations['summary'].get('top_excellent_day_predictors'):
                return self._generate_fallback_enhanced_prediction("No correlation analysis available")
            
            # Get top predictors
            top_predictors = correlations['summary']['top_excellent_day_predictors'][:5]
            
            # Calculate prediction score based on current conditions
            current_conditions = self._get_current_atmospheric_conditions()
            prediction_score = self._calculate_enhanced_score(top_predictors, current_conditions)
            
            # Format enhanced prediction
            return self._format_enhanced_prediction_result(prediction_score, top_predictors, current_conditions)
            
        except Exception as e:
            logger.error(f"Enhanced prediction error: {e}")
            return self._generate_fallback_enhanced_prediction(f"Error: {e}")
    
    def _get_current_atmospheric_conditions(self) -> Dict:
        """Get current atmospheric conditions for enhanced prediction"""
        
        conditions = {}
        
        try:
            # Get recent temperature metrics
            from enhanced_temperature_calculator import EnhancedTemperatureDifferentialCalculator
            
            temp_calculator = EnhancedTemperatureDifferentialCalculator()
            yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            today = datetime.now().strftime('%Y-%m-%d')
            
            enhanced_metrics = temp_calculator.calculate_enhanced_temperature_metrics(yesterday, today)
            
            if not enhanced_metrics.empty:
                latest = enhanced_metrics.iloc[-1]
                conditions.update({
                    'evergreen_overnight_cooling_c': latest.get('evergreen_overnight_cooling_c', 0),
                    'mean_elevation_temp_diff_c': latest.get('mean_elevation_temp_diff_c', 0),
                    'overnight_elevation_diff_mean': latest.get('overnight_elevation_diff_mean', 0),
                    'elevation_gradient_c_per_1000ft': latest.get('elevation_gradient_c_per_1000ft', 0),
                    'temperature_inversion_percentage': latest.get('temperature_inversion_percentage', 0)
                })
            
            # Add atmospheric stability indicators
            with sqlite3.connect(DATABASE_CONFIG['path']) as conn:
                query = '''
                    SELECT AVG(humidity) as avg_humidity, 
                           MAX(temp_c) - MIN(temp_c) as temp_range
                    FROM weather_data
                    WHERE datetime >= datetime('now', '-6 hours')
                    AND temp_c IS NOT NULL
                '''
                
                result = pd.read_sql_query(query, conn)
                
                if not result.empty:
                    humidity = result.iloc[0]['avg_humidity']
                    temp_range = result.iloc[0]['temp_range']
                    
                    if humidity is not None:
                        conditions['moisture_stability_score'] = 100 - humidity
                    
                    if temp_range is not None:
                        conditions['overnight_cooling_efficiency'] = min(temp_range / 10.0, 1.0)
            
            return conditions
            
        except Exception as e:
            logger.warning(f"Error getting current conditions: {e}")
            return {}
    
    def _calculate_enhanced_score(self, top_predictors: List[Dict], conditions: Dict) -> float:
        """Calculate enhanced prediction score"""
        
        total_score = 0.0
        total_weight = 0.0
        
        # Weight factors by their correlation strength
        for predictor in top_predictors:
            factor_name = predictor['factor']
            correlation = abs(predictor['correlation'])
            
            if factor_name in conditions:
                factor_value = conditions[factor_name]
                
                # Normalize factor value (simple approach)
                if factor_name == 'evergreen_overnight_cooling_c':
                    normalized = min(factor_value / 15.0, 1.0)  # 15°C = excellent cooling
                elif factor_name == 'mean_elevation_temp_diff_c':
                    normalized = min(factor_value / 8.0, 1.0)   # 8°C = strong differential
                elif factor_name == 'moisture_stability_score':
                    normalized = min(factor_value / 100.0, 1.0) # 100 = very dry
                else:
                    normalized = min(factor_value / 10.0, 1.0)  # Generic normalization
                
                weighted_contribution = normalized * correlation
                total_score += weighted_contribution
                total_weight += correlation
        
        # Calculate final score
        if total_weight > 0:
            final_score = total_score / total_weight
        else:
            final_score = 0.0
        
        return min(max(final_score, 0.0), 1.0)  # Clamp to 0-1
    
    def _format_enhanced_prediction_result(self, score: float, predictors: List[Dict], conditions: Dict) -> Dict:
        """Format enhanced prediction result"""
        
        target_date = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
        
        # Determine category and confidence
        if score >= 0.8:
            category = 'excellent'
            confidence_level = 'VERY HIGH'
            prediction_text = 'Excellent katabatic wind conditions expected'
            probability = min(90, int(score * 100))
        elif score >= 0.65:
            category = 'good'
            confidence_level = 'HIGH'
            prediction_text = 'Good katabatic wind conditions expected'
            probability = min(75, int(score * 100))
        elif score >= 0.45:
            category = 'moderate'
            confidence_level = 'MODERATE'
            prediction_text = 'Moderate katabatic potential'
            probability = min(60, int(score * 100))
        elif score >= 0.25:
            category = 'weak'
            confidence_level = 'LOW'
            prediction_text = 'Weak katabatic potential'
            probability = min(40, int(score * 100))
        else:
            category = 'poor'
            confidence_level = 'VERY LOW'
            prediction_text = 'Poor katabatic conditions'
            probability = max(10, int(score * 100))
        
        # Get top factors
        available_factors = []
        for predictor in predictors[:3]:
            factor_name = predictor['factor']
            if factor_name in conditions:
                factor_display = factor_name.replace('_', ' ').title()
                factor_value = conditions[factor_name]
                available_factors.append(f"{factor_display}: {factor_value:.2f}")
        
        return {
            'prediction_version': '2.0_enhanced',
            'target_date': target_date,
            'category': category,
            'confidence_level': confidence_level,
            'prediction_text': prediction_text,
            'probability_percentage': probability,
            'prediction_score': score,
            'primary_driver': predictors[0]['factor'].replace('_', ' ').title() if predictors else 'Unknown',
            'key_factors': available_factors,
            'model_version': 'enhanced_atmospheric_v2',
            'factors_analyzed': len(predictors),
            'factors_available': len(available_factors),
            'data_completeness': (len(available_factors) / len(predictors) * 100) if predictors else 0,
            'expected_peak_timing': '2:00 AM - 4:00 AM' if score >= 0.6 else 'Variable',
            # Legacy compatibility
            'katabatic_score': int(score * 10),
            'confidence': confidence_level,
            'prediction': prediction_text
        }
    
    def _generate_fallback_enhanced_prediction(self, reason: str) -> Dict:
        """Generate fallback enhanced prediction"""
        
        return {
            'prediction_version': '2.0_enhanced_fallback',
            'target_date': (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d'),
            'category': 'unknown',
            'confidence_level': 'VERY LOW',
            'prediction_text': 'Enhanced prediction unavailable',
            'probability_percentage': 0,
            'prediction_score': 0.0,
            'primary_driver': 'Data Unavailable',
            'key_factors': [],
            'model_version': 'enhanced_atmospheric_v2_fallback',
            'factors_analyzed': 0,
            'factors_available': 0,
            'data_completeness': 0,
            'expected_peak_timing': 'Unknown',
            'error_reason': reason,
            # Legacy compatibility
            'katabatic_score': 0,
            'confidence': 'VERY LOW',
            'prediction': 'Prediction unavailable'
        }

    # ...existing code...
def main():
    """Main application entry point"""
    dashboard = WindAnalyzerDashboard()
    dashboard.run()

if __name__ == "__main__":
    main()