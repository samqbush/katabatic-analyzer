#!/usr/bin/env python3
"""
Update terminology from katabatic to wind analysis
This script updates all references to be more accurate
"""
import os
import re

def update_file_terminology(filepath):
    """Update terminology in a single file"""
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        return False
    
    print(f"Updating {filepath}...")
    
    # Read the file
    with open(filepath, 'r') as f:
        content = f.read()
    
    # Store original content for comparison
    original_content = content
    
    # Define replacements (order matters!)
    replacements = [
        # Class names
        ('KatabticAnalyzer', 'WindAnalyzer'),
        ('katabatic_analyzer', 'wind_analyzer'),
        
        # Method names
        ('detect_katabatic_events', 'detect_strong_wind_events'),
        ('get_katabatic_events', 'get_strong_wind_events'),
        
        # Variable names and config
        ('katabatic_threshold_mph', 'wind_threshold_mph'),
        ('is_katabatic_event', 'is_strong_wind_event'),
        ('katabatic_events', 'strong_wind_events'),
        ('katabatic_mask', 'strong_wind_mask'),
        ('total_katabatic_events', 'total_strong_wind_events'),
        
        # Comments and strings - be more careful with these
        ('katabatic wind events', 'strong wind events'),
        ('Katabatic wind events', 'Strong wind events'),
        ('katabatic events', 'strong wind events'),
        ('Katabatic events', 'Strong wind events'),
        ('Detected katabatic events', 'Detected strong wind events'),
        ('detect katabatic events', 'detect strong wind events'),
        ('Detect katabatic', 'Detect strong wind'),
        ('katabatic wind detection', 'strong wind detection'),
        ('Katabatic wind detection', 'Strong wind detection'),
        ('katabatic event', 'strong wind event'),
        ('Katabatic event', 'Strong wind event'),
        ('Flag katabatic events', 'Flag strong wind events'),
        ('Categorize katabatic event', 'Categorize wind event'),
        
        # Index names
        ('idx_katabatic_events', 'idx_strong_wind_events'),
    ]
    
    # Apply replacements
    for old, new in replacements:
        content = content.replace(old, new)
    
    # Check if any changes were made
    if content != original_content:
        # Write the updated content back
        with open(filepath, 'w') as f:
            f.write(content)
        print(f"  ✅ Updated {filepath}")
        return True
    else:
        print(f"  ℹ️  No changes needed in {filepath}")
        return False

def main():
    """Update terminology in all relevant files"""
    print("🔄 Updating terminology from 'katabatic events' to 'strong wind events'")
    print("=" * 70)
    
    # List of files to update
    files_to_update = [
        'analyzer.py',
        'app.py',
        'database.py',
        'config.py',
        'analyze_katabatic.py',
        'export_summary.py',
        'test_charts.py',
        'docs/user_guide.md',
        'docs/katabatic-wind-analyzer-spec.md',
        'README.md'
    ]
    
    updated_count = 0
    
    for filepath in files_to_update:
        if update_file_terminology(filepath):
            updated_count += 1
    
    print()
    print(f"✅ Updated {updated_count} files")
    print()
    print("📝 Key terminology changes:")
    print("  • 'katabatic events' → 'strong wind events'")
    print("  • 'KatabticAnalyzer' → 'WindAnalyzer'")
    print("  • 'katabatic_threshold_mph' → 'wind_threshold_mph'")
    print("  • 'is_katabatic_event' → 'is_strong_wind_event'")
    print()
    print("💡 We now correctly describe the system as:")
    print("  • Wind speed analysis (not katabatic detection)")
    print("  • Strong wind events during morning hours")
    print("  • Data collection for future katabatic correlation")

if __name__ == "__main__":
    main()
