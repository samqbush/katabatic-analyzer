"""
Katabatic Wind Analyzer - Simplified Main Dashboard
Morrison, Colorado Wind Pattern Analysis
Focused on Enhanced Katabatic Wind Prediction
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import logging
from datetime import datetime, timedelta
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
    .enhanced-prediction {
        background-color: #e8f5e8;
        padding: 1.5rem;
        border-radius: 0.75rem;
        border-left: 6px solid #28a745;
    }
    .navigation-card {
        background-color: #f8f9fa;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #007bff;
    }
</style>
""", unsafe_allow_html=True)

class SimplifiedWindAnalyzerDashboard:
    """Simplified dashboard focused on Enhanced Katabatic Wind Prediction"""
    
    def __init__(self):
        """Initialize dashboard components"""
        try:
            self.config_valid = validate_config()
            self.db = WindDatabase()
            self.collector = EcowittCollector()
            self.analyzer = WindAnalyzer(self.db)
        except Exception as e:
            st.error(f"Configuration error: {e}")
            self.config_valid = False
    
    def run(self):
        """Run the main dashboard"""
        # Header
        st.title("🌪️ Morrison Wind Analyzer")
        st.subheader("Enhanced Katabatic Wind Prediction System")
        
        if not self.config_valid:
            st.error("Please check your configuration.")
            return
        
        # Sidebar for basic controls
        self._render_sidebar()
        
        # Main dashboard content
        self._render_main_content()
    
    def _render_sidebar(self):
        """Render sidebar with basic controls"""
        st.sidebar.header("Quick Actions")
        
        # Data collection buttons
        if st.sidebar.button("Collect Yesterday"):
            self._collect_yesterday()
        
        if st.sidebar.button("Collect Today"):
            self._collect_today()
        
        if st.sidebar.button("Fill Missing Days"):
            self._fill_missing_days()
        
        st.sidebar.markdown("---")
        
        # Configuration display
        st.sidebar.subheader("Settings")
        st.sidebar.info(f"""
        **Wind Threshold:** {ANALYSIS_CONFIG['wind_threshold_mph']} mph  
        **Morning Hours:** {ANALYSIS_CONFIG['morning_start_hour']}:00 - {ANALYSIS_CONFIG['morning_end_hour']}:00  
        **Timezone:** America/Denver
        """)
    
    def _render_main_content(self):
        """Render main dashboard content"""
        # Enhanced Katabatic Wind Prediction - Main Feature
        self._render_enhanced_prediction_section()
        
        st.markdown("---")
        
        # Simple data status overview
        self._render_simple_data_status()
        
        st.markdown("---")
        
        # Analysis Navigation Hub
        self._render_analysis_navigation()
    
    def _render_enhanced_prediction_section(self):
        """Render Enhanced Katabatic Wind Prediction - Main Dashboard Feature"""
        st.header("🔮 Enhanced Katabatic Wind Prediction")
        st.caption("Advanced multi-factor atmospheric analysis for Morrison, Colorado")
        
        try:
            # Get enhanced prediction
            prediction = self._get_enhanced_prediction()
            
            if 'error' in prediction:
                st.error(f"Prediction Error: {prediction['error']}")
                st.info("🔗 **For detailed analysis**, visit the [Raw Data & Causation](Raw_Data_Causation) page")
                return
            
            # Main prediction display
            col1, col2, col3 = st.columns(3)
            
            with col1:
                prediction_score = prediction.get('probability', 0)
                st.metric(
                    "Excellent Day Probability", 
                    f"{prediction_score:.1%}",
                    delta=prediction.get('confidence_level', 'Unknown')
                )
            
            with col2:
                primary_driver = prediction.get('primary_driver', 'Unknown')
                st.metric(
                    "Primary Factor",
                    primary_driver.replace('_', ' ').title(),
                    delta=f"Model v{prediction.get('model_version', '2.0')}"
                )
            
            with col3:
                data_completeness = prediction.get('data_completeness', 0)
                st.metric(
                    "Data Completeness",
                    f"{data_completeness:.0f}%",
                    delta=f"{prediction.get('factors_available', 0)}/{prediction.get('factors_analyzed', 0)} factors"
                )
            
            # Contributing factors
            key_factors = prediction.get('key_factors', {})
            if key_factors and len(key_factors) > 0:
                st.markdown("### 🎯 Top Contributing Factors")
                
                factor_cols = st.columns(min(len(key_factors), 3))
                for i, (factor_name, factor_data) in enumerate(list(key_factors.items())[:3]):
                    with factor_cols[i]:
                        contribution = factor_data.get('contribution', 0)
                        value = factor_data.get('value', 'N/A')
                        
                        st.metric(
                            factor_name.replace('_', ' ').title(),
                            f"{contribution:.3f}",
                            delta=f"Value: {value}"
                        )
            
            # Model insights
            st.markdown("### 💡 Prediction Insights")
            prediction_text = prediction.get('prediction', 'No prediction available')
            st.info(prediction_text)
            
            # Expected timing
            expected_timing = prediction.get('expected_peak_timing', 'Variable')
            st.markdown(f"**Expected Peak Timing:** {expected_timing}")
            
            # Detailed factor analysis
            self._render_atmospheric_factor_analysis(prediction)
            
        except Exception as e:
            st.error(f"Enhanced Prediction Error: {e}")
            st.info("🔗 **For detailed analysis**, visit the [Raw Data & Causation](Raw_Data_Causation) page")
    
    def _render_simple_data_status(self):
        """Render simple data status overview"""
        st.subheader("📊 Data Status")
        
        summary = self.db.get_data_summary(days=7)
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Data Coverage", f"{summary['data_coverage']:.1f}%")
        
        with col2:
            st.metric("Total Records", f"{summary['total_records']:,}")
        
        with col3:
            st.metric("Missing Days", f"{len(summary['missing_dates'])}")
    
    def _render_analysis_navigation(self):
        """Render analysis navigation hub"""
        st.subheader("🧭 Analysis Navigation")
        st.caption("Access specialized analysis pages for detailed insights")
        
        nav_cols = st.columns(3)
        
        with nav_cols[0]:
            st.markdown("""
            **📊 [Raw Data & Causation](Raw_Data_Causation)**
            - Wind day classification
            - Multi-factor correlation analysis
            - Temperature differential analysis
            - Weather station data
            """)
        
        with nav_cols[1]:
            st.markdown("""
            **🌡️ Enhanced Analysis** *(Coming Soon)*
            - Atmospheric stability analysis
            - Pressure gradient evolution
            - Synoptic pattern detection
            - Advanced meteorological factors
            """)
        
        with nav_cols[2]:
            st.markdown("""
            **⚙️ System Management** *(Coming Soon)*
            - Data collection tools
            - Database maintenance
            - Configuration settings
            - Export functionality
            """)
    
    def _render_atmospheric_factor_analysis(self, prediction: Dict):
        """Render detailed atmospheric factor analysis explaining why conditions are favorable/unfavorable"""
        
        if st.checkbox("🔍 Show Detailed Factor Analysis", key="factor_analysis_toggle"):
            st.markdown("### 🌡️ Key Atmospheric Factors")
            st.caption("Current conditions and how they affect wind development")
            
            try:
                # Get the factor analysis details
                top_predictors = prediction.get('top_predictors', [])
                current_conditions = prediction.get('current_conditions', {})
                
                if not top_predictors:
                    # Try to get fresh factor analysis
                    from multi_factor_katabatic_analyzer import MultiFactorKatabacticAnalyzer
                    
                    multi_analyzer = MultiFactorKatabacticAnalyzer()
                    end_date = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
                    start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
                    
                    comprehensive_data = multi_analyzer.get_comprehensive_analysis(start_date, end_date)
                    
                    if not comprehensive_data.empty:
                        correlations = multi_analyzer.compute_factor_correlations(comprehensive_data)
                        top_predictors = correlations.get('summary', {}).get('top_excellent_day_predictors', [])[:5]
                        current_conditions = self._get_current_atmospheric_conditions()
                
                # Show Morrison vs Evergreen Temperature Analysis First
                self._render_temperature_differential_analysis(current_conditions)
                
                st.markdown("---")
                
                if top_predictors:
                    st.markdown("#### 🎯 Key Predictive Factors")
                    st.caption("How current atmospheric conditions relate to successful wind events")
                    
                    # Create tabs for better organization
                    tabs = st.tabs(["🌡️ Temperature", "🌬️ Atmospheric", "🔄 Pressure", "☁️ Synoptic"])
                    
                    # Categorize factors
                    temp_factors = [p for p in top_predictors if any(temp_word in p['factor'] for temp_word in ['temp', 'cooling', 'elevation', 'gradient'])]
                    atmos_factors = [p for p in top_predictors if any(atm_word in p['factor'] for atm_word in ['stability', 'dewpoint', 'radiative', 'humidity'])]
                    pressure_factors = [p for p in top_predictors if any(press_word in p['factor'] for press_word in ['pressure', 'gradient'])]
                    synoptic_factors = [p for p in top_predictors if any(syn_word in p['factor'] for syn_word in ['pattern', 'katabatic', 'synoptic'])]
                    
                    # Temperature factors tab
                    with tabs[0]:
                        if temp_factors:
                            self._render_factor_category(temp_factors, current_conditions, "Temperature & Cooling")
                        else:
                            st.info("No significant temperature factors in current analysis")
                    
                    # Atmospheric factors tab
                    with tabs[1]:
                        if atmos_factors:
                            self._render_factor_category(atmos_factors, current_conditions, "Atmospheric Stability")
                        else:
                            st.info("No significant atmospheric stability factors in current analysis")
                    
                    # Pressure factors tab
                    with tabs[2]:
                        if pressure_factors:
                            self._render_factor_category(pressure_factors, current_conditions, "Pressure Gradients")
                        else:
                            st.info("No significant pressure gradient factors in current analysis")
                    
                    # Synoptic factors tab
                    with tabs[3]:
                        if synoptic_factors:
                            self._render_factor_category(synoptic_factors, current_conditions, "Synoptic Patterns")
                        else:
                            st.info("No significant synoptic pattern factors in current analysis")
                
                # Summary and recommendations
                st.markdown("---")
                self._render_atmospheric_recommendations(prediction, current_conditions)
                
            except Exception as e:
                st.error(f"Factor analysis error: {e}")
                st.info("Visit the Raw Data & Causation page for detailed atmospheric analysis")
    
    
    def _render_temperature_differential_analysis(self, current_conditions: Dict):
        """Render Morrison vs Evergreen temperature differential analysis"""
        st.markdown("#### 🌡️ Morrison vs Evergreen Temperature Analysis")
        st.caption("How overnight cooling between elevations affects katabatic wind development")
        
        # Data source warning
        if abs(current_conditions.get('morrison_overnight_cooling_c', 0) - current_conditions.get('evergreen_overnight_cooling_c', 0)) < 0.1:
            st.warning("""
            ⚠️ **Data Quality Notice**: Visual Crossing API shows nearly identical cooling rates for both locations. 
            For more accurate temperature differential analysis, check the **Raw Temperature Data** page in the sidebar 
            which compares API data with Weather Channel forecasts.
            """)
        
        # Key temperature metrics
        col1, col2, col3 = st.columns(3)
        
        with col1:
            morrison_cooling = current_conditions.get('morrison_overnight_cooling_c', 0)
            if morrison_cooling != 0:
                st.metric(
                    "Morrison Cooling", 
                    f"{abs(morrison_cooling):.1f}°C",
                    delta="Overnight drop",
                    help="How much Morrison temperature dropped overnight"
                )
            else:
                st.metric("Morrison Cooling", "No data")
        
        with col2:
            evergreen_cooling = current_conditions.get('evergreen_overnight_cooling_c', 0)
            if evergreen_cooling != 0:
                st.metric(
                    "Evergreen Cooling", 
                    f"{abs(evergreen_cooling):.1f}°C",
                    delta="Overnight drop",
                    help="How much Evergreen temperature dropped overnight"
                )
            else:
                st.metric("Evergreen Cooling", "No data")
        
        with col3:
            temp_diff = current_conditions.get('mean_elevation_temp_diff_c', 0)
            if temp_diff != 0:
                delta_text = "Morrison warmer" if temp_diff > 0 else "Evergreen warmer"
                st.metric(
                    "Temperature Difference", 
                    f"{abs(temp_diff):.1f}°C",
                    delta=delta_text,
                    help="Difference between Morrison and Evergreen temperatures"
                )
            else:
                st.metric("Temperature Difference", "No data")
        
        # Temperature range comparison
        morrison_max = current_conditions.get('morrison_max_temp_f', 0)
        morrison_min = current_conditions.get('morrison_min_temp_f', 0)
        evergreen_max = current_conditions.get('evergreen_max_temp_f', 0)
        evergreen_min = current_conditions.get('evergreen_min_temp_f', 0)
        
        if morrison_max and evergreen_max:
            st.markdown("**📊 Temperature Ranges (Visual Crossing API):**")
            col_a, col_b = st.columns(2)
            with col_a:
                st.info(f"**Morrison**: {morrison_max:.0f}°F → {morrison_min:.0f}°F ({morrison_max-morrison_min:.0f}°F drop)")
            with col_b:
                st.info(f"**Evergreen**: {evergreen_max:.0f}°F → {evergreen_min:.0f}°F ({evergreen_max-evergreen_min:.0f}°F drop)")
        
        # Temperature inversion analysis
        if current_conditions.get('temperature_inversion_strength_c', 0) > 0:
            inversion_strength = current_conditions['temperature_inversion_strength_c']
            inversion_prob = current_conditions.get('temperature_inversion_probability', 0) * 100
            
            if inversion_strength > 3:
                st.success(f"🟢 **Strong Temperature Inversion**: {inversion_strength:.1f}°C difference ({inversion_prob:.0f}% probability) - Excellent for katabatic winds")
            elif inversion_strength > 1.5:
                st.info(f"🟡 **Moderate Temperature Inversion**: {inversion_strength:.1f}°C difference ({inversion_prob:.0f}% probability) - Good for katabatic winds")
            else:
                st.warning(f"🟠 **Weak Temperature Inversion**: {inversion_strength:.1f}°C difference ({inversion_prob:.0f}% probability) - Limited katabatic potential")
        else:
            st.error("🔴 **No Temperature Inversion Detected** - Poor conditions for katabatic winds")
        
        # Link to detailed analysis
        st.markdown("🔍 **Check the 'Raw Temperature Data' page in the sidebar for detailed comparison →**")
    
    def _render_factor_category(self, factors: List[Dict], current_conditions: Dict, category_name: str):
        """Render a category of atmospheric factors"""
        
        for i, predictor in enumerate(factors, 1):
            factor_name = predictor['factor']
            correlation = predictor['correlation']
            data_coverage = predictor.get('data_coverage_pct', 0)
            
            # Determine correlation strength in plain language
            abs_corr = abs(correlation)
            if abs_corr >= 0.5:
                strength_label = "Very Strong"
                strength_color = "green"
            elif abs_corr >= 0.3:
                strength_label = "Strong"  
                strength_color = "blue"
            elif abs_corr >= 0.15:
                strength_label = "Moderate"
                strength_color = "orange"
            else:
                strength_label = "Weak"
                strength_color = "red"
            
            # Create expandable section for each factor
            with st.expander(f"{factor_name.replace('_', ' ').title()}", expanded=False):
                
                # Factor description
                factor_description = self._get_factor_description(factor_name)
                st.markdown(f"**What it measures:** {factor_description}")
                
                # Current value and correlation info side by side
                col1, col2 = st.columns(2)
                
                with col1:
                    current_value = current_conditions.get(factor_name, None)
                    if current_value is not None and current_value != 'No data available':
                        # Format value appropriately
                        if isinstance(current_value, (int, float)):
                            if abs(current_value) >= 100:
                                value_str = f"{current_value:.0f}"
                            elif abs(current_value) >= 10:
                                value_str = f"{current_value:.1f}"
                            else:
                                value_str = f"{current_value:.2f}"
                        else:
                            value_str = str(current_value)
                        
                        st.metric("Current Value", value_str)
                    else:
                        st.warning("No current data")
                
                with col2:
                    # Correlation info
                    direction = "Higher values help" if correlation > 0 else "Lower values help"
                    st.metric("Predictive Power", strength_label, delta=f"r={correlation:.3f}")
                    st.caption(f"{direction} wind development")
                
                # Data quality indicator
                if data_coverage < 70:
                    st.warning(f"⚠️ Limited data coverage ({data_coverage:.0f}% of days)")
                elif data_coverage < 90:
                    st.info(f"ℹ️ Good data coverage ({data_coverage:.0f}% of days)")
                else:
                    st.success(f"✅ Excellent data coverage ({data_coverage:.0f}% of days)")
                
                # Factor impact explanation if current value is available
                if current_value is not None and current_value != 'No data available':
                    self._explain_factor_impact(factor_name, current_value, correlation)
    
    def _render_atmospheric_recommendations(self, prediction: Dict, current_conditions: Dict):
        """Render atmospheric recommendations based on current conditions"""
        st.markdown("#### 💡 Atmospheric Insights & Recommendations")
        
        category = prediction.get('category', 'unknown')
        
        # Temperature-specific recommendations
        if current_conditions.get('temperature_inversion_strength_c', 0) > 0:
            inversion_strength = current_conditions['temperature_inversion_strength_c']
            if inversion_strength > 3:
                st.success("🌡️ **Temperature conditions are excellent** - Strong temperature inversion supporting katabatic flow")
            elif inversion_strength > 1.5:
                st.info("🌡️ **Temperature conditions are good** - Moderate inversion should support some katabatic activity")
            else:
                st.warning("🌡️ **Temperature conditions are marginal** - Weak inversion may limit wind development")
        else:
            st.error("🌡️ **Temperature conditions are poor** - No temperature inversion detected")
        
        # Overall recommendations based on category
        if category == 'excellent':
            st.success("""
            🎯 **Excellent Conditions Detected**
            - All key atmospheric factors are aligned for strong katabatic winds
            - Best wind development expected between 2:00-6:00 AM
            - Monitor for peak intensity around 4:00 AM
            """)
        elif category == 'good':
            st.info("""
            🎯 **Good Conditions Present**
            - Most atmospheric factors support wind development
            - Moderate katabatic activity expected
            - Check for gradual strengthening overnight
            """)
        elif category == 'marginal':
            st.warning("""
            🎯 **Marginal Conditions**
            - Some favorable factors but not optimal alignment
            - Limited wind development possible
            - Monitor for changes as night progresses
            """)
        else:
            st.error("""
            🎯 **Poor Conditions**
            - Atmospheric factors do not support katabatic development
            - Strong wind events unlikely
            - Wait for better atmospheric alignment
            """)
        
        # Additional insights
        st.markdown("**🔍 For detailed analysis**, visit the [Raw Data & Causation](Raw_Data_Causation) page")

    def _get_factor_description(self, factor_name: str) -> str:
        """Get human-readable description of atmospheric factors"""
        
        descriptions = {
            'evergreen_overnight_cooling_c': 'How much Evergreen (high elevation) cooled overnight. Negative values show temperature drop. Stronger cooling (more negative) creates better temperature inversions.',
            'morrison_overnight_cooling_c': 'How much Morrison (low elevation) cooled overnight. Negative values show temperature drop. Compare with Evergreen to assess differential cooling.',
            'katabatic_potential_score': 'Overall atmospheric potential for katabatic wind development based on synoptic patterns. Values 0-1, higher is better.',
            'pattern_confidence': 'Confidence level in current synoptic pattern analysis and katabatic potential assessment. Values 0-1, higher means more reliable.',
            'atmospheric_stability_index': 'Atmospheric stability measure. Values 0-1. Higher values indicate more stable conditions that support katabatic flows.',
            'avg_pressure_gradient_mb': 'Average pressure gradient between Morrison and Evergreen (mb). Positive gradients support downslope (katabatic) flow. Typical range: -2 to +4 mb.',
            'overnight_cooling_efficiency': 'How efficiently the atmosphere cools overnight through radiative processes. Scale: 0-1 (0% to 100%), higher is better.',
            'mean_elevation_temp_diff_c': 'Morrison minus Evergreen temperature difference (°C). Negative values mean Evergreen is colder (good for katabatic winds). Scale: -10°C to +5°C typical.',
            'overnight_elevation_diff_mean': 'Average overnight temperature difference between Morrison and Evergreen (°C). Negative values indicate temperature inversion. Scale: -8°C to +3°C.',
            'elevation_gradient_c_per_1000ft': 'Temperature change per 1000 feet of elevation (°C/1000ft). Negative values indicate temperature inversion (colder at higher elevation). Scale: -6 to +2°C/1000ft typical.',
            'dewpoint_depression_avg_c': 'Difference between temperature and dewpoint (°C). Scale: 0-20°C typical range. Higher values indicate drier air, better for radiative cooling and katabatic wind development.',
            'radiative_cooling_potential': 'Atmospheric potential for radiative cooling based on humidity and cloud cover. Values 0-1, higher is better.',
            'moisture_stability_score': 'Atmospheric moisture stability that affects cooling efficiency. Values 0-1, higher indicates more stable moisture conditions.',
            'temperature_inversion_strength_c': 'Strength of temperature inversion between Morrison and Evergreen (°C). Higher values indicate stronger inversions. Scale: 0-8°C typical, >3°C excellent.',
            'temperature_inversion_probability': 'Probability (0-1) that a temperature inversion will develop or persist. Scale: 0% to 100%.',
            'differential_cooling_advantage_c': 'How much more Evergreen cools compared to Morrison (°C). Negative values are favorable for katabatic winds. Scale: -8°C to +3°C.'
        }
        
        return descriptions.get(factor_name, f'Atmospheric factor: {factor_name.replace("_", " ").title()}')
    
    def _explain_factor_impact(self, factor_name: str, current_value, correlation: float):
        """Explain how the current factor value impacts wind conditions"""
        
        if current_value == 'No data available':
            st.warning("Cannot assess impact without current data")
            return
        
        try:
            current_val = float(current_value) if isinstance(current_value, (int, float)) else 0
        except:
            st.info("Value format prevents detailed impact analysis")
            return
        
        # Factor-specific impact explanations
        if factor_name == 'evergreen_overnight_cooling_c':
            if current_val < -5:
                st.success(f"🟢 **Excellent cooling** ({current_val:.1f}°C): Strong temperature inversion likely")
            elif current_val < -2:
                st.info(f"🟡 **Moderate cooling** ({current_val:.1f}°C): Some inversion development expected")
            else:
                st.error(f"🔴 **Insufficient cooling** ({current_val:.1f}°C): Weak or no temperature inversion")
        
        elif factor_name == 'elevation_gradient_c_per_1000ft':
            if abs(current_val) > 3:
                st.success(f"🟢 **Strong gradient** ({current_val:.1f}°C/1000ft): Good elevation temperature difference")
            elif abs(current_val) > 1:
                st.info(f"🟡 **Moderate gradient** ({current_val:.1f}°C/1000ft): Some elevation difference")
            else:
                st.error(f"🔴 **Weak gradient** ({current_val:.1f}°C/1000ft): Poor elevation temperature difference")
        
        elif factor_name == 'atmospheric_stability_index':
            if current_val > 0.7:
                st.success(f"🟢 **Highly stable** ({current_val:.2f}): Excellent for katabatic development")
            elif current_val > 0.4:
                st.info(f"🟡 **Moderately stable** ({current_val:.2f}): Supports some katabatic flow")
            else:
                st.error(f"🔴 **Unstable conditions** ({current_val:.2f}): Poor for katabatic development")
        
        elif factor_name == 'dewpoint_depression_avg_c':
            if current_val >= 15:
                st.success(f"🟢 **Very dry air** ({current_val:.1f}°C): Excellent for radiative cooling and katabatic development")
            elif current_val >= 10:
                st.success(f"🟢 **Dry air** ({current_val:.1f}°C): Good conditions for radiative cooling")
            elif current_val >= 5:
                st.info(f"🟡 **Moderately dry** ({current_val:.1f}°C): Some radiative cooling potential")
            elif current_val >= 2:
                st.warning(f"🟠 **Moist air** ({current_val:.1f}°C): Limited radiative cooling potential")
            else:
                st.error(f"🔴 **Very moist air** ({current_val:.1f}°C): Poor conditions for radiative cooling")
        
        elif factor_name == 'avg_pressure_gradient_mb':
            if current_val >= 2:
                st.success(f"🟢 **Strong downslope gradient** ({current_val:.1f} mb): Excellent pressure support for katabatic flow")
            elif current_val >= 1:
                st.success(f"🟢 **Good downslope gradient** ({current_val:.1f} mb): Good pressure support for katabatic flow")
            elif current_val >= 0:
                st.info(f"🟡 **Neutral gradient** ({current_val:.1f} mb): Some pressure support")
            elif current_val >= -1:
                st.warning(f"🟠 **Weak upslope gradient** ({current_val:.1f} mb): Opposes katabatic flow")
            else:
                st.error(f"🔴 **Strong upslope gradient** ({current_val:.1f} mb): Strongly opposes katabatic flow")
        
        elif factor_name in ['mean_elevation_temp_diff_c', 'overnight_elevation_diff_mean']:
            if current_val <= -5:
                st.success(f"🟢 **Strong temperature inversion** ({current_val:.1f}°C): Evergreen much colder - excellent for katabatic winds")
            elif current_val <= -2:
                st.success(f"🟢 **Good temperature inversion** ({current_val:.1f}°C): Evergreen colder - good for katabatic winds")
            elif current_val <= 0:
                st.info(f"🟡 **Weak temperature inversion** ({current_val:.1f}°C): Slight temperature difference")
            elif current_val <= 2:
                st.warning(f"🟠 **No inversion** ({current_val:.1f}°C): Morrison colder - opposes katabatic flow")
            else:
                st.error(f"🔴 **Strong anti-inversion** ({current_val:.1f}°C): Morrison much colder - strongly opposes katabatic flow")
        
        else:
            # Generic impact based on correlation
            if correlation > 0:
                if current_val > 0:
                    st.info(f"🟡 **Positive value** ({current_val:.2f}): Supports wind development")
                else:
                    st.warning(f"🟠 **Negative value** ({current_val:.2f}): Less favorable for wind development")
            else:
                if current_val < 0:
                    st.info(f"🟡 **Negative value** ({current_val:.2f}): Supports wind development (inverse correlation)")
                else:
                    st.warning(f"🟠 **Positive value** ({current_val:.2f}): Less favorable (inverse correlation)")
    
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
        
        try:
            # NEW: Try forecast-based analysis first (Visual Crossing)
            from enhanced_current_conditions_provider import EnhancedCurrentConditionsProvider
            
            logger.info("Using Enhanced Current Conditions Provider (Visual Crossing forecast data)")
            provider = EnhancedCurrentConditionsProvider()
            forecast_conditions = provider.get_current_atmospheric_conditions()
            
            if forecast_conditions and forecast_conditions.get('total_factors', 0) > 5:
                logger.info(f"Successfully retrieved {forecast_conditions.get('total_factors')} forecast-based factors")
                return forecast_conditions
            else:
                logger.warning("Insufficient forecast data, falling back to historical analysis")
                
        except Exception as e:
            logger.warning(f"Forecast analysis failed: {e}, falling back to historical analysis")
        
        # FALLBACK: Historical analysis (original method)
        logger.info("Using historical analysis fallback")
        return self._get_historical_atmospheric_conditions()
    
    def _get_historical_atmospheric_conditions(self) -> Dict:
        """Get current atmospheric conditions from historical data (fallback method)"""
        
        conditions = {}
        
        try:
            # Get recent temperature metrics
            from enhanced_temperature_calculator import EnhancedTemperatureDifferentialCalculator
            
            temp_calculator = EnhancedTemperatureDifferentialCalculator()
            yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            today = datetime.now().strftime('%Y-%m-%d')
            
            temp_metrics = temp_calculator.calculate_enhanced_temperature_metrics(yesterday, today)
            
            if not temp_metrics.empty:
                latest_metrics = temp_metrics.iloc[-1]
                
                # Extract key atmospheric conditions
                for factor in ['evergreen_overnight_cooling_c', 'mean_elevation_temp_diff_c', 
                             'overnight_elevation_diff_mean', 'elevation_gradient_c_per_1000ft']:
                    if factor in latest_metrics:
                        conditions[factor] = latest_metrics[factor]
            
            # Add other atmospheric factors if available
            try:
                from atmospheric_stability_analyzer import AtmosphericStabilityAnalyzer
                stability_analyzer = AtmosphericStabilityAnalyzer()
                stability_metrics = stability_analyzer.get_stability_metrics(yesterday, today)
                
                if not stability_metrics.empty:
                    latest_stability = stability_metrics.iloc[-1]
                    for factor in ['atmospheric_stability_index', 'dewpoint_depression_avg_c',
                                 'overnight_cooling_efficiency', 'radiative_cooling_potential']:
                        if factor in latest_stability:
                            conditions[factor] = latest_stability[factor]
                            
            except Exception:
                pass  # Stability analysis optional
            
        except Exception as e:
            logger.debug(f"Could not get historical atmospheric conditions: {e}")
        
        return conditions
    
    def _calculate_enhanced_score(self, top_predictors: List[Dict], conditions: Dict) -> float:
        """Calculate enhanced prediction score based on top predictors and current conditions (CORRECTED)"""
        
        if not top_predictors or not conditions:
            return 0.0
        
        total_weight = 0
        weighted_score = 0
        
        # Add explicit weight for key katabatic temperature factors (even if not in top predictors)
        key_temp_factors = {
            'temperature_inversion_category': 0.4,  # High weight for corrected temperature analysis
            'mean_elevation_temp_diff_c': 0.3,
            'temperature_inversion_probability': 0.3,
            'excellent_katabatic_hours': 0.2
        }
        
        # Score key temperature factors using correct katabatic physics
        for factor, weight in key_temp_factors.items():
            if factor in conditions:
                value = conditions[factor]
                factor_score = self._score_katabatic_factor(factor, value)
                
                if factor_score is not None:
                    weighted_score += factor_score * weight
                    total_weight += weight
                    logger.debug(f"Katabatic factor {factor}: value={value}, score={factor_score:.3f}, weight={weight}")
        
        # Score historical top predictors
        for predictor in top_predictors:
            factor_name = predictor['factor']
            correlation = predictor['correlation']
            
            # Skip if already scored as key temperature factor
            if factor_name in key_temp_factors:
                continue
            
            if factor_name in conditions:
                factor_weight = abs(correlation) * 0.1  # Reduced weight for historical predictors
                factor_value = conditions[factor_name]
                
                if pd.notna(factor_value):
                    # Improved scoring for general factors
                    if isinstance(factor_value, (int, float)):
                        if correlation > 0:
                            # For positive correlation, higher values are better
                            factor_score = min(1.0, max(0.0, (factor_value * 0.5 + 0.5)))
                        else:
                            # For negative correlation, lower values are better
                            factor_score = min(1.0, max(0.0, (0.5 - factor_value * 0.1)))
                    else:
                        factor_score = 0.5  # Neutral for non-numeric
                    
                    weighted_score += factor_score * factor_weight
                    total_weight += factor_weight
        
        final_score = weighted_score / total_weight if total_weight > 0 else 0.0
        logger.info(f"Enhanced prediction score: {final_score:.3f} (total_weight: {total_weight:.3f})")
        return final_score
    
    def _score_katabatic_factor(self, factor_name: str, value) -> Optional[float]:
        """Score individual katabatic factors using correct physics"""
        
        if value is None or pd.isna(value):
            return None
            
        if factor_name == 'temperature_inversion_category':
            category_scores = {
                'excellent': 1.0,
                'good': 0.8,
                'moderate': 0.6,
                'marginal': 0.4,
                'poor': 0.2,
                'none': 0.1
            }
            return category_scores.get(value, 0.5)
            
        elif factor_name == 'mean_elevation_temp_diff_c':
            # CORRECT: More negative = better for katabatic (Evergreen colder than Morrison)
            if isinstance(value, (int, float)):
                if value < -3.0:
                    return 1.0  # Excellent gradient
                elif value < -1.5:
                    return 0.8  # Good gradient
                elif value < -0.5:
                    return 0.6  # Moderate gradient
                elif value < 1.0:
                    return 0.4  # Marginal
                else:
                    return 0.2  # Poor (temperature inversion)
            return None
            
        elif factor_name == 'temperature_inversion_probability':
            # Probability values are already 0-1, use directly
            if isinstance(value, (int, float)):
                return min(1.0, max(0.0, value))
            return None
            
        elif factor_name == 'excellent_katabatic_hours':
            # More excellent hours = better score
            if isinstance(value, (int, float)):
                return min(1.0, value / 15.0)  # Normalize against 15 total hours
            return None
            
        return None
    
    def _format_enhanced_prediction_result(self, score: float, predictors: List[Dict], conditions: Dict) -> Dict:
        """Format enhanced prediction result for display"""
        
        # Determine prediction category
        if score >= 0.7:
            category = 'excellent'
            prediction_text = 'Excellent conditions expected! Strong atmospheric factors aligned for sustained katabatic winds.'
            confidence_level = 'HIGH'
        elif score >= 0.5:
            category = 'good'
            prediction_text = 'Good conditions likely. Several favorable atmospheric factors present.'
            confidence_level = 'MODERATE'
        elif score >= 0.3:
            category = 'marginal'
            prediction_text = 'Marginal conditions possible. Some favorable factors but not optimal alignment.'
            confidence_level = 'LOW'
        else:
            category = 'poor'
            prediction_text = 'Poor conditions expected. Atmospheric factors not favorable for strong katabatic winds.'
            confidence_level = 'LOW'
        
        # Extract key factors that are available
        available_factors = {}
        for i, predictor in enumerate(predictors[:5]):  # Check all top 5 factors for completeness
            factor_name = predictor['factor']
            if factor_name in conditions:
                available_factors[factor_name] = {
                    'value': conditions[factor_name],
                    'correlation': predictor['correlation'],
                    'contribution': abs(predictor['correlation']) * 0.2  # Simplified contribution
                }
        
        target_date = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
        
        return {
            'prediction_version': '2.0_enhanced',
            'target_date': target_date,
            'category': category,
            'probability': score,
            'confidence_level': confidence_level,
            'primary_driver': predictors[0]['factor'].replace('_', ' ').title() if predictors else 'Unknown',
            'key_factors': available_factors,
            'model_version': 'enhanced_atmospheric_v2',
            'factors_analyzed': len(predictors),
            'factors_available': len(available_factors),
            'data_completeness': (len(available_factors) / len(predictors) * 100) if predictors else 0,
            'expected_peak_timing': '2:00 AM - 4:00 AM' if score >= 0.6 else 'Variable',
            'prediction': prediction_text,
            # Add factor analysis details
            'top_predictors': predictors,
            'current_conditions': conditions
        }
    
    def _generate_fallback_enhanced_prediction(self, reason: str) -> Dict:
        """Generate fallback enhanced prediction"""
        
        return {
            'prediction_version': '2.0_enhanced_fallback',
            'target_date': (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d'),
            'category': 'unknown',
            'error': f'Enhanced prediction unavailable: {reason}',
            'fallback_message': 'Visit the Raw Data & Causation page for detailed analysis',
            'prediction': 'Enhanced prediction system temporarily unavailable. Check Raw Data & Causation page for detailed meteorological analysis.'
        }
    
    def _collect_yesterday(self):
        """Collect data for yesterday"""
        try:
            with st.spinner("Collecting yesterday's data..."):
                records = self.collector.collect_yesterday()
                if records:
                    inserted = self.db.insert_wind_data(records)
                    st.success(f"✅ Successfully collected {inserted} records for yesterday")
                else:
                    st.warning("No data collected for yesterday")
        except Exception as e:
            st.error(f"Failed to collect yesterday's data: {e}")
    
    def _collect_today(self):
        """Collect data for today"""
        try:
            with st.spinner("Collecting today's data..."):
                records = self.collector.collect_today()
                if records:
                    inserted = self.db.insert_wind_data(records)
                    st.success(f"✅ Successfully collected {inserted} records for today")
                else:
                    st.warning("No data collected for today")
        except Exception as e:
            st.error(f"Failed to collect today's data: {e}")
    
    def _fill_missing_days(self):
        """Fill missing days in the last week"""
        try:
            with st.spinner("Filling missing days..."):
                # Simple implementation - could be enhanced
                summary = self.db.get_data_summary(days=7)
                missing_dates = summary['missing_dates']
                
                if not missing_dates:
                    st.info("No missing days to fill")
                    return
                
                filled = 0
                for date_str in missing_dates[:3]:  # Limit to prevent excessive API calls
                    try:
                        date_obj = datetime.strptime(date_str, '%Y-%m-%d').date()
                        records = self.collector.collect_date(date_obj)
                        if records:
                            inserted = self.db.insert_wind_data(records)
                            filled += inserted
                    except Exception:
                        continue
                
                if filled > 0:
                    st.success(f"✅ Filled {filled} records for missing days")
                else:
                    st.warning("No data could be filled for missing days")
                    
        except Exception as e:
            st.error(f"Failed to fill missing days: {e}")

def main():
    """Main application entry point"""
    dashboard = SimplifiedWindAnalyzerDashboard()
    dashboard.run()

if __name__ == "__main__":
    main()