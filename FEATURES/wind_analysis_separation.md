# Wind Analysis Section Separation

## Overview
Refactor the Raw Data & Causation page to separate wind analysis from weather correlation analysis into two distinct, focused sections. This will improve user experience by providing dedicated tools for analyzing Ecowitt wind patterns and exploring weather-driven causation separately.

## Requirements

### Wind Analysis Section Requirements
- **Configurable Wind Thresholds**: Allow users to adjust strong wind threshold (default 15mph, but configurable to 10mph or other values)
- **Custom Day Quality Classifications**: 
  - Excellent: 60+ minutes of strong wind
  - Good: 30-59 minutes of strong wind  
  - Marginal: 10-29 minutes of strong wind
  - Poor: <10 minutes of strong wind
  - **Flyable Days**: Excellent + Good days combined (30+ minutes of strong wind)
- **Extended Time Analysis**: Cover both 6-8am (primary) and 8-9am (extended) periods
- **Day Count Summaries**: Show how many days fall into each quality category
- **Wind Pattern Insights**: Direction, consistency, and strength patterns for excellent days
- **Traceability**: All metrics must trace back to raw Ecowitt measurements

### Weather Correlation Section Requirements  
- **NOAA Data Focus**: Use only NOAA weather stations (Wheat Ridge 2 & Evergreen) for consistency
- **Excellent Day Correlation**: Focus correlation analysis on what weather patterns cause excellent wind days
- **Temperature Differential Analysis**: Maintain elevation-based inversion analysis
- **Statistical Rigor**: Pearson/Spearman correlations with confidence intervals
- **Causal Insights**: Clear presentation of weather patterns that predict good wind days

### Configuration Requirements
- **Time Window Configuration**: Add 8-9am analysis option to ANALYSIS_CONFIG
- **Threshold Configuration**: Make wind thresholds user-configurable in UI
- **Geographic Transparency**: Clear labeling of NOAA station locations and elevations

## Implementation Steps

### Phase 1: Configuration Updates
1. **Update `config.py`**:
   - Add `extended_morning_end_hour: 9` to ANALYSIS_CONFIG
   - Add wind day quality thresholds configuration
   - Add UI customization options

2. **Update `raw_dashboard_analyzer.py`**:
   - Add method for extended time window analysis (6-9am)
   - Add configurable wind day classification method
   - Add wind pattern analysis for excellent days only

### Phase 2: UI Component Separation
3. **Create Wind Analysis Helper Functions**:
   - `_render_wind_analysis_section()`: Dedicated wind analysis with configurable thresholds
   - `_render_wind_day_classification()`: Quality breakdown with user controls
   - `_render_extended_time_analysis()`: 6-8am vs 8-9am comparison
   - `_render_wind_pattern_insights()`: Direction and consistency analysis for excellent days

4. **Create Weather Correlation Helper Functions**:
   - `_render_weather_correlation_section()`: NOAA weather correlation focused on excellent days
   - `_render_temperature_differential_analysis()`: Inversion strength analysis
   - `_render_correlation_statistics()`: Statistical correlation metrics
   - `_render_causal_insights()`: Weather patterns that predict excellent days

### Phase 3: Section Replacement
5. **Remove Duplicate Correlation Sections**:
   - Delete lines 443-610 (first correlation section)
   - Delete lines 610-822 (duplicate correlation section) 
   - Remove redundant "Correlation Explorer" section at bottom

6. **Add New Separated Sections**:
   - Replace with `_render_wind_analysis_section()`
   - Follow with `_render_weather_correlation_section()`
   - Maintain clear section separators (`st.markdown("---")`)

### Phase 4: Enhanced Analytics
7. **Implement Configurable Thresholds**:
   - Add UI controls for wind speed threshold (slider: 10-20mph)
   - Add UI controls for day quality thresholds (sliders for excellent/good minutes)
   - Update analysis functions to use dynamic thresholds

8. **Add Extended Time Window Analysis**:
   - Analyze 8-9am period separately from 6-8am
   - Compare wind patterns between time windows
   - Show transition analysis (does 6-8am wind predict 8-9am wind?)

### Phase 5: Enhanced Insights  
9. **Add Wind Pattern Analysis**:
   - Wind direction consistency for excellent days
   - Wind speed ramp-up patterns during excellent mornings
   - Day-of-week patterns for different quality categories

10. **Add Predictive Weather Insights**:
    - Temperature differential ranges that predict excellent days
    - Weather combinations most likely to produce good wind
    - Probability tables: "Given X temperature differential, Y% chance of excellent day"

## Testing

### Unit Tests
- **Test `test_raw_data_causation.py`**:
  - Verify configurable threshold handling
  - Test extended time window calculations
  - Validate wind day classification logic
  - Test weather correlation analysis with mock data

### Integration Tests  
- **Test UI Component Separation**:
  - Verify both sections render independently
  - Test threshold configuration updates
  - Validate data consistency between sections

### Data Quality Tests
- **Test Threshold Edge Cases**:
  - Verify behavior with no excellent days
  - Test with missing weather data
  - Validate with incomplete time windows

### User Experience Tests
- **Test Configuration Changes**:
  - Verify threshold sliders update analysis in real-time
  - Test extended time window toggle
  - Validate export includes custom thresholds

## Implementation Notes

### Code Organization
- Keep wind analysis functions in main page file for UI responsiveness
- Extend `RawDataCausationAnalyzer` for new analysis methods
- Use existing caching patterns (`@st.cache_data`) for performance

### Data Consistency
- All wind metrics must trace to `wind_data` table measurements
- Weather correlations use only NOAA stations (not Visual Crossing predictions)
- Extended time window analysis preserves existing 6-8am as primary reference

### Performance Considerations
- Cache extended time window calculations separately from 6-8am
- Use existing date range filtering to minimize data loading
- Implement progressive disclosure for detailed statistics

### Migration Path
- Maintain backward compatibility with existing exports
- Preserve existing correlation insights where not duplicated
- Add feature flags for extended analysis if needed

## Completion Criteria

### Wind Analysis Section Complete When:
- [ ] Configurable wind threshold with UI slider (10-20mph range)
- [ ] Custom day quality thresholds (excellent 60+, good 30+)
- [ ] Extended time window analysis (6-8am vs 8-9am)
- [ ] Wind pattern insights for excellent days only
- [ ] Day count summaries with quality breakdown
- [ ] Direction and consistency analysis

### Weather Correlation Section Complete When:
- [ ] NOAA-only weather correlation analysis
- [ ] Focus on excellent day prediction
- [ ] Temperature differential statistical analysis
- [ ] Clear causal insights presentation
- [ ] Probability tables for weather → wind prediction
- [ ] Geographic transparency for weather stations

### Overall Completion When:
- [ ] Duplicate sections removed from codebase
- [ ] Two distinct, focused sections operational
- [ ] All user requirements met (15mph default, 60min excellent, etc.)
- [ ] Tests pass for new configuration options
- [ ] Export functionality includes new metrics
- [ ] Documentation updated for new analysis capabilities

## Future Enhancements
- Machine learning model for wind day prediction based on weather patterns
- Real-time wind forecasting using weather correlation insights
- Mobile app integration for wind day quality notifications
- Historical trend analysis for seasonal patterns