"""
Dashboard Alert Integration
Integrates early warning systems and enhanced analysis into the Streamlit dashboard
"""
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import logging

# Import our new analysis modules
from enhanced_weather_analysis import EnhancedWeatherAnalysis
from morning_transition_monitor import MorningTransitionMonitor, Alert
from synoptic_detector import SynopticDetector

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DashboardAlertIntegration:
    """Integrates early warning systems into the dashboard"""
    
    def __init__(self):
        """Initialize the dashboard alert integration"""
        self.enhanced_analysis = EnhancedWeatherAnalysis()
        self.synoptic_detector = SynopticDetector()
        logger.info("Dashboard alert integration initialized")
    
    def render_enhanced_weather_section(self):
        """Render enhanced weather analysis with early warning alerts"""
        st.subheader("🌟 Enhanced Katabatic Analysis with Synoptic Detection")
        
        try:
            # Get enhanced analysis
            enhanced_results = self.enhanced_analysis.get_enhanced_katabatic_analysis()
            
            if 'error' in enhanced_results:
                st.error(f"Enhanced analysis error: {enhanced_results['error']}")
                return
            
            # Render critical alerts first
            self._render_critical_alerts(enhanced_results)
            
            # Render enhanced scoring
            self._render_enhanced_scoring(enhanced_results)
            
            # Render synoptic interference analysis
            self._render_synoptic_analysis(enhanced_results)
            
            # Render morning sustainability analysis
            self._render_sustainability_analysis(enhanced_results)
            
            # Render failure risk assessment
            self._render_failure_risk_assessment(enhanced_results)
            
            # Render session recommendations
            self._render_session_recommendations(enhanced_results)
            
        except Exception as e:
            st.error(f"Error rendering enhanced weather analysis: {e}")
            logger.error(f"Dashboard integration error: {e}")
    
    def render_morning_monitoring_section(self):
        """Render morning transition monitoring section"""
        st.subheader("🌅 Morning Transition Monitoring")
        
        try:
            # Initialize monitor (don't start automatically)
            monitor = MorningTransitionMonitor()
            
            # Check if we're in monitoring window
            current_hour = datetime.now().hour
            in_monitoring_window = 4 <= current_hour <= 8
            
            # Display monitoring status
            self._render_monitoring_status(monitor, in_monitoring_window)
            
            # Display current conditions assessment
            self._render_current_conditions_assessment(monitor)
            
            # Display session outcome prediction
            self._render_session_outcome_prediction(monitor)
            
            # Display current alerts
            self._render_current_alerts(monitor)
            
            # Monitoring controls (for manual activation)
            self._render_monitoring_controls(monitor, in_monitoring_window)
            
        except Exception as e:
            st.error(f"Error rendering morning monitoring: {e}")
            logger.error(f"Morning monitoring error: {e}")
    
    def render_pattern_classification_section(self):
        """Render wind pattern classification section"""
        st.subheader("🌀 Wind Pattern Classification")
        
        try:
            # Get synoptic pattern analysis
            synoptic_results = self.synoptic_detector.detect_synoptic_patterns(analysis_days=3)
            
            if 'error' in synoptic_results:
                st.error(f"Pattern classification error: {synoptic_results['error']}")
                return
            
            # Render pattern classification results
            self._render_pattern_classification(synoptic_results)
            
            # Render interference events
            self._render_interference_events(synoptic_results)
            
            # Render pattern forecast
            self._render_pattern_forecast(synoptic_results)
            
        except Exception as e:
            st.error(f"Error rendering pattern classification: {e}")
            logger.error(f"Pattern classification error: {e}")
    
    def _render_critical_alerts(self, enhanced_results: Dict):
        """Render critical alerts at the top of the page"""
        warnings = enhanced_results.get('warnings_and_alerts', {})
        critical_alerts = warnings.get('critical_alerts', [])
        
        if critical_alerts:
            st.error("🚨 **CRITICAL ALERTS**")
            for alert in critical_alerts:
                st.error(f"⚠️ **ACTION REQUIRED:** {alert}")
        
        # Check for high failure risk
        failure_risk = enhanced_results.get('failure_risk_assessment', {})
        risk_level = failure_risk.get('risk_level')
        
        if risk_level == 'high':
            risk_score = failure_risk.get('risk_score', 0)
            time_to_failure = failure_risk.get('time_to_failure_estimate', 'unknown')
            
            st.error(f"🚨 **HIGH FAILURE RISK:** Risk score {risk_score:.2f} - Expected failure in {time_to_failure}")
            
            # Show mitigation strategies
            mitigation = failure_risk.get('mitigation_strategies', [])
            if mitigation:
                st.error("**Immediate Actions:**")
                for strategy in mitigation:
                    st.error(f"• {strategy}")
    
    def _render_enhanced_scoring(self, enhanced_results: Dict):
        """Render enhanced katabatic scoring with synoptic adjustments"""
        enhanced_scoring = enhanced_results.get('enhanced_scoring', {})
        
        if 'error' in enhanced_scoring:
            st.warning(f"Scoring error: {enhanced_scoring['error']}")
            return
        
        st.markdown("### 📊 Enhanced Katabatic Scoring")
        
        # Create columns for scoring metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            base_score = enhanced_scoring.get('base_score', 0)
            enhanced_score = enhanced_scoring.get('enhanced_score', 0)
            score_change = enhanced_score - base_score
            
            st.metric(
                label="Enhanced Katabatic Score",
                value=f"{enhanced_score:.1f}/10",
                delta=f"{score_change:+.1f}" if abs(score_change) >= 0.1 else None
            )
        
        with col2:
            confidence_level = enhanced_scoring.get('confidence_level', 'UNKNOWN')
            confidence_color = {
                'VERY HIGH': '🟢',
                'HIGH': '🟢', 
                'MODERATE': '🟡',
                'LOW': '🟠',
                'VERY LOW': '🔴'
            }.get(confidence_level, '⚪')
            
            st.metric(
                label="Confidence Level",
                value=f"{confidence_color} {confidence_level}"
            )
        
        with col3:
            synoptic_penalty = enhanced_scoring.get('synoptic_penalty', 0)
            st.metric(
                label="Synoptic Penalty",
                value=f"{synoptic_penalty:.1f}",
                delta="Interference detected" if synoptic_penalty < -0.5 else "Clear"
            )
        
        with col4:
            pattern_adjustment = enhanced_scoring.get('pattern_adjustments', 0)
            stability_adjustment = enhanced_scoring.get('stability_adjustment', 0)
            total_adjustment = pattern_adjustment + stability_adjustment
            
            st.metric(
                label="Pattern Adjustments",
                value=f"{total_adjustment:+.1f}",
                delta="Stable" if total_adjustment >= 0 else "Unstable"
            )
        
        # Score explanation
        score_explanation = enhanced_scoring.get('score_explanation', '')
        if score_explanation:
            st.info(f"**Scoring Explanation:** {score_explanation}")
        
        # Detailed breakdown
        with st.expander("📋 Detailed Score Breakdown"):
            breakdown = enhanced_scoring.get('score_breakdown', {})
            
            st.markdown(f"**Base Katabatic Score:** {breakdown.get('base_katabatic_score', 0):.1f}/10")
            st.markdown(f"**Synoptic Interference Penalty:** {breakdown.get('synoptic_interference_penalty', 0):+.1f}")
            st.markdown(f"**Pattern Mixing Adjustment:** {breakdown.get('pattern_mixing_adjustment', 0):+.1f}")
            st.markdown(f"**Stability Adjustment:** {breakdown.get('stability_adjustment', 0):+.1f}")
            st.markdown(f"**Total Adjustments:** {breakdown.get('total_adjustments', 0):+.1f}")
            st.markdown(f"**Final Enhanced Score:** {enhanced_score:.1f}/10")
    
    def _render_synoptic_analysis(self, enhanced_results: Dict):
        """Render synoptic interference analysis"""
        synoptic_analysis = enhanced_results.get('synoptic_interference', {})
        
        if 'error' in synoptic_analysis:
            st.warning(f"Synoptic analysis error: {synoptic_analysis['error']}")
            return
        
        st.markdown("### 🌀 Synoptic Interference Analysis")
        
        # Current synoptic risk
        current_risk = synoptic_analysis.get('current_synoptic_risk', {})
        risk_level = current_risk.get('risk_level', 'unknown')
        
        risk_colors = {
            'low': '🟢',
            'moderate': '🟡', 
            'high': '🔴',
            'unknown': '⚪'
        }
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric(
                label="Synoptic Risk Level",
                value=f"{risk_colors.get(risk_level, '⚪')} {risk_level.upper()}"
            )
        
        with col2:
            override_probability = synoptic_analysis.get('override_probability', 0)
            st.metric(
                label="Override Probability",
                value=f"{override_probability:.1%}",
                delta="High risk" if override_probability > 0.6 else "Manageable"
            )
        
        with col3:
            interference_strength = synoptic_analysis.get('interference_strength', 0)
            st.metric(
                label="Interference Strength",
                value=f"{interference_strength:.2f}",
                delta="Strong" if interference_strength > 0.6 else "Weak"
            )
        
        # Pattern classification
        pattern_classification = synoptic_analysis.get('pattern_classification', {})
        if pattern_classification:
            pattern_type = pattern_classification.get('pattern_type', 'unknown')
            confidence = pattern_classification.get('confidence', 0)
            
            pattern_colors = {
                'katabatic': '🟢',
                'synoptic': '🔴',
                'mixed': '🟡',
                'unknown': '⚪'
            }
            
            st.info(f"**Current Pattern:** {pattern_colors.get(pattern_type, '⚪')} {pattern_type.upper()} (confidence: {confidence:.1%})")
        
        # Recent interference events
        recent_events = synoptic_analysis.get('recent_interference_events', [])
        if recent_events:
            with st.expander(f"📅 Recent Interference Events ({len(recent_events)})"):
                for event in recent_events:
                    st.markdown(f"• **{event.get('date')}:** {event.get('interference_type', 'Unknown type')}")
        
        # Synoptic warnings
        warnings = enhanced_results.get('warnings_and_alerts', {})
        synoptic_warnings = warnings.get('synoptic_warnings', [])
        if synoptic_warnings:
            st.warning("**Synoptic Warnings:**")
            for warning in synoptic_warnings:
                st.warning(f"• {warning}")
    
    def _render_sustainability_analysis(self, enhanced_results: Dict):
        """Render morning sustainability analysis"""
        sustainability = enhanced_results.get('morning_sustainability', {})
        
        if 'error' in sustainability:
            st.warning(f"Sustainability analysis error: {sustainability['error']}")
            return
        
        st.markdown("### ⏱️ Morning Session Sustainability")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            sustainability_score = sustainability.get('sustainability_score', 0)
            score_color = '🟢' if sustainability_score > 0.7 else '🟡' if sustainability_score > 0.4 else '🔴'
            
            st.metric(
                label="Sustainability Score",
                value=f"{score_color} {sustainability_score:.2f}",
                delta="Excellent" if sustainability_score > 0.7 else "Moderate" if sustainability_score > 0.4 else "Poor"
            )
        
        with col2:
            expected_duration = sustainability.get('expected_duration', 'Unknown')
            st.metric(
                label="Expected Duration",
                value=expected_duration
            )
        
        with col3:
            degradation_timeline = sustainability.get('degradation_timeline', {})
            degradation_start = degradation_timeline.get('degradation_start_time', 'Unknown')
            
            st.metric(
                label="Degradation Start",
                value=degradation_start
            )
        
        # Critical times
        critical_times = sustainability.get('critical_times', [])
        if critical_times:
            st.info("**Critical Monitoring Times:**")
            for time_point in critical_times:
                st.info(f"• {time_point}")
        
        # Session quality forecast
        quality_forecast = sustainability.get('session_quality_forecast', {})
        if quality_forecast:
            with st.expander("📈 Session Quality Forecast"):
                st.markdown(f"**Current Quality:** {quality_forecast.get('current_quality', 'Unknown')}")
                st.markdown(f"**Quality Trend:** {quality_forecast.get('quality_trend', 'Unknown')}")
                st.markdown(f"**Peak Quality Time:** {quality_forecast.get('peak_quality_time', 'Unknown')}")
    
    def _render_failure_risk_assessment(self, enhanced_results: Dict):
        """Render failure risk assessment"""
        failure_risk = enhanced_results.get('failure_risk_assessment', {})
        
        if 'error' in failure_risk:
            st.warning(f"Risk assessment error: {failure_risk['error']}")
            return
        
        st.markdown("### ⚠️ Session Failure Risk Assessment")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            risk_level = failure_risk.get('risk_level', 'unknown')
            risk_score = failure_risk.get('risk_score', 0)
            
            risk_colors = {
                'low': '🟢',
                'moderate': '🟡',
                'high': '🔴',
                'unknown': '⚪'
            }
            
            st.metric(
                label="Failure Risk",
                value=f"{risk_colors.get(risk_level, '⚪')} {risk_level.upper()}",
                delta=f"Score: {risk_score:.2f}"
            )
        
        with col2:
            confidence = failure_risk.get('confidence', 0)
            st.metric(
                label="Assessment Confidence",
                value=f"{confidence:.1%}"
            )
        
        with col3:
            time_to_failure = failure_risk.get('time_to_failure_estimate', 'Unknown')
            st.metric(
                label="Time to Failure",
                value=time_to_failure
            )
        
        # Risk factors breakdown
        risk_factors = failure_risk.get('risk_factors', {})
        if risk_factors:
            with st.expander("📊 Risk Factors Breakdown"):
                for factor, value in risk_factors.items():
                    factor_name = factor.replace('_', ' ').title()
                    risk_level_factor = 'High' if value > 0.7 else 'Medium' if value > 0.4 else 'Low'
                    st.markdown(f"**{factor_name}:** {value:.2f} ({risk_level_factor} risk)")
    
    def _render_session_recommendations(self, enhanced_results: Dict):
        """Render session recommendations"""
        recommendations = enhanced_results.get('session_recommendations', {})
        
        st.markdown("### 💡 Session Recommendations")
        
        # Session advice
        session_advice = recommendations.get('session_advice', [])
        if session_advice:
            st.markdown("**Session Advice:**")
            for advice in session_advice:
                st.success(f"• {advice}")
        
        # Timing recommendations
        timing_recs = recommendations.get('timing_recommendations', [])
        if timing_recs:
            st.markdown("**Timing Recommendations:**")
            for rec in timing_recs:
                st.info(f"• {rec}")
        
        # Safety considerations
        safety_considerations = recommendations.get('safety_considerations', [])
        if safety_considerations:
            st.markdown("**Safety Considerations:**")
            for consideration in safety_considerations:
                st.warning(f"• {consideration}")
    
    def _render_monitoring_status(self, monitor: MorningTransitionMonitor, in_window: bool):
        """Render monitoring status"""
        if in_window:
            st.success(f"🌅 **MONITORING WINDOW ACTIVE** (4:00 AM - 8:00 AM MT)")
        else:
            next_window = "Tomorrow 4:00 AM" if datetime.now().hour > 8 else "Today 4:00 AM"
            st.info(f"⏰ **Next monitoring window:** {next_window}")
    
    def _render_current_conditions_assessment(self, monitor: MorningTransitionMonitor):
        """Render current conditions assessment"""
        st.markdown("#### 📊 Current Conditions Assessment")
        
        conditions = monitor.assess_current_conditions()
        status = conditions.get('status')
        
        if status == 'ready':
            st.success("✅ **Data Ready** - Monitoring systems operational")
            
            # Show key metrics
            col1, col2 = st.columns(2)
            
            with col1:
                current_pattern = conditions.get('current_pattern', {})
                pattern_type = current_pattern.get('pattern_type', 'unknown')
                consistency = current_pattern.get('consistency', 0)
                
                st.metric(
                    label="Current Pattern",
                    value=pattern_type.upper(),
                    delta=f"Consistency: {consistency:.2f}"
                )
            
            with col2:
                data_quality = conditions.get('data_quality', {})
                quality = data_quality.get('quality', 'unknown')
                data_points = data_quality.get('data_points', 0)
                
                st.metric(
                    label="Data Quality",
                    value=quality.upper(),
                    delta=f"{data_points} points"
                )
            
            # Early indicators
            early_indicators = conditions.get('early_indicators', [])
            if early_indicators and early_indicators != ['No significant warning indicators detected']:
                st.warning("**Early Warning Indicators:**")
                for indicator in early_indicators:
                    st.warning(f"• {indicator}")
            else:
                st.success("✅ No significant warning indicators detected")
                
        elif status == 'no_data':
            st.error("❌ **No Data Available** - Check data collection system")
        elif status == 'stale_data':
            last_data = conditions.get('last_data_time', 'unknown')
            st.warning(f"⚠️ **Stale Data** - Last update: {last_data}")
        else:
            st.info(f"ℹ️ **Status:** {conditions.get('message', 'Unknown status')}")
    
    def _render_session_outcome_prediction(self, monitor: MorningTransitionMonitor):
        """Render session outcome prediction"""
        st.markdown("#### 🔮 Session Outcome Prediction")
        
        prediction = monitor.predict_session_outcome()
        
        predicted_outcome = prediction.get('prediction', 'unknown')
        confidence = prediction.get('confidence', 0)
        
        outcome_colors = {
            'success': '🟢',
            'failure': '🔴',
            'uncertain': '🟡',
            'unknown': '⚪'
        }
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.metric(
                label="Predicted Outcome",
                value=f"{outcome_colors.get(predicted_outcome, '⚪')} {predicted_outcome.upper()}",
                delta=f"Confidence: {confidence:.1%}"
            )
        
        with col2:
            if 'success_probability' in prediction:
                success_prob = prediction['success_probability']
                st.metric(
                    label="Success Probability",
                    value=f"{success_prob:.1%}"
                )
        
        # Prediction explanation
        reason = prediction.get('reason', '')
        if reason:
            if predicted_outcome == 'failure':
                st.error(f"**Reason:** {reason}")
            elif predicted_outcome == 'success':
                st.success(f"**Reason:** {reason}")
            else:
                st.info(f"**Reason:** {reason}")
    
    def _render_current_alerts(self, monitor: MorningTransitionMonitor):
        """Render current monitoring alerts"""
        st.markdown("#### 🚨 Current Alerts")
        
        current_alerts = monitor.get_current_alerts()
        
        if not current_alerts:
            st.success("✅ No current alerts")
            return
        
        # Group alerts by severity
        critical_alerts = [a for a in current_alerts if a.severity == 'critical']
        high_alerts = [a for a in current_alerts if a.severity == 'high']
        other_alerts = [a for a in current_alerts if a.severity in ['medium', 'low']]
        
        # Display critical alerts
        if critical_alerts:
            st.error(f"🚨 **CRITICAL ALERTS ({len(critical_alerts)})**")
            for alert in critical_alerts:
                st.error(f"⚠️ **{alert.alert_type.replace('_', ' ').title()}:** {alert.message}")
                if alert.action_required:
                    st.error("🔥 **IMMEDIATE ACTION REQUIRED**")
        
        # Display high severity alerts
        if high_alerts:
            st.warning(f"⚠️ **HIGH PRIORITY ALERTS ({len(high_alerts)})**")
            for alert in high_alerts:
                st.warning(f"• **{alert.alert_type.replace('_', ' ').title()}:** {alert.message}")
        
        # Display other alerts
        if other_alerts:
            with st.expander(f"📋 Other Alerts ({len(other_alerts)})"):
                for alert in other_alerts:
                    st.info(f"• **{alert.alert_type.replace('_', ' ').title()}:** {alert.message}")
    
    def _render_monitoring_controls(self, monitor: MorningTransitionMonitor, in_window: bool):
        """Render monitoring controls"""
        st.markdown("#### 🎛️ Monitoring Controls")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if in_window:
                if st.button("🚀 Start Real-time Monitoring", type="primary"):
                    result = monitor.start_monitoring()
                    if result['status'] == 'active':
                        st.success("✅ Monitoring started!")
                        st.rerun()
                    else:
                        st.error(f"❌ Failed to start: {result['message']}")
            else:
                st.info("⏰ Monitoring available during 4:00-8:00 AM MT")
        
        with col2:
            if st.button("🔄 Refresh Assessment"):
                st.rerun()
    
    def _render_pattern_classification(self, synoptic_results: Dict):
        """Render pattern classification results"""
        pattern_classification = synoptic_results.get('synoptic_patterns', {}).get('pattern_classification', {})
        summary = pattern_classification.get('classification_summary', {})
        
        if not summary:
            st.info("No pattern classification data available")
            return
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            total_days = summary.get('total_days_analyzed', 0)
            st.metric(label="Days Analyzed", value=total_days)
        
        with col2:
            katabatic_days = summary.get('katabatic_days', 0)
            katabatic_pct = summary.get('katabatic_percentage', 0)
            st.metric(
                label="Katabatic Days",
                value=f"{katabatic_days}",
                delta=f"{katabatic_pct:.1f}%"
            )
        
        with col3:
            synoptic_days = summary.get('synoptic_days', 0)
            synoptic_pct = summary.get('synoptic_percentage', 0)
            st.metric(
                label="Synoptic Days", 
                value=f"{synoptic_days}",
                delta=f"{synoptic_pct:.1f}%"
            )
        
        with col4:
            mixed_days = summary.get('mixed_days', 0)
            st.metric(label="Mixed Pattern Days", value=mixed_days)
    
    def _render_interference_events(self, synoptic_results: Dict):
        """Render interference events"""
        interference = synoptic_results.get('interference_events', {})
        events = interference.get('detected_events', [])
        
        if events:
            st.markdown(f"#### 🌪️ Recent Interference Events ({len(events)})")
            
            for event in events[-5:]:  # Show last 5 events
                date = event.get('date', 'Unknown')
                interference_type = event.get('interference_type', 'Unknown')
                
                with st.expander(f"📅 {date} - {interference_type.replace('_', ' ').title()}"):
                    st.json(event.get('details', {}))
        else:
            st.success("✅ No recent interference events detected")
    
    def _render_pattern_forecast(self, synoptic_results: Dict):
        """Render pattern forecast"""
        forecast = synoptic_results.get('pattern_forecasting', {})
        
        if not forecast:
            return
        
        st.markdown("#### 🔮 Pattern Evolution Forecast")
        
        col1, col2 = st.columns(2)
        
        with col1:
            current_pattern = forecast.get('current_pattern_type', 'unknown')
            stability = forecast.get('stability_assessment', 'unknown')
            
            st.metric(
                label="Current Pattern",
                value=current_pattern.upper(),
                delta=f"Stability: {stability}"
            )
        
        with col2:
            evolution_prob = forecast.get('evolution_probability', {})
            katabatic_prob = evolution_prob.get('katabatic_development', 0)
            synoptic_prob = evolution_prob.get('synoptic_dominance', 0)
            
            st.metric(
                label="Evolution Forecast",
                value=f"K:{katabatic_prob:.1%} S:{synoptic_prob:.1%}"
            )
        
        # Recommendations
        recommendations = forecast.get('recommendations', [])
        if recommendations:
            st.markdown("**Forecast Recommendations:**")
            for rec in recommendations:
                st.info(f"• {rec}")

# Function to integrate into main app.py
def add_enhanced_weather_section_to_dashboard():
    """Function to add enhanced weather section to existing dashboard"""
    
    # Initialize alert integration
    alert_integration = DashboardAlertIntegration()
    
    # Add enhanced sections
    st.markdown("---")
    
    # Enhanced weather analysis (replaces or supplements existing weather section)
    alert_integration.render_enhanced_weather_section()
    
    st.markdown("---")
    
    # Morning monitoring section
    alert_integration.render_morning_monitoring_section()
    
    st.markdown("---")
    
    # Pattern classification section  
    alert_integration.render_pattern_classification_section()

def main():
    """Main function for testing dashboard integration"""
    st.title("🌟 Enhanced Katabatic Wind Analysis Dashboard")
    
    # Initialize and render all sections
    alert_integration = DashboardAlertIntegration()
    
    # Render enhanced sections
    alert_integration.render_enhanced_weather_section()
    
    st.markdown("---")
    
    alert_integration.render_morning_monitoring_section()
    
    st.markdown("---")
    
    alert_integration.render_pattern_classification_section()

if __name__ == "__main__":
    main()
