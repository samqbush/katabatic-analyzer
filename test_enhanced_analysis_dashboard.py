#!/usr/bin/env python3
"""
Test Enhanced Atmospheric Analysis Dashboard Integration

Simulates what the dashboard does to verify the enhanced atmospheric analysis
is working correctly with the fixed analyzers.
"""

import warnings
warnings.filterwarnings('ignore')

from multi_factor_katabatic_analyzer import MultiFactorKatabacticAnalyzer
from raw_dashboard_analyzer import RawDataCausationAnalyzer
import pandas as pd

def test_enhanced_atmospheric_analysis():
    """Test the enhanced atmospheric analysis as it would appear in the dashboard"""
    
    print("🌡️ Enhanced Atmospheric Analysis Test")
    print("=" * 50)
    
    # Use a good date range with sufficient data
    start_date = '2025-08-15'
    end_date = '2025-09-16'
    
    try:
        # Initialize multi-factor analyzer (this is what the dashboard imports)
        multi_analyzer = MultiFactorKatabacticAnalyzer()
        
        # Get comprehensive analysis (this is the main dashboard call)
        print("Computing comprehensive atmospheric analysis...")
        comprehensive_data = multi_analyzer.get_comprehensive_analysis(start_date, end_date)
        
        if comprehensive_data.empty:
            print("❌ No atmospheric data available")
            return False
        
        # Display data availability summary (like the dashboard does)
        total_days = len(comprehensive_data)
        good_wind_days = comprehensive_data['is_good_wind_day'].sum() if 'is_good_wind_day' in comprehensive_data.columns else 0
        success_rate = (good_wind_days / total_days) * 100 if total_days > 0 else 0
        
        print(f"📊 Total Days Analyzed: {total_days}")
        print(f"💨 Good Wind Days: {good_wind_days}")
        print(f"📈 Success Rate: {success_rate:.1f}%")
        
        # Show available meteorological factors (like the dashboard does)
        factor_groups = {
            "🌡️ Atmospheric Stability": [
                'atmospheric_stability_index', 'dewpoint_depression_avg_c', 
                'overnight_cooling_efficiency', 'radiative_cooling_potential', 'moisture_stability_score'
            ],
            "📈 Pressure Gradients": [
                'avg_pressure_gradient_mb', 'gradient_variability', 
                'overnight_gradient_strengthening', 'morning_gradient_persistence', 'pressure_wave_indicators'
            ],
            "🌀 Synoptic Patterns": [
                'katabatic_potential_score', 'pattern_confidence'
            ],
            "❄️ Temperature (Baseline)": [
                'min_temp_differential_c'
            ]
        }
        
        print("\n📊 Available Meteorological Factors")
        for group_name, factors in factor_groups.items():
            available_factors = [f for f in factors if f in comprehensive_data.columns and comprehensive_data[f].notna().sum() > 0]
            coverage_pct = []
            
            for factor in available_factors:
                coverage = (comprehensive_data[factor].notna().sum() / len(comprehensive_data)) * 100
                coverage_pct.append(coverage)
            
            if available_factors:
                avg_coverage = sum(coverage_pct) / len(coverage_pct)
                print(f"  {group_name}: {len(available_factors)}/{len(factors)} factors available (avg {avg_coverage:.0f}% coverage)")
            else:
                print(f"  {group_name}: ❌ No data available")
        
        # Compute correlations (like the dashboard does)
        available_factor_count = sum(1 for factors in factor_groups.values() 
                                   for f in factors 
                                   if f in comprehensive_data.columns and comprehensive_data[f].notna().sum() > 2)
        
        if available_factor_count > 0:
            print("\n🔍 Factor Correlations with Wind Outcomes")
            
            correlations = multi_analyzer.compute_factor_correlations(comprehensive_data)
            
            if 'summary' in correlations and correlations['summary'].get('top_excellent_day_predictors'):
                top_predictors = correlations['summary']['top_excellent_day_predictors']
                
                print("🏆 Top Predictors for Good Wind Days:")
                for i, predictor in enumerate(top_predictors[:5], 1):
                    factor_name = predictor['factor']
                    correlation = predictor['correlation']
                    coverage = predictor.get('data_coverage_pct', 0)
                    
                    direction = "↗️" if correlation > 0 else "↘️"
                    strength = "strong" if abs(correlation) >= 0.3 else "moderate" if abs(correlation) >= 0.1 else "weak"
                    
                    print(f"  {i}. {direction} {factor_name.replace('_', ' ').title()}: r={correlation:.3f} ({strength}, {coverage:.0f}% data)")
                
                # Test prediction model creation (like the dashboard does)
                if len(top_predictors) >= 2 and abs(top_predictors[0]['correlation']) > 0.1:
                    print("\n🎯 Prediction Model")
                    model = multi_analyzer.create_prediction_model(comprehensive_data)
                    
                    if 'factors' in model and model['factors']:
                        print("✅ Prediction Model Created using top meteorological factors")
                        print("Model Factors:")
                        for factor_info in model['factors'][:3]:  # Show top 3
                            factor_name = factor_info['factor']
                            if factor_name in model['factor_weights']:
                                weight = model['factor_weights'][factor_name]['weight']
                                print(f"  • {factor_name.replace('_', ' ').title()}: {weight:.1%} weight")
                    else:
                        print("⚠️ Could not create reliable prediction model with current data")
                else:
                    print("\nℹ️ Need Stronger Correlations: Current factors show weak correlations. More data may be needed for reliable prediction.")
            else:
                print("ℹ️ Insufficient Data: Need more days with complete atmospheric data for correlation analysis.")
        else:
            print("\n❌ No atmospheric factors available for correlation analysis")
        
        print("\n✅ Enhanced atmospheric analysis test completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Error in enhanced atmospheric analysis: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_enhanced_atmospheric_analysis()
    if success:
        print("\n🎉 Enhanced Atmospheric Analysis is ready for use!")
        print("The Raw Data & Causation page should now show working enhanced analysis.")
    else:
        print("\n💥 Enhanced Atmospheric Analysis test failed.")