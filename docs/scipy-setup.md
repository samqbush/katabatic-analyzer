# Enhanced Statistical Analysis Setup

## Install Scipy for Advanced Correlations

The Raw Data & Causation page provides both **Pearson** and **Spearman** correlation analysis. While Pearson correlation works out of the box, Spearman correlation requires the `scipy` library.

### Quick Install

```bash
# Install scipy for full statistical functionality
pip install scipy>=1.11.0
```

### What You Get

**Without scipy:**
- ✅ Pearson correlation (linear relationships)
- ✅ All wind analysis features
- ✅ Temperature differential analysis
- ❌ Spearman correlation (rank-based relationships)

**With scipy:**
- ✅ Pearson correlation (linear relationships) 
- ✅ Spearman correlation (rank-based relationships)
- ✅ All wind analysis features  
- ✅ Temperature differential analysis
- ✅ More robust statistical analysis

### Why Both Matter

- **Pearson**: Measures linear relationships (good for temperature → wind patterns)
- **Spearman**: Measures monotonic relationships (better for ranked data and non-linear patterns)

For wind analysis, both correlations help understand different aspects of how temperature inversions relate to wind strength.

## Alternative: Use Without Scipy

The application gracefully falls back when scipy is unavailable:
- Pearson correlation still provides meaningful insights
- All other functionality remains fully operational
- Clear indicators show when features require scipy

No functionality is broken - scipy just unlocks additional statistical depth.