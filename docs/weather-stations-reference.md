# Weather Stations Reference
**Katabatic Wind Analyzer - Historical Station Usage**

This document tracks all weather stations used in the katabatic wind analysis project, including their geographic appropriateness and data availability.

## 🎯 Current Active Stations

### Morrison Area (Lower Elevation Reference)
**Purpose**: Valley temperature reference for katabatic temperature differentials

| Station | ID | Location | Elevation | Distance | Status | Notes |
|---------|----|---------|-----------|---------| -------|-------|
| Wheat Ridge 2 CO US | USC00058995 | 39.774°N, -105.114°W | 5,395 ft | 10 mi NE | ✅ Active | Near Lakewood 80228, has TMAX/TMIN |

### Evergreen Area (Higher Elevation Reference)  
**Purpose**: Mountain temperature reference for katabatic temperature differentials

| Station | ID | Location | Elevation | Distance | Status | Notes |
|---------|----|---------|-----------|---------| -------|-------|
| Evergreen CO US | USC00052790 | 39.638°N, -105.315°W | 7,002 ft | 9 mi W | ✅ Active | In Evergreen 80439 area, has TMAX/TMIN |

## 📍 Wind Monitor Reference Point
- **Location**: Soda Lake Beach, Morrison, CO
- **Coordinates**: ~39.65°N, 105.18°W  
- **Elevation**: ~5,675 ft
- **Wind Pattern**: Consistent westerly winds (274°) during strong events

## � **API Migration Complete (Sept 19, 2025)**

### **✅ NOAA CDO Web Services v2 API**
- **Base URL**: `https://www.ncei.noaa.gov/cdo-web/api/v2/`
- **Authentication**: Token required in header (`token: <your-token>`)
- **Station Format**: `GHCND:US1COJF0340` (GHCND prefix for daily data)
- **Data Endpoint**: `/data?datasetid=GHCND&stationid=GHCND:US1COJF0340`
- **Rate Limits**: 5 requests/second, 10,000 requests/day

### **🎯 Station ID Format Update**
- **Old (incorrect)**: `US1COJF0340`
- **New (correct)**: `GHCND:US1COJF0340`

### **📋 Token Requirement**
Get your free NOAA CDO token at: https://www.ncdc.noaa.gov/cdo-web/token

### Original Visual Crossing Locations
**Used before NOAA migration (deprecated)**

| Location Key | Coordinates | Notes |
|--------------|-------------|-------|
| morrison | 39.6553°N, 105.1844°W | Original Morrison reference point |
| evergreen | 39.6369°N, 105.3178°W | Original Evergreen reference point |

### NOAA Station History

#### Previous NOAA Stations (Replaced Sept 2025)
| Station | ID | Elevation | Status | Replacement Reason |
|---------|----|-----------|---------| -------------------|
| Chatfield Dam CO US | USC00051294 | 5,500 ft | ❌ Replaced | Lower elevation, further from wind monitor |
| Golden 2 SW CO US | USC00052759 | 6,200 ft | ❌ Replaced | Too far north of wind corridor |

## 🗺️ Geographic Analysis

### Current Configuration Issues
1. **Golden 2 SW Station**: Too far north for accurate katabatic analysis
   - Located near I-70 corridor 
   - ~15 miles from wind monitor
   - Does not represent immediate foothills west of Soda Lake Beach

2. **Ideal Configuration**: Direct west-side station needed
   - Target area: Mount Falcon/Indian Hills/immediate foothills
   - Distance: <10 miles from wind monitor
   - Elevation: 6,000+ ft (higher than Chatfield Dam)

### Wind Flow Analysis
- **Confirmed Pattern**: Westerly winds (274° average) during strong events
- **Flow Direction**: FROM mountains/foothills TO plains/lake
- **Katabatic Confirmation**: Wind direction supports downslope flow theory
- **Geographic Challenge**: Current stations don't align with optimal wind corridor

## 📊 Data Quality Summary

### Temperature Differential Analysis
- **Current Formula**: Golden 2 SW - Chatfield Dam
- **Correlation Found**: +0.381 (unexpected positive correlation)
- **Data Period**: July 2025 - September 2025 
- **Valid Days**: 54 days with complete weather + wind data

### Geographic Impact on Correlation
The positive correlation may be influenced by:
1. **Station Misalignment**: Golden too far north of wind corridor
2. **Mixed Weather Patterns**: Capturing I-70 corridor vs. local foothills
3. **Elevation Mismatch**: Not representing true mountain-valley differential

## 🎯 Future Improvements

### Priority 1: Better West-Side Station
**Research Requirements**:
- NOAA stations in USC format (compatible with current API)
- Located directly west of Soda Lake Beach
- Elevation >6,000 ft
- Active recent data through 2025

**Target Areas**:
- Evergreen (closer than Golden)
- Conifer area
- Bear Creek Canyon
- Indian Hills area

### Priority 2: Alternative Data Sources
- **Weather Underground**: Personal weather stations
- **Colorado Mesonet**: State weather network  
- **USGS**: Geological survey weather data
- **NCAR**: Research weather stations

### Priority 3: API Research
- **NOAA US1 Stations**: Research alternative API endpoints
- **Modern NOAA APIs**: Check for updated station access methods
- **Direct Station Contact**: Some stations provide direct data feeds

## 📋 Station Selection Criteria

### Essential Requirements
1. **Geographic**: Within 10 miles of Soda Lake Beach
2. **Directional**: West/southwest of wind monitor (wind corridor alignment)
3. **Elevation**: >5,700 ft (higher than wind monitor)
4. **Data Quality**: Recent data through 2024-2025
5. **API Access**: Compatible with current NOAA collector

### Preferred Characteristics
1. **Distance**: <5 miles from wind monitor
2. **Elevation**: 6,000-7,000 ft range
3. **Data Density**: Daily temperature min/max available
4. **Reliability**: Consistent data with minimal gaps
5. **Location**: Immediate foothills (Mount Falcon area ideal)

## 📚 Related Documentation
- [NOAA Weather Collector](../noaa_weather_collector.py) - Current implementation
- [Weather Data Setup](./weather-data-setup.md) - Configuration guide
- [Correlation Analysis](../pages/02_Raw_Data_Causation.py) - Analysis implementation

---
*Last Updated: September 19, 2025*  
*Project: Katabatic Wind Analyzer*