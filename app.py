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

# Import our modules
from config import validate_config, DISPLAY_CONFIG, ANALYSIS_CONFIG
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
        tab1, tab2, tab3, tab4 = st.tabs(["Wind Sessions", "Recent Measurements", "Daily Summary", "Export Data"])
        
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
            # Daily summary
            daily_patterns = self.analyzer.analyze_daily_patterns()
            
            if daily_patterns and 'daily_summary' in daily_patterns:
                summary_df = pd.DataFrame.from_dict(daily_patterns['daily_summary'], orient='index')
                summary_df.index.name = 'Date'
                summary_df = summary_df.reset_index()
                
                st.dataframe(
                    summary_df,
                    column_config={
                        'Date': 'Date',
                        'wind_speed_mean': st.column_config.NumberColumn('Avg Wind (mph)', format="%.1f"),
                        'wind_speed_max': st.column_config.NumberColumn('Max Wind (mph)', format="%.1f"),
                        'is_strong_wind_event_sum': st.column_config.NumberColumn('Strong Wind Events', format="%d")
                    },
                    use_container_width=True
                )
            else:
                st.info("No daily summary data available")
        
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
                    title="Daily Average Morning Wind Speed (Wing Foiling Conditions)",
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
            
            # Katabatic Prediction for Verification
            prediction = weather_summary.get('katabatic_prediction', {})
            if prediction:
                st.markdown("### 🔮 Tonight's Katabatic Prediction")
                
                pred_col1, pred_col2, pred_col3 = st.columns(3)
                
                with pred_col1:
                    confidence = prediction.get('confidence', 'Unknown')
                    prediction_text = prediction.get('prediction', 'No prediction')
                    
                    if confidence == 'HIGH':
                        st.success(f"**{confidence} CONFIDENCE**")
                        st.markdown(f"🌪️ {prediction_text}")
                    elif confidence == 'MODERATE':
                        st.warning(f"**{confidence} CONFIDENCE**")
                        st.markdown(f"🟡 {prediction_text}")
                    else:
                        st.info(f"**{confidence} CONFIDENCE**") 
                        st.markdown(f"🔍 {prediction_text}")
                
                with pred_col2:
                    peak_timing = prediction.get('peak_timing', 'Unknown')
                    expected_dir = prediction.get('expected_direction', 'Unknown')
                    st.markdown("**Peak Timing:**")
                    st.markdown(f"⏰ {peak_timing}")
                    st.markdown("**Expected Direction:**")
                    st.markdown(f"🧭 {expected_dir}")
                
                with pred_col3:
                    expected_strength = prediction.get('expected_strength', 'Unknown')
                    verification_note = prediction.get('verification_note', 'No verification needed')
                    st.markdown("**Expected Strength:**")
                    st.markdown(f"💨 {expected_strength}")
                    st.markdown("**Verification:**")
                    st.markdown(f"📝 {verification_note}")
                
                # Prediction details in info box
                prediction_date = prediction.get('date_predicted_for', 'Unknown')
                prediction_time = prediction.get('prediction_time', 'Unknown')
                score = prediction.get('katabatic_score', 0)
                percentage = prediction.get('percentage', 0)
                
                st.info(f"""
                **Prediction Made:** {prediction_time[:19]} for {prediction_date}  
                **Katabatic Score:** {score}/10 ({percentage}%)  
                **Track this prediction to verify accuracy!**
                """)
            
            # Add expandable section with technical details
            with st.expander("🔧 Technical Analysis Details"):
                st.markdown("### Current Weather Conditions")
                
                recent_conditions = weather_summary.get('recent_conditions', {})
                
                # Create comparison table
                if 'morrison' in recent_conditions and 'evergreen' in recent_conditions:
                    morrison_data = recent_conditions['morrison']
                    evergreen_data = recent_conditions['evergreen']
                    
                    comparison_data = {
                        'Location': ['Morrison (5,675 ft)', 'Evergreen (7,220 ft)', 'Difference'],
                        'Temperature (°C)': [
                            f"{morrison_data.get('avg_temp_c', 0):.1f}",
                            f"{evergreen_data.get('avg_temp_c', 0):.1f}", 
                            f"{(evergreen_data.get('avg_temp_c', 0) - morrison_data.get('avg_temp_c', 0)):.1f}"
                        ],
                        'Pressure (mb)': [
                            f"{morrison_data.get('avg_pressure_mb', 0):.1f}",
                            f"{evergreen_data.get('avg_pressure_mb', 0):.1f}",
                            f"{(morrison_data.get('avg_pressure_mb', 0) - evergreen_data.get('avg_pressure_mb', 0)):.1f}"
                        ],
                        'Humidity (%)': [
                            f"{morrison_data.get('avg_humidity', 0):.1f}",
                            f"{evergreen_data.get('avg_humidity', 0):.1f}",
                            f"{(evergreen_data.get('avg_humidity', 0) - morrison_data.get('avg_humidity', 0)):.1f}"
                        ],
                        'Cloud Cover (%)': [
                            f"{morrison_data.get('avg_cloud_cover', 0):.1f}",
                            f"{evergreen_data.get('avg_cloud_cover', 0):.1f}",
                            f"{(evergreen_data.get('avg_cloud_cover', 0) - morrison_data.get('avg_cloud_cover', 0)):.1f}"
                        ]
                    }
                    
                    df_comparison = pd.DataFrame(comparison_data)
                    st.dataframe(df_comparison, use_container_width=True)
                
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
                
                st.markdown("### Key Findings")
                st.markdown("""
                - **June 29 & July 2**: Your "good wind days" were **synoptic weather patterns** (regional winds), not katabatic flows
                - **Wind Direction**: Good days had southerly winds (164-174°), katabatic requires westerly (225-315°)
                - **Pattern Type**: Morrison experiences terrain-enhanced regional winds rather than true mountain katabatic flows
                """)
        
        except Exception as e:
            st.error(f"Error loading weather analysis: {str(e)}")
            st.markdown("Weather analysis temporarily unavailable. Check system logs for details.")

    # ...existing code...
def main():
    """Main application entry point"""
    dashboard = WindAnalyzerDashboard()
    dashboard.run()

if __name__ == "__main__":
    main()