# Mobile App Integration Plan: Katabatic Wind Analyzer → DP-Soda

## Overview

This plan outlines the integration of the Morrison Katabatic Wind Analyzer into the existing DP-Soda mobile app as new tabs. This approach leverages the existing React Native/Expo architecture while providing a native mobile experience for katabatic wind analysis.

## Current DP-Soda Architecture Analysis

### **Technology Stack**
- **Framework**: Expo/React Native with TypeScript
- **Navigation**: Expo Router with tab-based navigation
- **State Management**: React Context + Custom Hooks
- **Charts**: react-native-chart-kit + react-native-svg
- **Data**: Ecowitt API integration with caching
- **Build**: EAS Build for Android/iOS distribution

### **Existing Tab Structure**
- **Soda Lake**: Main wind monitoring (Ecowitt station)
- **Standley Lake**: Secondary monitoring location
- **Wind Guru**: Advanced katabatic predictions (server-based)
- **Settings**: App configuration and testing

### **Key Reusable Components**
- `WindStationTab.tsx`: Main template for wind station displays
- `CustomWindChart.tsx`: Advanced wind visualization component
- Service layer for data fetching and transformation
- Alarm/notification system already in place

## Recommended Architecture: Single Katabatic Analysis Tab

### **Simplified Approach: Single Tab Integration**
Instead of GitHub Pages hosting, integrate directly into the mobile app with one focused tab:

1. **Katabatic Analysis** - Complete Morrison wind analysis, predictions, and session recommendations

## Implementation Plan

### Phase 1: Data Layer Integration (Week 1-2)

#### Step 1.1: Data Architecture Strategy
Address the critical question: **What data is shared vs user-specific?**

**Shared Data (Same for all users):**
- Historical wind measurements from Ecowitt API
- Weather conditions and atmospheric data
- Location-based calculations (Morrison timezone, etc.)

**User-Specific Data:**
- Personal prediction history (when user made predictions)
- Individual settings (wind thresholds, notification preferences)
- Personal session analysis and bookmarks
- Accuracy tracking based on user's prediction timing

**File**: `services/katabatiDataService.ts`
```typescript
export interface MorrisonWindData {
  datetime_local: string;
  wind_speed: number;
  wind_gust: number;
  wind_direction: number;
  temperature: number;
  humidity: number;
  pressure: number;
  is_morning_hours: boolean;
  is_strong_wind_event: boolean;
}

export interface UserPrediction {
  id: string;
  user_id: string; // Device-specific ID
  prediction_timestamp: string;
  target_date: string;
  confidence_level: 'high' | 'medium' | 'low';
  katabatic_score: number;
  prediction_text: string;
  user_settings_snapshot: UserKatabatiSettings; // Settings used when prediction was made
}

export interface UserKatabatiSettings {
  wind_threshold_mph: number;
  morning_start_hour: number;
  morning_end_hour: number;
  notification_enabled: boolean;
}

export class KatabatiDataService {
  // Shared data (cached locally, same for all users)
  async fetchHistoricalWindData(dateRange: DateRange): Promise<MorrisonWindData[]>
  
  // User-specific data (stored locally per device)
  async saveUserPrediction(prediction: UserPrediction): Promise<void>
  async getUserPredictions(userId: string): Promise<UserPrediction[]>
  async getUserSettings(userId: string): Promise<UserKatabatiSettings>
}
```

#### Step 1.2: Storage Architecture Clarification
**IMPORTANT**: Everything is stored locally on each device using AsyncStorage. There is no "shared" storage between users.

**What I meant by "shared data"**: Data that comes from the same source (Ecowitt API) but is cached locally on each device.

**Local Storage Strategy (All on each device):**

```typescript
// Environmental data - same source for all users, but stored locally on each device
export const ENVIRONMENTAL_STORAGE_KEYS = {
  MORRISON_WIND_DATA: 'morrison_wind_data', // Wind measurements from API
  MORRISON_DAILY_SUMMARIES: 'morrison_daily_summaries', 
  LAST_DATA_FETCH: 'last_morrison_fetch'
};

// User-specific data - unique per device
export const USER_STORAGE_KEYS = {
  KATABATIC_USER_ID: 'katabatic_user_id', // Device-specific UUID
  USER_PREDICTIONS: 'user_katabatic_predictions',
  USER_KATABATIC_SETTINGS: 'user_katabatic_settings',
  USER_ACCURACY_HISTORY: 'user_accuracy_history'
};

interface LocalStorageStrategy {
  // Environmental data: Fetched from API, cached locally, auto-cleanup
  environmentalData: {
    location: 'AsyncStorage on each device';
    retention: '7 days'; // Auto-cleanup old data to save space
    refreshInterval: '1 hour'; // How often to fetch from API
    maxSize: '50MB'; // Storage limit per device
  };
  
  // User data: Created by user, stored permanently
  userData: {
    location: 'AsyncStorage on each device';
    retention: 'permanent'; // Never auto-delete user's predictions
    backup: 'local_only'; // No cloud sync (for now)
  };
}
```

**Storage Reality:**
- **User A's device**: Has its own copy of wind data + User A's predictions
- **User B's device**: Has its own copy of the same wind data + User B's predictions  
- **No communication** between devices
- **Same wind data** because they both fetch from the same Ecowitt API

#### Step 1.3: Hook Development with User Context
Create katabatic-specific hooks that handle both shared and user data:

**File**: `hooks/useKatabatiAnalysis.ts`
```typescript
export function useKatabatiAnalysis() {
  const [sharedData, setSharedData] = useState<MorrisonWindData[]>([]);
  const [userPredictions, setUserPredictions] = useState<UserPrediction[]>([]);
  const [userSettings, setUserSettings] = useState<UserKatabatiSettings>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  const userId = useDeviceId(); // Get device-specific ID
  
  const makePrediction = async (predictionData: Partial<UserPrediction>) => {
    const prediction: UserPrediction = {
      id: generateId(),
      user_id: userId,
      prediction_timestamp: new Date().toISOString(),
      user_settings_snapshot: userSettings,
      ...predictionData
    };
    
    await storageService.saveUserPrediction(prediction);
    setUserPredictions(prev => [...prev, prediction]);
  };
  
  const getAccuracyForUser = () => {
    // Calculate accuracy based on user's specific predictions
    // This will be different for each user based on when they made predictions
    return analyzeUserPredictionAccuracy(userPredictions, sharedData);
  };
  
  return { 
    sharedData, 
    userPredictions, 
    userSettings,
    loading, 
    error, 
    makePrediction,
    getAccuracyForUser,
    refetch 
  };
}
```

### Phase 2: UI Components Development (Week 3-4)

#### Step 2.1: Extend WindStationTab Component
Modify existing `WindStationTab.tsx` to support Morrison-specific features:

```typescript
// Add Morrison-specific configuration
interface WindStationConfig {
  // ... existing properties
  morrisonFeatures?: {
    katabatiAnalysis: boolean;
    sessionAnalysis: boolean;
    predictionTracking: boolean;
    wingFoilingRecommendations: boolean;
  };
}
```

#### Step 2.2: Katabatic Analysis Components
Create specialized components for katabatic analysis:

**File**: `components/KatabatiAnalysis.tsx`
- Morning wind event detection
- Session quality scoring
- Historical accuracy tracking
- Prediction verification results

**File**: `components/SessionRecommendations.tsx`
- Wing foiling condition analysis
- Gear recommendations
- Optimal time windows
- Safety assessments

**File**: `components/PredictionTracker.tsx`
- Forecast accuracy metrics
- Verification results
- Confidence scoring
- Model improvement tracking

### Phase 3: Single Tab Integration (Week 5-6)

#### Step 3.1: Add Single Katabatic Analysis Tab
Modify `app/(tabs)/_layout.tsx`:

```typescript
export default function TabLayout() {
  const { settings } = useAppSettings();
  
  return (
    <Tabs screenOptions={...}>
      {/* ... existing tabs */}
      
      <Tabs.Screen
        name="katabatic-analysis"
        options={{
          title: 'Katabatic Analysis',
          tabBarIcon: ({ color }) => <IconSymbol size={28} name="chart.bar.xaxis" color={color} />,
          href: settings.katabatiAnalysisEnabled ? '/katabatic-analysis' : null,
        }}
      />
    </Tabs>
  );
}
```

#### Step 3.2: Create Comprehensive Tab Screen

**File**: `app/(tabs)/katabatic-analysis.tsx`
```typescript
import React from 'react';
import { ScrollView, View, Text } from 'react-native';
import { useKatabatiAnalysis } from '@/hooks/useKatabatiAnalysis';
import CurrentConditions from '@/components/CurrentConditions';
import KatabatiPredictionMaker from '@/components/KatabatiPredictionMaker';
import UserPredictionHistory from '@/components/UserPredictionHistory';
import PersonalAccuracyTracker from '@/components/PersonalAccuracyTracker';
import SessionRecommendations from '@/components/SessionRecommendations';

export default function KatabatiAnalysisScreen() {
  const { 
    sharedData, 
    userPredictions, 
    userSettings,
    makePrediction,
    getAccuracyForUser,
    loading 
  } = useKatabatiAnalysis();
  
  return (
    <ScrollView style={{ flex: 1 }}>
      {/* Current Morrison conditions */}
      <CurrentConditions data={sharedData} />
      
      {/* Make new prediction */}
      <KatabatiPredictionMaker 
        onPredict={makePrediction}
        userSettings={userSettings}
      />
      
      {/* User's prediction history */}
      <UserPredictionHistory 
        predictions={userPredictions}
        windData={sharedData}
      />
      
      {/* Personal accuracy tracking */}
      <PersonalAccuracyTracker 
        accuracy={getAccuracyForUser()}
        totalPredictions={userPredictions.length}
      />
      
      {/* Session recommendations based on current conditions */}
      <SessionRecommendations 
        currentData={sharedData}
        userSettings={userSettings}
      />
    </ScrollView>
  );
}
```

### Phase 4: Algorithm Migration (Week 7-8)

#### Step 4.1: Port Python Analysis Logic
Convert core Python algorithms to TypeScript:

**File**: `utils/katabatiAnalysis.ts`
```typescript
export interface AnalysisConfig {
  windThresholdMph: number;
  morningStartHour: number;
  morningEndHour: number;
  minSessionDuration: number;
}

export class KatabatiAnalyzer {
  constructor(private config: AnalysisConfig) {}
  
  detectStrongWindEvents(data: MorrisonWindData[]): MorrisonWindData[] {
    return data.filter(record => 
      record.is_morning_hours && 
      record.wind_speed >= this.config.windThresholdMph
    );
  }
  
  analyzeWindSessions(data: MorrisonWindData[]): WindSession[] {
    // Port session analysis logic from Python
    // Group consecutive strong wind periods
    // Calculate session quality metrics
    // Generate gear recommendations
  }
  
  calculateKatabatiScore(conditions: WeatherConditions): number {
    // Port katabatic scoring algorithm
    // Include temperature differential, pressure trends, etc.
  }
}
```

#### Step 4.2: Timezone Handling
Create timezone utilities for Morrison:

**File**: `utils/morrisonTime.ts`
```typescript
export class MorrisonTimeUtils {
  private static MORRISON_TZ = 'America/Denver';
  
  static toMorrisonTime(utcDate: Date): Date {
    // Convert UTC to Morrison local time
  }
  
  static isMorningHours(date: Date): boolean {
    const morrisonTime = this.toMorrisonTime(date);
    const hour = morrisonTime.getHours();
    return hour >= 6 && hour < 8;
  }
  
  static formatMorrisonDateTime(date: Date): string {
    // Format for display in Morrison timezone
  }
}
```

### Phase 5: Data Pipeline Integration (Week 9)

#### Step 5.1: Background Data Collection
Extend existing background processing:

**File**: `services/backgroundDataService.ts`
```typescript
export class BackgroundDataService {
  // ... existing methods
  
  async collectMorrisonData(): Promise<void> {
    try {
      const ecowittService = new EcowittService();
      const morrisonData = await ecowittService.fetchMorrisonData();
      await this.storeMorrisonData(morrisonData);
      
      // Analyze for katabatic events
      const analyzer = new KatabatiAnalyzer(ANALYSIS_CONFIG);
      const sessions = analyzer.analyzeWindSessions(morrisonData);
      await this.storeMorrisonSessions(sessions);
      
    } catch (error) {
      console.error('Morrison data collection failed:', error);
    }
  }
}
```

#### Step 5.2: Push Notifications
Extend existing notification system:

**File**: `services/notificationService.ts`
```typescript
export class NotificationService {
  // ... existing methods
  
  async checkMorrisonConditions(): Promise<void> {
    const morrisonService = new MorrisonWindService();
    const currentConditions = await morrisonService.getCurrentConditions();
    
    if (this.isKatabatiEvent(currentConditions)) {
      await this.sendKatabatiAlert({
        title: '🌪️ Katabatic Wind Detected!',
        body: `Morrison showing ${currentConditions.wind_speed}mph - time to head out!`,
        data: { location: 'morrison', type: 'katabatic' }
      });
    }
  }
}
```

### Phase 6: Settings & Configuration (Week 10)

#### Step 6.1: Katabatic Settings Integration
Extend existing settings context:

**File**: `contexts/SettingsContext.tsx`
```typescript
interface AppSettings {
  // ... existing settings
  katabatiAnalysisEnabled: boolean;
  katabatiNotifications: boolean;
  
  // User-specific katabatic settings (stored separately)
  katabatiSettings: UserKatabatiSettings;
}

interface UserKatabatiSettings {
  windThreshold: number; // mph
  morningStartHour: number; // 6
  morningEndHour: number; // 8
  notificationEnabled: boolean;
  predictionReminders: boolean; // Remind user to make predictions
  accuracyGoal: number; // Target accuracy percentage
}
```

#### Step 6.2: Settings UI Components
Add katabatic-specific settings to existing settings screen:

```typescript
// In app/(tabs)/settings.tsx
<Section title="Katabatic Wind Analysis">
  <SettingToggle
    title="Enable Katabatic Tab"
    value={settings.katabatiAnalysisEnabled}
    onValueChange={(value) => updateSettings({ katabatiAnalysisEnabled: value })}
  />
  
  <SettingSlider
    title="Wind Threshold for Predictions"
    value={settings.katabatiSettings.windThreshold}
    min={10}
    max={25}
    unit="mph"
    onValueChange={(value) => updateKatabatiSettings({ windThreshold: value })}
  />
  
  <SettingToggle
    title="Daily Prediction Reminders"
    subtitle="Remind me to make katabatic predictions"
    value={settings.katabatiSettings.predictionReminders}
    onValueChange={(value) => updateKatabatiSettings({ predictionReminders: value })}
  />
  
  {/* Personal Statistics Display */}
  <PersonalStatsCard 
    totalPredictions={userStats.totalPredictions}
    accuracy={userStats.averageAccuracy}
    bestStreak={userStats.bestStreak}
  />
</Section>
```

## Technical Benefits of Mobile Integration

### **Native Mobile Advantages**
- **Performance**: Native rendering and caching
- **Offline Access**: AsyncStorage for data persistence
- **Push Notifications**: Real-time katabatic alerts
- **Background Processing**: Automatic data collection
- **Device Integration**: Haptic feedback, audio alarms

### **Code Reuse & Consistency**
- **Existing Components**: Leverage WindStationTab architecture
- **Data Patterns**: Follow established service/hook patterns  
- **UI Consistency**: Match existing design system
- **Error Handling**: Reuse existing error boundaries
- **Testing**: Extend existing test infrastructure

### **User Experience Benefits**
- **Single App**: All wind monitoring in one place
- **Consistent Navigation**: Familiar tab-based interface
- **Cross-Location Analysis**: Compare Morrison vs Soda Lake
- **Unified Settings**: Single configuration experience
- **Integrated Alarms**: Combined notification system

## Data Architecture Deep Dive

### **The User-Specific Data Challenge**
You're absolutely right - predictions will be different per user! Here's how we solve this:

**Problem**: If User A makes a prediction on Monday morning and User B makes the same prediction on Tuesday, their accuracy tracking will be completely different even for the same weather event.

**Solution**: Separate shared environmental data from user-specific prediction tracking.

### **Storage Strategy (AsyncStorage on Each Device)**
```typescript
// Environmental data structure (stored locally on each device)
interface LocalEnvironmentalCache {
  windData: {
    [date: string]: MorrisonWindData[]; // Limited to last 7 days
  };
  lastFetch: string;
  cacheExpiry: string;
}

// User-specific data structure (stored locally on each device)
interface LocalUserKatabatiData {
  userId: string; // Device-specific UUID
  predictions: {
    [predictionId: string]: UserPrediction;
  };
  settings: UserKatabatiSettings;
  accuracyHistory: UserAccuracyRecord[];
  personalStats: {
    totalPredictions: number;
    correctPredictions: number;
    averageAccuracy: number;
    bestStreak: number;
  };
}

// What's actually stored in AsyncStorage on each device:
interface DeviceAsyncStorage {
  // Environmental data (same source, locally cached)
  'morrison_environmental_cache': LocalEnvironmentalCache;
  
  // User data (unique to this device/user)
  'morrison_user_data': LocalUserKatabatiData;
}
```

### **Data Flow Architecture (All Local Storage)**

**1. Environmental Data (Same Source, Local Storage)**
- **Source**: Ecowitt API (Morrison station) 
- **Storage**: AsyncStorage on each individual device
- **Refresh**: Every 1-2 hours when app is active
- **Result**: Each device has the same wind data (because same API source) but stored locally

**2. User Predictions (Personal)**
- **Created**: When user makes a prediction in the app
- **Storage**: AsyncStorage on that specific device only
- **Unique per device**: Based on when that user made predictions and their settings
- **Never shared**: Each device has its own prediction history

**Example of what's actually stored:**

**Device A (User A):**
```
AsyncStorage:
├── morrison_wind_data: [wind measurements from API]
├── user_predictions: [User A's personal predictions]
└── user_settings: [User A's personal settings]
```

**Device B (User B):**  
```
AsyncStorage:
├── morrison_wind_data: [same wind measurements from API]
├── user_predictions: [User B's personal predictions] 
└── user_settings: [User B's personal settings]
```

**No data sharing between devices** - they just happen to fetch the same wind data from the same API endpoint.

**3. Accuracy Calculation (Personal)**
```typescript
function calculateUserAccuracy(userPredictions: UserPrediction[], windData: MorrisonWindData[]): UserAccuracy {
  return userPredictions.map(prediction => {
    // Find actual wind data for the predicted date
    const actualData = windData.filter(d => d.date === prediction.target_date);
    
    // Calculate if prediction was correct based on user's settings at time of prediction
    const wasCorrect = analyzeWhetherPredictionWasCorrect(
      prediction,
      actualData,
      prediction.user_settings_snapshot // Use settings from when prediction was made!
    );
    
    return {
      predictionId: prediction.id,
      wasCorrect,
      actualWindSpeed: actualData.maxWindSpeed,
      predictedConditions: prediction.prediction_text,
      accuracyScore: calculateScore(prediction, actualData)
    };
  });
}
```

### **Why This Solves Your Concerns:**

1. **User-Specific Predictions**: Each user builds their own prediction history based on when they use the app
2. **Fair Accuracy Tracking**: Users are only judged on predictions they actually made
3. **Settings Snapshot**: Each prediction stores the user's settings at that time, so accuracy is calculated fairly
4. **No Data Conflicts**: Shared environmental data is read-only, user data is completely separate

### **Storage Size Management (Per Device)**
- **Environmental cache**: ~50MB max (7 days of 5-minute interval data) - stored in AsyncStorage
- **User data**: ~5MB typical (hundreds of predictions + settings) - stored in AsyncStorage  
- **Auto-cleanup**: Old environmental data automatically removed to save space
- **User control**: Users can clear their prediction history if desired
- **Total per device**: ~55MB maximum in AsyncStorage

## Migration Strategy

### **Phase-by-Phase Rollout**
1. **Alpha**: Basic Katabatic Analysis tab (current conditions + prediction making)
2. **Beta**: Add user prediction history and accuracy tracking
3. **Release**: Complete feature set with notifications and advanced analysis
4. **Enhancement**: Machine learning improvements and cross-user analytics (anonymized)

### **Feature Parity Mapping**
| Python App Feature | Mobile Implementation | Priority |
|-------------------|----------------------|----------|
| Real-time monitoring | WindStationTab + hooks | P0 |
| Morning wind detection | KatabatiAnalyzer service | P0 |
| Session analysis | SessionRecommendations component | P1 |
| Data export | Share/export functionality | P1 |
| Prediction tracking | PredictionTracker component | P2 |
| Historical analysis | Advanced analytics tab | P2 |

### **Testing Strategy**
- **Unit Tests**: Algorithm accuracy (Jest)
- **Integration Tests**: Data flow end-to-end
- **UI Tests**: Component rendering and interactions
- **Performance Tests**: Large dataset handling
- **Device Testing**: iOS/Android compatibility

## Success Metrics

### **Technical Metrics**
- ✅ Feature parity with Python application
- ✅ <3 second tab load times
- ✅ Offline functionality for cached data  
- ✅ 99%+ algorithm accuracy match
- ✅ Push notification delivery <30 seconds

### **User Experience Metrics**
- ✅ Intuitive navigation between wind locations
- ✅ Consistent UI/UX with existing tabs
- ✅ Real-time data updates without manual refresh
- ✅ Actionable katabatic wind alerts
- ✅ Comprehensive session recommendations

## Timeline Summary

| Week | Phase | Key Deliverables |
|------|-------|------------------|
| 1-2  | Data Layer | Morrison service, hooks, storage |
| 3-4  | UI Components | Katabatic analysis components |
| 5-6  | Tab Integration | New tabs, navigation, screens |
| 7-8  | Algorithm Migration | Analysis logic, timezone handling |
| 9    | Data Pipeline | Background collection, notifications |
| 10   | Settings & Polish | Configuration UI, final testing |

**Total Estimated Effort**: 10 weeks for full integration with comprehensive testing

This mobile integration approach provides a superior user experience compared to GitHub Pages hosting while leveraging the existing app's mature architecture and established user base.
