#!/usr/bin/env python3
"""
Quick Debug Export - Simple command line tool
Usage: python quick_export.py
"""
import sys
from pathlib import Path

def main():
    print("🔧 Morrison Wind Analyzer - Quick Debug Export")
    print("=" * 50)
    
    try:
        from export_debug_data import export_debug_data
        
        # Use defaults for quick export
        print("📊 Exporting last 14 days of data for debugging...")
        print("📁 Output will go to: ./debug_exports (git-ignored)")
        output_path, export_prefix = export_debug_data()
        
        print(f"\n✅ Export complete! Files saved to: {output_path}")
        print(f"📁 Export prefix: {export_prefix}")
        print("\n📎 Share these files for debugging support:")
        
        # List the created files
        for file_path in Path(output_path).glob(f"{export_prefix}*"):
            print(f"   • {file_path.name}")
        
        print(f"\n💡 Advanced options:")
        print(f"   python export_debug_data.py --days 30 --clean --zip")
        print(f"   python export_debug_data.py --help")
        print(f"\n🧹 To clean up: rm -rf debug_exports")
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Make sure you're running from the project directory with all dependencies installed.")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Export failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
