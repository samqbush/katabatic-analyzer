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
from analyzer import KatabticAnalyzer
from timezone_utils import get_morrison_now, get_date_string

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Page configuration
st.set_page_config(
    page_title="Katabatic Wind Analyzer",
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
    .katabatic-event {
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

class KatabticDashboard:
    """Main dashboard application class"""
    
    def __init__(self):
        """Initialize dashboard components"""
        try:
            validate_config()
            self.db = WindDatabase()
            self.collector = EcowittCollector()
            self.analyzer = KatabticAnalyzer(self.db)
            self.config_valid = True
        except Exception as e:
            st.error(f"Configuration error: {e}")
            self.config_valid = False
    
    def run(self):
        """Run the main dashboard"""
        # Header
        st.title("🌪️ Katabatic Wind Analyzer")
        st.subheader("Morrison, Colorado Wind Pattern Analysis")
        
        if not self.config_valid:
            st.error("Please check your configuration and API credentials in the .env file")
            return
        
        # Sidebar for configuration and controls
        self._render_sidebar()
        
        # Main dashboard content
        self._render_main_content()
    
    def _render_sidebar(self):
        """Render sidebar with controls and configuration"""
        st.sidebar.header("Data Collection")
        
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
        **Katabatic Threshold:** {ANALYSIS_CONFIG['katabatic_threshold_mph']} mph  
        **Morning Hours:** {ANALYSIS_CONFIG['morning_start_hour']}:00 - {ANALYSIS_CONFIG['morning_end_hour']}:00  
        **Timezone:** America/Denver
        """)
    
    def _render_main_content(self):
        """Render main dashboard content"""
        # Data status overview
        self._render_data_status()
        
        st.markdown("---")
        
        # Key metrics
        self._render_key_metrics()
        
        st.markdown("---")
        
        # Charts and visualizations
        self._render_visualizations()
        
        st.markdown("---")
        
        # Data tables
        self._render_data_tables()
    
    def _render_data_status(self):
        """Render data availability status for recent days"""
        st.subheader("📊 Data Status (Last 7 Days)")
        
        # Get data summary
        summary = self.db.get_data_summary(days=7)
        
        # Display as columns for each day
        cols = st.columns(7)
        
        end_date = get_morrison_now().date() - timedelta(days=1)
        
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
    
    def _render_key_metrics(self):
        """Render key metrics and summary cards"""
        st.subheader("🌪️ Katabatic Events Summary")
        
        # Get event summary
        event_summary = self.analyzer.get_event_summary(days=7)
        
        # Display metrics in columns
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                label="Events This Week",
                value=event_summary['total_events']
            )
        
        with col2:
            st.metric(
                label="Strongest Wind",
                value=f"{event_summary['strongest_wind_mph']} mph"
            )
        
        with col3:
            st.metric(
                label="Average Event Wind",
                value=f"{event_summary['average_wind_speed']} mph"
            )
        
        with col4:
            latest_date = event_summary['latest_event_date']
            if latest_date:
                latest_display = pd.to_datetime(latest_date).strftime('%m/%d')
            else:
                latest_display = "None"
            
            st.metric(
                label="Latest Event",
                value=latest_display
            )
    
    def _render_visualizations(self):
        """Render charts and visualizations"""
        st.subheader("📈 Morning Wind Speed Analysis (6-8am)")
        
        # Get recent wind data
        end_date = get_date_string(get_morrison_now() - timedelta(days=1))
        start_date = get_date_string(get_morrison_now() - timedelta(days=14))
        
        df = self.db.get_wind_data(start_date, end_date, morning_only=True)
        
        if not df.empty:
            # Convert datetime for plotting
            df['datetime_local'] = pd.to_datetime(df['datetime_local'])
            
            # Create time series chart
            fig = go.Figure()
            
            # Add wind speed line
            fig.add_trace(go.Scatter(
                x=df['datetime_local'],
                y=df['wind_speed'],
                mode='lines+markers',
                name='Wind Speed',
                line=dict(color='#1f77b4'),
                marker=dict(size=4)
            ))
            
            # Add katabatic threshold line
            fig.add_hline(
                y=ANALYSIS_CONFIG['katabatic_threshold_mph'],
                line_dash="dash",
                line_color="red",
                annotation_text=f"Katabatic Threshold ({ANALYSIS_CONFIG['katabatic_threshold_mph']} mph)"
            )
            
            # Highlight katabatic events
            katabatic_events = df[df['is_katabatic_event'] == True]
            if not katabatic_events.empty:
                fig.add_trace(go.Scatter(
                    x=katabatic_events['datetime_local'],
                    y=katabatic_events['wind_speed'],
                    mode='markers',
                    name='Katabatic Events',
                    marker=dict(color='red', size=8, symbol='star')
                ))
            
            fig.update_layout(
                title="Morning Wind Speed Patterns",
                xaxis_title="Date/Time",
                yaxis_title="Wind Speed (mph)",
                height=DISPLAY_CONFIG['chart_height'],
                hovermode='x unified'
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Daily maximum wind speeds
            daily_max = df.groupby('date')['wind_speed'].max().reset_index()
            
            if len(daily_max) > 1:
                fig_daily = px.bar(
                    daily_max,
                    x='date',
                    y='wind_speed',
                    title="Daily Maximum Morning Wind Speed",
                    labels={'wind_speed': 'Max Wind Speed (mph)', 'date': 'Date'}
                )
                
                fig_daily.add_hline(
                    y=ANALYSIS_CONFIG['katabatic_threshold_mph'],
                    line_dash="dash",
                    line_color="red"
                )
                
                fig_daily.update_layout(height=300)
                st.plotly_chart(fig_daily, use_container_width=True)
        
        else:
            st.warning("No morning wind data available for visualization")
    
    def _render_data_tables(self):
        """Render data tables"""
        st.subheader("📋 Recent Data")
        
        # Tabs for different data views
        tab1, tab2, tab3, tab4 = st.tabs(["Katabatic Events", "Recent Measurements", "Daily Summary", "Export Data"])
        
        with tab1:
            # Recent katabatic events
            events_df = self.db.get_katabatic_events(limit=20)
            
            if not events_df.empty:
                # Format for display
                events_display = events_df.copy()
                events_display['datetime_local'] = pd.to_datetime(events_display['datetime_local']).dt.strftime('%Y-%m-%d %H:%M')
                events_display['wind_speed'] = events_display['wind_speed'].round(1)
                
                if 'wind_gust' in events_display.columns:
                    events_display['wind_gust'] = events_display['wind_gust'].round(1)
                
                st.dataframe(
                    events_display,
                    column_config={
                        'datetime_local': 'Date/Time',
                        'wind_speed': st.column_config.NumberColumn('Wind Speed (mph)', format="%.1f"),
                        'wind_gust': st.column_config.NumberColumn('Wind Gust (mph)', format="%.1f"),
                        'wind_direction': st.column_config.NumberColumn('Direction (°)', format="%.0f")
                    },
                    use_container_width=True
                )
            else:
                st.info("No katabatic events found in recent data")
        
        with tab2:
            # Recent measurements
            end_date = get_date_string(get_morrison_now() - timedelta(days=1))
            start_date = get_date_string(get_morrison_now() - timedelta(days=3))
            
            recent_df = self.db.get_wind_data(start_date, end_date)
            
            if not recent_df.empty:
                # Format for display
                display_df = recent_df.tail(50).copy()
                display_df['datetime_local'] = pd.to_datetime(display_df['datetime_local']).dt.strftime('%Y-%m-%d %H:%M')
                
                # Select relevant columns
                columns = ['datetime_local', 'wind_speed', 'wind_gust', 'wind_direction', 'is_morning_hours', 'is_katabatic_event']
                display_df = display_df[columns]
                
                st.dataframe(
                    display_df,
                    column_config={
                        'datetime_local': 'Date/Time',
                        'wind_speed': st.column_config.NumberColumn('Wind Speed (mph)', format="%.1f"),
                        'wind_gust': st.column_config.NumberColumn('Wind Gust (mph)', format="%.1f"),
                        'wind_direction': st.column_config.NumberColumn('Direction (°)', format="%.0f"),
                        'is_morning_hours': 'Morning Hours',
                        'is_katabatic_event': 'Katabatic Event'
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
                        'is_katabatic_event_sum': st.column_config.NumberColumn('Katabatic Events', format="%d")
                    },
                    use_container_width=True
                )
            else:
                st.info("No daily summary data available")
        
        with tab4:
            # Data export functionality
            st.subheader("Export Data")
            
            col1, col2 = st.columns(2)
            
            with col1:
                export_start = st.date_input("Export Start Date", value=get_morrison_now().date() - timedelta(days=7))
                export_end = st.date_input("Export End Date", value=get_morrison_now().date() - timedelta(days=1))
            
            with col2:
                export_type = st.selectbox("Data Type", [
                    "All Data",
                    "Morning Hours Only", 
                    "Katabatic Events Only"
                ])
            
            if st.button("Generate Export"):
                start_str = export_start.strftime('%Y-%m-%d')
                end_str = export_end.strftime('%Y-%m-%d')
                
                # Get data based on selection
                if export_type == "All Data":
                    export_df = self.db.get_wind_data(start_str, end_str)
                elif export_type == "Morning Hours Only":
                    export_df = self.db.get_wind_data(start_str, end_str, morning_only=True)
                else:  # Katabatic Events Only
                    export_df = self.db.get_wind_data(start_str, end_str, katabatic_only=True)
                
                if not export_df.empty:
                    # Format for export
                    export_df['datetime_local'] = pd.to_datetime(export_df['datetime_local']).dt.strftime('%Y-%m-%d %H:%M:%S')
                    
                    # Convert to CSV
                    csv = export_df.to_csv(index=False)
                    
                    # Download button
                    filename = f"katabatic_wind_data_{start_str}_to_{end_str}_{export_type.lower().replace(' ', '_')}.csv"
                    st.download_button(
                        label="Download CSV",
                        data=csv,
                        file_name=filename,
                        mime="text/csv"
                    )
                    
                    st.success(f"Generated export with {len(export_df)} records")
                    
                    # Show preview
                    st.subheader("Preview")
                    st.dataframe(export_df.head(10))
                    
                else:
                    st.warning("No data found for the selected criteria")
    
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

def main():
    """Main application entry point"""
    dashboard = KatabticDashboard()
    dashboard.run()

if __name__ == "__main__":
    main()