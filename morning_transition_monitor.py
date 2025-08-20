"""
Morning Transition Monitor
Real-time monitoring of wind pattern changes during critical morning hours (4am-8am)
Provides early warning for pattern failures before they ruin your session
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import sqlite3
from typing import Dict, List, Tuple, Optional, Callable

from database import WindDatabase
from timezone_utils import get_morrison_now

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MorningTransitionMonitor:
    """Real-time monitoring for early detection of morning wind pattern failures"""
    
    def __init__(self):
        self.db = WindDatabase()
        self.alert_callbacks = []
        self.monitoring_thresholds = {
            'direction_change_threshold': 30,  # degrees in 30 minutes
            'speed_drop_threshold': 20,        # percent drop in 30 minutes
            'minimum_monitoring_period': 30,   # minutes
            'critical_speed_threshold': 12,    # mph - below this is session-ending
            'sustainability_window': 60        # minutes to look ahead
        }
        
    def add_alert_callback(self, callback: Callable):
        """Add a callback function for alerts"""
        self.alert_callbacks.append(callback)
        
    def monitor_current_conditions(self) -> Dict:
        """Monitor current morning conditions and provide real-time assessment"""
        now = get_morrison_now()
        current_hour = now.hour
        
        # Only monitor during critical morning hours
        if not (4 <= current_hour <= 8):
            return {
                'monitoring_active': False,
                'reason': f'Outside monitoring hours (4-8am), current: {current_hour:02d}:00'
            }
            
        logger.info(f"Monitoring morning conditions at {now.strftime('%H:%M')}")
        
        analysis = {
            'monitoring_active': True,
            'timestamp': now.isoformat(),
            'current_hour': current_hour,
            'pattern_health': {},
            'degradation_alerts': [],
            'sustainability_forecast': {},
            'recommendations': [],
            'abort_signals': []
        }
        
        # Get recent data for analysis
        today = now.strftime('%Y-%m-%d')
        recent_data = self._get_recent_monitoring_data(today, hours_back=2)
        
        if recent_data.empty:
            analysis['pattern_health'] = {'status': 'no_data', 'confidence': 0}
            return analysis
            
        # Analyze pattern health
        analysis['pattern_health'] = self._assess_pattern_health(recent_data, now)
        
        # Check for degradation signals
        analysis['degradation_alerts'] = self._detect_degradation_signals(recent_data, now)
        
        # Forecast sustainability
        analysis['sustainability_forecast'] = self._forecast_sustainability(recent_data, now)
        
        # Generate recommendations
        analysis['recommendations'] = self._generate_recommendations(analysis)
        
        # Check for abort signals
        analysis['abort_signals'] = self._check_abort_signals(analysis)
        
        # Trigger alerts if needed
        self._trigger_alerts_if_needed(analysis)
        
        return analysis
    
    def _get_recent_monitoring_data(self, date: str, hours_back: int = 2) -> pd.DataFrame:
        """Get recent data for monitoring analysis"""
        # Get data from start of monitoring period
        now = get_morrison_now()
        start_time = now - timedelta(hours=hours_back)
        
        # Get today's data
        data = self.db.get_wind_data(date, date)
        
        if data.empty:
            return pd.DataFrame()
            
        # Filter to recent data
        data['datetime_obj'] = pd.to_datetime(data['datetime_local'])
        recent_data = data[data['datetime_obj'] >= start_time].copy()
        recent_data = recent_data.sort_values('datetime_obj').reset_index(drop=True)
        
        # Add derived fields
        recent_data['hour'] = recent_data['datetime_obj'].dt.hour
        recent_data['minute'] = recent_data['datetime_obj'].dt.minute
        recent_data['minutes_from_4am'] = (recent_data['hour'] - 4) * 60 + recent_data['minute']
        
        return recent_data
    
    def _assess_pattern_health(self, data: pd.DataFrame, current_time: datetime) -> Dict:
        """Assess overall health of the wind pattern"""
        if data.empty:
            return {'status': 'no_data', 'confidence': 0}
            
        health = {
            'status': 'unknown',
            'confidence': 0,
            'current_speed': 0,
            'current_direction': 0,
            'speed_trend': 0,
            'direction_stability': 0,
            'katabatic_consistency': 0,
            'pattern_classification': 'unknown'
        }
        
        # Get most recent readings
        if not data.empty:
            latest = data.iloc[-1]
            health['current_speed'] = latest['wind_speed']
            health['current_direction'] = latest['wind_direction']
            
        # Calculate trends over last 30-60 minutes
        recent_30min = data[data['datetime_obj'] >= current_time - timedelta(minutes=30)]
        recent_60min = data[data['datetime_obj'] >= current_time - timedelta(minutes=60)]
        
        if len(recent_30min) >= 6:  # At least 30 minutes of data
            # Speed trend
            speeds = recent_30min['wind_speed'].values
            times = np.arange(len(speeds))
            if len(speeds) > 1:
                health['speed_trend'] = np.polyfit(times, speeds, 1)[0] * 12  # Per hour rate
            
            # Direction stability
            directions = recent_30min['wind_direction'].dropna()
            if not directions.empty:
                health['direction_stability'] = self._calculate_direction_stability(directions)
                
                # Katabatic consistency
                katabatic_count = len(directions[(directions >= 225) & (directions <= 315)])
                health['katabatic_consistency'] = (katabatic_count / len(directions)) * 100
        
        # Pattern classification
        health['pattern_classification'] = self._classify_current_pattern(recent_60min)
        
        # Overall health status
        health['status'], health['confidence'] = self._determine_health_status(health)
        
        return health
    
    def _calculate_direction_stability(self, directions: pd.Series) -> float:
        """Calculate direction stability score (0-100)"""
        if directions.empty:
            return 0
            
        # Use circular statistics
        directions_rad = np.radians(directions)
        avg_x = np.mean(np.cos(directions_rad))
        avg_y = np.mean(np.sin(directions_rad))
        
        # Resultant vector magnitude
        stability = np.sqrt(avg_x**2 + avg_y**2) * 100
        return stability
    
    def _classify_current_pattern(self, data: pd.DataFrame) -> str:
        """Classify the current wind pattern"""
        if data.empty:
            return 'no_data'
            
        directions = data['wind_direction'].dropna()
        speeds = data['wind_speed'].dropna()
        
        if directions.empty or speeds.empty:
            return 'insufficient_data'
            
        # Pattern classification logic
        katabatic_count = len(directions[(directions >= 225) & (directions <= 315)])
        katabatic_pct = (katabatic_count / len(directions)) * 100
        
        avg_speed = speeds.mean()
        strong_wind_pct = (len(speeds[speeds >= 15]) / len(speeds)) * 100
        
        if katabatic_pct >= 80 and avg_speed >= 15:
            return 'strong_katabatic'
        elif katabatic_pct >= 80 and avg_speed >= 10:
            return 'moderate_katabatic'
        elif katabatic_pct >= 60:
            return 'weak_katabatic'
        elif katabatic_pct >= 30:
            return 'mixed_pattern'
        else:
            return 'synoptic_dominant'
    
    def _determine_health_status(self, health: Dict) -> Tuple[str, float]:
        """Determine overall health status and confidence"""
        
        speed = health['current_speed']
        speed_trend = health['speed_trend']
        direction_stability = health['direction_stability']
        katabatic_consistency = health['katabatic_consistency']
        pattern = health['pattern_classification']
        
        # Calculate confidence based on data quality
        confidence = 50  # Base confidence
        
        if direction_stability >= 70:
            confidence += 20
        elif direction_stability >= 50:
            confidence += 10
            
        if katabatic_consistency >= 70:
            confidence += 20
        elif katabatic_consistency >= 50:
            confidence += 10
        
        # Determine status
        if speed >= 15 and speed_trend > -1 and katabatic_consistency >= 70:
            return 'excellent', min(confidence + 10, 95)
        elif speed >= 12 and speed_trend > -2 and katabatic_consistency >= 50:
            return 'good', confidence
        elif speed >= 10 and speed_trend > -3:
            return 'fair', max(confidence - 10, 30)
        elif speed >= 8:
            return 'poor', max(confidence - 20, 20)
        else:
            return 'failing', max(confidence - 30, 10)
    
    def _detect_degradation_signals(self, data: pd.DataFrame, current_time: datetime) -> List[Dict]:
        """Detect signals of pattern degradation"""
        alerts = []
        
        if data.empty:
            return alerts
            
        # Check for rapid speed drops
        recent_30min = data[data['datetime_obj'] >= current_time - timedelta(minutes=30)]
        
        if len(recent_30min) >= 6:
            speeds = recent_30min['wind_speed'].values
            
            # Check for significant drops
            if len(speeds) >= 12:  # 1 hour of data
                early_speeds = speeds[:6]
                late_speeds = speeds[-6:]
                
                early_avg = np.mean(early_speeds)
                late_avg = np.mean(late_speeds)
                
                if early_avg > 10 and late_avg < early_avg * 0.8:
                    drop_pct = ((early_avg - late_avg) / early_avg) * 100
                    alerts.append({
                        'type': 'speed_degradation',
                        'severity': 'high' if drop_pct > 30 else 'moderate',
                        'message': f'Speed dropped {drop_pct:.0f}% in last 30 minutes ({early_avg:.1f} → {late_avg:.1f} mph)',
                        'timestamp': current_time.isoformat()
                    })
        
        # Check for direction instability
        recent_15min = data[data['datetime_obj'] >= current_time - timedelta(minutes=15)]
        
        if len(recent_15min) >= 3:
            directions = recent_15min['wind_direction'].dropna()
            if not directions.empty:
                direction_std = directions.std()
                
                if direction_std > 45:
                    alerts.append({
                        'type': 'direction_instability',
                        'severity': 'high' if direction_std > 60 else 'moderate',
                        'message': f'High direction variability ({direction_std:.0f}° std) suggests pattern breakdown',
                        'timestamp': current_time.isoformat()
                    })
        
        # Check for non-katabatic direction shifts
        recent_20min = data[data['datetime_obj'] >= current_time - timedelta(minutes=20)]
        
        if not recent_20min.empty:
            directions = recent_20min['wind_direction'].dropna()
            if not directions.empty:
                non_katabatic_count = len(directions[(directions < 225) | (directions > 315)])
                non_katabatic_pct = (non_katabatic_count / len(directions)) * 100
                
                if non_katabatic_pct > 50:
                    alerts.append({
                        'type': 'synoptic_takeover',
                        'severity': 'high',
                        'message': f'Non-katabatic directions dominating ({non_katabatic_pct:.0f}%) - synoptic override likely',
                        'timestamp': current_time.isoformat()
                    })
        
        return alerts
    
    def _forecast_sustainability(self, data: pd.DataFrame, current_time: datetime) -> Dict:
        """Forecast pattern sustainability for next hour"""
        forecast = {
            'next_hour_outlook': 'unknown',
            'sustainability_score': 0,
            'expected_peak_time': None,
            'decline_timing': None,
            'session_end_prediction': None
        }
        
        if data.empty:
            return forecast
            
        # Get trends from last hour
        recent_hour = data[data['datetime_obj'] >= current_time - timedelta(hours=1)]
        
        if len(recent_hour) < 12:  # Need at least 1 hour of data
            forecast['next_hour_outlook'] = 'insufficient_data'
            return forecast
            
        # Analyze trends
        speeds = recent_hour['wind_speed'].values
        times = np.arange(len(speeds))
        
        if len(speeds) > 1:
            speed_trend = np.polyfit(times, speeds, 1)[0]  # Per 5-minute change
            speed_trend_per_hour = speed_trend * 12
            
            current_speed = speeds[-1]
            predicted_speed_1hr = current_speed + speed_trend_per_hour
            
            # Sustainability scoring
            if speed_trend_per_hour > -1 and current_speed >= 12:
                forecast['sustainability_score'] = 80
                forecast['next_hour_outlook'] = 'sustainable'
            elif speed_trend_per_hour > -2 and current_speed >= 10:
                forecast['sustainability_score'] = 60
                forecast['next_hour_outlook'] = 'moderately_sustainable'
            elif speed_trend_per_hour > -4:
                forecast['sustainability_score'] = 40
                forecast['next_hour_outlook'] = 'declining'
            else:
                forecast['sustainability_score'] = 20
                forecast['next_hour_outlook'] = 'rapid_decline'
            
            # Predict session end if declining
            if speed_trend_per_hour < -2 and current_speed > 8:
                # Estimate when speed will drop below usable threshold
                minutes_to_end = max(0, (current_speed - 8) / abs(speed_trend_per_hour) * 60)
                if minutes_to_end < 120:  # Within 2 hours
                    end_time = current_time + timedelta(minutes=minutes_to_end)
                    forecast['session_end_prediction'] = end_time.strftime('%H:%M')
        
        return forecast
    
    def _generate_recommendations(self, analysis: Dict) -> List[str]:
        """Generate actionable recommendations based on analysis"""
        recommendations = []
        
        pattern_health = analysis.get('pattern_health', {})
        alerts = analysis.get('degradation_alerts', [])
        forecast = analysis.get('sustainability_forecast', {})
        
        status = pattern_health.get('status', 'unknown')
        outlook = forecast.get('next_hour_outlook', 'unknown')
        
        # Status-based recommendations
        if status == 'excellent':
            recommendations.append("🟢 CONDITIONS EXCELLENT - Full session recommended")
        elif status == 'good':
            recommendations.append("🟡 CONDITIONS GOOD - Proceed with normal session")
        elif status == 'fair':
            recommendations.append("🟠 CONDITIONS FAIR - Consider shorter session")
        elif status == 'poor':
            recommendations.append("🔴 CONDITIONS POOR - Short session only, monitor closely")
        else:
            recommendations.append("🚫 CONDITIONS FAILING - Consider aborting")
        
        # Alert-based recommendations
        high_severity_alerts = [a for a in alerts if a.get('severity') == 'high']
        if high_severity_alerts:
            recommendations.append("⚠️ HIGH SEVERITY ALERTS - Immediate attention required")
            
        # Forecast-based recommendations
        if outlook == 'rapid_decline':
            recommendations.append("📉 RAPID DECLINE PREDICTED - End session soon")
            session_end = forecast.get('session_end_prediction')
            if session_end:
                recommendations.append(f"⏰ Estimated session end: {session_end}")
        elif outlook == 'declining':
            recommendations.append("📊 GRADUAL DECLINE - Monitor for further degradation")
        
        # Time-based recommendations
        current_hour = analysis.get('current_hour', 0)
        if current_hour >= 7:
            recommendations.append("🕰️ LATE MORNING - Katabatic patterns typically weaken after 7am")
        
        return recommendations
    
    def _check_abort_signals(self, analysis: Dict) -> List[str]:
        """Check for signals that suggest aborting the session"""
        abort_signals = []
        
        pattern_health = analysis.get('pattern_health', {})
        alerts = analysis.get('degradation_alerts', [])
        forecast = analysis.get('sustainability_forecast', {})
        
        # Critical speed threshold
        current_speed = pattern_health.get('current_speed', 0)
        if current_speed < self.monitoring_thresholds['critical_speed_threshold']:
            abort_signals.append(f"Speed below critical threshold ({current_speed:.1f} < {self.monitoring_thresholds['critical_speed_threshold']} mph)")
        
        # Multiple high severity alerts
        high_alerts = [a for a in alerts if a.get('severity') == 'high']
        if len(high_alerts) >= 2:
            abort_signals.append(f"Multiple high-severity alerts ({len(high_alerts)} detected)")
        
        # Synoptic takeover
        synoptic_alerts = [a for a in alerts if a.get('type') == 'synoptic_takeover']
        if synoptic_alerts:
            abort_signals.append("Synoptic patterns overriding katabatic flow")
        
        # Rapid decline forecast
        if forecast.get('next_hour_outlook') == 'rapid_decline':
            abort_signals.append("Rapid decline predicted in next hour")
        
        # Pattern health critical
        if pattern_health.get('status') == 'failing':
            abort_signals.append("Pattern health assessment: FAILING")
        
        return abort_signals
    
    def _trigger_alerts_if_needed(self, analysis: Dict):
        """Trigger registered alert callbacks if conditions warrant"""
        
        # Check if any callbacks are registered
        if not self.alert_callbacks:
            return
            
        # Determine alert level
        abort_signals = analysis.get('abort_signals', [])
        high_alerts = [a for a in analysis.get('degradation_alerts', []) if a.get('severity') == 'high']
        
        alert_level = None
        alert_message = ""
        
        if abort_signals:
            alert_level = 'critical'
            alert_message = f"ABORT RECOMMENDED: {'; '.join(abort_signals)}"
        elif high_alerts:
            alert_level = 'high'
            alert_message = f"HIGH ALERT: {'; '.join([a['message'] for a in high_alerts])}"
        elif analysis.get('degradation_alerts'):
            alert_level = 'moderate'
            alert_message = "Pattern degradation detected"
        
        # Trigger callbacks
        if alert_level:
            for callback in self.alert_callbacks:
                try:
                    callback(alert_level, alert_message, analysis)
                except Exception as e:
                    logger.error(f"Alert callback failed: {e}")
    
    def get_monitoring_summary(self, analysis: Dict) -> str:
        """Get a concise summary for quick reference"""
        if not analysis.get('monitoring_active'):
            return analysis.get('reason', 'Monitoring not active')
            
        pattern_health = analysis.get('pattern_health', {})
        status = pattern_health.get('status', 'unknown')
        speed = pattern_health.get('current_speed', 0)
        direction = pattern_health.get('current_direction', 0)
        
        forecast = analysis.get('sustainability_forecast', {})
        outlook = forecast.get('next_hour_outlook', 'unknown')
        
        alerts_count = len(analysis.get('degradation_alerts', []))
        abort_count = len(analysis.get('abort_signals', []))
        
        summary = f"Status: {status.upper()} | Speed: {speed:.1f}mph @ {direction:.0f}° | Outlook: {outlook}"
        
        if abort_count > 0:
            summary += f" | 🚨 ABORT SIGNALS: {abort_count}"
        elif alerts_count > 0:
            summary += f" | ⚠️ Alerts: {alerts_count}"
        else:
            summary += " | ✅ No alerts"
            
        return summary
    
    def print_monitoring_report(self, analysis: Dict):
        """Print detailed monitoring report"""
        print(f"🔍 MORNING TRANSITION MONITORING REPORT")
        print("=" * 50)
        
        if not analysis.get('monitoring_active'):
            print(f"❌ {analysis.get('reason', 'Monitoring not active')}")
            return
            
        timestamp = analysis.get('timestamp', '')
        print(f"📅 {timestamp}")
        
        # Pattern Health
        pattern_health = analysis.get('pattern_health', {})
        status = pattern_health.get('status', 'unknown').upper()
        confidence = pattern_health.get('confidence', 0)
        speed = pattern_health.get('current_speed', 0)
        direction = pattern_health.get('current_direction', 0)
        speed_trend = pattern_health.get('speed_trend', 0)
        
        print(f"\n🌪️ PATTERN HEALTH: {status} ({confidence:.0f}% confidence)")
        print(f"   Current: {speed:.1f} mph @ {direction:.0f}°")
        print(f"   Trend: {speed_trend:+.1f} mph/hour")
        
        # Alerts
        alerts = analysis.get('degradation_alerts', [])
        if alerts:
            print(f"\n⚠️ DEGRADATION ALERTS ({len(alerts)}):")
            for alert in alerts:
                severity = alert.get('severity', 'unknown').upper()
                message = alert.get('message', '')
                print(f"   {severity}: {message}")
        else:
            print(f"\n✅ No degradation alerts")
        
        # Sustainability Forecast
        forecast = analysis.get('sustainability_forecast', {})
        outlook = forecast.get('next_hour_outlook', 'unknown')
        score = forecast.get('sustainability_score', 0)
        
        print(f"\n📈 SUSTAINABILITY FORECAST:")
        print(f"   Next hour: {outlook.replace('_', ' ').title()} ({score}%)")
        
        session_end = forecast.get('session_end_prediction')
        if session_end:
            print(f"   Predicted session end: {session_end}")
        
        # Abort Signals
        abort_signals = analysis.get('abort_signals', [])
        if abort_signals:
            print(f"\n🚨 ABORT SIGNALS ({len(abort_signals)}):")
            for signal in abort_signals:
                print(f"   • {signal}")
        
        # Recommendations
        recommendations = analysis.get('recommendations', [])
        if recommendations:
            print(f"\n💡 RECOMMENDATIONS:")
            for rec in recommendations:
                print(f"   {rec}")


def main():
    """Run morning transition monitoring"""
    monitor = MorningTransitionMonitor()
    
    print("Starting morning transition monitoring...")
    analysis = monitor.monitor_current_conditions()
    monitor.print_monitoring_report(analysis)
    
    return analysis


if __name__ == "__main__":
    main()
