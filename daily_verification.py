#!/usr/bin/env python3
"""
Daily verification script for katabatic wind predictions
Automatically verifies predictions against actual wind data and updates accuracy metrics
"""
import sys
import os
from datetime import datetime
import logging

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from prediction_tracker import PredictionTracker
from config import DATABASE_CONFIG

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('./data/logs/prediction_verification.log', 'a'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def run_daily_verification():
    """Run daily prediction verification process"""
    logger.info("Starting daily prediction verification")
    
    try:
        # Initialize tracker
        tracker = PredictionTracker()
        
        # Run automatic verification for predictions from the last 3 days
        # (to account for timezone differences and late data collection)
        results = tracker.auto_verify_ready_predictions()
        
        # Log results
        total_verified = results['total_verified']
        avg_accuracy = results['average_accuracy']
        successful = results['successful_verifications']
        
        logger.info(f"Verification completed:")
        logger.info(f"  - Total verified: {total_verified}")
        logger.info(f"  - Successful (>50% accuracy): {successful}")
        logger.info(f"  - Average accuracy: {avg_accuracy:.3f}")
        
        if total_verified > 0:
            # Get updated accuracy stats
            stats = tracker.get_accuracy_summary(days=30)
            logger.info(f"30-day accuracy statistics:")
            logger.info(f"  - Total predictions: {stats['total_predictions']}")
            logger.info(f"  - Overall accuracy: {stats['overall_accuracy']:.3f}")
            
            # Log performance by confidence level
            for confidence, conf_stats in stats['by_confidence'].items():
                logger.info(f"  - {confidence}: {conf_stats['accuracy_score']:.3f} ({conf_stats['total_predictions']} predictions)")
        
        # Check for predictions that still need verification
        pending = tracker.db.get_predictions_needing_verification(days_old=1)
        if not pending.empty:
            logger.info(f"Note: {len(pending)} predictions still pending verification (may need more recent wind data)")
        
        logger.info("Daily verification completed successfully")
        return True
        
    except Exception as e:
        logger.error(f"Daily verification failed: {e}")
        return False

def check_system_health():
    """Check system health for prediction tracking"""
    logger.info("Checking prediction tracking system health")
    
    try:
        tracker = PredictionTracker()
        
        # Check database connectivity
        recent_predictions = tracker.get_recent_predictions(limit=1)
        logger.info(f"✅ Database connectivity: OK")
        
        # Check recent prediction activity
        if not recent_predictions.empty:
            latest_prediction = recent_predictions.iloc[0]
            prediction_date = latest_prediction['prediction_timestamp'][:10]
            today = datetime.now().strftime('%Y-%m-%d')
            
            if prediction_date == today:
                logger.info(f"✅ Recent prediction activity: Prediction made today")
            else:
                logger.info(f"ℹ️  Recent prediction activity: Last prediction on {prediction_date}")
        else:
            logger.info(f"ℹ️  Recent prediction activity: No predictions found")
        
        # Check accuracy stats
        stats = tracker.get_accuracy_summary(days=7)
        if stats['total_predictions'] > 0:
            logger.info(f"✅ Accuracy tracking: {stats['total_predictions']} predictions, {stats['overall_accuracy']:.3f} avg accuracy")
        else:
            logger.info(f"ℹ️  Accuracy tracking: No verified predictions yet")
        
        logger.info("System health check completed")
        return True
        
    except Exception as e:
        logger.error(f"System health check failed: {e}")
        return False

if __name__ == "__main__":
    print("🔮 Katabatic Wind Prediction Verification")
    print("=" * 50)
    
    # Ensure log directory exists
    os.makedirs('./data/logs', exist_ok=True)
    
    # Run system health check
    print("\n🔍 Running system health check...")
    health_ok = check_system_health()
    
    if not health_ok:
        print("❌ System health check failed. Check logs for details.")
        sys.exit(1)
    
    # Run daily verification
    print("\n🔄 Running daily verification...")
    verification_ok = run_daily_verification()
    
    if verification_ok:
        print("✅ Daily verification completed successfully!")
        print("\n📝 Next steps:")
        print("   - Check the dashboard for updated prediction accuracy")
        print("   - Review prediction_verification.log for detailed results")
        print("   - Consider scheduling this script to run daily via cron")
        sys.exit(0)
    else:
        print("❌ Daily verification failed. Check logs for details.")
        sys.exit(1)
