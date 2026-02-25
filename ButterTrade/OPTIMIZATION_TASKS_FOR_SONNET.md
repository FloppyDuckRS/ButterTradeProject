# 🧈 ButterTrade Pro - Optimization Task List for Sonnet

## Overview
This document contains a detailed list of optimization tasks that can be executed by Sonnet 4.6 to clean up, optimize, and improve the ButterTrade Pro codebase after the v8.0 AI integration.

**Current State:**
- app.py: ~2,885 lines
- ai_engine.py: ~401 lines  
- analysis_engine.py: ~795 lines
- data_engine.py: ~586 lines
- Total: ~4,667 lines

---

## Priority 1: Code Deduplication

### 1.1 HTML Component Extraction
**Location:** app.py throughout
**Issue:** Repeated HTML patterns for cards, badges, data rows
**Task:** Extract into reusable functions

```python
# Create these helper functions:
def render_card(content, border_color=None, style=""):
    """Render a standard card component"""
    
def render_badge(text, badge_type="neutral"):
    """Render a badge (bullish/bearish/neutral/info)"""
    
def render_data_row(label, value, tooltip=None):
    """Render a label-value data row"""
    
def render_metric_card(value, label, color=None):
    """Render a metric display card"""
```

### 1.2 Chart Configuration
**Location:** Multiple Plotly chart functions
**Issue:** Repeated chart layout configuration
**Task:** Create base chart config function

```python
def get_base_chart_layout(height=250, title=None):
    """Return base Plotly layout with theme colors"""
    return dict(
        height=height,
        margin=dict(l=40, r=40, t=30, b=40),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color=T['text'], family='Inter Tight'),
        # ... etc
    )
```

---

## Priority 2: Performance Optimization

### 2.1 API Call Reduction
**Location:** data_engine.py, app.py
**Issue:** Multiple API calls for same ticker
**Task:** Implement smarter caching

```python
# Add TTL-based caching with different durations:
@st.cache_data(ttl=300)   # 5 min for quotes
@st.cache_data(ttl=3600)  # 1 hour for fundamentals
@st.cache_data(ttl=86400) # 24 hours for company info
```

### 2.2 Lazy Loading
**Location:** Stock page tabs
**Issue:** All tabs compute on page load
**Task:** Only compute active tab data

```python
# Wrap expensive computations in tab:
with tabs[X]:
    if st.session_state.get('active_tab') == X:
        # Do expensive computation
```

### 2.3 Reduce Redundant Calculations
**Location:** Stock page header + tabs
**Issue:** Same calculations done multiple times (e.g., 52-week score adjustment)
**Task:** Calculate once, store in variable, reuse

---

## Priority 3: Code Organization

### 3.1 Split app.py into Modules
**Current:** 2,885 lines in one file
**Target Structure:**
```
buttertrade/
├── app.py              # Main app, routing, session state (~500 lines)
├── ui_components.py    # Reusable UI components (~300 lines)
├── stock_page.py       # Stock page with all tabs (~800 lines)
├── pages/
│   ├── home.py
│   ├── congress.py
│   ├── signals.py
│   └── portfolio.py
├── data_engine.py      # (existing)
├── analysis_engine.py  # (existing)
└── ai_engine.py        # (existing)
```

### 3.2 Constants Extraction
**Location:** app.py
**Issue:** Magic numbers and repeated strings
**Task:** Create constants.py

```python
# constants.py
CACHE_TTL_QUOTE = 300
CACHE_TTL_OVERVIEW = 3600
DEFAULT_WATCHLIST = ['AAPL', 'TSLA', 'NVDA', 'GOOGL', 'META', 'MSFT', 'AMD']
TAB_NAMES = ["🤖 AI Analysis", "📊 Overview", ...]
```

---

## Priority 4: Error Handling

### 4.1 Add Try-Except Blocks
**Location:** All API calls, data processing
**Issue:** Crashes on API failures
**Task:** Wrap in try-except with user-friendly errors

```python
try:
    data = get_stock_data(ticker)
except Exception as e:
    st.error(f"Could not load data for {ticker}. Please try again.")
    st.stop()
```

### 4.2 Input Validation
**Location:** Ticker input, user inputs
**Issue:** No validation on user inputs
**Task:** Add validation functions

```python
def validate_ticker(ticker):
    """Validate ticker format"""
    if not ticker or len(ticker) > 5:
        return False
    return ticker.isalpha()
```

---

## Priority 5: UI Polish (v7.3 items)

### 5.1 Loading States
**Location:** All data-fetching operations
**Task:** Add skeleton loaders or spinners

```python
with st.spinner("Loading..."):
    data = expensive_operation()
    
# Or skeleton placeholder:
placeholder = st.empty()
placeholder.markdown("<div class='skeleton'>Loading...</div>")
data = load_data()
placeholder.empty()
```

### 5.2 Empty States
**Location:** Lists, charts with no data
**Task:** Add friendly empty state messages

```python
if not data:
    st.markdown("""
    <div style='text-align:center;padding:40px;'>
        <div style='font-size:2rem;'>📭</div>
        <div>No data available</div>
    </div>
    """, unsafe_allow_html=True)
```

### 5.3 Mobile Responsiveness
**Location:** CSS grid layouts
**Task:** Add responsive breakpoints or use st.columns more carefully

---

## Priority 6: Cleanup

### 6.1 Remove Unused Code
**Functions to check:**
- `create_price_target_card()` - Was inlined, may be unused now
- Check for any other dead code

### 6.2 Consistent Naming
**Issue:** Mix of snake_case and camelCase in some places
**Task:** Standardize to snake_case for Python

### 6.3 Add Type Hints
**Location:** All functions
**Task:** Add type hints for better IDE support

```python
def calculate_52week_position(data: pd.DataFrame, current_price: float) -> dict:
```

### 6.4 Add Docstrings
**Location:** Functions missing docstrings
**Task:** Add comprehensive docstrings

---

## Quick Wins (Do First)

1. **Remove duplicate tab index comment** - There may be leftover comments
2. **Standardize quote marks** - Mix of ' and " in f-strings
3. **Remove print() statements** - Replace with proper logging
4. **Add constants for repeated values** - Colors, timeframes, etc.

---

## Testing Checklist After Optimization

- [ ] App starts without errors
- [ ] All 7 tabs load correctly
- [ ] AI analysis works
- [ ] Chat works
- [ ] Quick insights work
- [ ] Watchlist works
- [ ] Portfolio page works
- [ ] Congress page works
- [ ] Signal history works
- [ ] Theme toggle works
- [ ] Search works

---

## Estimated Time for Sonnet

| Task Category | Estimated Time |
|---------------|----------------|
| Code Deduplication | 30-45 min |
| Performance | 20-30 min |
| Code Organization | 45-60 min |
| Error Handling | 20-30 min |
| UI Polish | 30-45 min |
| Cleanup | 15-20 min |
| **Total** | **~3-4 hours** |

---

## How to Use This Document

1. Start a new chat with Sonnet 4.6
2. Upload the current code files (app.py, ai_engine.py, etc.)
3. Share this document
4. Ask Sonnet to work through the tasks in priority order
5. Test after each major change

Good luck! 🧈
