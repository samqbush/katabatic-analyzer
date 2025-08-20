"""
Successful Session Analyzer
Analyzes what made successful wind sessions (like Aug 14-15) different from failed patterns
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import sqlite3
from typing import Dict, List, Tuple, Optional

from database import WindDatabase
from timezone_utils import get_morrison_now

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SuccessfulSessionAnalyzer:
    """Analyzes characteristics of successful wind sessions vs failures"""
    
    def __init__(self):
        self.db = WindDatabase()
        self.successful_dates = ['2025-08-14', '2025-08-15']  # Known successful sessions
        self.recent_failed_dates = ['2025-08-16', '2025-08-17', '2025-08-18', '2025-08-19', '2025-08-20']
        
    def analyze_successful_sessions(self) -> Dict:
        """Comprehensive analysis of successful sessions"""
        logger.info("Analyzing successful sessions vs failed patterns")
        
        analysis = {
            'successful_sessions': {},
            'failed_sessions': {},
            'comparison': {},
            'success_factors': {},
            'failure_patterns': {}
        }
        
        # Analyze successful sessions
        for date in self.successful_dates:
            session_data = self._analyze_single_session(date, is_successful=True)
            analysis['successful_sessions'][date] = session_data
            
        # Analyze failed sessions
        for date in self.recent_failed_dates:
            session_data = self._analyze_single_session(date, is_successful=False)
            if session_data:  # Only include if we have data
                analysis['failed_sessions'][date] = session_data
        
        # Compare patterns
        analysis['comparison'] = self._compare_success_vs_failure(
            analysis['successful_sessions'], 
            analysis['failed_sessions']
        )
        
        # Identify success factors
        analysis['success_factors'] = self._identify_success_factors(
            analysis['successful_sessions']
        )
        
        # Identify failure patterns
        analysis['failure_patterns'] = self._identify_failure_patterns(
            analysis['failed_sessions']
        )
        
        return analysis
    
    def _analyze_single_session(self, date: str, is_successful: bool) -> Optional[Dict]:
        """Analyze a single session in detail"""
        logger.info(f"Analyzing session: {date} ({'successful' if is_successful else 'failed'})")
        
        # Get wind data for the date
        data = self.db.get_wind_data(date, date)
        if data.empty:
            logger.warning(f"No data found for {date}")
            return None
            
        # Focus on critical hours (3am-10am)
        critical_hours = self._extract_critical_hours(data)
        if critical_hours.empty:
            logger.warning(f"No critical hour data for {date}")
            return None
        
        session_analysis = {
            'date': date,
            'is_successful': is_successful,
            'total_records': len(data),
            'critical_hour_records': len(critical_hours),
            'hourly_breakdown': self._get_hourly_breakdown(critical_hours),
            'wind_metrics': self._calculate_wind_metrics(critical_hours),
            'direction_analysis': self._analyze_wind_direction(critical_hours),
            'sustainability_metrics': self._calculate_sustainability(critical_hours),
            'pattern_classification': self._classify_wind_pattern(critical_hours),
            'early_morning_evolution': self._analyze_early_morning_evolution(critical_hours)
        }
        
        return session_analysis
    
    def _extract_critical_hours(self, data: pd.DataFrame) -> pd.DataFrame:
        """Extract data for critical hours (3am-10am)"""
        if data.empty or 'datetime_local' not in data.columns:
            return pd.DataFrame()
            
        # Convert to datetime if needed
        data['datetime_obj'] = pd.to_datetime(data['datetime_local'])
        data['hour'] = data['datetime_obj'].dt.hour
        
        # Focus on critical hours: 3am-10am
        critical_data = data[data['hour'].between(3, 10)].copy()
        critical_data = critical_data.sort_values('datetime_obj').reset_index(drop=True)
        
        return critical_data
    
    def _get_hourly_breakdown(self, data: pd.DataFrame) -> Dict:
        """Get hour-by-hour breakdown of wind patterns"""
        if data.empty:
            return {}
            
        hourly = {}
        for hour in range(3, 11):  # 3am to 10am
            hour_data = data[data['hour'] == hour]
            if not hour_data.empty:
                hourly[f"{hour:02d}:00"] = {
                    'count': len(hour_data),
                    'avg_speed': hour_data['wind_speed'].mean(),
                    'max_speed': hour_data['wind_speed'].max(),
                    'avg_direction': hour_data['wind_direction'].mean(),
                    'strong_wind_events': len(hour_data[hour_data['wind_speed'] >= 15]),
                    'direction_consistency': self._calculate_direction_consistency(hour_data['wind_direction']),
                    'speed_consistency': hour_data['wind_speed'].std()
                }
        
        return hourly
    
    def _calculate_wind_metrics(self, data: pd.DataFrame) -> Dict:
        """Calculate comprehensive wind metrics"""
        if data.empty:
            return {}
            
        return {
            'overall_avg_speed': data['wind_speed'].mean(),
            'overall_max_speed': data['wind_speed'].max(),
            'overall_min_speed': data['wind_speed'].min(),
            'speed_std': data['wind_speed'].std(),
            'strong_wind_percentage': (len(data[data['wind_speed'] >= 15]) / len(data)) * 100,
            'very_strong_percentage': (len(data[data['wind_speed'] >= 20]) / len(data)) * 100,
            'peak_hour': data.loc[data['wind_speed'].idxmax(), 'hour'] if not data.empty else None,
            'peak_time': data.loc[data['wind_speed'].idxmax(), 'datetime_local'] if not data.empty else None,
            'sustained_15plus_periods': self._count_sustained_periods(data, 15),
            'sustained_20plus_periods': self._count_sustained_periods(data, 20)
        }
    
    def _analyze_wind_direction(self, data: pd.DataFrame) -> Dict:
        """Analyze wind direction patterns"""
        if data.empty or 'wind_direction' not in data.columns:
            return {}
            
        # Clean direction data
        valid_directions = data.dropna(subset=['wind_direction'])
        if valid_directions.empty:
            return {}
            
        directions = valid_directions['wind_direction']
        
        # Calculate direction statistics
        avg_direction = directions.mean()
        direction_std = directions.std()
        
        # Classify directions
        katabatic_count = len(directions[(directions >= 225) & (directions <= 315)])
        southerly_count = len(directions[(directions >= 135) & (directions <= 225)])
        easterly_count = len(directions[(directions >= 45) & (directions <= 135)])
        northerly_count = len(directions[(directions >= 315) | (directions <= 45)])
        
        total_count = len(directions)
        
        return {
            'avg_direction': avg_direction,
            'direction_std': direction_std,
            'direction_consistency_score': self._calculate_direction_consistency(directions),
            'katabatic_percentage': (katabatic_count / total_count) * 100,
            'southerly_percentage': (southerly_count / total_count) * 100,
            'easterly_percentage': (easterly_count / total_count) * 100,
            'northerly_percentage': (northerly_count / total_count) * 100,
            'dominant_pattern': self._determine_dominant_direction_pattern(
                katabatic_count, southerly_count, easterly_count, northerly_count
            ),
            'direction_shifts': self._count_significant_direction_shifts(directions)
        }
    
    def _calculate_direction_consistency(self, directions: pd.Series) -> float:
        """Calculate how consistent wind directions are (0-100)"""
        if directions.empty:
            return 0
            
        # Handle circular nature of wind direction
        directions_rad = np.radians(directions)
        avg_x = np.mean(np.cos(directions_rad))
        avg_y = np.mean(np.sin(directions_rad))
        
        # Calculate resultant vector magnitude (0-1)
        consistency = np.sqrt(avg_x**2 + avg_y**2)
        
        return consistency * 100
    
    def _determine_dominant_direction_pattern(self, katabatic: int, southerly: int, 
                                           easterly: int, northerly: int) -> str:
        """Determine which direction pattern dominates"""
        counts = {
            'katabatic': katabatic,
            'southerly': southerly, 
            'easterly': easterly,
            'northerly': northerly
        }
        
        dominant = max(counts, key=counts.get)
        max_count = counts[dominant]
        total = sum(counts.values())
        
        if total == 0:
            return 'no_data'
        
        percentage = (max_count / total) * 100
        
        if percentage >= 60:
            return f"{dominant}_dominant"
        elif percentage >= 40:
            return f"{dominant}_majority"
        else:
            return "mixed_patterns"
    
    def _count_significant_direction_shifts(self, directions: pd.Series) -> int:
        """Count significant direction shifts (>45 degrees)"""
        if len(directions) < 2:
            return 0
            
        shifts = 0
        for i in range(1, len(directions)):
            diff = abs(directions.iloc[i] - directions.iloc[i-1])
            # Handle wraparound (e.g., 350° to 10°)
            if diff > 180:
                diff = 360 - diff
            if diff > 45:
                shifts += 1
                
        return shifts
    
    def _calculate_sustainability(self, data: pd.DataFrame) -> Dict:
        """Calculate session sustainability metrics"""
        if data.empty:
            return {}
            
        # Group into 30-minute periods
        data['period'] = (data['hour'] * 2) + (data['datetime_obj'].dt.minute // 30)
        
        period_stats = []
        for period in data['period'].unique():
            period_data = data[data['period'] == period]
            if not period_data.empty:
                period_stats.append({
                    'period': period,
                    'avg_speed': period_data['wind_speed'].mean(),
                    'strong_wind_count': len(period_data[period_data['wind_speed'] >= 15])
                })
        
        if not period_stats:
            return {}
            
        period_df = pd.DataFrame(period_stats)
        
        # Calculate sustainability metrics
        speed_trend = np.polyfit(range(len(period_df)), period_df['avg_speed'], 1)[0] if len(period_df) > 1 else 0
        
        return {
            'speed_trend_per_30min': speed_trend,
            'trend_direction': 'increasing' if speed_trend > 0.5 else 'decreasing' if speed_trend < -0.5 else 'stable',
            'peak_period': period_df.loc[period_df['avg_speed'].idxmax(), 'period'] if not period_df.empty else None,
            'sustained_strength': len(period_df[period_df['avg_speed'] >= 12]) / len(period_df) * 100,
            'early_vs_late_ratio': self._calculate_early_late_ratio(period_df)
        }
    
    def _calculate_early_late_ratio(self, period_df: pd.DataFrame) -> float:
        """Calculate ratio of early morning (4-6am) vs late morning (7-9am) wind strength"""
        if period_df.empty:
            return 1.0
            
        # Convert period back to hours (rough approximation)
        early_periods = period_df[period_df['period'] <= 12]  # ~6am and before
        late_periods = period_df[period_df['period'] > 14]    # ~7am and after
        
        early_avg = early_periods['avg_speed'].mean() if not early_periods.empty else 0
        late_avg = late_periods['avg_speed'].mean() if not late_periods.empty else 0
        
        if late_avg == 0:
            return float('inf') if early_avg > 0 else 1.0
            
        return early_avg / late_avg
    
    def _count_sustained_periods(self, data: pd.DataFrame, threshold: float) -> int:
        """Count sustained periods above threshold (consecutive 15+ minute periods)"""
        if data.empty:
            return 0
            
        # Mark periods above threshold
        above_threshold = data['wind_speed'] >= threshold
        
        # Count consecutive periods
        sustained_count = 0
        current_streak = 0
        
        for is_strong in above_threshold:
            if is_strong:
                current_streak += 1
            else:
                if current_streak >= 3:  # At least 15 minutes (3 x 5-minute readings)
                    sustained_count += 1
                current_streak = 0
                
        # Check final streak
        if current_streak >= 3:
            sustained_count += 1
            
        return sustained_count
    
    def _classify_wind_pattern(self, data: pd.DataFrame) -> Dict:
        """Classify the overall wind pattern for this session"""
        if data.empty:
            return {'pattern': 'no_data'}
            
        direction_analysis = self._analyze_wind_direction(data)
        wind_metrics = self._calculate_wind_metrics(data)
        
        # Determine pattern type
        katabatic_pct = direction_analysis.get('katabatic_percentage', 0)
        southerly_pct = direction_analysis.get('southerly_percentage', 0)
        strong_wind_pct = wind_metrics.get('strong_wind_percentage', 0)
        direction_consistency = direction_analysis.get('direction_consistency_score', 0)
        
        if katabatic_pct >= 60 and strong_wind_pct >= 30 and direction_consistency >= 70:
            pattern = 'true_katabatic'
        elif southerly_pct >= 50 and strong_wind_pct >= 20:
            pattern = 'synoptic_southerly'
        elif strong_wind_pct >= 20 and direction_consistency < 50:
            pattern = 'mixed_synoptic'
        elif strong_wind_pct < 10:
            pattern = 'weak_winds'
        else:
            pattern = 'unclassified'
            
        return {
            'pattern': pattern,
            'confidence': self._calculate_pattern_confidence(
                katabatic_pct, southerly_pct, strong_wind_pct, direction_consistency
            ),
            'supporting_evidence': {
                'katabatic_percentage': katabatic_pct,
                'southerly_percentage': southerly_pct,
                'strong_wind_percentage': strong_wind_pct,
                'direction_consistency': direction_consistency
            }
        }
    
    def _calculate_pattern_confidence(self, katabatic_pct: float, southerly_pct: float,
                                    strong_wind_pct: float, direction_consistency: float) -> float:
        """Calculate confidence in pattern classification (0-100)"""
        # Higher confidence when one pattern dominates clearly
        max_directional = max(katabatic_pct, southerly_pct)
        
        confidence = 0
        if max_directional >= 70:
            confidence += 40
        elif max_directional >= 50:
            confidence += 25
        elif max_directional >= 30:
            confidence += 15
            
        # Add confidence based on consistency
        if direction_consistency >= 80:
            confidence += 30
        elif direction_consistency >= 60:
            confidence += 20
        elif direction_consistency >= 40:
            confidence += 10
            
        # Add confidence based on wind strength
        if strong_wind_pct >= 40:
            confidence += 30
        elif strong_wind_pct >= 20:
            confidence += 20
        elif strong_wind_pct >= 10:
            confidence += 10
            
        return min(confidence, 100)
    
    def _analyze_early_morning_evolution(self, data: pd.DataFrame) -> Dict:
        """Analyze how patterns evolved in early morning (4-8am critical period)"""
        if data.empty:
            return {}
            
        # Focus on 4-8am period
        early_morning = data[data['hour'].between(4, 8)].copy()
        if early_morning.empty:
            return {}
            
        # Analyze evolution by hour
        evolution = {}
        for hour in range(4, 9):
            hour_data = early_morning[early_morning['hour'] == hour]
            if not hour_data.empty:
                evolution[f"{hour:02d}:00"] = {
                    'avg_speed': hour_data['wind_speed'].mean(),
                    'avg_direction': hour_data['wind_direction'].mean(),
                    'max_speed': hour_data['wind_speed'].max(),
                    'strong_events': len(hour_data[hour_data['wind_speed'] >= 15])
                }
        
        # Calculate evolution metrics
        evolution_metrics = {}
        if len(evolution) >= 2:
            hours = list(evolution.keys())
            speeds = [evolution[h]['avg_speed'] for h in hours]
            directions = [evolution[h]['avg_direction'] for h in hours]
            
            # Speed evolution
            speed_trend = np.polyfit(range(len(speeds)), speeds, 1)[0]
            evolution_metrics['speed_trend'] = speed_trend
            evolution_metrics['speed_change_per_hour'] = speed_trend
            
            # Direction stability
            direction_changes = []
            for i in range(1, len(directions)):
                diff = abs(directions[i] - directions[i-1])
                if diff > 180:
                    diff = 360 - diff
                direction_changes.append(diff)
            
            evolution_metrics['avg_direction_change_per_hour'] = np.mean(direction_changes) if direction_changes else 0
            evolution_metrics['max_direction_change'] = max(direction_changes) if direction_changes else 0
            
            # Pattern stability assessment
            if speed_trend > 1.0:
                stability = 'strengthening'
            elif speed_trend < -1.0:
                stability = 'weakening'
            else:
                stability = 'stable'
                
            evolution_metrics['pattern_stability'] = stability
            evolution_metrics['early_morning_trend'] = 'sustainable' if speed_trend > -0.5 else 'declining'
        
        return {
            'hourly_evolution': evolution,
            'evolution_metrics': evolution_metrics
        }
    
    def _compare_success_vs_failure(self, successful: Dict, failed: Dict) -> Dict:
        """Compare successful sessions against failed ones"""
        comparison = {
            'key_differences': {},
            'success_indicators': [],
            'failure_indicators': [],
            'statistical_comparison': {}
        }
        
        if not successful or not failed:
            return comparison
            
        # Aggregate metrics for comparison
        success_metrics = self._aggregate_session_metrics(successful)
        failure_metrics = self._aggregate_session_metrics(failed)
        
        # Compare key metrics
        metrics_to_compare = [
            'avg_wind_speed', 'max_wind_speed', 'strong_wind_percentage',
            'katabatic_percentage', 'direction_consistency', 'speed_trend'
        ]
        
        for metric in metrics_to_compare:
            if metric in success_metrics and metric in failure_metrics:
                success_val = success_metrics[metric]
                failure_val = failure_metrics[metric]
                difference = success_val - failure_val
                
                comparison['key_differences'][metric] = {
                    'successful_avg': success_val,
                    'failed_avg': failure_val,
                    'difference': difference,
                    'significance': 'high' if abs(difference) > success_val * 0.3 else 'moderate' if abs(difference) > success_val * 0.1 else 'low'
                }
        
        # Identify success indicators
        comparison['success_indicators'] = self._identify_success_indicators(success_metrics)
        comparison['failure_indicators'] = self._identify_failure_indicators(failure_metrics)
        
        return comparison
    
    def _aggregate_session_metrics(self, sessions: Dict) -> Dict:
        """Aggregate metrics across multiple sessions"""
        if not sessions:
            return {}
            
        aggregated = {}
        metric_lists = {}
        
        # Collect all metrics
        for date, session in sessions.items():
            if not session:
                continue
                
            # Wind metrics
            wind_metrics = session.get('wind_metrics', {})
            for key, value in wind_metrics.items():
                if value is not None:
                    if key not in metric_lists:
                        metric_lists[key] = []
                    metric_lists[key].append(value)
            
            # Direction metrics
            direction_analysis = session.get('direction_analysis', {})
            for key, value in direction_analysis.items():
                if value is not None:
                    if key not in metric_lists:
                        metric_lists[key] = []
                    metric_lists[key].append(value)
            
            # Sustainability metrics
            sustainability = session.get('sustainability_metrics', {})
            if 'speed_trend_per_30min' in sustainability:
                if 'speed_trend' not in metric_lists:
                    metric_lists['speed_trend'] = []
                metric_lists['speed_trend'].append(sustainability['speed_trend_per_30min'])
        
        # Calculate averages
        for key, values in metric_lists.items():
            if values:
                aggregated[key] = np.mean(values)
                
        return aggregated
    
    def _identify_success_factors(self, successful_sessions: Dict) -> Dict:
        """Identify what factors contribute to successful sessions"""
        if not successful_sessions:
            return {}
            
        success_factors = {
            'common_patterns': [],
            'strength_indicators': [],
            'timing_factors': [],
            'direction_factors': []
        }
        
        success_metrics = self._aggregate_session_metrics(successful_sessions)
        
        # Analyze patterns
        for date, session in successful_sessions.items():
            if not session:
                continue
                
            pattern_info = session.get('pattern_classification', {})
            pattern = pattern_info.get('pattern', '')
            
            if pattern:
                success_factors['common_patterns'].append({
                    'date': date,
                    'pattern': pattern,
                    'confidence': pattern_info.get('confidence', 0)
                })
        
        # Strength indicators
        if success_metrics.get('strong_wind_percentage', 0) > 30:
            success_factors['strength_indicators'].append(f"High strong wind percentage: {success_metrics['strong_wind_percentage']:.1f}%")
            
        if success_metrics.get('overall_max_speed', 0) > 20:
            success_factors['strength_indicators'].append(f"Peak speeds exceeded 20 mph: {success_metrics['overall_max_speed']:.1f} mph")
        
        # Direction factors
        if success_metrics.get('katabatic_percentage', 0) > 50:
            success_factors['direction_factors'].append(f"Predominantly katabatic directions: {success_metrics['katabatic_percentage']:.1f}%")
            
        if success_metrics.get('direction_consistency_score', 0) > 70:
            success_factors['direction_factors'].append(f"High direction consistency: {success_metrics['direction_consistency_score']:.1f}%")
        
        return success_factors
    
    def _identify_failure_patterns(self, failed_sessions: Dict) -> Dict:
        """Identify common failure patterns"""
        if not failed_sessions:
            return {}
            
        failure_patterns = {
            'common_failures': [],
            'weakness_indicators': [],
            'direction_issues': [],
            'timing_problems': []
        }
        
        failure_metrics = self._aggregate_session_metrics(failed_sessions)
        
        # Analyze common failure modes
        for date, session in failed_sessions.items():
            if not session:
                continue
                
            pattern_info = session.get('pattern_classification', {})
            evolution = session.get('early_morning_evolution', {})
            
            # Check for early weakening
            evolution_metrics = evolution.get('evolution_metrics', {})
            if evolution_metrics.get('speed_trend', 0) < -1.0:
                failure_patterns['timing_problems'].append({
                    'date': date,
                    'issue': 'Early morning weakening',
                    'speed_trend': evolution_metrics.get('speed_trend', 0)
                })
        
        # Weakness indicators
        if failure_metrics.get('strong_wind_percentage', 0) < 15:
            failure_patterns['weakness_indicators'].append(f"Low strong wind percentage: {failure_metrics['strong_wind_percentage']:.1f}%")
            
        # Direction issues
        if failure_metrics.get('direction_consistency_score', 0) < 40:
            failure_patterns['direction_issues'].append(f"Poor direction consistency: {failure_metrics['direction_consistency_score']:.1f}%")
        
        return failure_patterns
    
    def _identify_success_indicators(self, success_metrics: Dict) -> List[str]:
        """Identify key indicators of successful sessions"""
        indicators = []
        
        if success_metrics.get('strong_wind_percentage', 0) > 30:
            indicators.append(f"Strong wind events >30% of time ({success_metrics['strong_wind_percentage']:.1f}%)")
            
        if success_metrics.get('katabatic_percentage', 0) > 60:
            indicators.append(f"Predominantly katabatic directions ({success_metrics['katabatic_percentage']:.1f}%)")
            
        if success_metrics.get('direction_consistency_score', 0) > 70:
            indicators.append(f"High directional consistency ({success_metrics['direction_consistency_score']:.1f}%)")
            
        if success_metrics.get('speed_trend', 0) > -0.5:
            indicators.append(f"Stable or strengthening pattern ({success_metrics['speed_trend']:.2f} mph/30min)")
        
        return indicators
    
    def _identify_failure_indicators(self, failure_metrics: Dict) -> List[str]:
        """Identify key indicators of failed sessions"""
        indicators = []
        
        if failure_metrics.get('strong_wind_percentage', 0) < 15:
            indicators.append(f"Low strong wind activity ({failure_metrics['strong_wind_percentage']:.1f}%)")
            
        if failure_metrics.get('direction_consistency_score', 0) < 40:
            indicators.append(f"Poor directional consistency ({failure_metrics['direction_consistency_score']:.1f}%)")
            
        if failure_metrics.get('speed_trend', 0) < -1.0:
            indicators.append(f"Rapidly weakening pattern ({failure_metrics['speed_trend']:.2f} mph/30min)")
            
        if failure_metrics.get('southerly_percentage', 0) > 50:
            indicators.append(f"Predominantly synoptic patterns ({failure_metrics['southerly_percentage']:.1f}% southerly)")
        
        return indicators
    
    def print_analysis_summary(self, analysis: Dict):
        """Print a human-readable summary of the analysis"""
        print("🔍 SUCCESSFUL SESSION ANALYSIS SUMMARY")
        print("=" * 50)
        
        # Successful sessions overview
        print(f"\n📈 SUCCESSFUL SESSIONS ({len(analysis['successful_sessions'])} sessions)")
        for date, session in analysis['successful_sessions'].items():
            if session:
                wind_metrics = session.get('wind_metrics', {})
                direction_analysis = session.get('direction_analysis', {})
                pattern = session.get('pattern_classification', {}).get('pattern', 'unknown')
                
                print(f"  {date}: {wind_metrics.get('overall_avg_speed', 0):.1f} mph avg, "
                      f"{wind_metrics.get('overall_max_speed', 0):.1f} mph max, "
                      f"{direction_analysis.get('katabatic_percentage', 0):.0f}% katabatic, "
                      f"Pattern: {pattern}")
        
        # Failed sessions overview
        print(f"\n📉 FAILED SESSIONS ({len(analysis['failed_sessions'])} sessions)")
        for date, session in analysis['failed_sessions'].items():
            if session:
                wind_metrics = session.get('wind_metrics', {})
                direction_analysis = session.get('direction_analysis', {})
                pattern = session.get('pattern_classification', {}).get('pattern', 'unknown')
                
                print(f"  {date}: {wind_metrics.get('overall_avg_speed', 0):.1f} mph avg, "
                      f"{wind_metrics.get('overall_max_speed', 0):.1f} mph max, "
                      f"{direction_analysis.get('katabatic_percentage', 0):.0f}% katabatic, "
                      f"Pattern: {pattern}")
        
        # Key differences
        print(f"\n🔍 KEY DIFFERENCES")
        comparison = analysis.get('comparison', {})
        key_diffs = comparison.get('key_differences', {})
        
        for metric, diff_data in key_diffs.items():
            if diff_data.get('significance') in ['high', 'moderate']:
                print(f"  {metric}: Success {diff_data['successful_avg']:.1f} vs Failed {diff_data['failed_avg']:.1f} "
                      f"(diff: {diff_data['difference']:+.1f}, {diff_data['significance']} significance)")
        
        # Success factors
        print(f"\n✅ SUCCESS INDICATORS")
        success_indicators = comparison.get('success_indicators', [])
        for indicator in success_indicators:
            print(f"  • {indicator}")
        
        # Failure patterns
        print(f"\n❌ FAILURE INDICATORS")
        failure_indicators = comparison.get('failure_indicators', [])
        for indicator in failure_indicators:
            print(f"  • {indicator}")


def main():
    """Run the successful session analysis"""
    analyzer = SuccessfulSessionAnalyzer()
    
    print("Starting successful session analysis...")
    analysis = analyzer.analyze_successful_sessions()
    
    analyzer.print_analysis_summary(analysis)
    
    return analysis


if __name__ == "__main__":
    main()
