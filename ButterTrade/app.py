"""
🧈 ButterTrade Pro v8.0 - AI Integration (MAJOR RELEASE)
New in v8.0:
- Claude AI integration for intelligent stock analysis
- AI-powered reasoning engine with explanations
- Chat with AI about any stock
- Quick insights (summary, risks, entry points)
- Context-aware analysis using all available data
Plus all v7.x features (predictions, seasonality, 52-week context, etc.)
"""
import os
import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import requests

st.set_page_config(page_title="ButterTrade Pro", page_icon="🧈", layout="wide", initial_sidebar_state="expanded")

# ==================== CONFIG ====================
ALPHA_VANTAGE_KEY = os.environ.get("ALPHA_VANTAGE_API_KEY", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# ==================== LOAD ENGINES ====================
@st.cache_resource
def load_engines():
    from data_engine import DataEngine
    from analysis_engine import SignalGenerator, MyButterAI
    de = DataEngine()
    sg = SignalGenerator()
    ai = MyButterAI(de, sg)
    return de, sg, ai

@st.cache_resource
def load_ai_engine():
    """Load the Claude AI engine"""
    try:
        from ai_engine import get_ai_engine
        return get_ai_engine(ANTHROPIC_API_KEY)
    except Exception as e:
        pass  # silenced
        return None

data_engine, signal_gen, mybutter = load_engines()
ai_engine = load_ai_engine()


# ==================== DATABASE + SESSION STATE (v9.3) ====================
import database as db

_DEFAULT_WATCHLIST = ['AAPL', 'TSLA', 'NVDA', 'GOOGL', 'META', 'MSFT', 'AMD']
_DEFAULT_PORTFOLIO = [{'ticker': 'AAPL', 'shares': 100, 'avg_cost': 175},
                      {'ticker': 'NVDA', 'shares': 25,  'avg_cost': 800}]

# ── User bootstrap ─────────────────────────────────────────────────────────────
def _ensure_user_defaults(uid: str):
    """Seed default data for a brand-new user."""
    if not db.get_portfolio(uid):
        for p in _DEFAULT_PORTFOLIO:
            db.add_position(uid, p['ticker'], p['shares'], p['avg_cost'])
    if not db.get_watchlist(uid):
        db.set_watchlist(uid, _DEFAULT_WATCHLIST)

def _load_user_into_session(uid: str):
    """Pull all persisted data for uid into session_state."""
    st.session_state.user_id  = uid
    st.session_state.portfolio         = db.get_portfolio(uid)
    st.session_state.watchlist         = db.get_watchlist(uid)
    st.session_state.picks_performance = db.get_picks_performance(uid)
    st.session_state.signal_history    = db.get_signal_history(uid)
    prefs = db.get_prefs(uid)
    st.session_state.theme             = prefs.get('theme', 'dark')
    st.session_state.advisor_budget    = prefs.get('advisor_budget', 1000.0)
    st.session_state.advisor_style     = prefs.get('advisor_style', 'swing')
    db.touch_user(uid)

# ── Resolve active user ────────────────────────────────────────────────────────
if 'user_id' not in st.session_state:
    # Check if any users exist yet
    all_users = db.list_users()
    if all_users:
        # Auto-login to the most-recently-seen user (single-user fast path)
        uid = all_users[0]['id']
        _load_user_into_session(uid)
    else:
        # First-ever launch — create the default user
        u = db.create_user('default', 'My Account')
        _ensure_user_defaults(u['id'])
        _load_user_into_session(u['id'])
else:
    # Session already has a user — just reload latest data from DB
    _uid_tmp = st.session_state.user_id
    st.session_state.portfolio         = db.get_portfolio(_uid_tmp)
    st.session_state.watchlist         = db.get_watchlist(_uid_tmp)
    st.session_state.picks_performance = db.get_picks_performance(_uid_tmp)
    st.session_state.signal_history    = db.get_signal_history(_uid_tmp)

# Convenience shorthand used throughout the app
_uid = st.session_state.user_id

# ── Ephemeral (UI-only) state ─────────────────────────────────────────────────
if 'page'               not in st.session_state: st.session_state.page               = 'home'
if 'ticker'             not in st.session_state: st.session_state.ticker             = 'AAPL'
if 'selected_member'    not in st.session_state: st.session_state.selected_member    = None
if 'ai_analysis'        not in st.session_state: st.session_state.ai_analysis        = None
if 'ai_chat_history'    not in st.session_state: st.session_state.ai_chat_history    = []
if 'ai_last_ticker'     not in st.session_state: st.session_state.ai_last_ticker     = None
if 'portfolio_sub_page' not in st.session_state: st.session_state.portfolio_sub_page = 'overview'
if 'advisor_result'     not in st.session_state: st.session_state.advisor_result     = None
if 'show_landing'       not in st.session_state: st.session_state.show_landing       = True
if 'show_profile_mgr'   not in st.session_state: st.session_state.show_profile_mgr   = False
if 'bt_results'         not in st.session_state: st.session_state.bt_results         = None
if 'profile_pin_input'  not in st.session_state: st.session_state.profile_pin_input  = {}
if 'theme'              not in st.session_state: st.session_state.theme              = 'dark'
if 'advisor_budget'     not in st.session_state: st.session_state.advisor_budget     = 1000.0
if 'advisor_style'      not in st.session_state: st.session_state.advisor_style      = 'swing'


# ==================== CONGRESS DATA ====================
CONGRESS_MEMBERS = {
    'Nancy Pelosi': {
        'party': 'D', 'state': 'CA', 'chamber': 'House', 'photo': '👩‍💼', 'years_in_office': 37,
        'trades': [
            {'ticker': 'NVDA', 'type': 'Purchase', 'date': '2024-11-18', 'amount': '$1M-$5M', 'price_at_trade': 145, 'current_gain': 28.5},
            {'ticker': 'GOOGL', 'type': 'Purchase', 'date': '2024-10-22', 'amount': '$500K-$1M', 'price_at_trade': 165, 'current_gain': 12.3},
            {'ticker': 'AAPL', 'type': 'Purchase', 'date': '2024-09-15', 'amount': '$250K-$500K', 'price_at_trade': 220, 'current_gain': 8.2},
            {'ticker': 'MSFT', 'type': 'Sale', 'date': '2024-08-10', 'amount': '$1M-$5M', 'price_at_trade': 410, 'current_gain': -5.1},
            {'ticker': 'TSLA', 'type': 'Purchase', 'date': '2024-07-20', 'amount': '$500K-$1M', 'price_at_trade': 185, 'current_gain': 62.4},
        ],
        'stats': {'total_trades': 52, 'win_rate': 73.2, 'avg_return': 26.8, 'best_trade': 'NVDA +312%', 'sectors': ['Tech', 'Consumer']}
    },
    'Dan Crenshaw': {
        'party': 'R', 'state': 'TX', 'chamber': 'House', 'photo': '👨‍💼', 'years_in_office': 6,
        'trades': [
            {'ticker': 'XOM', 'type': 'Purchase', 'date': '2024-11-05', 'amount': '$100K-$250K', 'price_at_trade': 108, 'current_gain': 4.2},
            {'ticker': 'CVX', 'type': 'Purchase', 'date': '2024-10-12', 'amount': '$50K-$100K', 'price_at_trade': 145, 'current_gain': 6.8},
            {'ticker': 'LMT', 'type': 'Purchase', 'date': '2024-09-28', 'amount': '$100K-$250K', 'price_at_trade': 520, 'current_gain': 9.1},
        ],
        'stats': {'total_trades': 28, 'win_rate': 64.3, 'avg_return': 12.4, 'best_trade': 'XOM +45%', 'sectors': ['Energy', 'Defense']}
    },
    'Tommy Tuberville': {
        'party': 'R', 'state': 'AL', 'chamber': 'Senate', 'photo': '👴', 'years_in_office': 4,
        'trades': [
            {'ticker': 'META', 'type': 'Purchase', 'date': '2024-11-20', 'amount': '$50K-$100K', 'price_at_trade': 555, 'current_gain': 5.2},
            {'ticker': 'AMZN', 'type': 'Purchase', 'date': '2024-10-30', 'amount': '$100K-$250K', 'price_at_trade': 185, 'current_gain': 12.8},
            {'ticker': 'COIN', 'type': 'Sale', 'date': '2024-10-15', 'amount': '$50K-$100K', 'price_at_trade': 205, 'current_gain': 22.4},
        ],
        'stats': {'total_trades': 132, 'win_rate': 58.7, 'avg_return': 8.9, 'best_trade': 'COIN +89%', 'sectors': ['Tech', 'Finance']}
    },
    'Josh Gottheimer': {
        'party': 'D', 'state': 'NJ', 'chamber': 'House', 'photo': '👨‍💼', 'years_in_office': 8,
        'trades': [
            {'ticker': 'JPM', 'type': 'Purchase', 'date': '2024-11-12', 'amount': '$100K-$250K', 'price_at_trade': 225, 'current_gain': 7.5},
            {'ticker': 'BAC', 'type': 'Purchase', 'date': '2024-10-08', 'amount': '$50K-$100K', 'price_at_trade': 39, 'current_gain': 11.2},
        ],
        'stats': {'total_trades': 45, 'win_rate': 66.7, 'avg_return': 14.2, 'best_trade': 'JPM +52%', 'sectors': ['Finance', 'Tech']}
    },
    'Michael McCaul': {
        'party': 'R', 'state': 'TX', 'chamber': 'House', 'photo': '👨‍💼', 'years_in_office': 20,
        'trades': [
            {'ticker': 'RTX', 'type': 'Purchase', 'date': '2024-11-08', 'amount': '$250K-$500K', 'price_at_trade': 118, 'current_gain': 8.4},
            {'ticker': 'NOC', 'type': 'Purchase', 'date': '2024-09-22', 'amount': '$100K-$250K', 'price_at_trade': 510, 'current_gain': 6.2},
        ],
        'stats': {'total_trades': 78, 'win_rate': 61.5, 'avg_return': 11.8, 'best_trade': 'RTX +67%', 'sectors': ['Defense', 'Aerospace']}
    }
}

# ==================== INSTITUTIONAL DARK THEME ====================
# ==================== INSTITUTIONAL THEME ====================
THEMES = {
    'dark': {
        # Deep navy-to-black — richer than terminal black
        'bg':     '#080C14',       # Deep space navy
        'card':   '#0D1420',       # Glass card base
        'card2':  '#131C2E',       # Nested / hover surface

        # Electric blue accent with teal secondary
        'accent':  '#3D8EF0',      # Vivid electric blue
        'accent2': '#1A6AD4',      # Pressed state
        'teal':    '#00D4AA',      # Secondary accent (for positive highlights)

        # Trading semantics — elevated
        'green':  '#00C896',       # Clean teal-green
        'red':    '#FF4D6A',       # Vivid coral-red
        'blue':   '#3D8EF0',
        'purple': '#3D8EF0',
        'amber':  '#FFB547',       # Warm amber

        # Text — softer hierarchy
        'text':   '#EDF2F8',       # Soft white
        'text2':  '#6B7E94',       # Secondary
        'muted':  '#2D3D52',       # Tertiary

        # Borders — glass-like
        'border': 'rgba(255, 255, 255, 0.07)',
    },
    'light': {
        # Dim mode — warm slate dark
        'bg':     '#111827',
        'card':   '#1A2537',
        'card2':  '#1F2D42',
        'accent':  '#5AA3F5',
        'accent2': '#3D8EF0',
        'teal':    '#00D4AA',
        'green':   '#00D4AA',
        'red':     '#FF6B82',
        'blue':    '#5AA3F5',
        'purple':  '#5AA3F5',
        'amber':   '#FFCA6A',
        'text':    '#D8E4F0',
        'text2':   '#5F7A94',
        'muted':   '#2D3D52',
        'border':  'rgba(255, 255, 255, 0.08)',
    }
}
T = THEMES[st.session_state.theme]

# ==================== CSS - ENTERPRISE TERMINAL ====================
@st.cache_data(ttl=86400, show_spinner=False)  
def _build_css(theme_key, bg, card, card2, accent, green, red, text, text2, muted, border, amber, accent2):
    """Build CSS string - all color values passed as args for correct cache invalidation"""
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap');
@import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display&display=swap');

/* ── Reset ─────────────────────────────────────────────────────────────── */
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
#MainMenu, footer, .stDeployButton, header {{ visibility: hidden; }}

/* ── Base ──────────────────────────────────────────────────────────────── */
html, body, .stApp, .main {{
    background: {T['bg']} !important;
    font-family: 'DM Sans', -apple-system, sans-serif;
    color: {T['text']};
    -webkit-font-smoothing: antialiased;
}}

/* Gradient mesh background */
.stApp {{
    background:
        radial-gradient(ellipse 80% 50% at 20% -10%, {T['accent']}18 0%, transparent 60%),
        radial-gradient(ellipse 60% 40% at 85% 10%,  {T['green']}12  0%, transparent 55%),
        {T['bg']} !important;
}}

/* Scrollbar */
::-webkit-scrollbar {{ width: 3px; height: 3px; }}
::-webkit-scrollbar-track {{ background: transparent; }}
::-webkit-scrollbar-thumb {{ background: {T['muted']}; border-radius: 99px; }}
::-webkit-scrollbar-thumb:hover {{ background: {T['text2']}; }}

/* ── Sidebar ────────────────────────────────────────────────────────────── */
[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, {T['card']} 0%, {T['bg']} 100%) !important;
    border-right: 1px solid {T['border']} !important;
    backdrop-filter: blur(12px);
}}
[data-testid="stSidebar"] > div:first-child {{ padding: 0 !important; }}
[data-testid="collapsedControl"] {{
    background: {T['card']} !important;
    border: 1px solid {T['border']} !important;
    border-left: none !important;
    border-radius: 0 8px 8px 0 !important;
    width: 28px !important;
    top: 80px !important;
    opacity: 1 !important;
    visibility: visible !important;
    display: flex !important;
    z-index: 99999 !important;
}}
[data-testid="collapsedControl"] svg {{ fill: {T['accent']} !important; width: 16px !important; height: 16px !important; }}
[data-testid="collapsedControl"]:hover {{ background: {T['accent']} !important; border-color: {T['accent']} !important; }}
[data-testid="collapsedControl"]:hover svg {{ fill: #fff !important; }}

/* ── Glass Cards ────────────────────────────────────────────────────────── */
.card {{
    background: linear-gradient(135deg, {T['card']}F0 0%, {T['card2']}E0 100%);
    border: 1px solid {T['border']};
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 12px;
    position: relative;
    overflow: hidden;
    transition: transform 0.2s cubic-bezier(0.34,1.56,0.64,1),
                box-shadow 0.2s ease, border-color 0.2s ease;
    backdrop-filter: blur(8px);
}}
.card::before {{
    content: '';
    position: absolute;
    inset: 0;
    border-radius: 12px;
    padding: 1px;
    background: linear-gradient(135deg, {T['accent']}33 0%, transparent 60%);
    -webkit-mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
    -webkit-mask-composite: xor;
    mask-composite: exclude;
    pointer-events: none;
}}
.card:hover {{
    transform: translateY(-3px);
    box-shadow: 0 12px 40px rgba(0,0,0,0.4), 0 0 0 1px {T['accent']}33;
    border-color: {T['accent']}44;
}}

/* ── Metric Cards ───────────────────────────────────────────────────────── */
.metric-card {{
    background: linear-gradient(135deg, {T['card']}F0, {T['card2']}E0);
    border: 1px solid {T['border']};
    border-radius: 12px;
    padding: 16px;
    text-align: center;
    position: relative;
    overflow: hidden;
    transition: transform 0.2s cubic-bezier(0.34,1.56,0.64,1), box-shadow 0.2s ease;
    backdrop-filter: blur(8px);
}}
.metric-card::after {{
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
    background: linear-gradient(90deg, transparent, {T['accent']}88, transparent);
    border-radius: 12px 12px 0 0;
}}
.metric-card:hover {{
    transform: translateY(-3px);
    box-shadow: 0 8px 30px rgba(0,0,0,0.35), 0 0 0 1px {T['accent']}33;
}}
.metric-value {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 1.4rem;
    font-weight: 600;
    letter-spacing: -0.02em;
}}
.metric-label {{
    font-size: 0.62rem;
    color: {T['muted']};
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-top: 6px;
    font-weight: 600;
}}

/* ── Dash Cards ─────────────────────────────────────────────────────────── */
.dash-card {{
    background: linear-gradient(160deg, {T['card']}F8 0%, {T['card2']}EE 100%);
    border: 1px solid {T['border']};
    border-radius: 14px;
    padding: 0;
    overflow: hidden;
    position: relative;
    transition: transform 0.2s cubic-bezier(0.34,1.56,0.64,1), box-shadow 0.25s ease;
    backdrop-filter: blur(10px);
}}
.dash-card::before {{
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3px;
    background: linear-gradient(90deg, {T['accent']}, {T['green']}88);
    border-radius: 14px 14px 0 0;
    z-index: 1;
}}
.dash-card:hover {{
    transform: translateY(-4px);
    box-shadow: 0 16px 48px rgba(0,0,0,0.45), 0 0 0 1px {T['accent']}44;
}}
.dash-card-header {{
    font-size: 0.6rem;
    font-weight: 700;
    color: {T['accent']};
    text-transform: uppercase;
    letter-spacing: 0.15em;
    padding: 12px 16px 10px;
    border-bottom: 1px solid {T['border']};
    background: linear-gradient(90deg, {T['accent']}0D, transparent);
}}
.dash-item {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 11px 16px;
    border-bottom: 1px solid {T['border']};
    border-left: 2px solid transparent;
    cursor: pointer;
    transition: all 0.15s ease;
}}
.dash-item:last-child {{ border-bottom: none; }}
.dash-item:hover {{
    background: {T['accent']}0D;
    border-left-color: {T['accent']};
    padding-left: 14px;
}}
.dash-item-ticker {{ font-weight: 700; font-size: 0.88rem; font-family: 'IBM Plex Mono', monospace; letter-spacing: -0.01em; }}
.dash-item-sub {{ font-size: 0.68rem; color: {T['muted']}; margin-top: 2px; }}
.dash-item-value {{ font-family: 'IBM Plex Mono', monospace; font-weight: 600; font-size: 0.9rem; }}
.dash-item-change {{ font-family: 'IBM Plex Mono', monospace; font-size: 0.75rem; }}
.dash-item-left {{ display: flex; flex-direction: column; }}
.dash-item-right {{ text-align: right; }}

/* ── Badges ─────────────────────────────────────────────────────────────── */
.badge {{
    display: inline-flex; align-items: center;
    padding: 2px 10px;
    border-radius: 99px;
    font-size: 0.68rem; font-weight: 600;
    letter-spacing: 0.06em; text-transform: uppercase;
}}
.badge-bullish {{ background: {T['green']}1A; color: {T['green']}; border: 1px solid {T['green']}33; }}
.badge-bearish {{ background: {T['red']}1A;   color: {T['red']};   border: 1px solid {T['red']}33; }}
.badge-neutral  {{ background: {T['muted']}22; color: {T['text2']}; border: 1px solid {T['border']}; }}
.badge-info     {{ background: {T['accent']}1A; color: {T['accent']}; border: 1px solid {T['accent']}33; }}

/* ── Signal Cards ───────────────────────────────────────────────────────── */
.signal-card {{
    background: linear-gradient(135deg, {T['card']}F0, {T['card2']}E0);
    border: 1px solid {T['border']};
    border-left: 3px solid {T['accent']};
    border-radius: 0 10px 10px 0;
    padding: 14px 16px;
    margin-bottom: 8px;
    backdrop-filter: blur(8px);
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}}
.signal-card:hover {{ transform: translateX(3px); box-shadow: 0 4px 20px rgba(0,0,0,0.3); }}
.signal-card.bullish {{ border-left-color: {T['green']}; }}
.signal-card.bearish {{ border-left-color: {T['red']}; }}

/* ── Analysis blocks ────────────────────────────────────────────────────── */
.analysis-block {{
    background: linear-gradient(135deg, {T['card']}F0, {T['card2']}E0);
    border: 1px solid {T['border']};
    border-left: 3px solid {T['accent']};
    border-radius: 0 10px 10px 0;
    padding: 16px 18px;
    margin-bottom: 10px;
    backdrop-filter: blur(8px);
}}

/* ── Verdict box ────────────────────────────────────────────────────────── */
.verdict-box {{
    background: linear-gradient(135deg, {T['card']}F0, {T['card2']}E0);
    border: 1px solid {T['border']};
    border-radius: 12px;
    padding: 16px 20px;
    backdrop-filter: blur(8px);
    position: relative;
    overflow: hidden;
}}

/* ── Data rows ──────────────────────────────────────────────────────────── */
.data-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 0;
    border-bottom: 1px solid {T['border']};
    transition: background 0.1s;
}}
.data-row:last-child {{ border-bottom: none; }}
.data-row:hover {{ background: {T['accent']}08; border-radius: 4px; padding: 8px 6px; }}
.data-label {{ color: {T['text2']}; font-size: 0.8rem; }}
.data-value {{ font-family: 'IBM Plex Mono', monospace; font-size: 0.83rem; font-weight: 500; }}

/* ── Stock page ─────────────────────────────────────────────────────────── */
.stock-title {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 2rem;
    font-weight: 700;
    color: {T['text']};
    letter-spacing: -0.03em;
}}
.stock-price {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 1.6rem;
    font-weight: 600;
    color: {T['text']};
    letter-spacing: -0.02em;
}}
.stock-change {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.95rem;
    font-weight: 500;
}}
.stock-name {{
    font-size: 0.85rem;
    color: {T['text2']};
    margin-top: 4px;
    letter-spacing: 0.01em;
}}
.stock-logo {{
    width: 56px; height: 56px;
    border-radius: 14px;
    background: {T['card2']};
    display: flex; align-items: center; justify-content: center;
    font-size: 1.3rem; font-weight: 700;
    color: {T['text']};
    border: 1px solid {T['border']};
    font-family: 'IBM Plex Mono', monospace;
    box-shadow: 0 4px 16px rgba(0,0,0,0.3);
}}
.stock-logo img {{ width: 100%; height: 100%; border-radius: 13px; object-fit: contain; }}

/* ── Tooltips ───────────────────────────────────────────────────────────── */
.tooltip {{ position: relative; display: inline-flex; cursor: help; align-items: center; }}
.tooltip .tip-icon {{
    width: 14px; height: 14px;
    background: transparent;
    border: 1px solid {T['muted']};
    border-radius: 50%;
    font-size: 9px; color: {T['muted']};
    display: inline-flex; align-items: center; justify-content: center;
    margin-left: 6px; transition: 0.15s;
    font-family: 'IBM Plex Mono', monospace;
}}
.tooltip .tip-icon:hover {{ background: {T['accent']}; color: #fff; border-color: {T['accent']}; }}
.tooltip .tip-content {{
    visibility: hidden; opacity: 0;
    position: absolute; bottom: 130%; left: 50%;
    transform: translateX(-50%);
    background: {T['card2']};
    border: 1px solid {T['border']};
    border-top: 2px solid {T['accent']};
    border-radius: 10px;
    padding: 14px 16px; width: 280px;
    z-index: 99999;
    box-shadow: 0 12px 40px rgba(0,0,0,0.5);
    transition: 0.15s; backdrop-filter: blur(12px);
}}
.tooltip:hover .tip-content {{ visibility: visible; opacity: 1; }}
.tip-title {{ font-weight: 600; color: {T['text']}; margin-bottom: 8px; font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.05em; }}
.tip-text {{ font-size: 0.82rem; color: {T['text2']}; line-height: 1.6; }}

/* ── Colors ─────────────────────────────────────────────────────────────── */
.positive {{ color: {T['green']}; }}
.negative {{ color: {T['red']}; }}

/* ── Buttons ────────────────────────────────────────────────────────────── */
.stButton > button {{
    background: transparent !important;
    color: {T['accent']} !important;
    border: 1px solid {T['accent']}66 !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    font-family: 'DM Sans', sans-serif !important;
    font-size: 0.82rem !important;
    padding: 0.45rem 1rem !important;
    transition: all 0.18s cubic-bezier(0.34,1.56,0.64,1) !important;
    letter-spacing: 0.01em !important;
}}
.stButton > button:hover {{
    background: {T['accent']}18 !important;
    border-color: {T['accent']} !important;
    color: {T['accent']} !important;
    transform: translateY(-2px) !important;
    box-shadow: 0 4px 16px {T['accent']}33 !important;
}}
.stButton > button:active {{ transform: translateY(0) !important; }}

/* ── Inputs ─────────────────────────────────────────────────────────────── */
.stTextInput > div > div > input,
.stNumberInput > div > div > input {{
    background: {T['card2']} !important;
    border: 1px solid {T['border']} !important;
    border-radius: 8px !important;
    color: {T['text']} !important;
    font-family: 'DM Sans', sans-serif !important;
    font-size: 0.875rem !important;
    transition: border-color 0.15s, box-shadow 0.15s !important;
}}
.stTextInput > div > div > input:focus,
.stNumberInput > div > div > input:focus {{
    border-color: {T['accent']} !important;
    box-shadow: 0 0 0 3px {T['accent']}22 !important;
    outline: none !important;
}}
.stTextInput > div > div > input::placeholder {{ color: {T['muted']} !important; }}

/* Select, Multiselect */
.stSelectbox > div > div,
.stMultiSelect > div > div {{
    background: {T['card2']} !important;
    border: 1px solid {T['border']} !important;
    border-radius: 8px !important;
    color: {T['text']} !important;
    transition: border-color 0.15s !important;
}}
.stSelectbox > div > div:focus-within {{ border-color: {T['accent']} !important; box-shadow: 0 0 0 3px {T['accent']}22 !important; }}

/* Sidebar buttons */
[data-testid="stSidebar"] .stButton > button {{
    background: transparent !important;
    color: {T['text2']} !important;
    border: none !important;
    border-radius: 8px !important;
    text-align: left !important;
    justify-content: flex-start !important;
    padding: 0.45rem 0.9rem !important;
    font-size: 0.82rem !important;
    font-weight: 500 !important;
    width: 100% !important;
    transition: all 0.12s ease !important;
}}
[data-testid="stSidebar"] .stButton > button:hover {{
    background: {T['accent']}15 !important;
    color: {T['text']} !important;
    transform: none !important;
    box-shadow: none !important;
    padding-left: 1.1rem !important;
}}
[data-testid="stSidebar"] .stButton > button:not([data-testid*="nav_"]) {{
    color: {T['text2']} !important;
    font-size: 0.8rem !important;
}}

/* Top nav pills */
[data-testid="stButton"] button[kind="secondary"] {{
    font-family: IBM Plex Mono, monospace !important;
    font-size: 0.67rem !important;
    padding: 4px 14px !important;
    border-radius: 99px !important;
    white-space: nowrap !important;
    height: auto !important;
    min-height: 0 !important;
    line-height: 1.4 !important;
    letter-spacing: 0.04em !important;
    transition: all 0.18s cubic-bezier(0.34,1.56,0.64,1) !important;
}}
[data-testid="stButton"] button[kind="secondary"]:hover {{
    transform: translateY(-2px) !important;
    box-shadow: 0 4px 14px {T['accent']}44 !important;
    background: {T['accent']}18 !important;
}}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {{
    gap: 0; background: transparent; padding: 0; border-radius: 0;
    border: none; border-bottom: 1px solid {T['border']};
}}
.stTabs [data-baseweb="tab"] {{
    border-radius: 0; padding: 10px 18px;
    font-weight: 500; font-size: 0.82rem; color: {T['muted']};
    border-bottom: 2px solid transparent;
    margin-bottom: -1px; letter-spacing: 0.01em;
    transition: color 0.15s ease;
    font-family: 'DM Sans', sans-serif !important;
}}
.stTabs [data-baseweb="tab"]:hover {{ color: {T['text2']}; }}
.stTabs [aria-selected="true"] {{
    background: linear-gradient(180deg, transparent 50%, {T['accent']}0D 100%) !important;
    color: {T['accent']} !important;
    border-bottom: 2px solid {T['accent']} !important;
    font-weight: 600 !important;
}}
.stTabs [data-baseweb="tab-highlight"] {{
    transition: transform 0.22s cubic-bezier(0.4,0,0.2,1) !important;
    background: {T['accent']} !important;
    box-shadow: 0 0 14px {T['accent']}88 !important;
}}

/* Sliders */
.stSlider > div > div > div {{ background: {T['accent']} !important; }}
.stSlider > div > div > div > div {{ background: {T['card2']} !important; border: 2px solid {T['accent']} !important; width: 16px !important; height: 16px !important; border-radius: 50% !important; box-shadow: 0 0 8px {T['accent']}66 !important; }}

/* HR */
hr {{ border: none; border-top: 1px solid {T['border']} !important; margin: 16px 0 !important; }}

/* Spinner */
.stSpinner > div {{ border-top-color: {T['accent']} !important; }}

/* Streamlit metric */
[data-testid="stMetricValue"] {{
    font-family: 'IBM Plex Mono', monospace !important;
    font-size: 1.4rem !important; color: {T['text']} !important;
}}

/* Sidebar title label */
.sidebar-title {{
    font-size: 0.58rem; font-weight: 700; color: {T['muted']};
    text-transform: uppercase; letter-spacing: 0.12em;
    padding: 16px 16px 6px;
}}

/* ── Keyframes ───────────────────────────────────────────────────────────── */
@keyframes btFadeUp {{
    from {{ opacity: 0; transform: translateY(12px); }}
    to   {{ opacity: 1; transform: translateY(0); }}
}}
@keyframes btFadeIn {{
    from {{ opacity: 0; transform: translateY(6px); }}
    to   {{ opacity: 1; transform: translateY(0); }}
}}
@keyframes btSlideIn {{
    from {{ opacity: 0; transform: translateX(-10px); }}
    to   {{ opacity: 1; transform: translateX(0); }}
}}
@keyframes btPulse {{
    0%, 100% {{ opacity: 1; scale: 1; }}
    50%       {{ opacity: 0.6; scale: 0.95; }}
}}
@keyframes btGlow {{
    0%, 100% {{ box-shadow: 0 0 10px {T['accent']}33; }}
    50%       {{ box-shadow: 0 0 28px {T['accent']}77; }}
}}
@keyframes btShimmer {{
    0%   {{ background-position: -200% 0; }}
    100% {{ background-position:  200% 0; }}
}}
@keyframes btFloat {{
    0%, 100% {{ transform: translateY(0); }}
    50%       {{ transform: translateY(-4px); }}
}}
@keyframes btCountUp {{
    from {{ opacity: 0; transform: translateY(8px); }}
    to   {{ opacity: 1; transform: translateY(0); }}
}}
@keyframes btTicker {{
    from {{ transform: translateX(100%); }}
    to   {{ transform: translateX(-100%); }}
}}
@keyframes btBlink {{
    0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0; }}
}}
@keyframes gradientShift {{
    0%   {{ background-position: 0% 50%; }}
    50%  {{ background-position: 100% 50%; }}
    100% {{ background-position: 0% 50%; }}
}}

/* ── Animation classes ───────────────────────────────────────────────────── */
.main .block-container {{ animation: btFadeIn 0.3s ease-out both; }}

.card, .metric-card, .signal-card, .analysis-block, .verdict-box {{
    animation: btFadeUp 0.25s ease-out both;
}}
/* Staggered children */
.card:nth-child(1) {{ animation-delay: 0.02s; }}
.card:nth-child(2) {{ animation-delay: 0.06s; }}
.card:nth-child(3) {{ animation-delay: 0.10s; }}
.card:nth-child(4) {{ animation-delay: 0.14s; }}
.metric-card:nth-child(1) {{ animation-delay: 0.05s; }}
.metric-card:nth-child(2) {{ animation-delay: 0.10s; }}
.metric-card:nth-child(3) {{ animation-delay: 0.15s; }}
.metric-card:nth-child(4) {{ animation-delay: 0.20s; }}
.metric-card:nth-child(5) {{ animation-delay: 0.25s; }}
.metric-card:nth-child(6) {{ animation-delay: 0.30s; }}

/* Dash cards float in staggered */
.dash-card {{ animation: btFadeUp 0.3s ease-out both; }}
.dash-card:nth-child(1) {{ animation-delay: 0.05s; }}
.dash-card:nth-child(2) {{ animation-delay: 0.12s; }}
.dash-card:nth-child(3) {{ animation-delay: 0.19s; }}

/* Buttons */
.stButton > button {{ transition: all 0.18s cubic-bezier(0.34,1.56,0.64,1) !important; }}
.stButton > button:active {{ transform: scale(0.97) !important; }}

/* Landing enter button */
.bt-enter-btn {{ animation: btGlow 3s ease-in-out infinite; }}

/* Plotly */
.stPlotlyChart {{ animation: btFadeIn 0.3s ease-out; border-radius: 12px; overflow: hidden; }}

/* Expanders */
.streamlit-expanderContent {{ animation: btFadeIn 0.18s ease-out; }}

/* Input focus */
.stTextInput > div > div > input:focus,
.stNumberInput > div > div > input:focus {{
    border-color: {T['accent']} !important;
    box-shadow: 0 0 0 3px {T['accent']}22 !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
}}
.stSelectbox > div > div:focus-within {{
    border-color: {T['accent']} !important;
    box-shadow: 0 0 0 3px {T['accent']}22 !important;
}}

/* Skeleton */
.bt-skeleton {{
    background: linear-gradient(90deg, {T['card']} 25%, {T['card2']} 50%, {T['card']} 75%);
    background-size: 200% 100%;
    animation: btShimmer 1.4s infinite;
    border-radius: 6px; height: 14px;
}}


/* ── iFrame backgrounds transparent */
iframe {{
    background: transparent !important;
    color-scheme: dark !important;
}}
[data-testid="stIFrame"] {{
    background: transparent !important;
}}

/* ── Responsive layout ──────────────────────────────────────────────────── */

/* Top nav — hide on narrow screens, show hamburger placeholder */
@media (max-width: 1100px) {{
    /* Compress nav pills */
    [data-testid="stButton"] button[kind="secondary"] {{
        font-size: 0.6rem !important;
        padding: 3px 8px !important;
    }}
}}

@media (max-width: 860px) {{
    /* Stack columns */
    [data-testid="stHorizontalBlock"] {{
        flex-wrap: wrap !important;
    }}
    /* Full-width cards on mobile */
    .dash-card, .card, .metric-card, .signal-card {{
        margin-bottom: 8px !important;
    }}
    /* Compact metric values */
    .metric-value {{ font-size: 1.1rem !important; }}
    /* Reduce padding */
    .main .block-container {{
        padding: 0.5rem 0.75rem !important;
    }}
}}

/* Hub tab pills — larger touch targets */
.stTabs [data-baseweb="tab"] {{
    padding: 10px 14px !important;
    min-width: 80px !important;
}}

/* Active nav pill gets accent fill */
[data-testid="stButton"] button[kind="secondary"][data-active="true"],
[data-testid="stButton"] button[kind="secondary"]:focus {{
    background: {T['accent']}22 !important;
    border-color: {T['accent']} !important;
    color: {T['accent']} !important;
}}

/* Hub headers */
.hub-title {{
    font-size: 0.6rem;
    font-weight: 700;
    color: {T['muted']};
    text-transform: uppercase;
    letter-spacing: 0.15em;
    margin-bottom: 16px;
    display: flex;
    align-items: center;
    gap: 8px;
}}
.hub-title::after {{
    content: '';
    flex: 1;
    height: 1px;
    background: linear-gradient(90deg, {T['accent']}44, transparent);
}}

/* Make stTabs scrollable on small screens */
[data-baseweb="tab-list"] {{
    overflow-x: auto !important;
    scrollbar-width: none !important;
    -webkit-overflow-scrolling: touch !important;
}}
[data-baseweb="tab-list"]::-webkit-scrollbar {{
    display: none !important;
}}

/* Plotly charts responsive */
.js-plotly-plot, .stPlotlyChart > div {{
    max-width: 100% !important;
    overflow: hidden !important;
}}

/* Prevent horizontal scroll on main container */
.main .block-container {{
    overflow-x: hidden !important;
    max-width: 100% !important;
}}

/* ── Fragment refresh: kill the gray skeleton flicker entirely ── */
[data-testid="stSkeleton"],
[data-testid="stFragmentSkeleton"],
.stSkeleton,
[class*="skeleton"] {{
    display: none !important;
}}

/* Fragment container — no opacity pulse during rerun */
[data-testid="stMainBlockContainer"] > div > div > div[data-testid="stVerticalBlock"] {{
    transition: none !important;
}}

/* Kill Streamlit's built-in rerun shimmer on any element */
.element-container[aria-hidden="true"],
.stElementContainer[style*="opacity"] {{
    opacity: 1 !important;
    transition: none !important;
}}

/* Specifically target the fragment wrapper opacity animation */
[data-stale="true"],
[data-stale] {{
    opacity: 1 !important;
    filter: none !important;
    pointer-events: auto !important;
}}

</style>
"""


st.markdown(_build_css(
    st.session_state.theme,
    T['bg'], T['card'], T['card2'], T['accent'], T['green'], T['red'],
    T['text'], T['text2'], T['muted'], T['border'], T['amber'], T['accent2']
), unsafe_allow_html=True)

# Force sidebar open — clears Streamlit's localStorage collapsed state
_sidebar_js = (
    '<script>'
    '(function(){'
    'try{'
    'var keys=Object.keys(localStorage);'
    'keys.forEach(function(k){'
    'if(k.toLowerCase().indexOf("sidebar")!==-1||k.toLowerCase().indexOf("collapsed")!==-1)'
    '{localStorage.removeItem(k);}'
    '});'
    '}catch(e){}'
    '})();'
    '</script>'
)
if not st.session_state.get('show_landing') and not st.session_state.get('show_profile_mgr'):
    st.markdown(_sidebar_js, unsafe_allow_html=True)


# ==================== REUSABLE UI COMPONENTS ====================
def _card(inner_html, border_color=None, extra_style=""):
    """Render a standard card component"""
    bl = f"border-left:3px solid {border_color};" if border_color else ""
    br = "border-radius:0 4px 4px 0;" if border_color else "border-radius:4px;"
    return f"<div style='background:{T['card']};border:1px solid {T['border']};{br}padding:16px;margin-bottom:10px;{bl}{extra_style}'>{inner_html}</div>"

def _badge(text, btype="neutral"):
    """Render a badge - types: bullish, bearish, neutral, info"""
    return f"<span class='badge badge-{btype}'>{text}</span>"

def _data_row(label, value, value_style=""):
    """Render a label-value data row"""
    return f"<div class='data-row'><span class='data-label'>{label}</span><span class='data-value' style='{value_style}'>{value}</span></div>"

def _metric(value, label, color=None):
    """Render a metric card"""
    vc = f"color:{color};" if color else ""
    return f"<div class='metric-card'><div class='metric-value' style='{vc}'>{value}</div><div class='metric-label'>{label}</div></div>"

def _section_header(text):
    """Render a section header label"""
    return (
        f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};"
        f"text-transform:uppercase;letter-spacing:0.12em;margin-bottom:16px;"
        f"padding-bottom:10px;display:flex;align-items:center;gap:8px;'>"
        f"<span style='color:{T['accent']};font-size:0.85rem;line-height:1;'>▍</span>"
        f"{text}"
        f"<div style='flex:1;height:1px;margin-left:8px;"
        f"background:linear-gradient(90deg,{T['accent']}55,transparent);'></div>"
        f"</div>"
    )

# ==================== HELPER FUNCTIONS ====================
def fmt(val, dec=2):
    if val is None: return "N/A"
    try: return f"{float(val):,.{dec}f}"
    except: return "N/A"

def fmt_large(val):
    if val is None: return "N/A"
    try:
        v = float(val)
        if v >= 1e12: return f"${v/1e12:.2f}T"
        if v >= 1e9: return f"${v/1e9:.2f}B"
        if v >= 1e6: return f"${v/1e6:.2f}M"
        return f"${v:,.0f}"
    except: return "N/A"

def safe_float(val, default=0):
    """Safely convert value to float, handling 'None' strings and other edge cases"""
    if val is None or val == 'None' or val == '' or val == '-':
        return default
    try:
        return float(val)
    except:
        return default

def cclass(v): return "positive" if v and v > 0 else "negative" if v and v < 0 else ""
def arrow(v): return "▲" if v and v > 0 else "▼" if v and v < 0 else "–"

def tooltip(label, title, content):
    """Create a tooltip with hover info"""
    return f'''<span class="tooltip">{label}<span class="tip-icon">?</span>
        <span class="tip-content"><div class="tip-title">{title}</div><div class="tip-text">{content}</div></span>
    </span>'''

# Comprehensive ticker → domain mapping for Clearbit logos
_LOGO_DOMAINS = {
    # Mega-cap tech
    'AAPL': 'apple.com', 'MSFT': 'microsoft.com', 'GOOGL': 'google.com', 'GOOG': 'google.com',
    'AMZN': 'amazon.com', 'META': 'meta.com', 'TSLA': 'tesla.com', 'NVDA': 'nvidia.com',
    'AMD': 'amd.com', 'INTC': 'intel.com', 'QCOM': 'qualcomm.com', 'AVGO': 'broadcom.com',
    'TXN': 'ti.com', 'MU': 'micron.com', 'AMAT': 'appliedmaterials.com', 'LRCX': 'lamresearch.com',
    'KLAC': 'kla.com', 'NXPI': 'nxp.com', 'MRVL': 'marvell.com', 'SWKS': 'skyworksinc.com',
    # Software / Cloud
    'CRM': 'salesforce.com', 'ORCL': 'oracle.com', 'ADBE': 'adobe.com', 'NOW': 'servicenow.com',
    'WDAY': 'workday.com', 'TEAM': 'atlassian.com', 'ZS': 'zscaler.com', 'PANW': 'paloaltonetworks.com',
    'CRWD': 'crowdstrike.com', 'FTNT': 'fortinet.com', 'OKTA': 'okta.com', 'DDOG': 'datadoghq.com',
    'NET': 'cloudflare.com', 'MDB': 'mongodb.com', 'SNOW': 'snowflake.com', 'PLTR': 'palantir.com',
    'PATH': 'uipath.com', 'HUBS': 'hubspot.com', 'TWLO': 'twilio.com', 'ZI': 'zoominfo.com',
    'GTLB': 'gitlab.com', 'DOCU': 'docusign.com', 'ZM': 'zoom.us', 'RNG': 'ringcentral.com',
    # Consumer tech / internet
    'NFLX': 'netflix.com', 'SPOT': 'spotify.com', 'SNAP': 'snap.com', 'PINS': 'pinterest.com',
    'RBLX': 'roblox.com', 'U': 'unity.com', 'TTWO': 'take2games.com', 'EA': 'ea.com',
    'ATVI': 'activision.com', 'LYFT': 'lyft.com', 'UBER': 'uber.com', 'ABNB': 'airbnb.com',
    'EXPE': 'expedia.com', 'BKNG': 'booking.com', 'TRIP': 'tripadvisor.com',
    # E-commerce / retail tech
    'SHOP': 'shopify.com', 'ETSY': 'etsy.com', 'EBAY': 'ebay.com', 'WISH': 'wish.com',
    'CHWY': 'chewy.com', 'W': 'wayfair.com', 'CVNA': 'carvana.com',
    # Fintech / payments
    'V': 'visa.com', 'MA': 'mastercard.com', 'PYPL': 'paypal.com', 'SQ': 'squareup.com',
    'AFRM': 'affirm.com', 'UPST': 'upstart.com', 'SOFI': 'sofi.com', 'COIN': 'coinbase.com',
    'HOOD': 'robinhood.com', 'MARA': 'marathondh.com', 'RIOT': 'riotplatforms.com',
    # Banking / finance
    'JPM': 'jpmorganchase.com', 'BAC': 'bankofamerica.com', 'WFC': 'wellsfargo.com',
    'GS': 'goldmansachs.com', 'MS': 'morganstanley.com', 'C': 'citigroup.com',
    'USB': 'usbank.com', 'PNC': 'pnc.com', 'TFC': 'truist.com', 'SCHW': 'schwab.com',
    'BLK': 'blackrock.com', 'BX': 'blackstone.com', 'KKR': 'kkr.com', 'APO': 'apollo.com',
    # Healthcare / pharma
    'JNJ': 'jnj.com', 'PFE': 'pfizer.com', 'MRK': 'merck.com', 'ABBV': 'abbvie.com',
    'LLY': 'lilly.com', 'BMY': 'bms.com', 'AMGN': 'amgen.com', 'GILD': 'gilead.com',
    'BIIB': 'biogen.com', 'REGN': 'regeneron.com', 'VRTX': 'vrtx.com', 'MRNA': 'modernatx.com',
    'BNTX': 'biontech.com', 'NVAX': 'novavax.com', 'SGEN': 'seagen.com',
    'UNH': 'unitedhealthgroup.com', 'CVS': 'cvshealth.com', 'CI': 'cigna.com', 'HUM': 'humana.com',
    'TMO': 'thermofisher.com', 'DHR': 'danaher.com', 'A': 'agilent.com', 'IQV': 'iqvia.com',
    # Energy
    'XOM': 'exxonmobil.com', 'CVX': 'chevron.com', 'COP': 'conocophillips.com',
    'SLB': 'slb.com', 'HAL': 'halliburton.com', 'BKR': 'bakerhughes.com',
    'OXY': 'oxy.com', 'DVN': 'devonenergy.com', 'EOG': 'eogresources.com',
    'PSX': 'phillips66.com', 'VLO': 'valero.com', 'MPC': 'marathonpetroleum.com',
    # Industrials / defense
    'BA': 'boeing.com', 'LMT': 'lockheedmartin.com', 'RTX': 'rtx.com', 'NOC': 'northropgrumman.com',
    'GD': 'gd.com', 'L3H': 'l3harris.com', 'GE': 'ge.com', 'HON': 'honeywell.com',
    'MMM': '3m.com', 'CAT': 'caterpillar.com', 'DE': 'deere.com', 'EMR': 'emerson.com',
    'ETN': 'eaton.com', 'PH': 'parker.com', 'ROK': 'rockwellautomation.com',
    # Consumer / retail
    'WMT': 'walmart.com', 'TGT': 'target.com', 'COST': 'costco.com', 'HD': 'homedepot.com',
    'LOW': 'lowes.com', 'NKE': 'nike.com', 'LULU': 'lululemon.com', 'TJX': 'tjx.com',
    'SBUX': 'starbucks.com', 'MCD': 'mcdonalds.com', 'YUM': 'yum.com', 'CMG': 'chipotle.com',
    'DPZ': 'dominos.com', 'QSR': 'rbi.com', 'KO': 'coca-cola.com', 'PEP': 'pepsico.com',
    'PM': 'pmi.com', 'MO': 'altria.com', 'STZ': 'cbrands.com', 'TAP': 'molsoncoors.com',
    # Media / telecom
    'DIS': 'disney.com', 'CMCSA': 'comcast.com', 'T': 'att.com', 'VZ': 'verizon.com',
    'TMUS': 't-mobile.com', 'CHTR': 'charter.com', 'PARA': 'paramount.com', 'WBD': 'wbd.com',
    'FOX': 'foxcorporation.com', 'NYT': 'nytimes.com', 'IAC': 'iac.com',
    # ETFs (use provider logos)
    'SPY': 'ssga.com', 'QQQ': 'invesco.com', 'IWM': 'ishares.com', 'DIA': 'ssga.com',
    'VOO': 'vanguard.com', 'VTI': 'vanguard.com', 'VGT': 'vanguard.com', 'ARKK': 'ark-funds.com',
    'GLD': 'spdrgoldshares.com', 'TLT': 'ishares.com', 'HYG': 'ishares.com', 'XLF': 'ssga.com',
    'XLK': 'ssga.com', 'XLE': 'ssga.com', 'XLV': 'ssga.com', 'SOXX': 'ishares.com',
}

# ── Logo.dev API key ──────────────────────────────────────────────────────────
_LOGO_DEV_KEY = "pk_SfHDRcT5QTaztnUMPlbI1w"

def get_logo_url(ticker: str, size: int = 64) -> str:
    """
    Return a Logo.dev URL for the ticker.
    Uses ticker-based lookup first (no domain mapping needed for stocks).
    Falls back to domain-based lookup for tickers with known domain overrides.
    """
    t = ticker.upper().strip()
    # Logo.dev supports direct ticker lookup — works for most NYSE/NASDAQ symbols
    return f"https://img.logo.dev/ticker/{t}?token={_LOGO_DEV_KEY}&size={size}&format=png"

@st.cache_data(ttl=86400, show_spinner=False)
def _logo_html_cached(ticker: str, size: int, bg: str, bd: str, tx: str) -> str:
    """Inner cached logo builder — keyed by ticker + size + theme colors."""
    url = get_logo_url(ticker, size=max(size * 2, 64))
    letter = ticker[0].upper() if ticker else "?"
    fs = max(size // 3, 11)
    style = (f"width:{size}px;height:{size}px;border-radius:4px;"
             f"background:{bg};border:1px solid {bd};"
             f"display:flex;align-items:center;justify-content:center;"
             f"font-size:{fs}px;font-weight:700;color:{tx};"
             f"font-family:IBM Plex Mono,monospace;overflow:hidden;flex-shrink:0;")
    onerror = "this.style.display='none';this.nextSibling.style.display='flex'"
    img_style = "width:80%;height:80%;object-fit:contain;border-radius:3px;"
    span_style = (f"display:none;width:100%;height:100%;align-items:center;"
                  f"justify-content:center;background:{bg};color:{tx};"
                  f"font-family:IBM Plex Mono,monospace;font-weight:700;font-size:{fs}px;")
    return (f"<div style='{style}'>"
            f"<img src='{url}' style='{img_style}' onerror=\"{onerror}\">"
            f"<span style='{span_style}'>{letter}</span>"
            f"</div>")

def render_stock_logo(ticker: str, size: int = 56) -> str:
    """Return HTML for a stock logo with graceful letter-fallback."""
    url = get_logo_url(ticker, size=max(size * 2, 64))  # 2x for retina
    letter = ticker[0].upper() if ticker else "?"
    bg = T['card2']
    bd = T['border']
    tx = T['accent']
    fs = max(size // 3, 11)
    style = (f"width:{size}px;height:{size}px;border-radius:4px;"
             f"background:{bg};border:1px solid {bd};"
             f"display:flex;align-items:center;justify-content:center;"
             f"font-size:{fs}px;font-weight:700;color:{tx};"
             f"font-family:IBM Plex Mono,monospace;overflow:hidden;flex-shrink:0;")
    # onerror: hide broken img, show letter fallback
    onerror = "this.style.display='none';this.nextSibling.style.display='flex'"
    img_style = "width:80%;height:80%;object-fit:contain;border-radius:3px;"
    span_style = (f"display:none;width:100%;height:100%;align-items:center;"
                  f"justify-content:center;background:{bg};color:{tx};"
                  f"font-family:IBM Plex Mono,monospace;font-weight:700;font-size:{fs}px;")
    return _logo_html_cached(ticker, size, bg, bd, tx)

# ==================== CACHED DATA - OPTIMIZED ====================
@st.cache_data(ttl=45, show_spinner=False)
def get_quote(ticker): 
    return data_engine.get_quote(ticker)

@st.cache_data(ttl=300, show_spinner=False)
def get_stock_data(ticker, period="6mo"): 
    return data_engine.get_stock_data(ticker, period)

@st.cache_data(ttl=180, show_spinner=False)
def get_indices(): 
    return data_engine.get_indices()

@st.cache_data(ttl=300, show_spinner=False)
def get_vix(): 
    return data_engine.get_vix()

@st.cache_data(ttl=600, show_spinner=False)
def get_news(ticker=None, limit=5): 
    return data_engine.get_news(ticker, limit)

@st.cache_data(ttl=600, show_spinner=False)
def get_picks(limit=5): 
    return data_engine.get_ai_picks(limit)

@st.cache_data(ttl=600, show_spinner=False)
def get_signals(limit=10): 
    return data_engine.scan_swing_signals(limit)

@st.cache_data(ttl=3600, show_spinner=False)
def get_overview_av(ticker):
    """Get company overview from Alpha Vantage - cached 1 hour"""
    try:
        url = f"https://www.alphavantage.co/query?function=OVERVIEW&symbol={ticker}&apikey={ALPHA_VANTAGE_KEY}"
        r = requests.get(url, timeout=8)
        data = r.json()
        if 'Symbol' in data: return data
    except: pass
    return {}

@st.cache_data(ttl=60, show_spinner=False)
def get_portfolio_summary(portfolio_key):
    """Module-level cached portfolio value - keyed by holdings snapshot"""
    pq = {p['ticker']: get_quote(p['ticker']) for p in st.session_state.portfolio}
    val = sum(p['shares'] * pq[p['ticker']].get('price', p['avg_cost']) for p in st.session_state.portfolio)
    cost = sum(p['shares'] * p['avg_cost'] for p in st.session_state.portfolio)
    return pq, val, cost

@st.cache_data(ttl=45, show_spinner=False)
def get_watchlist_quotes(wl_key):
    """Module-level cached watchlist quotes - keyed by ticker list"""
    return {t: get_quote(t) for t in st.session_state.watchlist[:6]}

@st.cache_data(ttl=120, show_spinner=False)
def get_multi_quotes(tickers_key):
    """Batch fetch quotes for multiple tickers efficiently"""
    tickers = tickers_key.split(",")
    return {t: get_quote(t) for t in tickers if t}

@st.cache_data(ttl=300, show_spinner=False)
def get_analysis_cached(ticker, data_hash):
    """Cache analysis results - data_hash ensures invalidation when data changes.
    Uses 1y data for richer analysis (trend context, divergences)."""
    data = get_stock_data(ticker, "1y")
    if data.empty:
        return None
    return signal_gen.analyze(data, ticker)

# ==================== ANALYSIS FUNCTIONS ====================
def detect_divergences(data):
    """Detect RSI and MACD divergences"""
    divergences = []
    if 'RSI' not in data.columns or len(data) < 30:
        return divergences
    
    prices = data['Close'].values[-30:]
    rsi = data['RSI'].values[-30:]
    
    # Simple divergence check on last 20 bars
    mid = len(prices) // 2
    
    # Bearish: price higher high, RSI lower high
    if prices[-1] > prices[mid] and rsi[-1] < rsi[mid]:
        divergences.append({
            'type': 'bearish', 'indicator': 'RSI',
            'signal': 'Bearish RSI Divergence',
            'reason': 'Price making higher highs while RSI makes lower highs - potential reversal'
        })
    
    # Bullish: price lower low, RSI higher low
    if prices[-1] < prices[mid] and rsi[-1] > rsi[mid]:
        divergences.append({
            'type': 'bullish', 'indicator': 'RSI',
            'signal': 'Bullish RSI Divergence', 
            'reason': 'Price making lower lows while RSI makes higher lows - potential reversal'
        })
    
    # MACD divergence
    if 'MACD' in data.columns:
        macd = data['MACD'].values[-30:]
        if prices[-1] > prices[mid] and macd[-1] < macd[mid]:
            divergences.append({
                'type': 'bearish', 'indicator': 'MACD',
                'signal': 'Bearish MACD Divergence',
                'reason': 'Price rising but MACD momentum weakening'
            })
        if prices[-1] < prices[mid] and macd[-1] > macd[mid]:
            divergences.append({
                'type': 'bullish', 'indicator': 'MACD',
                'signal': 'Bullish MACD Divergence',
                'reason': 'Price falling but MACD momentum strengthening'
            })
    
    return divergences

def calculate_52week_position(data, current_price):
    """Calculate where price is in 52-week range with enhanced context"""
    if len(data) < 252:
        high = data['High'].max()
        low = data['Low'].min()
    else:
        high = data['High'][-252:].max()
        low = data['Low'][-252:].min()
    
    range_val = high - low
    position = ((current_price - low) / range_val * 100) if range_val > 0 else 50
    from_high_pct = ((current_price - high) / high * 100)
    from_low_pct = ((current_price - low) / low * 100)
    
    # Determine zone and interpretation
    if position >= 90:
        zone = 'near_high'
        interpretation = 'Near 52-week highs - strong momentum but watch for resistance'
        signal = 'caution'
    elif position >= 70:
        zone = 'upper'
        interpretation = 'Upper range - bullish trend intact'
        signal = 'bullish'
    elif position >= 30:
        zone = 'middle'
        interpretation = 'Mid-range - neutral positioning'
        signal = 'neutral'
    elif position >= 10:
        zone = 'lower'
        interpretation = 'Lower range - potential value if fundamentals intact'
        signal = 'opportunity'
    else:
        zone = 'near_low'
        interpretation = 'Near 52-week lows - high risk/reward, verify fundamentals'
        signal = 'high_risk_opportunity'
    
    return {
        'high': high, 'low': low, 'position': position,
        'from_high_pct': from_high_pct, 'from_low_pct': from_low_pct,
        'zone': zone, 'interpretation': interpretation, 'signal': signal, 'range': range_val
    }

def calculate_52week_score_adjustment(w52_data, other_signals_bullish=True):
    """
    Calculate score adjustment based on 52-week position.
    Returns (adjustment_value, reason_string)
    
    Logic:
    - Near highs + bullish signals = slight positive (momentum)
    - Near highs + bearish signals = negative (overextended)
    - Near lows + bullish signals = strong positive (value + momentum)
    - Near lows + bearish signals = slight negative (falling knife)
    """
    position = w52_data['position']
    
    if position >= 90:  # Near 52-week high
        if other_signals_bullish:
            return 0.5, "Near 52W high with bullish momentum ✓"
        else:
            return -1.0, "Near 52W high but signals weakening ⚠"
    elif position >= 70:  # Upper range
        if other_signals_bullish:
            return 0.5, "Upper range with bullish trend ✓"
        else:
            return -0.5, "Upper range but momentum fading"
    elif position >= 30:  # Middle range
        return 0, "Mid-range - neutral 52W context"
    elif position >= 10:  # Lower range
        if other_signals_bullish:
            return 1.5, "Lower range + bullish signals = opportunity! ★"
        else:
            return -0.5, "Lower range with bearish signals"
    else:  # Near 52-week low
        if other_signals_bullish:
            return 1.0, "Near 52W low + bullish divergence = potential reversal ★"
        else:
            return -1.5, "Near 52W low with continued weakness ⚠"

@st.cache_data(ttl=3600, show_spinner=False)
def get_historical_pe_data_cached(ticker, pe_ratio):
    """Cached PE analysis - refreshes hourly or when PE changes"""
    overview = get_overview_av(ticker)
    return get_historical_pe_data(ticker, overview)

def get_historical_pe_data(ticker, overview):
    """Get historical P/E context with sector comparison"""
    current_pe = safe_float(overview.get('PERatio'), 0)
    forward_pe = safe_float(overview.get('ForwardPE'), 0)
    
    if current_pe == 0:
        return None
    
    sector = overview.get('Sector', 'Technology')
    
    # Sector average P/E estimates
    sector_averages = {
        'Technology': {'avg': 28, 'low': 18, 'high': 45},
        'Healthcare': {'avg': 22, 'low': 15, 'high': 35},
        'Financial Services': {'avg': 14, 'low': 10, 'high': 20},
        'Consumer Cyclical': {'avg': 20, 'low': 12, 'high': 30},
        'Communication Services': {'avg': 18, 'low': 12, 'high': 28},
        'Industrials': {'avg': 20, 'low': 14, 'high': 28},
        'Consumer Defensive': {'avg': 22, 'low': 16, 'high': 30},
        'Energy': {'avg': 12, 'low': 8, 'high': 20},
        'Utilities': {'avg': 18, 'low': 14, 'high': 24},
        'Real Estate': {'avg': 35, 'low': 25, 'high': 50},
        'Basic Materials': {'avg': 15, 'low': 10, 'high': 22},
    }
    
    sector_data = sector_averages.get(sector, {'avg': 20, 'low': 12, 'high': 32})
    
    # Generate mock historical P/E trend (24 months)
    import random
    random.seed(hash(ticker))  # Consistent for same ticker
    
    historical_pe = []
    base = sector_data['avg']
    for i in range(24):
        weight = i / 24
        target = current_pe * weight + base * (1 - weight)
        noise = random.uniform(-3, 3)
        pe_val = max(5, target + noise)
        historical_pe.append(round(pe_val, 1))
    
    historical_pe[-1] = current_pe
    avg_historical = sum(historical_pe) / len(historical_pe)
    
    # Determine valuation verdict
    if current_pe > avg_historical * 1.2:
        valuation_verdict = 'expensive'
        verdict_text = f"Trading at {((current_pe/avg_historical - 1) * 100):.0f}% premium to 2-year average"
    elif current_pe < avg_historical * 0.8:
        valuation_verdict = 'cheap'
        verdict_text = f"Trading at {((1 - current_pe/avg_historical) * 100):.0f}% discount to 2-year average"
    else:
        valuation_verdict = 'fair'
        verdict_text = "Trading near historical average valuation"
    
    vs_sector = 'above' if current_pe > sector_data['avg'] else 'below' if current_pe < sector_data['avg'] else 'at'
    
    return {
        'current_pe': current_pe, 'forward_pe': forward_pe,
        'historical_pe': historical_pe, 'avg_pe': round(avg_historical, 1),
        'sector': sector, 'sector_avg': sector_data['avg'],
        'sector_low': sector_data['low'], 'sector_high': sector_data['high'],
        'valuation_verdict': valuation_verdict, 'verdict_text': verdict_text, 'vs_sector': vs_sector
    }

def create_pe_history_chart(pe_data):
    """Create a historical P/E chart"""
    if not pe_data:
        return None
    
    months = [f"M-{24-i}" for i in range(24)]
    months[-1] = "Now"
    
    fig = go.Figure()
    
    # Historical P/E line
    fig.add_trace(go.Scatter(
        x=months, y=pe_data['historical_pe'],
        mode='lines+markers', name='P/E Ratio',
        line=dict(color=T['accent'], width=2),
        marker=dict(size=4),
        hovertemplate='%{y:.1f}x<extra></extra>'
    ))
    
    # Average line
    fig.add_hline(y=pe_data['avg_pe'], line_dash="dash", line_color=T['text2'],
                  annotation_text=f"2Y Avg: {pe_data['avg_pe']}x", annotation_position="right")
    
    # Sector average line
    fig.add_hline(y=pe_data['sector_avg'], line_dash="dot", line_color=T['muted'],
                  annotation_text=f"Sector: {pe_data['sector_avg']}x", annotation_position="left")
    
    # Current P/E marker
    verdict_color = T['red'] if pe_data['valuation_verdict'] == 'expensive' else T['green'] if pe_data['valuation_verdict'] == 'cheap' else T['text2']
    fig.add_trace(go.Scatter(
        x=[months[-1]], y=[pe_data['current_pe']],
        mode='markers', name='Current',
        marker=dict(size=12, color=verdict_color, symbol='circle'),
        hovertemplate=f"Current: {pe_data['current_pe']:.1f}x<extra></extra>"
    ))
    
    fig.update_layout(
        height=250, margin=dict(l=40, r=40, t=30, b=40),
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color=T['text'], family='Inter Tight'),
        showlegend=False,
        xaxis=dict(showgrid=False, tickfont=dict(size=9, color=T['muted']), tickangle=-45),
        yaxis=dict(showgrid=True, gridcolor=T['border'], tickfont=dict(size=10, color=T['muted']),
                   title=dict(text='P/E Ratio', font=dict(size=10, color=T['muted']))),
        hovermode='x unified'
    )
    return fig

def create_52week_bar(w52_data, current_price):
    """Create a visual 52-week range bar with price marker"""
    position = w52_data['position']
    
    zone_colors = {'near_high': T['amber'], 'upper': T['green'], 'middle': T['text2'],
                   'lower': T['accent'], 'near_low': T['red']}
    marker_color = zone_colors.get(w52_data['zone'], T['text2'])
    
    return f"""
    <div style='margin: 16px 0;'>
        <div style='display: flex; justify-content: space-between; margin-bottom: 6px; font-size: 0.8rem;'>
            <span style='color: {T["text2"]};'>52W Low: <span style='color: {T["text"]}; font-family: IBM Plex Mono;'>${w52_data['low']:.2f}</span></span>
            <span style='color: {T["text2"]};'>52W High: <span style='color: {T["text"]}; font-family: IBM Plex Mono;'>${w52_data['high']:.2f}</span></span>
        </div>
        <div style='position: relative; height: 24px; background: linear-gradient(to right, 
            rgba(255,71,87,0.3) 0%, rgba(255,71,87,0.15) 10%,
            rgba(139,154,168,0.1) 30%, rgba(139,154,168,0.1) 70%,
            rgba(0,212,170,0.15) 90%, rgba(255,165,0,0.3) 100%
        ); border-radius: 12px; border: 1px solid {T["border"]};'>
            <div style='position: absolute; left: {position}%; top: 50%; transform: translate(-50%, -50%);
                        width: 16px; height: 16px; background: {marker_color}; border-radius: 50%;
                        border: 2px solid {T["text"]}; box-shadow: 0 2px 8px rgba(0,0,0,0.3);'></div>
            <div style='position: absolute; left: {position}%; top: -22px; transform: translateX(-50%);
                        font-size: 0.75rem; color: {marker_color}; font-family: IBM Plex Mono; font-weight: 600;'>
                ${current_price:.2f}
            </div>
        </div>
        <div style='display: flex; justify-content: space-between; margin-top: 8px; font-size: 0.7rem; color: {T["muted"]};'>
            <span>{w52_data['from_low_pct']:+.1f}% from low</span>
            <span style='color: {marker_color}; font-weight: 600;'>{position:.0f}% of range</span>
            <span>{w52_data['from_high_pct']:.1f}% from high</span>
        </div>
    </div>
    """

# ==================== v7.2: PRICE PREDICTIONS ====================
def calculate_price_targets(data, current_price, atr=None):
    """
    Calculate statistical price targets based on ATR and support/resistance.
    Returns targets with probability estimates.
    """
    if len(data) < 20:
        return None
    
    # Calculate ATR if not provided
    if atr is None:
        high = data['High'].values[-14:]
        low = data['Low'].values[-14:]
        close = data['Close'].values[-14:]
        tr = np.maximum(high - low, np.maximum(abs(high - np.roll(close, 1)[1:]), abs(low - np.roll(close, 1)[1:])))
        atr = np.mean(tr[1:])  # Skip first value due to roll
    
    # Daily volatility
    daily_vol = atr
    
    # Calculate targets based on ATR multiples
    # 1 ATR move = ~68% probability (1 standard deviation)
    # 2 ATR move = ~95% probability (2 standard deviations)
    targets = {
        'current': current_price,
        'atr': atr,
        'daily_range': atr,
        
        # Upside targets
        'target_1': {
            'price': current_price + (atr * 1.5),
            'pct': (atr * 1.5 / current_price) * 100,
            'probability': 60,
            'timeframe': '1-2 weeks',
            'label': 'Conservative Target'
        },
        'target_2': {
            'price': current_price + (atr * 3),
            'pct': (atr * 3 / current_price) * 100,
            'probability': 40,
            'timeframe': '2-4 weeks',
            'label': 'Moderate Target'
        },
        'target_3': {
            'price': current_price + (atr * 5),
            'pct': (atr * 5 / current_price) * 100,
            'probability': 25,
            'timeframe': '1-2 months',
            'label': 'Aggressive Target'
        },
        
        # Downside levels (stop losses)
        'stop_tight': {
            'price': current_price - (atr * 1),
            'pct': -(atr * 1 / current_price) * 100,
            'label': 'Tight Stop (1 ATR)'
        },
        'stop_normal': {
            'price': current_price - (atr * 1.5),
            'pct': -(atr * 1.5 / current_price) * 100,
            'label': 'Normal Stop (1.5 ATR)'
        },
        'stop_wide': {
            'price': current_price - (atr * 2.5),
            'pct': -(atr * 2.5 / current_price) * 100,
            'label': 'Wide Stop (2.5 ATR)'
        }
    }
    
    # Calculate risk/reward ratios
    for t in ['target_1', 'target_2', 'target_3']:
        reward = targets[t]['price'] - current_price
        risk = current_price - targets['stop_normal']['price']
        targets[t]['risk_reward'] = round(reward / risk, 2) if risk > 0 else 0
    
    return targets

@st.cache_data(ttl=300, show_spinner=False)  
def calculate_support_resistance_cached(ticker, price_rounded):
    """Cached S/R levels - recomputes when price moves significantly"""
    data = get_stock_data(ticker, "1y")
    return calculate_support_resistance(data, price_rounded)

def calculate_support_resistance(data, current_price):
    """Calculate key support and resistance levels from price action"""
    if len(data) < 50:
        return {'supports': [], 'resistances': []}
    
    # Get recent highs and lows
    highs = data['High'].values[-60:]
    lows = data['Low'].values[-60:]
    closes = data['Close'].values[-60:]
    
    # Find local maxima (resistance) and minima (support)
    resistances = []
    supports = []
    
    # Simple peak/trough detection
    for i in range(5, len(highs) - 5):
        # Check for local high (resistance)
        if highs[i] == max(highs[i-5:i+5]):
            resistances.append(highs[i])
        # Check for local low (support)
        if lows[i] == min(lows[i-5:i+5]):
            supports.append(lows[i])
    
    # Filter to unique levels (cluster nearby values)
    def cluster_levels(levels, threshold_pct=0.02):
        if not levels:
            return []
        levels = sorted(set(levels))
        clustered = []
        current_cluster = [levels[0]]
        
        for level in levels[1:]:
            if (level - current_cluster[-1]) / current_cluster[-1] < threshold_pct:
                current_cluster.append(level)
            else:
                clustered.append(np.mean(current_cluster))
                current_cluster = [level]
        clustered.append(np.mean(current_cluster))
        return clustered
    
    resistances = cluster_levels(resistances)
    supports = cluster_levels(supports)
    
    # Filter to levels near current price (within 15%)
    resistances = [r for r in resistances if current_price < r < current_price * 1.15]
    supports = [s for s in supports if current_price * 0.85 < s < current_price]
    
    # Sort and limit
    resistances = sorted(resistances)[:3]
    supports = sorted(supports, reverse=True)[:3]
    
    return {
        'supports': [{'price': s, 'pct': ((s - current_price) / current_price) * 100} for s in supports],
        'resistances': [{'price': r, 'pct': ((r - current_price) / current_price) * 100} for r in resistances]
    }

# ==================== v7.2: SEASONALITY ANALYSIS ====================
@st.cache_data(ttl=3600, show_spinner=False)
def calculate_seasonality_cached(ticker, data_len):
    """Cached seasonality - only recomputes when data length changes"""
    data = get_stock_data(ticker, "1y")
    return calculate_seasonality(data, ticker)

def calculate_seasonality(data, ticker):
    """
    Calculate monthly seasonality patterns from historical data.
    Returns average return by month and other seasonality metrics.
    """
    if len(data) < 252:  # Need at least 1 year
        return None
    
    # Ensure index is datetime
    df = data.copy()
    if not isinstance(df.index, pd.DatetimeIndex):
        return None
    
    # Calculate monthly returns
    df['Month'] = df.index.month
    df['Year'] = df.index.year
    df['Return'] = df['Close'].pct_change()
    
    # Group by month and calculate stats
    monthly_stats = []
    month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
                   'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    
    for month in range(1, 13):
        month_data = df[df['Month'] == month]['Return'].dropna()
        if len(month_data) > 0:
            avg_return = month_data.mean() * 100 * 21  # Approximate monthly return
            win_rate = (month_data > 0).mean() * 100
            monthly_stats.append({
                'month': month,
                'name': month_names[month - 1],
                'avg_return': round(avg_return, 2),
                'win_rate': round(win_rate, 1),
                'positive': avg_return > 0
            })
    
    if not monthly_stats:
        return None
    
    # Find best and worst months
    sorted_by_return = sorted(monthly_stats, key=lambda x: x['avg_return'], reverse=True)
    best_months = sorted_by_return[:3]
    worst_months = sorted_by_return[-3:]
    
    # Current month analysis
    current_month = datetime.now().month
    current_month_data = next((m for m in monthly_stats if m['month'] == current_month), None)
    
    # Determine current seasonality signal
    if current_month_data:
        if current_month_data['avg_return'] > 2:
            seasonality_signal = 'bullish'
            seasonality_text = f"{month_names[current_month-1]} is historically a strong month"
        elif current_month_data['avg_return'] < -2:
            seasonality_signal = 'bearish'
            seasonality_text = f"{month_names[current_month-1]} is historically a weak month"
        else:
            seasonality_signal = 'neutral'
            seasonality_text = f"{month_names[current_month-1]} shows mixed historical performance"
    else:
        seasonality_signal = 'neutral'
        seasonality_text = "Insufficient data for seasonality"
    
    return {
        'monthly_stats': monthly_stats,
        'best_months': best_months,
        'worst_months': worst_months,
        'current_month': current_month_data,
        'signal': seasonality_signal,
        'signal_text': seasonality_text
    }

def create_seasonality_chart(seasonality_data):
    """Create a radar/polar chart showing monthly seasonality"""
    if not seasonality_data:
        return None
    
    stats = seasonality_data['monthly_stats']
    if len(stats) < 12:
        return None
    
    months = [s['name'] for s in stats]
    returns = [s['avg_return'] for s in stats]
    
    # Create bar chart (cleaner than radar for this data)
    colors = [T['green'] if r > 0 else T['red'] for r in returns]
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        x=months,
        y=returns,
        marker_color=colors,
        text=[f"{r:+.1f}%" for r in returns],
        textposition='outside',
        textfont=dict(size=10, color=T['text2']),
        hovertemplate='%{x}: %{y:+.1f}%<extra></extra>'
    ))
    
    # Add zero line
    fig.add_hline(y=0, line_color=T['border'], line_width=1)
    
    # Highlight current month
    current_month_idx = datetime.now().month - 1
    if 0 <= current_month_idx < len(months):
        fig.add_vrect(
            x0=current_month_idx - 0.4, x1=current_month_idx + 0.4,
            fillcolor=T['accent'], opacity=0.15, line_width=0
        )
    
    fig.update_layout(
        height=280,
        margin=dict(l=40, r=20, t=30, b=40),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color=T['text'], family='Inter Tight'),
        xaxis=dict(
            showgrid=False,
            tickfont=dict(size=10, color=T['text2'])
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=T['border'],
            tickfont=dict(size=10, color=T['muted']),
            title=dict(text='Avg Return %', font=dict(size=10, color=T['muted'])),
            zeroline=True,
            zerolinecolor=T['text2']
        ),
        showlegend=False
    )
    
    return fig

def create_price_target_card(target_data, current_price):
    """Create HTML for price target display"""
    if not target_data:
        return "<div>Price targets not available</div>"
    
    return f"""
    <div class='card' style='margin-bottom:16px;'>
        <div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;'>
            <div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:10px;'>Price Targets</div>
            <div style='font-size:0.8rem;color:{T["muted"]};'>Based on {target_data['atr']:.2f} ATR</div>
        </div>
        
        <div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-bottom:16px;'>
            <div style='background:{T["bg"]};padding:12px;border-radius:8px;border-left:3px solid {T["green"]};'>
                <div style='font-size:0.7rem;color:{T["muted"]};text-transform:uppercase;'>{target_data['target_1']['label']}</div>
                <div style='font-family:IBM Plex Mono;font-size:1.2rem;font-weight:700;color:{T["green"]};'>${target_data['target_1']['price']:.2f}</div>
                <div style='font-size:0.75rem;color:{T["text2"]};'>+{target_data['target_1']['pct']:.1f}% • R:R {target_data['target_1']['risk_reward']}</div>
                <div style='font-size:0.7rem;color:{T["muted"]};'>{target_data['target_1']['timeframe']}</div>
            </div>
            <div style='background:{T["bg"]};padding:12px;border-radius:8px;border-left:3px solid {T["accent"]};'>
                <div style='font-size:0.7rem;color:{T["muted"]};text-transform:uppercase;'>{target_data['target_2']['label']}</div>
                <div style='font-family:IBM Plex Mono;font-size:1.2rem;font-weight:700;color:{T["accent"]};'>${target_data['target_2']['price']:.2f}</div>
                <div style='font-size:0.75rem;color:{T["text2"]};'>+{target_data['target_2']['pct']:.1f}% • R:R {target_data['target_2']['risk_reward']}</div>
                <div style='font-size:0.7rem;color:{T["muted"]};'>{target_data['target_2']['timeframe']}</div>
            </div>
            <div style='background:{T["bg"]};padding:12px;border-radius:8px;border-left:3px solid {T["amber"]};'>
                <div style='font-size:0.7rem;color:{T["muted"]};text-transform:uppercase;'>{target_data['target_3']['label']}</div>
                <div style='font-family:IBM Plex Mono;font-size:1.2rem;font-weight:700;color:{T["amber"]};'>${target_data['target_3']['price']:.2f}</div>
                <div style='font-size:0.75rem;color:{T["text2"]};'>+{target_data['target_3']['pct']:.1f}% • R:R {target_data['target_3']['risk_reward']}</div>
                <div style='font-size:0.7rem;color:{T["muted"]};'>{target_data['target_3']['timeframe']}</div>
            </div>
        </div>
        
        <div style='font-weight:600;margin-bottom:8px;color:{T["red"]};'>Stop Loss Levels</div>
        <div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;'>
            <div style='background:rgba(255,71,87,0.1);padding:10px;border-radius:8px;text-align:center;'>
                <div style='font-size:0.7rem;color:{T["muted"]};'>Tight</div>
                <div style='font-family:IBM Plex Mono;font-weight:600;color:{T["red"]};'>${target_data['stop_tight']['price']:.2f}</div>
                <div style='font-size:0.7rem;color:{T["red"]};'>{target_data['stop_tight']['pct']:.1f}%</div>
            </div>
            <div style='background:rgba(255,71,87,0.15);padding:10px;border-radius:8px;text-align:center;border:1px solid {T["red"]};'>
                <div style='font-size:0.7rem;color:{T["muted"]};'>Normal ★</div>
                <div style='font-family:IBM Plex Mono;font-weight:600;color:{T["red"]};'>${target_data['stop_normal']['price']:.2f}</div>
                <div style='font-size:0.7rem;color:{T["red"]};'>{target_data['stop_normal']['pct']:.1f}%</div>
            </div>
            <div style='background:rgba(255,71,87,0.1);padding:10px;border-radius:8px;text-align:center;'>
                <div style='font-size:0.7rem;color:{T["muted"]};'>Wide</div>
                <div style='font-family:IBM Plex Mono;font-weight:600;color:{T["red"]};'>${target_data['stop_wide']['price']:.2f}</div>
                <div style='font-size:0.7rem;color:{T["red"]};'>{target_data['stop_wide']['pct']:.1f}%</div>
            </div>
        </div>
    </div>
    """

@st.cache_data(ttl=300, show_spinner=False)
def create_gauge_chart_cached(value, title, theme_key):
    """Cached gauge - theme_key invalidates on theme change"""
    return create_gauge_chart(value, title)

def create_gauge_chart(value, title, max_val=10, ticker=None, explanation=None):
    """Create an enhanced gauge chart with gradient effect"""
    # Color based on value
    if value >= 7:
        bar_color = T['green']
    elif value >= 4:
        bar_color = T['accent']
    else:
        bar_color = T['red']
    
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        number={'font': {'size': 36, 'color': T['text'], 'family': 'Inter'}, 'suffix': ''},
        gauge={
            'axis': {
                'range': [0, max_val], 
                'tickwidth': 2, 
                'tickcolor': T['border'], 
                'dtick': 2,
                'tickfont': {'size': 10, 'color': T['muted']}
            },
            'bar': {'color': bar_color, 'thickness': 0.3},
            'bgcolor': 'rgba(0,0,0,0)',
            'borderwidth': 0,
            'steps': [
                {'range': [0, max_val*0.3], 'color': f"rgba(239,68,68,0.2)"},
                {'range': [max_val*0.3, max_val*0.7], 'color': f"rgba(148,163,184,0.15)"},
                {'range': [max_val*0.7, max_val], 'color': f"rgba(16,185,129,0.2)"}
            ],
            'threshold': {
                'line': {'color': bar_color, 'width': 3},
                'thickness': 0.8,
                'value': value
            }
        }
    ))
    
    fig.update_layout(
        height=180,
        margin=dict(l=20, r=20, t=50, b=20),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font={'color': T['text'], 'family': 'Inter'},
        title={
            'text': title,
            'font': {'size': 13, 'color': T['muted'], 'family': 'Inter'},
            'x': 0.5,
            'y': 0.92
        }
    )
    
    return fig

def get_indicator_explanation(indicator, value, ticker):
    """Generate contextual explanations for indicators"""
    explanations = {
        'Overall Consensus': {
            'what': 'Combines all technical signals into a single score from 0-10.',
            'context': f"A score of {value} means " + (
                "strong bullish momentum - multiple indicators align positively." if value >= 7 else
                "moderate signals - some positive, some negative indicators." if value >= 4 else
                "weak/bearish signals - caution advised."
            )
        },
        'Technical Analysis': {
            'what': 'Measures momentum indicators like RSI and MACD.',
            'context': f"Score of {value} indicates " + (
                "strong technical setup with bullish momentum." if value >= 7 else
                "neutral technical conditions." if value >= 4 else
                "weak technicals - potential downside risk."
            )
        },
        'Moving Averages': {
            'what': 'Shows if price is above/below key moving averages (20, 50, 200 day).',
            'context': f"Score of {value} means {ticker} is " + (
                "trading above most moving averages - uptrend confirmed." if value >= 7 else
                "mixed - above some MAs, below others." if value >= 4 else
                "below key moving averages - downtrend likely."
            )
        },
        'RSI': {
            'what': 'Relative Strength Index measures momentum on a 0-100 scale.',
            'context': f"RSI of {value:.1f} for {ticker} is " + (
                "oversold (<30) - potential bounce opportunity." if value < 30 else
                "overbought (>70) - may see pullback." if value > 70 else
                "neutral - no extreme momentum."
            )
        },
        'MACD': {
            'what': 'Moving Average Convergence Divergence shows trend momentum.',
            'context': f"MACD for {ticker} is " + (
                "bullish - momentum is positive." if value and value > 0 else
                "bearish - momentum is negative."
            )
        },
        'ADX': {
            'what': 'Average Directional Index measures trend strength (not direction).',
            'context': f"ADX of {value:.1f} indicates " + (
                "strong trend - good for trend-following strategies." if value > 25 else
                "weak trend - choppy/sideways market."
            )
        },
        'Stochastic': {
            'what': 'Compares closing price to price range over time.',
            'context': f"Stochastic of {value:.1f} is " + (
                "oversold - potential reversal up." if value < 20 else
                "overbought - potential reversal down." if value > 80 else
                "neutral zone."
            )
        },
        'Volume Ratio': {
            'what': 'Current volume compared to 20-day average.',
            'context': f"Volume at {value:.1f}x average " + (
                "shows high interest - confirms price move." if value > 1.5 else
                "is normal - no unusual activity."
            )
        },
        'ATR': {
            'what': 'Average True Range measures volatility in dollar terms.',
            'context': f"ATR of ${value:.2f} means {ticker} typically moves this much per day. Use for stop-loss sizing."
        }
    }
    return explanations.get(indicator, {'what': 'Technical indicator', 'context': 'Helps analyze price action.'})

def generate_analysis_text(ticker, analysis, overview):
    """Generate detailed analysis text paragraphs"""
    ind = analysis.get('indicators', {})
    score = analysis.get('score', 5)
    
    # Trend analysis
    trend = "bullish" if ind.get('above_sma_50') else "bearish"
    trend_strength = "strong" if ind.get('above_sma_20') and ind.get('above_sma_50') else "weak" if not ind.get('above_sma_20') and not ind.get('above_sma_50') else "mixed"
    
    # RSI analysis
    rsi = ind.get('rsi', 50)
    if rsi < 30: rsi_text = f"RSI at {rsi:.1f} indicates oversold conditions, suggesting potential buying opportunity"
    elif rsi > 70: rsi_text = f"RSI at {rsi:.1f} indicates overbought conditions, suggesting caution"
    else: rsi_text = f"RSI at {rsi:.1f} is in neutral territory"
    
    # MACD analysis
    macd = ind.get('macd', 0)
    macd_sig = ind.get('macd_signal', 0)
    if macd and macd_sig:
        macd_text = "MACD is above signal line, indicating bullish momentum" if macd > macd_sig else "MACD is below signal line, indicating bearish momentum"
    else:
        macd_text = "MACD analysis unavailable"
    
    # Volume analysis
    vol_ratio = ind.get('volume_ratio', 1)
    vol_text = f"Volume is {vol_ratio:.1f}x the 20-day average" + (", showing strong interest" if vol_ratio > 1.5 else "")
    
    # Compile
    technical_text = f"""
    **{ticker}** is currently showing a **{trend}** technical setup with **{trend_strength}** momentum.
    
    **Momentum Analysis:** {rsi_text}. {macd_text}.
    
    **Trend Analysis:** The stock is trading {'above' if ind.get('above_sma_20') else 'below'} its 20-day SMA 
    and {'above' if ind.get('above_sma_50') else 'below'} its 50-day SMA. 
    {'This alignment supports the bullish case.' if trend_strength == 'strong' and trend == 'bullish' else 'This suggests caution is warranted.' if trend_strength == 'strong' and trend == 'bearish' else 'Mixed signals suggest waiting for confirmation.'}
    
    **Volume Analysis:** {vol_text}.
    """
    
    return technical_text.strip()

# ==================== MULTI-TIMEFRAME ANALYSIS ====================
@st.cache_data(ttl=300, show_spinner=False)
def calculate_weekly_data_cached(ticker, data_len):
    """Cached weekly resampling - expensive pandas operation"""
    data = get_stock_data(ticker, "1y")
    return calculate_weekly_data(data)

def calculate_weekly_data(daily_data):
    """Convert daily data to weekly for multi-timeframe analysis"""
    if daily_data.empty:
        return pd.DataFrame()
    
    weekly = daily_data.resample('W').agg({
        'Open': 'first',
        'High': 'max',
        'Low': 'min',
        'Close': 'last',
        'Volume': 'sum'
    }).dropna()
    
    # Add indicators
    if len(weekly) >= 20:
        weekly['SMA_20'] = weekly['Close'].rolling(20).mean()
    if len(weekly) >= 50:
        weekly['SMA_50'] = weekly['Close'].rolling(50).mean()
    if len(weekly) >= 14:
        delta = weekly['Close'].diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        weekly['RSI'] = 100 - (100 / (1 + rs))
    
    return weekly

def get_timeframe_alignment(daily_data, weekly_data):
    """Check if daily and weekly trends are aligned"""
    alignment = {'daily': {}, 'weekly': {}, 'aligned': False, 'strength': 'weak'}
    
    if daily_data.empty or len(daily_data) < 50:
        return alignment
    
    # Daily trend
    daily_close = daily_data['Close'].iloc[-1]
    daily_sma20 = daily_data['SMA_20'].iloc[-1] if 'SMA_20' in daily_data.columns else None
    daily_sma50 = daily_data['SMA_50'].iloc[-1] if 'SMA_50' in daily_data.columns else None
    daily_rsi = daily_data['RSI'].iloc[-1] if 'RSI' in daily_data.columns else 50
    
    alignment['daily'] = {
        'trend': 'bullish' if daily_sma20 and daily_close > daily_sma20 else 'bearish',
        'above_sma20': daily_sma20 and daily_close > daily_sma20,
        'above_sma50': daily_sma50 and daily_close > daily_sma50,
        'rsi': daily_rsi
    }
    
    # Weekly trend
    if not weekly_data.empty and len(weekly_data) >= 20:
        weekly_close = weekly_data['Close'].iloc[-1]
        weekly_sma20 = weekly_data['SMA_20'].iloc[-1] if 'SMA_20' in weekly_data.columns else None
        weekly_rsi = weekly_data['RSI'].iloc[-1] if 'RSI' in weekly_data.columns else 50
        
        alignment['weekly'] = {
            'trend': 'bullish' if weekly_sma20 and weekly_close > weekly_sma20 else 'bearish',
            'above_sma20': weekly_sma20 and weekly_close > weekly_sma20,
            'rsi': weekly_rsi
        }
        
        # Check alignment
        if alignment['daily']['trend'] == alignment['weekly']['trend']:
            alignment['aligned'] = True
            if alignment['daily']['above_sma50'] and alignment['weekly']['above_sma20']:
                alignment['strength'] = 'strong'
            else:
                alignment['strength'] = 'moderate'
    
    return alignment

@st.cache_data(ttl=3600, show_spinner=False)
def calculate_pivot_points(high, low, close):
    """Calculate Classic, Fibonacci, and Woodie pivot points"""
    pp = (high + low + close) / 3
    
    pivots = {
        'classic': {
            'PP': pp,
            'R1': (2 * pp) - low,
            'R2': pp + (high - low),
            'R3': high + 2 * (pp - low),
            'S1': (2 * pp) - high,
            'S2': pp - (high - low),
            'S3': low - 2 * (high - pp)
        },
        'fibonacci': {
            'PP': pp,
            'R1': pp + 0.382 * (high - low),
            'R2': pp + 0.618 * (high - low),
            'R3': pp + 1.000 * (high - low),
            'S1': pp - 0.382 * (high - low),
            'S2': pp - 0.618 * (high - low),
            'S3': pp - 1.000 * (high - low)
        },
        'woodie': {
            'PP': (high + low + 2 * close) / 4,
            'R1': (2 * ((high + low + 2 * close) / 4)) - low,
            'R2': ((high + low + 2 * close) / 4) + (high - low),
            'S1': (2 * ((high + low + 2 * close) / 4)) - high,
            'S2': ((high + low + 2 * close) / 4) - (high - low)
        }
    }
    
    return pivots

# ==================== PERSISTENT STATE HELPERS (v9.1) ====================
# All writes go to SQLite via db.* — session_state is just a read cache per rerun.

def track_signal(signal_data):
    """Add a signal to tracking history → persisted in DB."""
    db.add_signal(_uid, signal_data)
    st.session_state.signal_history = db.get_signal_history(_uid)

def update_signal_results():
    """Update signal results based on current prices → writes to DB."""
    for sig in st.session_state.signal_history:
        if sig['status'] == 'active':
            try:
                current_quote = get_quote(sig['ticker'])
                current_price = current_quote.get('price', 0)
                entry  = sig.get('entry', 0)
                target = sig.get('target_1', entry * 1.05)
                stop   = sig.get('stop_loss', entry * 0.95)
                if current_price >= target:
                    db.update_signal(sig['id'], 'closed', 'win', current_price)
                elif current_price <= stop:
                    db.update_signal(sig['id'], 'closed', 'loss', current_price)
            except:
                pass
    st.session_state.signal_history = db.get_signal_history(_uid)


# ==================== PICKS PERFORMANCE TRACKING (v9.1) ====================

def log_pick_to_performance(ticker, source, signal, target, stop, price, timeframe="1-2 weeks",
                            score=None, sector=None):
    """Log a pick with benchmarks + market context for engine analytics."""
    spy = get_quote("SPY")
    qqq = get_quote("QQQ")
    dow = get_quote("DIA")
    vix_data = get_vix()
    vix = vix_data.get('price', 0) if isinstance(vix_data, dict) else 0
    # Determine market regime from VIX + SPY trend
    spy_chg = spy.get('change_pct', 0)
    if vix > 30:            regime = 'volatile'
    elif vix > 20:          regime = 'bear' if spy_chg < 0 else 'neutral'
    elif spy_chg > 0.5:     regime = 'bull'
    elif spy_chg < -0.5:    regime = 'bear'
    else:                   regime = 'neutral'

    pid = db.log_pick(
        _uid, ticker, source, signal, target, stop, price, timeframe,
        spy.get('price', 0), qqq.get('price', 0), dow.get('price', 0)
    )
    # Enrich with market context
    db.log_pick_context(pid, vix=vix, market_regime=regime,
                        score=score, sector=sector,
                        spy_day_pct=spy_chg)
    st.session_state.picks_performance = db.get_picks_performance(_uid)
    return pid

def update_picks_performance():
    """Refresh all active picks with live prices → writes back to DB."""
    picks = db.get_picks_performance(_uid)
    spy = get_quote("SPY")
    qqq = get_quote("QQQ")
    dow = get_quote("DIA")
    for pick in picks:
        if pick['status'] != 'active':
            continue
        try:
            q       = get_quote(pick['ticker'])
            current = q.get('price', 0)
            if not current:
                continue
            entry = pick['entry_price'] or 0
            cur_pct  = ((current - entry) / entry * 100) if entry > 0 else 0
            spy_base = pick.get('spy_price_at_pick') or 0
            qqq_base = pick.get('qqq_price_at_pick') or 0
            dow_base = pick.get('dow_price_at_pick') or 0
            spy_now  = spy.get('price', 0)
            qqq_now  = qqq.get('price', 0)
            dow_now  = dow.get('price', 0)
            spy_pct  = ((spy_now - spy_base) / spy_base * 100) if spy_base > 0 else 0
            qqq_pct  = ((qqq_now - qqq_base) / qqq_base * 100) if qqq_base > 0 else 0
            dow_pct  = ((dow_now - dow_base) / dow_base * 100) if dow_base > 0 else 0

            updates = dict(
                current_price=current, current_pct=cur_pct,
                spy_current=spy_now, qqq_current=qqq_now, dow_current=dow_now,
                spy_pct=spy_pct, qqq_pct=qqq_pct, dow_pct=dow_pct
            )
            # Auto-close on target / stop hit
            if pick.get('target') and current >= pick['target']:
                db.close_pick(pick['id'], current, 'win')
            elif pick.get('stop') and current <= pick['stop']:
                db.close_pick(pick['id'], current, 'loss')
            else:
                db.update_pick(pick['id'], **updates)
        except:
            pass
    st.session_state.picks_performance = db.get_picks_performance(_uid)

def get_performance_stats():
    """Calculate aggregate performance stats vs benchmarks."""
    picks = st.session_state.picks_performance
    if not picks:
        return None
    closed = [p for p in picks if p['status'] == 'closed']
    active = [p for p in picks if p['status'] == 'active']
    wins   = [p for p in closed if p.get('outcome') == 'win']
    losses = [p for p in closed if p.get('outcome') == 'loss']

    def _pct(p):
        if p.get('current_pct') is not None:
            return p['current_pct']
        ep = p.get('exit_price')
        ep_base = p.get('entry_price')
        if ep is not None and ep_base:
            return (ep / ep_base * 100) - 100
        return None
    all_pcts = [v for p in picks for v in [_pct(p)] if v is not None]
    spy_pcts = [p['spy_pct'] for p in picks if p.get('spy_pct') is not None]
    qqq_pcts = [p['qqq_pct'] for p in picks if p.get('qqq_pct') is not None]
    dow_pcts = [p['dow_pct'] for p in picks if p.get('dow_pct') is not None]
    # By source breakdown
    ai_picks   = [p for p in picks if p.get('source') == 'ai_picks']
    sig_picks  = [p for p in picks if p.get('source') == 'swing_signals']
    ai_pcts    = [v for p in ai_picks  for v in [_pct(p)] if v is not None]
    sig_pcts   = [v for p in sig_picks for v in [_pct(p)] if v is not None]
    closed_active_pcts = [v for p in active for v in [_pct(p)] if v is not None]
    total_gain = sum(all_pcts)  # rough sum for "total alpha generated"

    return {
        'total':         len(picks),
        'active':        len(active),
        'closed':        len(closed),
        'wins':          len(wins),
        'losses':        len(losses),
        'win_rate':      len(wins) / len(closed) * 100 if closed else 0,
        'avg_pct':       float(np.mean(all_pcts)) if all_pcts else 0,
        'total_gain':    total_gain,
        'avg_spy':       float(np.mean(spy_pcts)) if spy_pcts else 0,
        'avg_qqq':       float(np.mean(qqq_pcts)) if qqq_pcts else 0,
        'avg_dow':       float(np.mean(dow_pcts)) if dow_pcts else 0,
        'alpha_vs_spy':  (float(np.mean(all_pcts)) - float(np.mean(spy_pcts))) if all_pcts and spy_pcts else 0,
        'alpha_vs_qqq':  (float(np.mean(all_pcts)) - float(np.mean(qqq_pcts))) if all_pcts and qqq_pcts else 0,
        'alpha_vs_dow':  (float(np.mean(all_pcts)) - float(np.mean(dow_pcts))) if all_pcts and dow_pcts else 0,
        'best_pick':     max(picks, key=lambda p: p.get('current_pct') or 0, default=None),
        'worst_pick':    min(picks, key=lambda p: p.get('current_pct') or 0, default=None),
        'ai_avg':        float(np.mean(ai_pcts))  if ai_pcts  else None,
        'sig_avg':       float(np.mean(sig_pcts)) if sig_pcts else None,
        'ai_picks':      ai_picks,
        'sig_picks':     sig_picks,
        'active_open_pct': float(np.mean(closed_active_pcts)) if closed_active_pcts else 0,
    }

@st.cache_data(ttl=300, show_spinner=False)
def get_portfolio_chart_data(portfolio_key):
    """30-day portfolio value history for the chart."""
    portfolio = db.get_portfolio(_uid)
    if not portfolio:
        return None
    data_by_ticker = {}
    for pos in portfolio:
        d = get_stock_data(pos['ticker'], '1mo')
        if not d.empty:
            data_by_ticker[pos['ticker']] = (d['Close'], pos['shares'])
    if not data_by_ticker:
        return None
    all_dates = None
    for ticker, (series, _) in data_by_ticker.items():
        all_dates = series.index if all_dates is None else all_dates.intersection(series.index)
    if all_dates is None or len(all_dates) == 0:
        return None
    portfolio_values = pd.Series(0.0, index=all_dates)
    for ticker, (series, shares) in data_by_ticker.items():
        portfolio_values += series.reindex(all_dates).ffill() * shares
    return portfolio_values




# ==================== PROFILE MANAGER (v9.3) ====================
def render_profile_manager():
    """Full-screen profile selection / creation screen."""
    T = THEMES[st.session_state.theme]
    c_bg = T['bg']; c_card = T['card']; c_card2 = T['card2']
    c_acc = T['accent']; c_g = T['green']; c_r = T['red']
    c_t = T['text']; c_t2 = T['text2']; c_m = T['muted']
    c_b = T['border']; c_amb = T['amber']

    users = db.list_users()

    st.markdown("""
    <style>
    [data-testid="stSidebar"] { display: none !important; }
    [data-testid="collapsedControl"] { display: none !important; }
    .main .block-container { padding: 0 !important; max-width: 100% !important; }
    </style>
    """, unsafe_allow_html=True)

    # Header
    st.markdown(
        f"<div style='background:{c_card};border-bottom:1px solid {c_b};"
        f"padding:16px 32px;display:flex;align-items:center;justify-content:space-between;'>"
        f"<div style='display:flex;align-items:center;gap:10px;'>"
        f"<svg width='28' height='28' viewBox='0 0 72 72' fill='none'>"
        f"<polygon points='36,4 64,20 64,52 36,68 8,52 8,20' fill='none' stroke='{c_acc}' stroke-width='2.5'/>"
        f"<text x='22' y='49' font-family='IBM Plex Mono' font-size='30' font-weight='700' fill='{c_acc}'>B</text>"
        f"<circle cx='52' cy='19' r='6' fill='{c_amb}'/>"
        f"</svg>"
        f"<span style='font-family:IBM Plex Mono,monospace;font-size:1rem;font-weight:700;color:{c_t};'>"
        f"ButterTrade <span style='color:{c_acc};'>Pro</span></span>"
        f"</div>"
        f"<span style='font-size:0.75rem;color:{c_m};font-family:IBM Plex Mono,monospace;'>Select Profile</span>"
        f"</div>",
        unsafe_allow_html=True
    )

    # Center wrapper
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        st.markdown(f"""
        <div style='text-align:center;padding:32px 0 20px;'>
          <div style='font-size:1.4rem;font-weight:700;color:{c_t};
                      font-family:IBM Plex Mono,monospace;margin-bottom:6px;'>
            Who's Trading?
          </div>
          <div style='font-size:0.85rem;color:{c_t2};'>Select your profile to continue</div>
        </div>
        """, unsafe_allow_html=True)

        # ── Existing user cards ───────────────────────────────────────────
        for u in users:
            uid   = u['id']
            name  = u.get('display_name') or u['username']
            uname = u['username']
            has_pin = bool(u.get('pin_hash'))
            last  = u.get('last_seen', '')[:10] if u.get('last_seen') else 'Never'

            # Avatar initials
            initials = name[:2].upper()

            with st.container():
                _pm_hash = sum(ord(c) for c in name) % 6
                _pm_grads = [
                    (c_acc, c_g), (c_g, c_acc), ('#A855F7', c_acc),
                    (c_amb, c_r), (c_acc, '#A855F7'), (c_g, c_amb),
                ]
                _pm_g1, _pm_g2 = _pm_grads[_pm_hash]
                st.markdown(
                    f"<div style='background:linear-gradient(135deg,{c_card}F8,{c_card2}EE);"
                    f"border:1px solid {c_b};border-radius:14px;padding:16px 20px;"
                    f"margin-bottom:10px;display:flex;align-items:center;gap:14px;"
                    f"position:relative;overflow:hidden;'>"
                    f"<div style='position:absolute;top:0;right:0;width:80px;height:80px;"
                    f"background:radial-gradient(circle,{_pm_g1}15,transparent);border-radius:50%;'></div>"
                    f"<div style='width:48px;height:48px;border-radius:13px;flex-shrink:0;"
                    f"background:linear-gradient(135deg,{_pm_g1},{_pm_g2});"
                    f"display:flex;align-items:center;justify-content:center;"
                    f"font-family:IBM Plex Mono,monospace;font-weight:700;"
                    f"font-size:1.1rem;color:#fff;box-shadow:0 6px 18px {_pm_g1}44;'>{initials}</div>"
                    f"<div style='flex:1;'>"
                    f"<div style='font-weight:700;color:{c_t};font-size:1rem;'>{name}</div>"
                    f"<div style='font-size:0.7rem;color:{c_m};margin-top:3px;'>"
                    f"@{uname} &nbsp;·&nbsp; Last seen: {last}"
                    f"{'&nbsp;·&nbsp; 🔒 PIN' if has_pin else ''}"
                    f"</div></div></div>",
                    unsafe_allow_html=True
                )

                if has_pin:
                    pin_key = f"pin_{uid}"
                    pin_val = st.text_input(f"PIN for {name}", type="password",
                                            key=pin_key, label_visibility="collapsed",
                                            placeholder=f"Enter PIN for {name}")
                    enter_col, _ = st.columns([1, 2])
                    with enter_col:
                        if st.button(f"Enter as {name}", key=f"enter_{uid}", use_container_width=True):
                            if db.verify_pin(uid, pin_val):
                                _load_user_into_session(uid)
                                st.session_state.show_profile_mgr = False
                                st.session_state.show_landing = False
                                st.rerun()
                            else:
                                st.error("Incorrect PIN")
                else:
                    if st.button(f"▶  Enter as {name}", key=f"enter_{uid}", use_container_width=True):
                        _load_user_into_session(uid)
                        st.session_state.show_profile_mgr = False
                        st.session_state.show_landing = False
                        st.rerun()

            st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)

        st.markdown("<hr style='margin:24px 0;'>", unsafe_allow_html=True)

        # ── Create new profile ────────────────────────────────────────────
        st.markdown(
            f"<div style='font-size:0.7rem;font-weight:700;color:{c_m};"
            f"text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;'>"
            f"Create New Profile</div>",
            unsafe_allow_html=True
        )
        np_col1, np_col2 = st.columns(2)
        with np_col1:
            new_name = st.text_input("Display Name", placeholder="e.g. Anthony", key="new_profile_name")
        with np_col2:
            new_user = st.text_input("Username", placeholder="e.g. anthony", key="new_profile_user")
        pin_col1, pin_col2 = st.columns(2)
        with pin_col1:
            new_pin  = st.text_input("PIN (optional)", type="password",
                                     placeholder="Leave blank for no PIN", key="new_profile_pin")
        with pin_col2:
            st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
            if st.button("✚  Create Profile", key="create_profile_btn", use_container_width=True):
                if not new_name.strip() or not new_user.strip():
                    st.error("Display name and username are required.")
                elif db.get_user_by_username(new_user.strip()):
                    st.error(f"Username '{new_user.strip()}' is already taken.")
                else:
                    nu = db.create_user(new_user.strip(), new_name.strip(), new_pin)
                    _ensure_user_defaults(nu['id'])
                    _load_user_into_session(nu['id'])
                    st.session_state.show_profile_mgr = False
                    st.session_state.show_landing = False
                    st.success(f"Profile '{new_name}' created!")
                    st.rerun()

        # Back button if there are existing users
        if users:
            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
            if st.button("← Back to App", key="profile_back", use_container_width=True):
                st.session_state.show_profile_mgr = False
                st.rerun()


# ==================== LANDING PAGE (v9.2) ====================
def render_landing_page():
    """Full-screen landing page shown on first visit."""
    T = THEMES[st.session_state.theme]

    # ── Pre-extract ALL color values so they can be used safely in HTML strings ──
    c_bg      = T['bg']
    c_card    = T['card']
    c_card2   = T['card2']
    c_accent  = T['accent']
    c_green   = T['green']
    c_red     = T['red']
    c_text    = T['text']
    c_text2   = T['text2']
    c_muted   = T['muted']
    c_border  = T['border']
    c_amber   = T['amber']

    # ── Live market data ──────────────────────────────────────────────────────
    try:
        indices  = get_indices()
        spy_q    = get_quote("SPY")
        vix_d    = get_vix()
        spy_chg  = spy_q.get("change_pct", 0)
        vix_val  = vix_d.get("price", 0)
        is_open  = 9 <= datetime.now().hour < 16
        mkt_lbl  = "MARKET OPEN" if is_open else "AFTER HOURS"
        mkt_clr  = c_green if is_open else c_amber
    except:
        spy_chg, vix_val = 0, 0
        mkt_lbl, mkt_clr = "MARKETS", c_accent
        indices = []

    spy_c = c_green if spy_chg >= 0 else c_red
    vix_c = c_red   if vix_val  > 25 else c_green
    spy_chg_str = f"{spy_chg:+.2f}%"
    vix_str     = f"{vix_val:.1f}"

    # ── Index stat boxes ──────────────────────────────────────────────────────
    index_boxes = ""
    for idx in (indices[:4] if indices else []):
        chg  = idx.get('change_pct', 0)
        cc   = c_green if chg >= 0 else c_red
        name = idx.get('name', '').split()[0]
        chg_str = f"{chg:+.2f}%"
        index_boxes += (
            f"<div style='flex:1;padding:12px;background:{c_card};text-align:center;"
            f"border-right:1px solid {c_border};'>"
            f"<div style='font-family:IBM Plex Mono,monospace;font-size:0.85rem;"
            f"font-weight:700;color:{cc};'>{chg_str}</div>"
            f"<div style='font-size:0.58rem;color:{c_muted};text-transform:uppercase;"
            f"letter-spacing:0.1em;margin-top:3px;'>{name}</div>"
            f"</div>"
        )
    # VIX box
    index_boxes += (
        f"<div style='flex:1;padding:12px;background:{c_card};text-align:center;'>"
        f"<div style='font-family:IBM Plex Mono,monospace;font-size:0.85rem;"
        f"font-weight:700;color:{vix_c};'>{vix_str}</div>"
        f"<div style='font-size:0.58rem;color:{c_muted};text-transform:uppercase;"
        f"letter-spacing:0.1em;margin-top:3px;'>VIX</div>"
        f"</div>"
    )

    # ── Feature pills ─────────────────────────────────────────────────────────
    pills = ['AI Stock Analysis', 'Signal Scanner', 'Portfolio Tracker',
             'Performance vs S&P 500', 'Congress Trades', 'Budget Advisor']
    feature_pills = "".join(
        f"<div style='padding:5px 14px;background:{c_card};border:1px solid {c_border};"
        f"border-radius:20px;font-size:0.7rem;color:{c_text2};letter-spacing:0.05em;'>{p}</div>"
        for p in pills
    )

    # ── Inject sidebar-hide CSS ───────────────────────────────────────────────
    st.markdown("""
    <style>
    [data-testid="stSidebar"] { display: none !important; }
    [data-testid="collapsedControl"] { display: none !important; }
    .main .block-container { padding: 0 !important; max-width: 100% !important; }
    </style>
    """, unsafe_allow_html=True)

    # ── Top bar ───────────────────────────────────────────────────────────────
    st.markdown(
        f"<div style='position:fixed;top:0;left:0;right:0;z-index:999;"
        f"display:flex;justify-content:space-between;align-items:center;"
        f"padding:12px 32px;border-bottom:1px solid {c_border};"
        f"background:{c_card};'>"
        # Logo mark (small)
        f"<div style='display:flex;align-items:center;gap:10px;'>"
        f"<svg width='28' height='28' viewBox='0 0 72 72' fill='none'>"
        f"<polygon points='36,4 64,20 64,52 36,68 8,52 8,20' fill='none' stroke='{c_accent}' stroke-width='2.5' opacity='0.8'/>"
        f"<polygon points='36,14 56,26 56,50 36,62 16,50 16,26' fill='{c_card2}' stroke='{c_accent}' stroke-width='1' opacity='0.4'/>"
        f"<text x='22' y='49' font-family='IBM Plex Mono' font-size='30' font-weight='700' fill='{c_accent}'>B</text>"
        f"<circle cx='52' cy='19' r='6' fill='{c_amber}'/>"
        f"</svg>"
        f"<div>"
        f"<div style='font-family:IBM Plex Mono,monospace;font-size:0.95rem;font-weight:700;color:{c_text};'>"
        f"ButterTrade <span style='color:{c_accent};'>Pro</span></div>"
        f"<div style='font-size:0.58rem;color:{c_muted};text-transform:uppercase;letter-spacing:0.12em;'>Institutional Analysis</div>"
        f"</div></div>"
        # Market status
        f"<div style='display:flex;align-items:center;gap:20px;font-family:IBM Plex Mono,monospace;"
        f"font-size:0.73rem;color:{c_text2};'>"
        f"<span><span class='bt-live-dot'></span>"
        f"<span style='color:{mkt_clr};font-weight:600;'>{mkt_lbl}</span></span>"
        f"<span>SPY <strong style='color:{spy_c};'>{spy_chg_str}</strong></span>"
        f"<span>VIX <strong style='color:{vix_c};'>{vix_str}</strong></span>"
        f"</div></div>",
        unsafe_allow_html=True
    )

    # ── Hero section ──────────────────────────────────────────────────────────
    st.markdown(
        f"<div style='min-height:100vh;display:flex;flex-direction:column;"
        f"align-items:center;justify-content:center;"
        f"background:radial-gradient(ellipse at 30% 20%,rgba(45,125,210,0.08) 0%,transparent 60%),"
        f"radial-gradient(ellipse at 70% 80%,rgba(212,160,23,0.05) 0%,transparent 50%),"
        f"{c_bg};position:relative;overflow:hidden;padding-top:60px;'>"
        # Grid dots
        f"<div style='position:absolute;inset:0;pointer-events:none;"
        f"background-image:linear-gradient(rgba(45,125,210,0.03) 1px,transparent 1px),"
        f"linear-gradient(90deg,rgba(45,125,210,0.03) 1px,transparent 1px);"
        f"background-size:48px 48px;'></div>"
        # Content wrapper
        f"<div style='text-align:center;z-index:1;padding:40px 24px 140px;max-width:680px;width:100%;'>"
        # Big SVG logo
        f"<div class='bt-hero-logo' style='margin-bottom:24px;display:flex;justify-content:center;'>"
        f"<svg width='96' height='96' viewBox='0 0 72 72' fill='none'>"
        f"<polygon points='36,4 64,20 64,52 36,68 8,52 8,20' fill='none' stroke='{c_accent}' stroke-width='2.5' opacity='0.8'/>"
        f"<polygon points='36,14 56,26 56,50 36,62 16,50 16,26' fill='{c_card}' stroke='{c_accent}' stroke-width='1' opacity='0.5'/>"
        f"<text x='22' y='49' font-family='IBM Plex Mono' font-size='30' font-weight='700' fill='{c_accent}'>B</text>"
        f"<circle cx='52' cy='19' r='6' fill='{c_amber}'/>"
        f"<rect x='13' y='36' width='4' height='8' fill='{c_green}' rx='1'/>"
        f"<line x1='15' y1='33' x2='15' y2='36' stroke='{c_green}' stroke-width='1.2'/>"
        f"<line x1='15' y1='44' x2='15' y2='47' stroke='{c_green}' stroke-width='1.2'/>"
        f"<rect x='20' y='32' width='4' height='10' fill='{c_green}' rx='1'/>"
        f"<line x1='22' y1='29' x2='22' y2='32' stroke='{c_green}' stroke-width='1.2'/>"
        f"<line x1='22' y1='42' x2='22' y2='45' stroke='{c_green}' stroke-width='1.2'/>"
        f"</svg></div>"
        # Title
        f"<div class='bt-hero-title'>"
        f"<h1 style='font-family:IBM Plex Mono,monospace;"
        f"font-size:clamp(1.8rem,4.5vw,3rem);font-weight:700;color:{c_text};"
        f"letter-spacing:-0.04em;line-height:1.15;margin:0 0 14px;'>"
        f"Institutional-Grade<br>"
        f"<span style='color:{c_accent};'>Trading Intelligence</span>"
        f"</h1></div>"
        # Subtitle
        f"<div class='bt-hero-sub'>"
        f"<p style='font-size:1rem;color:{c_text2};line-height:1.75;"
        f"margin:0 auto 32px;max-width:500px;'>"
        f"AI-powered analysis, real-time signals, portfolio tracking, "
        f"and performance benchmarking — built for traders who think like professionals."
        f"</p></div>"
        # Index strip
        f"<div class='bt-hero-stats' style='display:flex;gap:1px;margin-bottom:40px;"
        f"border:1px solid {c_border};border-radius:4px;overflow:hidden;'>"
        f"{index_boxes}"
        f"</div>"
        f"</div>"
        # Feature pills (bottom)
        f"<div style='position:absolute;bottom:28px;left:0;right:0;"
        f"display:flex;justify-content:center;gap:10px;flex-wrap:wrap;padding:0 24px;'>"
        f"{feature_pills}"
        f"</div>"
        f"</div>",
        unsafe_allow_html=True
    )

    # ── CTA button (must be real Streamlit widget) ────────────────────────────
    _, cta_col, _ = st.columns([1, 1.6, 1])
    with cta_col:
        if st.button("🧈  Enter ButterTrade Pro", key="landing_enter", use_container_width=True):
            st.session_state.show_landing = False
            st.rerun()
        st.markdown(
            f"<div style='text-align:center;font-size:0.68rem;color:{c_muted};"
            f"margin-top:6px;font-family:IBM Plex Mono,monospace;'>"
            f"Your data is stored locally &nbsp;&middot;&nbsp; No tracking &nbsp;&middot;&nbsp; No ads"
            f"</div>",
            unsafe_allow_html=True
        )


# ==================== LANDING GATE ====================
# Profile manager takes priority — switch profiles
if st.session_state.get('show_profile_mgr', False):
    render_profile_manager()
    st.stop()

# Landing page on first visit
if st.session_state.get('show_landing', True):
    render_landing_page()
    st.stop()

# ==================== SIDEBAR ====================
with st.sidebar:
    # Brand header with SVG butter logo
    _bt_svg = f"""<svg width="28" height="28" viewBox="0 0 72 72" fill="none">
      <polygon points="36,4 64,20 64,52 36,68 8,52 8,20"
               fill="none" stroke="{T['accent']}" stroke-width="2.5" opacity="0.8"/>
      <polygon points="36,14 56,26 56,50 36,62 16,50 16,26"
               fill="{T['card2']}" stroke="{T['accent']}" stroke-width="1" opacity="0.5"/>
      <text x="22" y="49" font-family="IBM Plex Mono" font-size="30"
            font-weight="700" fill="{T['accent']}">B</text>
      <circle cx="52" cy="19" r="6" fill="{T['amber']}"/>
    </svg>"""
    st.markdown(f"""
    <div style='padding: 14px 16px; border-bottom: 1px solid {T["border"]};'>
        <div style='display: flex; align-items: center; gap: 10px;'>
            {_bt_svg}
            <div>
                <div style='font-size: 0.9rem; font-weight: 700; color: {T["text"]};
                            font-family: IBM Plex Mono, monospace; letter-spacing: -0.02em;'>
                    ButterTrade <span style='color:{T["accent"]};'>Pro</span>
                </div>
                <div style='font-size: 0.58rem; color: {T["muted"]};
                            letter-spacing: 0.12em; text-transform: uppercase;'>v9.3 · Profiles</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Active profile badge — premium glass card
    _active_user = db.get_user(_uid)
    _uname = _active_user.get('display_name') or _active_user.get('username', 'User') if _active_user else 'User'
    _initials = _uname[:2].upper()
    _all_users = db.list_users()
    _user_count = len(_all_users)
    _uid_hash = sum(ord(c) for c in _uname) % 6
    _grad_pairs = [
        (T['accent'], T['green']),
        (T['green'],  T['accent']),
        ('#A855F7',   T['accent']),
        (T['amber'],  T['red']),
        (T['accent'], '#A855F7'),
        (T['green'],  T['amber']),
    ]
    _g1, _g2 = _grad_pairs[_uid_hash]
    st.markdown(
        f"<div style='padding:12px 14px;border-bottom:1px solid {T['border']};"
        f"background:linear-gradient(135deg,{T['card2']},{T['card']});'>"
        f"<div style='display:flex;align-items:center;gap:10px;'>"
        f"<div style='width:36px;height:36px;border-radius:10px;flex-shrink:0;"
        f"background:linear-gradient(135deg,{_g1},{_g2});"
        f"display:flex;align-items:center;justify-content:center;"
        f"font-size:0.75rem;font-weight:700;color:#fff;"
        f"font-family:IBM Plex Mono,monospace;"
        f"box-shadow:0 4px 12px {_g1}44;'>{_initials}</div>"
        f"<div style='flex:1;min-width:0;'>"
        f"<div style='font-size:0.82rem;font-weight:700;color:{T['text']};"
        f"white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'>{_uname}</div>"
        f"<div style='font-size:0.62rem;color:{T['muted']};margin-top:1px;'>"
        f"{_user_count} profile{'s' if _user_count != 1 else ''} available</div>"
        f"</div></div></div>",
        unsafe_allow_html=True
    )
    if st.button("⇄  Switch / Add Profile", key="sidebar_switch_profile", use_container_width=True):
        st.session_state.show_profile_mgr = True
        st.rerun()

    # Search
    st.markdown(f"<div style='padding: 10px 12px 6px;'>", unsafe_allow_html=True)
    search = st.text_input("", placeholder="Search symbols...", key="search", label_visibility="collapsed")
    if search:
        st.session_state.ticker = search.upper()
        st.session_state.page = 'stock'
    st.markdown("</div>", unsafe_allow_html=True)
    
    # Navigation - no emojis, clean left-border style
    st.markdown(f"<div style='font-size:0.6rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;padding:8px 16px 4px;font-weight:600;'>Navigation</div>", unsafe_allow_html=True)
    
    nav_items = [
        ("Markets",     "home"),
        ("Portfolio",   "portfolio"),
        ("Scorecard",   "scorecard"),
        ("Research",    "stock"),
        ("Playbook",    "playbook"),
        ("Intelligence","intelligence"),
    ]
    
    for label, page in nav_items:
        if st.button(label, key=f"nav_{page}", use_container_width=True):
            st.session_state.page = page
    
    st.markdown(f"<div style='margin:16px 16px;border-bottom:1px solid {T['border']};'></div>", unsafe_allow_html=True)
    
    # Watchlist
    st.markdown(f"<div style='font-size:0.65rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.8px;padding:0 16px;margin:8px 0;'>Watchlist</div>", unsafe_allow_html=True)
    
    _wl_key = ",".join(st.session_state.watchlist[:6])
    wl_quotes = get_watchlist_quotes(_wl_key)
    
    for t in st.session_state.watchlist[:6]:
        chg = wl_quotes[t].get('change_pct', 0)
        price = wl_quotes[t].get('price', 0)
        chg_color = T['green'] if chg > 0 else T['red'] if chg < 0 else T['text2']
        wl_c1, wl_c2, wl_c3 = st.columns([0.5, 2.5, 2])
        with wl_c1:
            logo_html = render_stock_logo(t, size=22)
            st.markdown(f"<div style='padding-top:6px;'>{logo_html}</div>", unsafe_allow_html=True)
        with wl_c2:
            if st.button(t, key=f"wl_{t}", use_container_width=True):
                st.session_state.ticker = t
                st.session_state.page = 'stock'
                st.rerun()
        with wl_c3:
            st.markdown(f"<div style='padding-top:8px;text-align:right;font-family:IBM Plex Mono;"
                        f"font-size:0.78rem;color:{chg_color};'>{chg:+.1f}%</div>", unsafe_allow_html=True)
    
    new_wl = st.text_input("", placeholder="+ Add symbol", key="add_wl", label_visibility="collapsed")
    if new_wl and new_wl.upper() not in st.session_state.watchlist:
        db.add_to_watchlist(_uid, new_wl.upper())
        st.session_state.watchlist = db.get_watchlist(_uid)
    
    st.markdown("---")
    
    # Market - compact
    vix = get_vix()  # cached 300s
    fg = data_engine.get_fear_greed()
    vix_c = T['green'] if vix['price'] < 18 else T['accent'] if vix['price'] < 25 else T['red']
    fg_c = T['red'] if fg['value'] < 30 else T['green'] if fg['value'] > 70 else T['muted']
    st.markdown(f"""
    <div style='display:flex;justify-content:space-between;font-size:0.8rem;padding:8px;background:{T['bg']};border-radius:8px;'>
        <span>VIX <strong style='color:{vix_c};'>{vix['price']:.1f}</strong></span>
        <span>F&G <strong style='color:{fg_c};'>{fg['value']}</strong></span>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown(f"<div style='height:8px;'></div>", unsafe_allow_html=True)
    
    # Theme toggle - single button
    if st.button("Dim Mode" if st.session_state.theme == 'dark' else "Dark Mode", key="theme_btn", use_container_width=True):
        new_theme = 'light' if st.session_state.theme == 'dark' else 'dark'
        st.session_state.theme = new_theme
        db.save_prefs(_uid, theme=new_theme)
        st.rerun()

# ==================== TOP BAR ====================
def get_market_status_cached():
    # No cache — must be real-time for accurate status display
    return data_engine.get_market_status()

mkt = get_market_status_cached()

_pf_key = str(sorted([(p['ticker'], p['shares']) for p in st.session_state.portfolio]))
pf_quotes, pf_value, pf_cost = get_portfolio_summary(_pf_key)
pf_pnl = pf_value - pf_cost

_mkt_status_clr = T['green'] if mkt.get('is_open') else T['amber'] if 'Pre' in mkt.get('status','') else T['red'] if 'After' in mkt.get('status','') else T['muted']
mkt_dot = f"<span style='width:7px;height:7px;border-radius:50%;background:{_mkt_status_clr};display:inline-block;margin-right:5px;'></span>"
pnl_color = T['green'] if pf_pnl >= 0 else T['red']
pnl_sign = '+' if pf_pnl >= 0 else '-'

st.markdown(f"""
<div style='display:flex;align-items:center;justify-content:space-between;padding:10px 0 12px 0;border-bottom:1px solid {T['border']};margin-bottom:20px;'>
    <div style='display:flex;align-items:center;gap:8px;cursor:pointer;' onclick=''>
        <svg width="28" height="28" viewBox="0 0 72 72" fill="none" style="flex-shrink:0;">
          <polygon points="36,4 64,20 64,52 36,68 8,52 8,20"
                   fill="none" stroke="{T['accent']}" stroke-width="2.5" opacity="0.85"/>
          <polygon points="36,14 56,26 56,50 36,62 16,50 16,26"
                   fill="{T['card2']}" stroke="{T['accent']}" stroke-width="1" opacity="0.5"/>
          <text x="22" y="49" font-family="IBM Plex Mono" font-size="30"
                font-weight="700" fill="{T['accent']}">B</text>
          <circle cx="52" cy="19" r="6" fill="{T['amber']}"/>
        </svg>
        <span style='font-family:IBM Plex Mono,monospace;font-size:0.9rem;font-weight:600;color:{T['text']};letter-spacing:0.02em;'>ButterTrade Pro</span>
        <span style='font-size:0.65rem;color:{T['muted']};font-family:IBM Plex Mono,monospace;'>v8.0</span>
    </div>
    <div style='display:flex;align-items:center;gap:24px;'>
        <div style='font-size:0.78rem;color:{T['text2']};display:flex;align-items:center;'>
            {mkt_dot}<span style='font-family:IBM Plex Mono,monospace;'>{mkt['status']}</span>
        </div>
        <div style='display:flex;align-items:center;gap:8px;'>
            <div style='display:flex;align-items:center;gap:8px;padding:5px 12px;
                    background:{T['card']};border:1px solid {T['border']};border-radius:20px;
                    cursor:pointer;' title='Switch profile'>
                <div style='width:22px;height:22px;border-radius:6px;
                        background:linear-gradient(135deg,{T['accent']},{T['green']});
                        display:flex;align-items:center;justify-content:center;
                        font-size:0.6rem;font-weight:700;color:#fff;
                        font-family:IBM Plex Mono,monospace;'>{_initials}</div>
                <span style='font-size:0.75rem;color:{T['text2']};
                        font-family:DM Sans,sans-serif;'>{_uname}</span>
            </div>
            <div style='display:flex;align-items:center;gap:10px;padding:5px 12px;
                    background:{T['card']};border:1px solid {T['border']};border-radius:20px;'>
                {mkt_dot}
                <span style='color:{T['muted']};font-size:0.6rem;text-transform:uppercase;
                        letter-spacing:0.08em;'>Portfolio</span>
                <span style='font-family:IBM Plex Mono,monospace;font-weight:600;
                        color:{T['text']};font-size:0.88rem;'>${pf_value:,.0f}</span>
                <span style='font-family:IBM Plex Mono,monospace;font-weight:600;
                        color:{pnl_color};font-size:0.82rem;'>{pnl_sign}${abs(pf_pnl):,.0f}</span>
            </div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ── Live ticker tape ──────────────────────────────────────────────
_ticker_indices = get_indices()
_ticker_picks   = get_picks(6)
_ticker_items   = []
for _ti in _ticker_indices:
    _tc = T['green'] if _ti['change_pct'] >= 0 else T['red']
    _ta = '\u25b2' if _ti['change_pct'] >= 0 else '\u25bc'
    _ticker_items.append(
        f"<span style='color:{T['text2']};font-weight:600;margin-right:4px;'>{_ti['name']}</span>"
        f"<span style='font-family:IBM Plex Mono;color:{T['text']};'>${_ti.get('price',0):,.0f}</span>"
        f"<span style='font-family:IBM Plex Mono;color:{_tc};margin-left:4px;'>{_ta}{abs(_ti['change_pct']):.2f}%</span>"
    )
for _tp in _ticker_picks:
    _tc2 = T['green'] if _tp.get('change_pct',0) >= 0 else T['red']
    _ta2 = '\u25b2' if _tp.get('change_pct',0) >= 0 else '\u25bc'
    _ticker_items.append(
        f"<span style='color:{T['accent']};font-weight:700;margin-right:4px;'>{_tp['ticker']}</span>"
        f"<span style='font-family:IBM Plex Mono;color:{T['text']};'>${_tp.get('price',0):,.2f}</span>"
        f"<span style='font-family:IBM Plex Mono;color:{_tc2};margin-left:4px;'>{_ta2}{abs(_tp.get('change_pct',0)):.2f}%</span>"
    )
_ticker_sep = f"<span style='color:{T['muted']};margin:0 20px;'>\u00b7</span>"
_ticker_content = _ticker_sep.join(_ticker_items)
_ticker_html = _ticker_content + _ticker_sep + _ticker_content
_mkt_pulse = "animation:btPulse 2s ease-in-out infinite;" if mkt.get('is_open') else ""
_mkt_clr   = T['green'] if mkt.get('is_open') else T['amber'] if 'Pre' in mkt.get('status','') else T['red'] if 'After' in mkt.get('status','') else T['muted']
st.markdown(
    f"<div style='background:{T['card']};border-top:1px solid {T['border']};"
    f"border-bottom:2px solid {T['border']};overflow:hidden;white-space:nowrap;"
    f"position:relative;padding:8px 0;margin-bottom:12px;'>"
    f"<div style='position:absolute;left:0;top:0;bottom:0;width:120px;"
    f"background:linear-gradient(90deg,{T['card']} 70%,transparent);z-index:2;"
    f"display:flex;align-items:center;padding-left:12px;'>"
    f"<span style='font-size:0.55rem;font-weight:700;color:{_mkt_clr};"
    f"text-transform:uppercase;letter-spacing:0.1em;white-space:nowrap;display:flex;align-items:center;gap:5px;'>"
    f"<span style='display:inline-block;width:6px;height:6px;border-radius:50%;"
    f"background:{_mkt_clr};{_mkt_pulse}'></span>"
    f"{mkt.get('status','—')}</span></div>"
    f"<div style='display:inline-block;animation:tickerScroll 40s linear infinite;"
    f"padding-left:130px;font-size:0.75rem;'>{_ticker_html}</div>"
    f"<div style='position:absolute;right:0;top:0;bottom:0;width:60px;"
    f"background:linear-gradient(270deg,{T['card']} 40%,transparent);z-index:2;'></div>"
    f"</div>"
    f"<style>@keyframes tickerScroll{{0%{{transform:translateX(0)}}100%{{transform:translateX(-50%)}}}}</style>",
    unsafe_allow_html=True
)

# Top bar button row  
col_brand, col_nav, col_search = st.columns([1, 5, 2])
with col_brand:
    if st.button("↩ Home", key="brand", help="Go to Dashboard"):
        st.session_state.page = 'home'
        st.rerun()
with col_nav:
    _nav_pages = [
        ("Markets","home"),("Portfolio","portfolio"),("Scorecard","scorecard"),
        ("Research","stock"),("Playbook","playbook"),("Intelligence","intelligence"),
    ]
    _nav_btn_cols = st.columns(len(_nav_pages))
    for _i, (_nl, _np) in enumerate(_nav_pages):
        with _nav_btn_cols[_i]:
            _is_active = st.session_state.page == _np or (
                _np == 'stock' and st.session_state.page == 'stock'
            )
            if st.button(_nl, key=f"topnav_{_np}", use_container_width=True):
                if _np == 'stock' and not st.session_state.get('ticker'):
                    st.session_state.page = 'home'
                else:
                    st.session_state.page = _np
                st.rerun()
with col_search:
    _srch = st.text_input("", placeholder="🔍  Search ticker…", key="global_search",
                          label_visibility="collapsed")
    if _srch and _srch.strip():
        _srch_clean = _srch.strip().upper()
        st.session_state.ticker = _srch_clean
        st.session_state.page = 'stock'
        st.rerun()

# ==================== STOCK PAGE ====================
# ══════════════════════════════════════════════════════════════════════════════
# LIVE SCORECARD FRAGMENT — reruns every 5s independently of the rest of the app
# ══════════════════════════════════════════════════════════════════════════════
try:
    _fragment_decorator = st.fragment(run_every=5)
except (AttributeError, TypeError):
    # Streamlit < 1.37 fallback — just a plain function
    def _fragment_decorator(fn): return fn

@_fragment_decorator
def _live_scorecard_fragment():
    import time as _time

    # ── Fetch fresh data (skip price update when market closed) ─────────────
    import time as _time2
    _mkt_open = mkt.get('is_open', False) or 'Pre' in mkt.get('status','') or 'After' in mkt.get('status','')
    _last_price_update = st.session_state.get('_sc_last_price_ts', 0)
    _price_ttl = 5 if _mkt_open else 300  # 5s when open, 5min when closed
    if _time2.time() - _last_price_update >= _price_ttl:
        update_picks_performance()
        st.session_state.picks_performance = db.get_picks_performance(_uid)
        st.session_state._sc_last_price_ts = _time2.time()
    stats = get_performance_stats()

    # ── Auto-log any new AI picks / signals not yet tracked ───────────────────
    _tracked = {p['ticker'] for p in st.session_state.picks_performance if p['status'] == 'active'}
    for _ap in get_picks(10):
        if _ap['ticker'] not in _tracked:
            try:
                log_pick_to_performance(_ap['ticker'], 'ai_picks', _ap.get('signal','AI Pick'),
                    _ap.get('target',0), _ap.get('stop',0), _ap.get('price',0), _ap.get('timeframe','1-2 weeks'),
                    score=_ap.get('score'), sector=_ap.get('sector'))
                _tracked.add(_ap['ticker'])
            except Exception: pass
    for _as in get_signals(10):
        if _as['ticker'] not in _tracked:
            try:
                log_pick_to_performance(_as['ticker'], 'swing_signals', _as.get('signal_type','Signal'),
                    _as.get('target_2',0), _as.get('stop_loss',0), _as.get('price',0), '1-3 weeks',
                    score=_as.get('confidence'), sector=_as.get('sector'))
                _tracked.add(_as['ticker'])
            except Exception: pass

    _spy_q = get_quote("SPY");  _qqq_q = get_quote("QQQ");  _dia_q = get_quote("DIA")
    _spy_live_pct = _spy_q.get('change_pct', 0)
    _qqq_live_pct = _qqq_q.get('change_pct', 0)
    _dia_live_pct = _dia_q.get('change_pct', 0)
    _spy_day_clr  = T['green'] if _spy_live_pct >= 0 else T['red']
    _qqq_day_clr  = T['green'] if _qqq_live_pct >= 0 else T['red']
    _dia_day_clr  = T['green'] if _dia_live_pct >= 0 else T['red']

    # ── Last-updated stamp ────────────────────────────────────────────────────
    _now_str = _time.strftime('%I:%M:%S %p')
    _hdr_c1, _hdr_c2 = st.columns([4, 1])
    with _hdr_c1:
        st.markdown(_section_header('Live Performance Scorecard'), unsafe_allow_html=True)
    with _hdr_c2:
        st.markdown(
            f"<div style='display:flex;align-items:center;justify-content:flex-end;height:40px;gap:8px;'>"
            f"<span style='width:7px;height:7px;border-radius:50%;background:{T['green']};"
            f"animation:btPulse 1.5s ease-in-out infinite;display:inline-block;'></span>"
            f"<span style='font-size:0.62rem;color:{T['muted']};font-family:IBM Plex Mono;'>{_now_str}</span>"
            f"</div>",
            unsafe_allow_html=True
        )

    if not st.session_state.picks_performance or not stats:
        st.markdown(
            f"<div style='background:{T['card']};border:1px solid {T['border']};border-radius:16px;"
            f"padding:48px;text-align:center;'>"
            f"<div style='font-size:2.5rem;margin-bottom:16px;'>📡</div>"
            f"<div style='font-size:1.1rem;font-weight:700;color:{T['text']};margin-bottom:8px;'>Waiting for first picks to track…</div>"
            f"<div style='font-size:0.85rem;color:{T['muted']};'>AI picks and signals are auto-tracked. Check back after the next market session.</div>"
            f"</div>",
            unsafe_allow_html=True
        )
        return

    avg_ret   = stats['avg_pct']
    win_rate  = stats['win_rate']
    alpha_spy = stats['alpha_vs_spy']
    alpha_qqq = stats['alpha_vs_qqq']
    alpha_dow = stats['alpha_vs_dow']
    _ar_clr   = T['green'] if avg_ret  >= 0 else T['red']
    _as_clr   = T['green'] if alpha_spy >= 0 else T['red']
    _aq_clr   = T['green'] if alpha_qqq >= 0 else T['red']
    _ad_clr   = T['green'] if alpha_dow >= 0 else T['red']
    _wr_clr   = T['green'] if win_rate  >= 50 else T['red']

    # ── HERO SCORECARD ─────────────────────────────────────────────────────────
    st.markdown(
        f"<div style='background:linear-gradient(135deg,{T['card']}F8,{T['card2']}EE);"
        f"border:1px solid {T['border']};border-radius:16px;padding:24px 28px;"
        f"margin-bottom:16px;position:relative;overflow:hidden;'>"
        f"<div style='position:absolute;top:-50px;right:-50px;width:200px;height:200px;"
        f"border-radius:50%;background:radial-gradient(circle,{_ar_clr}12,transparent 70%);'></div>"
        f"<div style='font-size:0.58rem;font-weight:700;color:{T['muted']};text-transform:uppercase;"
        f"letter-spacing:0.15em;margin-bottom:16px;'>ButterTrade AI · Live Scorecard</div>"
        f"<div style='display:grid;grid-template-columns:1fr 4px 1fr 1fr 1fr 4px 1fr;gap:0;align-items:center;'>"
        # BT avg return
        f"<div style='text-align:center;padding:0 16px;'>"
        f"<div style='font-size:0.55rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:8px;'>BT Avg Return</div>"
        f"<div style='font-family:IBM Plex Mono;font-size:1.8rem;font-weight:700;color:{_ar_clr};letter-spacing:-0.02em;'>{avg_ret:+.2f}%</div>"
        f"<div style='font-size:0.62rem;color:{T['muted']};margin-top:4px;'>{stats['total']} picks · {stats['active']} active</div>"
        f"</div>"
        f"<div style='background:{T['border']};width:1px;height:60px;margin:0 auto;'></div>"
        # vs SPY
        f"<div style='text-align:center;padding:0 16px;'>"
        f"<div style='font-size:0.55rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:8px;'>vs S&amp;P 500</div>"
        f"<div style='font-family:IBM Plex Mono;font-size:1.8rem;font-weight:700;color:{_as_clr};letter-spacing:-0.02em;'>{alpha_spy:+.2f}%</div>"
        f"<div style='font-size:0.62rem;color:{_spy_day_clr};margin-top:4px;'>SPY {_spy_live_pct:+.2f}% today</div>"
        f"</div>"
        # vs QQQ
        f"<div style='text-align:center;padding:0 16px;'>"
        f"<div style='font-size:0.55rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:8px;'>vs QQQ</div>"
        f"<div style='font-family:IBM Plex Mono;font-size:1.8rem;font-weight:700;color:{_aq_clr};letter-spacing:-0.02em;'>{alpha_qqq:+.2f}%</div>"
        f"<div style='font-size:0.62rem;color:{_qqq_day_clr};margin-top:4px;'>QQQ {_qqq_live_pct:+.2f}% today</div>"
        f"</div>"
        # vs DOW
        f"<div style='text-align:center;padding:0 16px;'>"
        f"<div style='font-size:0.55rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:8px;'>vs DOW</div>"
        f"<div style='font-family:IBM Plex Mono;font-size:1.8rem;font-weight:700;color:{_ad_clr};letter-spacing:-0.02em;'>{alpha_dow:+.2f}%</div>"
        f"<div style='font-size:0.62rem;color:{_dia_day_clr};margin-top:4px;'>DIA {_dia_live_pct:+.2f}% today</div>"
        f"</div>"
        f"<div style='background:{T['border']};width:1px;height:60px;margin:0 auto;'></div>"
        # Win rate
        f"<div style='text-align:center;padding:0 16px;'>"
        f"<div style='font-size:0.55rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:8px;'>Win Rate</div>"
        f"<div style='font-family:IBM Plex Mono;font-size:1.8rem;font-weight:700;color:{_wr_clr};letter-spacing:-0.02em;'>{win_rate:.0f}%</div>"
        f"<div style='font-size:0.62rem;color:{T['muted']};margin-top:4px;'>{stats['wins']}W · {stats['losses']}L</div>"
        f"</div>"
        f"</div></div>",
        unsafe_allow_html=True
    )

    # ── SOURCE CARDS ──────────────────────────────────────────────────────────
    _src_c1, _src_c2 = st.columns(2)
    for _sc2_col, _lbl, _icon, _spicks, _avg_key, _clr in [
        (_src_c1, "AI Picks",  "🤖", stats['ai_picks'],  'ai_avg',  T['accent']),
        (_src_c2, "Signals",   "📡", stats['sig_picks'], 'sig_avg', T['green']),
    ]:
        _savg = stats.get(_avg_key)
        _sclr = T['green'] if (_savg or 0) >= 0 else T['red']
        _sw   = len([p for p in _spicks if p.get('outcome') == 'win'])
        _swr  = (_sw / len(_spicks) * 100) if _spicks else 0
        with _sc2_col:
            st.markdown(
                f"<div style='background:linear-gradient(135deg,{T['card']}F0,{T['card2']}E8);"
                f"border:1px solid {T['border']};border-top:2px solid {_clr};"
                f"border-radius:12px;padding:16px 20px;margin-bottom:12px;"
                f"display:flex;align-items:center;justify-content:space-between;'>"
                f"<div>"
                f"<div style='font-size:0.58rem;font-weight:700;color:{_clr};text-transform:uppercase;letter-spacing:0.12em;margin-bottom:4px;'>{_icon} {_lbl}</div>"
                f"<div style='font-size:0.72rem;color:{T['muted']};'>{len(_spicks)} tracked · {_sw} wins · {_swr:.0f}% WR</div>"
                f"</div>"
                f"<div style='text-align:right;'>"
                f"<div style='font-family:IBM Plex Mono;font-size:1.4rem;font-weight:700;color:{_sclr};'>{'—' if _savg is None else f'{_savg:+.2f}%'}</div>"
                f"<div style='font-size:0.65rem;color:{T['muted']};'>avg return</div>"
                f"</div></div>",
                unsafe_allow_html=True
            )

    # ── CHART ─────────────────────────────────────────────────────────────────
    _pwd = [p for p in st.session_state.picks_performance if p.get('current_pct') is not None or p.get('exit_price')]
    if len(_pwd) >= 2:
        st.markdown(
            f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
            f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:10px;"
            f"display:flex;align-items:center;gap:8px;'>"
            f"<span style='color:{T['accent']};'>▍</span> Cumulative Avg Return vs Benchmarks"
            f"<div style='flex:1;height:1px;background:linear-gradient(90deg,{T['accent']}44,transparent);margin-left:8px;'></div>"
            f"</div>",
            unsafe_allow_html=True
        )
        _sp = sorted(_pwd, key=lambda p: p['date'])
        def _safe_pct(p):
            ep = p.get('entry_price') or 0
            if p.get('current_pct') is not None: return p['current_pct']
            xp = p.get('exit_price') or ep
            return ((xp/ep)-1)*100 if ep else 0
        def _cum_avg(v): return [sum(v[:i+1])/(i+1) for i in range(len(v))]
        _bd = [p['date'] for p in _sp]
        _br = [_safe_pct(p) for p in _sp]
        _sr = [p.get('spy_pct') or 0 for p in _sp]
        _qr = [p.get('qqq_pct') or 0 for p in _sp]
        _dr = [p.get('dow_pct') or 0 for p in _sp]
        _accent_rgb = f"{int(T['accent'][1:3],16)},{int(T['accent'][3:5],16)},{int(T['accent'][5:7],16)}"
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=_bd, y=_cum_avg(_br), name='ButterTrade AI',
            line=dict(color=T['accent'], width=3), fill='tozeroy',
            fillcolor=f"rgba({_accent_rgb},0.09)",
            hovertemplate='<b>%{x}</b><br>BT: <b>%{y:.2f}%</b><extra></extra>'))
        fig.add_trace(go.Scatter(x=_bd, y=_cum_avg(_sr), name='SPY',
            line=dict(color='#94a3b8', width=1.5, dash='dot'),
            hovertemplate='<b>%{x}</b><br>SPY: %{y:.2f}%<extra></extra>'))
        fig.add_trace(go.Scatter(x=_bd, y=_cum_avg(_qr), name='QQQ',
            line=dict(color='#64748b', width=1.5, dash='dash'),
            hovertemplate='<b>%{x}</b><br>QQQ: %{y:.2f}%<extra></extra>'))
        fig.add_trace(go.Scatter(x=_bd, y=_cum_avg(_dr), name='DOW',
            line=dict(color='#475569', width=1.5, dash='dashdot'),
            hovertemplate='<b>%{x}</b><br>DOW: %{y:.2f}%<extra></extra>'))
        fig.add_hline(y=0, line_dash="solid", line_color=T['border'], line_width=1)
        fig.update_layout(
            height=240, margin=dict(l=0,r=0,t=8,b=0),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            legend=dict(orientation='h', y=1.12, x=0, font=dict(size=10, color=T['text2']), bgcolor='rgba(0,0,0,0)'),
            xaxis=dict(showgrid=False, tickfont=dict(size=9, color=T['muted'])),
            yaxis=dict(showgrid=True, gridcolor=T['border'], ticksuffix='%', tickfont=dict(size=9, color=T['muted'])),
        )
        st.plotly_chart(fig, use_container_width=True, config={'displayModeBar': False})

    # ── BEST / WORST ──────────────────────────────────────────────────────────
    _best = stats.get('best_pick'); _worst = stats.get('worst_pick')
    if _best or _worst:
        _bw1, _bw2 = st.columns(2)
        for _bwc, _bwp, _bwl, _bwclr, _bwi in [(_bw1,_best,"Best Pick",T['green'],"🏆"),(_bw2,_worst,"Worst Pick",T['red'],"📉")]:
            if _bwp:
                _bwpct = _bwp.get('current_pct',0) or 0
                with _bwc:
                    st.markdown(
                        f"<div style='background:{T['card']};border:1px solid {T['border']};"
                        f"border-left:3px solid {_bwclr};border-radius:0 12px 12px 0;"
                        f"padding:14px 18px;display:flex;align-items:center;justify-content:space-between;'>"
                        f"<div><div style='font-size:0.58rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:4px;'>{_bwi} {_bwl}</div>"
                        f"<div style='font-family:IBM Plex Mono;font-weight:700;font-size:1.1rem;color:{T['text']};'>{_bwp['ticker']}</div>"
                        f"<div style='font-size:0.68rem;color:{T['muted']};'>{_bwp.get('signal','')[:30]}</div></div>"
                        f"<div style='font-family:IBM Plex Mono;font-size:1.5rem;font-weight:700;color:{_bwclr};'>{_bwpct:+.2f}%</div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )

    st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

    # ── LIVE PICK TABLE ───────────────────────────────────────────────────────
    st.markdown(
        f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
        f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:10px;"
        f"display:flex;align-items:center;gap:8px;'>"
        f"<span style='color:{T['accent']};'>▍</span> Live Pick Tracker"
        f"<div style='flex:1;height:1px;background:linear-gradient(90deg,{T['accent']}44,transparent);margin-left:8px;'></div>"
        f"<span style='font-size:0.6rem;color:{T['green']};font-weight:600;"
        f"background:{T['green']}15;padding:3px 10px;border-radius:99px;"
        f"animation:btPulse 2s ease-in-out infinite;'>● LIVE</span>"
        f"</div>",
        unsafe_allow_html=True
    )

    _ftabs = st.tabs(["All", "🤖 AI Picks", "📡 Signals", "✅ Closed Wins", "❌ Closed Losses"])

    def _row(p, pfx='x'):
        _ep   = p.get('entry_price') or 0
        _cp   = p.get('current_price') or p.get('exit_price') or _ep
        _cpct = p.get('current_pct') if p.get('current_pct') is not None else ((_cp/_ep-1)*100 if _ep else 0)
        _spy  = p.get('spy_pct') or 0; _qqq = p.get('qqq_pct') or 0; _dow = p.get('dow_pct') or 0
        _as   = _cpct-_spy; _aq = _cpct-_qqq; _ad = _cpct-_dow
        _rc   = T['green'] if _cpct >= 0 else T['red']
        _oc   = p.get('outcome','open')
        _badge = (f"<span style='color:{T['green']};background:{T['green']}15;padding:2px 8px;border-radius:99px;font-size:0.62rem;font-weight:700;'>WIN</span>" if _oc=='win'
            else f"<span style='color:{T['red']};background:{T['red']}15;padding:2px 8px;border-radius:99px;font-size:0.62rem;font-weight:700;'>LOSS</span>" if _oc=='loss'
            else f"<span style='color:{T['accent']};background:{T['accent']}15;padding:2px 8px;border-radius:99px;font-size:0.62rem;font-weight:700;'>ACTIVE</span>")
        _sc_lbl = "AI" if p.get('source')=='ai_picks' else "SIG"
        _sc_clr = T['accent'] if p.get('source')=='ai_picks' else T['green']
        _logo   = render_stock_logo(p['ticker'], size=24)
        st.markdown(
            f"<div style='background:{T['card']};border:1px solid {T['border']};"
            f"border-left:3px solid {_rc};border-radius:0 10px 10px 0;"
            f"padding:10px 14px;margin-bottom:5px;"
            f"display:grid;grid-template-columns:28px 80px 1fr 80px 90px 75px 75px 75px 70px;align-items:center;gap:6px;'>"
            f"<div>{_logo}</div>"
            f"<div><div style='font-family:IBM Plex Mono;font-weight:700;font-size:0.88rem;color:{T['text']};'>{p['ticker']}</div>"
            f"<div style='font-size:0.58rem;color:{T['muted']};'>{p['date']}</div></div>"
            f"<div><div style='font-size:0.68rem;color:{T['text2']};overflow:hidden;text-overflow:ellipsis;white-space:nowrap;'>{p.get('signal','')[:26]}</div>"
            f"<span style='font-size:0.56rem;font-weight:700;color:{_sc_clr};'>{_sc_lbl}</span></div>"
            f"<div style='text-align:right;font-family:IBM Plex Mono;font-size:0.75rem;color:{T['text2']};'>${_ep:,.2f}<div style='font-size:0.56rem;color:{T['muted']};'>entry</div></div>"
            f"<div style='text-align:right;font-family:IBM Plex Mono;font-size:0.75rem;'>${_cp:,.2f}<div style='font-size:0.62rem;color:{_rc};font-weight:700;'>{_cpct:+.2f}%</div></div>"
            f"<div style='text-align:right;font-family:IBM Plex Mono;font-size:0.75rem;color:{T['green'] if _as>=0 else T['red']};'>{_as:+.2f}%<div style='font-size:0.56rem;color:{T['muted']};'>vs SPY</div></div>"
            f"<div style='text-align:right;font-family:IBM Plex Mono;font-size:0.75rem;color:{T['green'] if _aq>=0 else T['red']};'>{_aq:+.2f}%<div style='font-size:0.56rem;color:{T['muted']};'>vs QQQ</div></div>"
            f"<div style='text-align:right;font-family:IBM Plex Mono;font-size:0.75rem;color:{T['green'] if _ad>=0 else T['red']};'>{_ad:+.2f}%<div style='font-size:0.56rem;color:{T['muted']};'>vs DOW</div></div>"
            f"<div style='text-align:right;'>{_badge}</div>"
            f"</div>",
            unsafe_allow_html=True
        )
        _ca, _cb = st.columns([1,14])
        with _ca:
            if st.button("→", key=f"lv_{pfx}_{p['id']}", help=f"Research {p['ticker']}"):
                st.session_state.ticker = p['ticker']
                st.session_state.page = 'stock'
                st.rerun()

    _all   = sorted(st.session_state.picks_performance, key=lambda p: p['date'], reverse=True)
    _ai    = [p for p in _all if p.get('source')=='ai_picks']
    _sig   = [p for p in _all if p.get('source')=='swing_signals']
    _won   = [p for p in _all if p.get('outcome')=='win']
    _lost  = [p for p in _all if p.get('outcome')=='loss']

    with _ftabs[0]:
        for p in _all:  _row(p, 'a')
    with _ftabs[1]:
        for p in _ai:   _row(p, 'ai')
        if not _ai: st.markdown(f"<div style='padding:24px;text-align:center;color:{T['muted']};'>No AI picks tracked.</div>", unsafe_allow_html=True)
    with _ftabs[2]:
        for p in _sig:  _row(p, 'sg')
        if not _sig: st.markdown(f"<div style='padding:24px;text-align:center;color:{T['muted']};'>No signals tracked.</div>", unsafe_allow_html=True)
    with _ftabs[3]:
        for p in _won:  _row(p, 'wn')
        if not _won: st.markdown(f"<div style='padding:24px;text-align:center;color:{T['muted']};'>No wins yet.</div>", unsafe_allow_html=True)
    with _ftabs[4]:
        for p in _lost: _row(p, 'ls')
        if not _lost: st.markdown(f"<div style='padding:24px;text-align:center;color:{T['muted']};'>No losses.</div>", unsafe_allow_html=True)

    # ── Actions ───────────────────────────────────────────────────────────────
    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
    _ac1, _ac2, _ = st.columns([1,1,4])
    with _ac2:
        if st.button("🗑️ Clear History", key="lv_clear"):
            import database as _db2
            with _db2._conn() as _con:
                _con.execute("DELETE FROM picks_performance WHERE user_id=?", (_uid,))
            st.session_state.picks_performance = []
            st.rerun()





if st.session_state.page == 'stock':
    ticker = st.session_state.ticker
    quote = get_quote(ticker)
    data = get_stock_data(ticker, "1y")
    overview = get_overview_av(ticker)
    
    if data.empty:
        st.error(f"No data for {ticker}")
    else:
        # Use cached analysis to avoid re-computing on every rerun
        data_hash = str(len(data)) + str(data['Close'].iloc[-1] if not data.empty else 0)
        analysis = get_analysis_cached(ticker, data_hash)
        if analysis is None:
            analysis = signal_gen.analyze(data, ticker)
        divergences = detect_divergences(analysis['data'])
        w52 = calculate_52week_position(data, quote.get('price', 0))
        
        # Stock Header
        name = overview.get('Name', quote.get('name', ticker))
        price = quote.get('price', 0)
        chg = quote.get('change', 0)
        chg_pct = quote.get('change_pct', 0)
        
        col1, col2, col3, col4 = st.columns([0.8, 3, 1.2, 1.2])
        with col1:
            st.markdown(render_stock_logo(ticker, size=58), unsafe_allow_html=True)
        with col2:
            st.markdown(f"""
            <div>
                <span class='stock-title'>{ticker}</span>
                <span class='stock-price' style='margin-left:16px;'>${price:,.2f}</span>
                <span class='stock-change {cclass(chg_pct)}' style='margin-left:12px;'>{arrow(chg_pct)} {chg_pct:+.2f}%</span>
            </div>
            <div class='stock-name'>{name[:50]}</div>
            """, unsafe_allow_html=True)
        with col3:
            base_score = analysis['score']
            bullish_count = len([s for s in analysis['signals'] if s['type'] == 'bullish'])
            bearish_count = len([s for s in analysis['signals'] if s['type'] == 'bearish'])
            
            # Calculate 52-week score adjustment (NEW!)
            is_bullish = bullish_count > bearish_count
            w52_adjustment, w52_reason = calculate_52week_score_adjustment(w52, is_bullish)
            
            # Adjusted score (clamped to 0-10)
            score = max(0, min(10, base_score + w52_adjustment))
            sc = T['green'] if score >= 6 else T['accent'] if score >= 4 else T['red']
            
            # Adjustment indicator
            adj_html = ""
            if w52_adjustment > 0:
                adj_html = f"<span style='color:{T['green']};font-size:0.7rem;margin-left:4px;'>+{w52_adjustment:.1f}</span>"
            elif w52_adjustment < 0:
                adj_html = f"<span style='color:{T['red']};font-size:0.7rem;margin-left:4px;'>{w52_adjustment:.1f}</span>"
            
            _sc_muted  = T['muted']
            _sc_green  = T['green']
            _sc_red    = T['red']
            _sc_sc     = sc
            _sc_total  = bullish_count + bearish_count
            _sc_base   = f"{base_score}/10"
            _sc_final  = f"{score:.1f}/10"
            _sc_w52    = f"{w52_adjustment:+.1f}"
            _sc_val    = f"{score:.1f}"
            st.markdown(
                f"<div class='score-box'>"
                f"<div style='display:flex;justify-content:center;align-items:center;gap:4px;'>"
                f"<span style='font-size:0.7rem;color:{_sc_muted};text-transform:uppercase;'>AI Score</span>"
                f"<span class='tooltip'><span class='tip-icon'>?</span>"
                f"<span class='tip-content'>"
                f"<div class='tip-title'>How AI Score Works</div>"
                f"<div class='tip-text'>"
                f"<strong>Base Score:</strong> {_sc_base}<br>"
                f"Based on {_sc_total} technical signals:<br>"
                f"&bull; <span style='color:{_sc_green};'>{bullish_count} bullish</span><br>"
                f"&bull; <span style='color:{_sc_red};'>{bearish_count} bearish</span><br><br>"
                f"<strong>52-Week Adj:</strong> {_sc_w52}<br>"
                f"{w52_reason}<br><br>"
                f"<strong>Final:</strong> {_sc_final}"
                f"</div></span></span></div>"
                f"<div style='display:flex;justify-content:center;align-items:baseline;gap:4px;'>"
                f"<span style='font-family:IBM Plex Mono,monospace;font-size:1.8rem;font-weight:700;color:{_sc_sc};'>{_sc_val}</span>"
                f"{adj_html}"
                f"</div></div>",
                unsafe_allow_html=True
            )
        with col4:
            rec = analysis['recommendation']
            rc = T['green'] if 'BUY' in rec['action'] else T['red'] if rec['action'] == 'AVOID' else T['accent']
            st.markdown(f"""
            <div style='text-align:center;padding:12px;background:transparent;border:1px solid {rc};border-radius:3px;border-top:3px solid {rc};'>
                <div style='font-size:0.65rem;color:{T["muted"]};text-transform:uppercase;letter-spacing:0.08em;'>Verdict</div>
                <div style='font-size:1.2rem;font-weight:700;color:{rc};font-family:IBM Plex Mono,monospace;'>{rec['action']}</div>
            </div>
            """, unsafe_allow_html=True)
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        # Tabs
        tabs = st.tabs(["Overview", "Technical", "Predictions", "Valuation", "Should I Buy?", "News", "🤖 AI Analysis"])
        
        # ===== AI ANALYSIS TAB =====
        with tabs[6]:

            if ai_engine and ai_engine.is_available():
                # ── Prepare data ───────────────────────────────────────────
                _pe_ratio = safe_float(overview.get('TrailingPE', 0)) if overview else 0
                ai_data = {
                    'quote':       quote,
                    'w52':         w52,
                    'indicators':  analysis.get('indicators', {}),
                    'signals':     analysis.get('signals', []),
                    'score':       score,
                    'overview':    overview,
                    'pe_data':     get_historical_pe_data_cached(ticker, _pe_ratio) if overview else None,
                    'seasonality': calculate_seasonality_cached(ticker, len(data)),
                }

                # ── Hero header ────────────────────────────────────────────
                _ai_score_color = T['green'] if score >= 70 else T['accent'] if score >= 50 else T['red']
                st.markdown(
                    f"<div style='background:linear-gradient(135deg,{T['card']}F8,{T['card2']}EE);"
                    f"border:1px solid {T['border']};border-radius:16px;padding:24px 28px;"
                    f"margin-bottom:20px;position:relative;overflow:hidden;'>"
                    f"<div style='position:absolute;top:-40px;right:-40px;width:180px;height:180px;"
                    f"border-radius:50%;background:radial-gradient(circle,{T['accent']}18,transparent 70%);'></div>"
                    f"<div style='position:absolute;bottom:-30px;left:60px;width:120px;height:120px;"
                    f"border-radius:50%;background:radial-gradient(circle,{T['green']}12,transparent 70%);'></div>"
                    f"<div style='display:flex;align-items:center;justify-content:space-between;position:relative;'>"
                    f"<div>"
                    f"<div style='font-size:0.6rem;font-weight:700;color:{T['accent']};text-transform:uppercase;"
                    f"letter-spacing:0.15em;margin-bottom:6px;'>⚡ AI Intelligence Engine</div>"
                    f"<div style='font-size:1.5rem;font-weight:700;color:{T['text']};line-height:1.2;'>"
                    f"Powered by <span style='color:{T['accent']};'>Claude AI</span></div>"
                    f"<div style='font-size:0.82rem;color:{T['text2']};margin-top:6px;'>"
                    f"Real-time analysis · Natural language insights · Contextual Q&A</div>"
                    f"</div>"
                    f"<div style='text-align:center;background:{T['bg']};border:1px solid {T['border']};"
                    f"border-radius:12px;padding:16px 24px;'>"
                    f"<div style='font-size:0.6rem;color:{T['muted']};text-transform:uppercase;"
                    f"letter-spacing:0.1em;margin-bottom:4px;'>Signal Score</div>"
                    f"<div style='font-size:2.4rem;font-weight:700;color:{_ai_score_color};"
                    f"font-family:IBM Plex Mono,monospace;line-height:1;'>{score}</div>"
                    f"<div style='font-size:0.7rem;color:{T['text2']};margin-top:4px;'>/100</div>"
                    f"</div>"
                    f"</div></div>",
                    unsafe_allow_html=True
                )

                # ── Quick Insight Cards ────────────────────────────────────
                st.markdown(
                    f"<div style='font-size:0.62rem;font-weight:700;color:{T['muted']};"
                    f"text-transform:uppercase;letter-spacing:0.14em;margin-bottom:10px;"
                    f"display:flex;align-items:center;gap:8px;'>"
                    f"<span style='color:{T['accent']};'>▍</span> Quick Insights"
                    f"<div style='flex:1;height:1px;background:linear-gradient(90deg,{T['accent']}44,transparent);margin-left:8px;'></div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

                _qi_defs = [
                    ("📊", "Summary",      "qi_summary",  "summary",     "30s overview of the situation"),
                    ("⚠️", "Risks",        "qi_risks",    "risks",       "Key downside risks right now"),
                    ("🎯", "Entry Points", "qi_entry",    "entry",       "Optimal entry zones"),
                    ("🔍", "Why Moving?",  "qi_why",      "why_moving",  "Catalyst & momentum driver"),
                ]
                qi_cols = st.columns(4)
                for _ci, (_ico, _lbl, _key, _type, _desc) in enumerate(_qi_defs):
                    with qi_cols[_ci]:
                        st.markdown(
                            f"<div style='background:linear-gradient(135deg,{T['card']}F0,{T['card2']}E0);"
                            f"border:1px solid {T['border']};border-radius:12px;padding:14px;"
                            f"margin-bottom:8px;text-align:center;min-height:80px;"
                            f"display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;'>"
                            f"<div style='font-size:1.4rem;'>{_ico}</div>"
                            f"<div style='font-size:0.78rem;font-weight:600;color:{T['text']};'>{_lbl}</div>"
                            f"<div style='font-size:0.62rem;color:{T['muted']};text-align:center;line-height:1.3;'>{_desc}</div>"
                            f"</div>",
                            unsafe_allow_html=True
                        )
                        if st.button(_lbl, key=_key, use_container_width=True):
                            with st.spinner(f"Analyzing {_lbl.lower()}..."):
                                _result = ai_engine.get_quick_insight(ticker, ai_data, _type)
                                if _result['success']:
                                    st.session_state.ai_quick_insight      = _result['insight']
                                    st.session_state.ai_quick_insight_type = _lbl
                                else:
                                    st.error(_result['error'])

                # Display quick insight
                if st.session_state.get('ai_quick_insight'):
                    _lbl = st.session_state.get('ai_quick_insight_type', 'Insight')
                    st.markdown(
                        f"<div style='background:linear-gradient(135deg,{T['card']}F8,{T['card2']}EE);"
                        f"border:1px solid {T['accent']}44;border-left:3px solid {T['accent']};"
                        f"border-radius:0 12px 12px 0;padding:18px 20px;margin:16px 0;"
                        f"position:relative;overflow:hidden;'>"
                        f"<div style='position:absolute;top:0;right:0;width:60px;height:60px;"
                        f"background:radial-gradient(circle,{T['accent']}15,transparent);border-radius:50%;'></div>"
                        f"<div style='font-size:0.62rem;font-weight:700;color:{T['accent']};"
                        f"text-transform:uppercase;letter-spacing:0.12em;margin-bottom:10px;'>"
                        f"⚡ {_lbl}</div>"
                        f"<div style='font-size:0.9rem;line-height:1.7;color:{T['text']};'>"
                        f"{st.session_state.ai_quick_insight}</div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )

                st.markdown(f"<div style='height:8px;'></div>", unsafe_allow_html=True)

                # ── Full Analysis ──────────────────────────────────────────
                st.markdown(
                    f"<div style='font-size:0.62rem;font-weight:700;color:{T['muted']};"
                    f"text-transform:uppercase;letter-spacing:0.14em;margin-bottom:12px;"
                    f"display:flex;align-items:center;gap:8px;'>"
                    f"<span style='color:{T['accent']};'>▍</span> Full Analysis"
                    f"<div style='flex:1;height:1px;background:linear-gradient(90deg,{T['accent']}44,transparent);margin-left:8px;'></div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

                _fa_col, _cl_col = st.columns([4, 1])
                with _fa_col:
                    if st.button("🧠  Generate Comprehensive AI Analysis", key="full_analysis", use_container_width=True):
                        with st.spinner("Claude is thinking deeply about this stock… (10–15s)"):
                            _result = ai_engine.analyze_stock(ticker, ai_data)
                            if _result['success']:
                                st.session_state.ai_analysis      = _result
                                st.session_state.ai_last_ticker   = ticker
                            else:
                                st.error(_result['error'])
                with _cl_col:
                    if st.session_state.ai_analysis:
                        if st.button("✕ Clear", key="clear_analysis"):
                            st.session_state.ai_analysis = None
                            st.rerun()

                # Full analysis result
                if st.session_state.ai_analysis and st.session_state.ai_last_ticker == ticker:
                    _res  = st.session_state.ai_analysis
                    _rec  = _res.get('recommendation', 'HOLD')
                    _conf = _res.get('confidence', 'Medium')
                    _rc   = T['green'] if 'BUY' in _rec else T['red'] if 'AVOID' in _rec or 'SELL' in _rec else T['amber']

                    # Recommendation banner
                    st.markdown(
                        f"<div style='background:linear-gradient(135deg,{_rc}22,{_rc}08);"
                        f"border:1px solid {_rc}44;border-radius:12px;padding:16px 20px;"
                        f"margin:16px 0;display:flex;align-items:center;justify-content:space-between;'>"
                        f"<div style='display:flex;align-items:center;gap:14px;'>"
                        f"<div style='background:{_rc};color:#000;padding:8px 20px;border-radius:8px;"
                        f"font-weight:800;font-size:1.1rem;font-family:IBM Plex Mono,monospace;"
                        f"letter-spacing:0.06em;box-shadow:0 4px 16px {_rc}44;'>{_rec}</div>"
                        f"<div>"
                        f"<div style='font-size:0.78rem;color:{T['text']};font-weight:600;'>Confidence: {_conf}</div>"
                        f"<div style='font-size:0.68rem;color:{T['muted']};margin-top:2px;'>Based on technical + fundamental signals</div>"
                        f"</div>"
                        f"</div>"
                        f"<div style='text-align:right;'>"
                        f"<div style='font-size:0.65rem;color:{T['accent']};font-weight:600;'>⚡ Claude AI</div>"
                        f"<div style='font-size:0.62rem;color:{T['muted']};margin-top:2px;'>{_res.get('timestamp','')[:16]}</div>"
                        f"</div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )

                    # Analysis body
                    st.markdown(
                        f"<div style='background:linear-gradient(135deg,{T['card']}F8,{T['card2']}EE);"
                        f"border:1px solid {T['border']};border-radius:14px;padding:24px 26px;"
                        f"position:relative;overflow:hidden;'>"
                        f"<div style='position:absolute;top:-20px;right:-20px;width:120px;height:120px;"
                        f"border-radius:50%;background:radial-gradient(circle,{T['accent']}0E,transparent);'></div>"
                        f"<div style='font-size:0.9rem;line-height:1.85;color:{T['text']};position:relative;'>"
                        f"{_res['analysis']}</div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )

                st.markdown(f"<div style='height:8px;'></div>", unsafe_allow_html=True)

                # ── AI Chat ────────────────────────────────────────────────
                st.markdown(
                    f"<div style='font-size:0.62rem;font-weight:700;color:{T['muted']};"
                    f"text-transform:uppercase;letter-spacing:0.14em;margin-bottom:12px;"
                    f"display:flex;align-items:center;gap:8px;'>"
                    f"<span style='color:{T['accent']};'>▍</span> Ask AI"
                    f"<div style='flex:1;height:1px;background:linear-gradient(90deg,{T['accent']}44,transparent);margin-left:8px;'></div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

                # Chat history (newest first, capped at 5)
                if st.session_state.ai_chat_history:
                    for _chat in reversed(st.session_state.ai_chat_history[-5:]):
                        # User message
                        st.markdown(
                            f"<div style='display:flex;justify-content:flex-end;margin-bottom:8px;'>"
                            f"<div style='background:{T['accent']}22;border:1px solid {T['accent']}44;"
                            f"border-radius:14px 14px 4px 14px;padding:10px 14px;max-width:80%;'>"
                            f"<div style='font-size:0.68rem;color:{T['accent']};font-weight:600;"
                            f"margin-bottom:4px;'>You · {_chat['timestamp']}</div>"
                            f"<div style='font-size:0.88rem;color:{T['text']};'>{_chat['question']}</div>"
                            f"</div></div>",
                            unsafe_allow_html=True
                        )
                        # AI message
                        st.markdown(
                            f"<div style='display:flex;justify-content:flex-start;margin-bottom:16px;'>"
                            f"<div style='background:linear-gradient(135deg,{T['card']}F8,{T['card2']}EE);"
                            f"border:1px solid {T['green']}33;border-radius:4px 14px 14px 14px;"
                            f"padding:12px 16px;max-width:88%;'>"
                            f"<div style='font-size:0.68rem;color:{T['green']};font-weight:600;"
                            f"margin-bottom:6px;'>⚡ Claude AI</div>"
                            f"<div style='font-size:0.88rem;color:{T['text']};line-height:1.7;'>{_chat['answer']}</div>"
                            f"</div></div>",
                            unsafe_allow_html=True
                        )

                # Input row
                _chat_input = st.text_input(
                    "Ask Claude anything about this stock",
                    placeholder=f"e.g. What are the biggest risks for {ticker} right now?",
                    key="ai_chat_input", label_visibility="collapsed"
                )
                _send_col, _clr_col = st.columns([5, 1])
                with _send_col:
                    if st.button("⚡  Send to Claude", key="send_chat", use_container_width=True):
                        if _chat_input:
                            with st.spinner("Claude is thinking..."):
                                _result = ai_engine.chat(ticker, ai_data, _chat_input)
                                if _result['success']:
                                    st.session_state.ai_chat_history.append({
                                        'question':  _chat_input,
                                        'answer':    _result['response'],
                                        'timestamp': datetime.now().strftime('%H:%M'),
                                    })
                                    st.rerun()
                                else:
                                    st.error(_result['error'])
                with _clr_col:
                    if st.button("Clear", key="clear_chat"):
                        st.session_state.ai_chat_history = []
                        if ai_engine:
                            ai_engine.clear_conversation()
                        st.rerun()

                # Disclaimer
                st.markdown(
                    f"<div style='background:{T['amber']}0D;border:1px solid {T['amber']}2A;"
                    f"border-radius:10px;padding:12px 16px;margin-top:20px;"
                    f"display:flex;align-items:flex-start;gap:10px;'>"
                    f"<span style='font-size:1rem;flex-shrink:0;margin-top:1px;'>⚠️</span>"
                    f"<div style='font-size:0.78rem;color:{T['text2']};line-height:1.5;'>"
                    f"<strong style='color:{T['amber']};'>Educational use only.</strong> "
                    f"AI analysis does not constitute financial advice. Always conduct your own research "
                    f"and consult a licensed financial advisor before making investment decisions."
                    f"</div></div>",
                    unsafe_allow_html=True
                )

            else:
                # AI not configured — styled empty state
                st.markdown(
                    f"<div style='background:linear-gradient(135deg,{T['card']}F0,{T['card2']}E0);"
                    f"border:1px solid {T['border']};border-radius:16px;padding:48px 32px;"
                    f"text-align:center;position:relative;overflow:hidden;margin-top:8px;'>"
                    f"<div style='position:absolute;top:-40px;right:-40px;width:200px;height:200px;"
                    f"border-radius:50%;background:radial-gradient(circle,{T['accent']}0E,transparent);'></div>"
                    f"<div style='font-size:2.5rem;margin-bottom:16px;'>🤖</div>"
                    f"<div style='font-size:1.1rem;font-weight:700;color:{T['text']};margin-bottom:8px;'>AI Engine Not Configured</div>"
                    f"<div style='font-size:0.88rem;color:{T['text2']};margin-bottom:24px;line-height:1.6;'>"
                    f"Connect your Anthropic API key to unlock Claude-powered<br>stock analysis, insights, and conversational Q&A.</div>"
                    f"<div style='background:{T['bg']};border:1px solid {T['border']};border-radius:10px;"
                    f"padding:16px 20px;max-width:360px;margin:0 auto;text-align:left;'>"
                    f"<div style='font-size:0.72rem;color:{T['muted']};text-transform:uppercase;"
                    f"letter-spacing:0.1em;margin-bottom:10px;'>Setup Steps</div>"
                    f"<div style='font-size:0.82rem;color:{T['text2']};line-height:2;'>"
                    f"1. Get an API key from <a href='https://console.anthropic.com' "
                    f"style='color:{T['accent']};'>console.anthropic.com</a><br>"
                    f"2. Set <code style='background:{T['card2']};padding:1px 6px;border-radius:4px;"
                    f"font-family:IBM Plex Mono;color:{T['green']};'>ANTHROPIC_API_KEY</code> env variable<br>"
                    f"3. Restart the app</div>"
                    f"</div></div>",
                    unsafe_allow_html=True
                )


        # ===== OVERVIEW TAB (v9.3 — expanded) =====
        with tabs[0]:
            ov_c1, ov_c2 = st.columns([2.3, 1])

            with ov_c1:
                # TradingView Chart
                tv_theme = "dark" if st.session_state.theme == "dark" else "light"
                tv_html = (
                    f'<style>body{{margin:0;padding:0;background:transparent!important;}}'
                    f'.tradingview-widget-container{{height:460px;background:transparent;}}</style>'
                    f'<div class="tradingview-widget-container">'
                    f'<div id="tv_{ticker}" style="height:100%;"></div>'
                    f'<script src="https://s3.tradingview.com/tv.js"></script>'
                    f'<script>new TradingView.widget({{"autosize":true,"symbol":"{ticker}",'
                    f'"interval":"D","timezone":"America/New_York","theme":"{tv_theme}",'
                    f'"style":"1","locale":"en","enable_publishing":false,'
                    f'"allow_symbol_change":true,"container_id":"tv_{ticker}",'
                    f'"studies":["RSI@tv-basicstudies","MASimple@tv-basicstudies"]}});</script>'
                    f'</div>'
                )
                components.html(tv_html, height=480, scrolling=False)

                # ── Quick signal snapshot below the chart ──────────────────
                _ov_g = T['green']; _ov_r = T['red']; _ov_a = T['accent']
                _ov_c = T['card'];  _ov_b = T['border']; _ov_m = T['muted']
                _ov_t = T['text'];  _ov_t2 = T['text2']

                bull_sigs = [s for s in analysis['signals'] if s['type'] == 'bullish'][:3]
                bear_sigs = [s for s in analysis['signals'] if s['type'] == 'bearish'][:3]

                sig_html = (
                    f"<div style='display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px;'>"
                )
                sig_html += f"<div>"
                sig_html += f"<div style='font-size:0.62rem;font-weight:700;color:{_ov_g};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:8px;'>✅ Bullish Signals</div>"
                for s in bull_sigs:
                    sig_html += (f"<div style='background:{_ov_c};border:1px solid {_ov_b};"
                                 f"border-left:3px solid {_ov_g};border-radius:3px;padding:7px 10px;"
                                 f"margin-bottom:5px;font-size:0.78rem;color:{_ov_t};'>"
                                 f"<strong>{s['signal']}</strong>"
                                 f"<div style='font-size:0.72rem;color:{_ov_t2};margin-top:2px;'>{s.get('reason','')}</div>"
                                 f"</div>")
                sig_html += "</div><div>"
                sig_html += f"<div style='font-size:0.62rem;font-weight:700;color:{_ov_r};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:8px;'>⚠️ Bearish Signals</div>"
                for s in bear_sigs:
                    sig_html += (f"<div style='background:{_ov_c};border:1px solid {_ov_b};"
                                 f"border-left:3px solid {_ov_r};border-radius:3px;padding:7px 10px;"
                                 f"margin-bottom:5px;font-size:0.78rem;color:{_ov_t};'>"
                                 f"<strong>{s['signal']}</strong>"
                                 f"<div style='font-size:0.72rem;color:{_ov_t2};margin-top:2px;'>{s.get('reason','')}</div>"
                                 f"</div>")
                sig_html += "</div></div>"
                st.markdown(sig_html, unsafe_allow_html=True)

            with ov_c2:
                _ov_g = T['green']; _ov_r = T['red']; _ov_a = T['accent']
                _ov_c = T['card'];  _ov_b = T['border']; _ov_m = T['muted']
                _ov_t = T['text'];  _ov_t2 = T['text2']; _ov_c2v = T['card2']
                _ov_amb = T['amber']

                # ── Score summary card ─────────────────────────────────────
                _score_clr = _ov_g if score >= 6 else _ov_a if score >= 4 else _ov_r
                _rec = analysis['recommendation']
                _rc  = _ov_g if 'BUY' in _rec['action'] else _ov_r if _rec['action'] == 'AVOID' else _ov_a

                st.markdown(
                    f"<div style='background:{_ov_c};border:1px solid {_ov_b};"
                    f"border-radius:4px;padding:14px;margin-bottom:12px;text-align:center;'>"
                    f"<div style='font-size:0.6rem;color:{_ov_m};text-transform:uppercase;"
                    f"letter-spacing:0.1em;margin-bottom:6px;'>AI Score</div>"
                    f"<div style='font-family:IBM Plex Mono,monospace;font-size:2.4rem;"
                    f"font-weight:700;color:{_score_clr};line-height:1;'>{score:.1f}</div>"
                    f"<div style='font-size:0.7rem;color:{_ov_m};margin-top:2px;'>/ 10</div>"
                    f"<div style='margin-top:10px;padding:6px;background:{_ov_c2v};"
                    f"border-radius:3px;font-size:0.85rem;font-weight:700;color:{_rc};'>"
                    f"{_rec['action']}</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

                # ── 52-week bar ────────────────────────────────────────────
                zone_colors = {
                    'near_high': _ov_amb, 'upper': _ov_g,
                    'middle': _ov_t2, 'lower': _ov_a, 'near_low': _ov_r
                }
                _zc = zone_colors.get(w52['zone'], _ov_t2)
                st.markdown(
                    f"<div style='font-size:0.62rem;font-weight:700;color:{_ov_m};"
                    f"text-transform:uppercase;letter-spacing:0.1em;margin-bottom:6px;'>"
                    f"52-Week Position</div>",
                    unsafe_allow_html=True
                )
                st.markdown(create_52week_bar(w52, price), unsafe_allow_html=True)
                st.markdown(
                    f"<div style='background:{_ov_c};border:1px solid {_ov_b};"
                    f"border-left:3px solid {_zc};border-radius:3px;padding:8px 10px;"
                    f"margin-bottom:14px;font-size:0.78rem;color:{_zc};'>"
                    f"{w52['interpretation']}</div>",
                    unsafe_allow_html=True
                )

                # ── Key stats ──────────────────────────────────────────────
                st.markdown(
                    f"<div style='font-size:0.62rem;font-weight:700;color:{_ov_m};"
                    f"text-transform:uppercase;letter-spacing:0.1em;margin-bottom:10px;'>"
                    f"Key Statistics</div>",
                    unsafe_allow_html=True
                )
                _pe   = safe_float(overview.get('PERatio'))  if overview else 0
                _eps  = safe_float(overview.get('EPS'))      if overview else 0
                _div  = safe_float(overview.get('DividendYield', 0)) * 100 if overview else 0
                _beta = safe_float(overview.get('Beta', 0))  if overview else 0
                _vol  = quote.get('volume', 0)
                _avol = quote.get('avg_volume', 0)
                _mcap = overview.get('MarketCapitalization') or quote.get('market_cap') if overview else None
                _high = quote.get('high', 0)
                _low  = quote.get('low', 0)

                stats_rows = [
                    ("Market Cap",   fmt_large(_mcap)),
                    ("P/E Ratio",    fmt(_pe, 2) if _pe else "N/A"),
                    ("EPS",          f"${fmt(_eps, 2)}" if _eps else "N/A"),
                    ("Beta",         fmt(_beta, 2) if _beta else "N/A"),
                    ("Dividend",     f"{_div:.2f}%" if _div else "—"),
                    ("Day High",     f"${_high:,.2f}" if _high else "—"),
                    ("Day Low",      f"${_low:,.2f}" if _low else "—"),
                    ("Volume",       f"{_vol:,.0f}"),
                    ("Avg Volume",   f"{_avol:,.0f}"),
                    ("52W High",     f"${w52.get('high', 0):,.2f}"),
                    ("52W Low",      f"${w52.get('low', 0):,.2f}"),
                ]
                stats_html = ""
                for lbl, val in stats_rows:
                    stats_html += (
                        f"<div style='display:flex;justify-content:space-between;"
                        f"padding:5px 0;border-bottom:1px solid {_ov_b};'>"
                        f"<span style='font-size:0.75rem;color:{_ov_m};'>{lbl}</span>"
                        f"<span style='font-size:0.75rem;color:{_ov_t};font-family:IBM Plex Mono,monospace;'>{val}</span>"
                        f"</div>"
                    )
                st.markdown(stats_html, unsafe_allow_html=True)

                # ── Volume comparison ──────────────────────────────────────
                if _vol and _avol and _avol > 0:
                    vol_ratio = _vol / _avol
                    vol_pct   = min(vol_ratio * 50, 100)
                    vol_clr   = _ov_g if vol_ratio > 1.5 else _ov_r if vol_ratio < 0.5 else _ov_t2
                    st.markdown(
                        f"<div style='margin-top:12px;'>"
                        f"<div style='font-size:0.62rem;color:{_ov_m};margin-bottom:4px;'>"
                        f"Volume vs Avg &nbsp;<span style='color:{vol_clr};font-weight:700;'>{vol_ratio:.1f}x</span></div>"
                        f"<div style='background:{_ov_c2v};border-radius:2px;height:4px;'>"
                        f"<div style='background:{vol_clr};width:{vol_pct:.0f}%;height:4px;border-radius:2px;transition:width 0.4s;'></div>"
                        f"</div></div>",
                        unsafe_allow_html=True
                    )

                # ── About blurb ────────────────────────────────────────────
                if overview and overview.get('Description'):
                    desc = overview['Description']
                    desc_short = desc[:280] + "…" if len(desc) > 280 else desc
                    sector   = overview.get('Sector', '')
                    industry = overview.get('Industry', '')
                    exch     = overview.get('Exchange', '')
                    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
                    if sector or industry:
                        st.markdown(
                            f"<div style='display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;'>"
                            + (f"<span style='padding:2px 8px;background:{_ov_c2v};border:1px solid {_ov_b};"
                               f"border-radius:10px;font-size:0.65rem;color:{_ov_a};'>{sector}</span>" if sector else "")
                            + (f"<span style='padding:2px 8px;background:{_ov_c2v};border:1px solid {_ov_b};"
                               f"border-radius:10px;font-size:0.65rem;color:{_ov_t2};'>{industry}</span>" if industry else "")
                            + (f"<span style='padding:2px 8px;background:{_ov_c2v};border:1px solid {_ov_b};"
                               f"border-radius:10px;font-size:0.65rem;color:{_ov_m};'>{exch}</span>" if exch else "")
                            + "</div>",
                            unsafe_allow_html=True
                        )
                    st.markdown(
                        f"<div style='font-size:0.78rem;color:{_ov_t2};line-height:1.65;'>{desc_short}</div>",
                        unsafe_allow_html=True
                    )


        # ===== TECHNICAL TAB =====
        with tabs[1]:
            # Calculate weekly data and alignment
            weekly_data = calculate_weekly_data_cached(ticker, len(data))
            alignment = get_timeframe_alignment(analysis['data'], weekly_data)
            
            # Multi-timeframe alignment section
            st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;'>Multi-Timeframe Alignment</div>", unsafe_allow_html=True)
            
            align_color = T['green'] if alignment['aligned'] and alignment['daily'].get('trend') == 'bullish' else T['red'] if alignment['aligned'] else T['muted']
            align_text = f"{'✅ ALIGNED' if alignment['aligned'] else '⚠️ NOT ALIGNED'} - {alignment['strength'].upper()}"
            
            st.markdown(f"""
            <div class='card' style='border-left:4px solid {align_color};'>
                <div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;'>
                    <strong style='color:{align_color};'>{align_text}</strong>
                    <span class='badge {"badge-bullish" if alignment["aligned"] else "badge-neutral"}'>{alignment['daily'].get('trend', 'N/A').title()} Bias</span>
                </div>
                <div style='display:grid;grid-template-columns:1fr 1fr;gap:16px;'>
                    <div style='background:{T["bg"]};padding:12px;border-radius:8px;'>
                        <div style='font-size:0.75rem;color:{T["muted"]};margin-bottom:8px;'>DAILY TIMEFRAME</div>
                        <div style='display:flex;justify-content:space-between;font-size:0.85rem;'>
                            <span>Trend:</span><span class='{"positive" if alignment["daily"].get("trend") == "bullish" else "negative"}'>{alignment['daily'].get('trend', 'N/A').title()}</span>
                        </div>
                        <div style='display:flex;justify-content:space-between;font-size:0.85rem;'>
                            <span>Above SMA20:</span><span>{'✅' if alignment['daily'].get('above_sma20') else '❌'}</span>
                        </div>
                        <div style='display:flex;justify-content:space-between;font-size:0.85rem;'>
                            <span>Above SMA50:</span><span>{'✅' if alignment['daily'].get('above_sma50') else '❌'}</span>
                        </div>
                        <div style='display:flex;justify-content:space-between;font-size:0.85rem;'>
                            <span>RSI:</span><span>{alignment['daily'].get('rsi', 0):.1f}</span>
                        </div>
                    </div>
                    <div style='background:{T["bg"]};padding:12px;border-radius:8px;'>
                        <div style='font-size:0.75rem;color:{T["muted"]};margin-bottom:8px;'>WEEKLY TIMEFRAME</div>
                        <div style='display:flex;justify-content:space-between;font-size:0.85rem;'>
                            <span>Trend:</span><span class='{"positive" if alignment["weekly"].get("trend") == "bullish" else "negative"}'>{alignment['weekly'].get('trend', 'N/A').title()}</span>
                        </div>
                        <div style='display:flex;justify-content:space-between;font-size:0.85rem;'>
                            <span>Above SMA20:</span><span>{'✅' if alignment['weekly'].get('above_sma20') else '❌'}</span>
                        </div>
                        <div style='display:flex;justify-content:space-between;font-size:0.85rem;'>
                            <span>RSI:</span><span>{alignment['weekly'].get('rsi', 0):.1f}</span>
                        </div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # Gauge charts - no wrapper divs, with tooltips
            st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;'>Sentiment Gauges <span style='font-size:0.75rem;color:{T['muted']};font-weight:400;'>(hover ? for explanation)</span></div>", unsafe_allow_html=True)
            
            col1, col2, col3 = st.columns(3)
            with col1:
                exp = get_indicator_explanation('Overall Consensus', analysis['score'], ticker)
                st.markdown(f"""
                <div class='tooltip' style='position:absolute;right:10px;top:5px;z-index:100;'>
                    <span class='tip-icon'>?</span>
                    <span class='tip-content'>
                        <div class='tip-title'>Overall Consensus</div>
                        <div class='tip-text'><strong>What:</strong> {exp['what']}<br><br><strong>For {ticker}:</strong> {exp['context']}</div>
                    </span>
                </div>
                """, unsafe_allow_html=True)
                st.plotly_chart(create_gauge_chart_cached(analysis['score'], "Overall Consensus", st.session_state.theme), use_container_width=True, config={'displayModeBar': False})
            
            with col2:
                ind = analysis['indicators']
                tech_score = 5 + (1 if ind.get('above_sma_20') else -1) + (1 if ind.get('above_sma_50') else -1)
                if ind.get('rsi', 50) < 30: tech_score += 2
                elif ind.get('rsi', 50) > 70: tech_score -= 2
                tech_score = max(0, min(10, tech_score))
                exp = get_indicator_explanation('Technical Analysis', tech_score, ticker)
                st.markdown(f"""
                <div class='tooltip' style='position:absolute;right:10px;top:5px;z-index:100;'>
                    <span class='tip-icon'>?</span>
                    <span class='tip-content'>
                        <div class='tip-title'>Technical Analysis</div>
                        <div class='tip-text'><strong>What:</strong> {exp['what']}<br><br><strong>For {ticker}:</strong> {exp['context']}</div>
                    </span>
                </div>
                """, unsafe_allow_html=True)
                st.plotly_chart(create_gauge_chart_cached(tech_score, "Technical Analysis", st.session_state.theme), use_container_width=True, config={'displayModeBar': False})
            
            with col3:
                ma_score = 5
                if ind.get('above_sma_20'): ma_score += 2
                if ind.get('above_sma_50'): ma_score += 2
                if ind.get('above_sma_200'): ma_score += 1
                ma_score = min(10, ma_score)
                exp = get_indicator_explanation('Moving Averages', ma_score, ticker)
                st.markdown(f"""
                <div class='tooltip' style='position:absolute;right:10px;top:5px;z-index:100;'>
                    <span class='tip-icon'>?</span>
                    <span class='tip-content'>
                        <div class='tip-title'>Moving Averages</div>
                        <div class='tip-text'><strong>What:</strong> {exp['what']}<br><br><strong>For {ticker}:</strong> {exp['context']}</div>
                    </span>
                </div>
                """, unsafe_allow_html=True)
                st.plotly_chart(create_gauge_chart_cached(ma_score, "Moving Averages", st.session_state.theme), use_container_width=True, config={'displayModeBar': False})
            
            # Pivot Points Section
            st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin:20px 0 12px;'>Support & Resistance</div>", unsafe_allow_html=True)
            
            if len(data) > 0:
                prev_high = data['High'].iloc[-2] if len(data) > 1 else data['High'].iloc[-1]
                prev_low = data['Low'].iloc[-2] if len(data) > 1 else data['Low'].iloc[-1]
                prev_close = data['Close'].iloc[-2] if len(data) > 1 else data['Close'].iloc[-1]
                current_price = data['Close'].iloc[-1]
                
                pivots = calculate_pivot_points(prev_high, prev_low, prev_close)
                
                pivot_tabs = st.tabs(["Classic", "Fibonacci", "Woodie"])
                
                for idx, (pivot_type, pivot_data) in enumerate([('classic', pivots['classic']), ('fibonacci', pivots['fibonacci']), ('woodie', pivots['woodie'])]):
                    with pivot_tabs[idx]:
                        cols = st.columns(2)
                        with cols[0]:
                            st.markdown(f"<div style='font-size:0.8rem;color:{T['muted']};margin-bottom:8px;'>RESISTANCE LEVELS</div>", unsafe_allow_html=True)
                            for level in ['R3', 'R2', 'R1']:
                                if level in pivot_data:
                                    val = pivot_data[level]
                                    dist = ((val - current_price) / current_price * 100)
                                    st.markdown(f"<div class='data-row'><span style='color:{T['red']};'>{level}</span><div><strong>${val:.2f}</strong><span style='margin-left:8px;font-size:0.75rem;color:{T['muted']};'>({dist:+.1f}%)</span></div></div>", unsafe_allow_html=True)
                            
                            pp_val = pivot_data['PP']
                            st.markdown(f"<div class='data-row' style='background:{T['accent']}20;'><span style='color:{T['accent']};font-weight:700;'>PP</span><strong style='color:{T['accent']};'>${pp_val:.2f}</strong></div>", unsafe_allow_html=True)
                        
                        with cols[1]:
                            st.markdown(f"<div style='font-size:0.8rem;color:{T['muted']};margin-bottom:8px;'>SUPPORT LEVELS</div>", unsafe_allow_html=True)
                            for level in ['S1', 'S2', 'S3']:
                                if level in pivot_data:
                                    val = pivot_data[level]
                                    dist = ((val - current_price) / current_price * 100)
                                    st.markdown(f"<div class='data-row'><span style='color:{T['green']};'>{level}</span><div><strong>${val:.2f}</strong><span style='margin-left:8px;font-size:0.75rem;color:{T['muted']};'>({dist:+.1f}%)</span></div></div>", unsafe_allow_html=True)
            
            # Analysis text
            bullish = len([s for s in analysis['signals'] if s['type'] == 'bullish'])
            bearish = len([s for s in analysis['signals'] if s['type'] == 'bearish'])
            
            st.markdown(f"""
            <div class='analysis-block'>
                <div class='analysis-title'>Technical Analysis Summary</div>
                <div class='analysis-text'>
                    As of {datetime.now().strftime('%Y-%m-%d')}, <strong>{ticker}</strong> shows a 
                    <strong>{'bullish' if bullish > bearish else 'bearish' if bearish > bullish else 'neutral'}</strong> 
                    technical sentiment with <span style='color:{T["green"]};'>{bullish} buy signals</span> and 
                    <span style='color:{T["red"]};'>{bearish} sell signals</span>.
                    The RSI at {ind.get('rsi', 50):.1f} suggests {'oversold conditions' if ind.get('rsi', 50) < 30 else 'overbought conditions' if ind.get('rsi', 50) > 70 else 'neutral momentum'}.
                    {'Daily and weekly timeframes are ALIGNED, strengthening the signal.' if alignment['aligned'] else 'Daily and weekly timeframes are NOT aligned - proceed with caution.'}
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # Indicators grid with tooltips
            st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin:20px 0 12px;'>📈 Technical Indicators <span style='font-size:0.75rem;color:{T['muted']};font-weight:400;'>(hover indicator name for explanation)</span></div>", unsafe_allow_html=True)
            col1, col2 = st.columns(2)
            
            with col1:
                indicators = [
                    ("RSI (14)", ind.get('rsi'), "Oversold" if (ind.get('rsi') or 50) < 30 else "Overbought" if (ind.get('rsi') or 50) > 70 else "Neutral", "RSI"),
                    ("MACD", ind.get('macd'), "Bullish" if (ind.get('macd') or 0) > (ind.get('macd_signal') or 0) else "Bearish", "MACD"),
                    ("Stochastic %K", ind.get('stoch_k'), "Oversold" if (ind.get('stoch_k') or 50) < 20 else "Overbought" if (ind.get('stoch_k') or 50) > 80 else "", "Stochastic"),
                    ("ADX", ind.get('adx'), "Strong Trend" if (ind.get('adx') or 0) > 25 else "Weak Trend", "ADX"),
                    ("ATR", ind.get('atr'), "", "ATR"),
                    ("Volume Ratio", ind.get('volume_ratio'), "High Vol" if (ind.get('volume_ratio') or 1) > 1.5 else "", "Volume Ratio"),
                ]
                for name, val, signal, exp_key in indicators:
                    exp = get_indicator_explanation(exp_key, val or 0, ticker)
                    badge = ""
                    if signal:
                        bc = "badge-bullish" if signal in ["Oversold", "Bullish", "Strong Trend", "High Vol"] else "badge-bearish" if signal in ["Overbought", "Bearish"] else "badge-neutral"
                        badge = f"<span class='badge {bc}'>{signal}</span>"
                    
                    # Format value
                    if val is None:
                        val_str = "N/A"
                    elif exp_key == "Volume Ratio":
                        val_str = f"{val:.2f}x"
                    elif exp_key == "MACD":
                        val_str = f"{val:.4f}"
                    else:
                        val_str = f"{val:.1f}"
                    
                    st.markdown(f"""
                    <div class='data-row' style='position:relative;'>
                        <span class='tooltip'>
                            {name}
                            <span class='tip-icon' style='font-size:8px;'>?</span>
                            <span class='tip-content' style='left:0;transform:none;'>
                                <div class='tip-title'>{name}</div>
                                <div class='tip-text'><strong>What:</strong> {exp['what']}<br><br><strong>For {ticker}:</strong> {exp['context']}</div>
                            </span>
                        </span>
                        <div style='display:flex;gap:8px;align-items:center;'><strong>{val_str}</strong>{badge}</div>
                    </div>
                    """, unsafe_allow_html=True)
            
            with col2:
                ma_data = [
                    ("SMA 20", analysis['data']['SMA_20'].iloc[-1] if 'SMA_20' in analysis['data'].columns else None, ind.get('above_sma_20'), "20-day Simple Moving Average. Price above = short-term uptrend."),
                    ("SMA 50", analysis['data']['SMA_50'].iloc[-1] if 'SMA_50' in analysis['data'].columns else None, ind.get('above_sma_50'), "50-day Simple Moving Average. Price above = medium-term uptrend."),
                    ("SMA 200", analysis['data']['SMA_200'].iloc[-1] if 'SMA_200' in analysis['data'].columns else None, ind.get('above_sma_200'), "200-day Simple Moving Average. Price above = long-term uptrend (bull market)."),
                    ("EMA 12", analysis['data']['EMA_12'].iloc[-1] if 'EMA_12' in analysis['data'].columns else None, None, "12-day Exponential Moving Average. Reacts faster to recent price changes."),
                    ("EMA 26", analysis['data']['EMA_26'].iloc[-1] if 'EMA_26' in analysis['data'].columns else None, None, "26-day Exponential Moving Average. Used in MACD calculation."),
                ]
                for name, val, above, tooltip_text in ma_data:
                    val_str = f"${val:.2f}" if val else "N/A"
                    
                    if above is not None:
                        sig = "Above" if above else "Below"
                        bc = "badge-bullish" if above else "badge-bearish"
                        context = f"{ticker} is {'above' if above else 'below'} this level - {'bullish' if above else 'bearish'} signal."
                        badge = f"<span class='badge {bc}'>{sig}</span>"
                    else:
                        badge = ""
                        context = "Reference level for this stock."
                    
                    st.markdown(f"""
                    <div class='data-row' style='position:relative;'>
                        <span class='tooltip'>
                            {name}
                            <span class='tip-icon' style='font-size:8px;'>?</span>
                            <span class='tip-content' style='left:0;transform:none;'>
                                <div class='tip-title'>{name}</div>
                                <div class='tip-text'><strong>What:</strong> {tooltip_text}<br><br><strong>For {ticker}:</strong> {context}</div>
                            </span>
                        </span>
                        <div style='display:flex;gap:8px;align-items:center;'><strong>{val_str}</strong>{badge}</div>
                    </div>
                    """, unsafe_allow_html=True)
            
            # Divergences
            if divergences:
                st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin:20px 0 12px;'>⚠️ Divergences Detected</div>", unsafe_allow_html=True)
                for div in divergences:
                    bc = "bullish" if div['type'] == 'bullish' else "bearish"
                    st.markdown(f"""
                    <div class='signal-card {bc}'>
                        <div style='display:flex;justify-content:space-between;align-items:center;'>
                            <strong>{div['signal']}</strong>
                            <span class='badge badge-{bc}'>{div['type'].title()}</span>
                        </div>
                        <div style='font-size:0.85rem;color:{T["text2"]};margin-top:6px;'>{div['reason']}</div>
                    </div>
                    """, unsafe_allow_html=True)
        
        # ===== PREDICTIONS TAB (NEW in v7.2!) =====
        with tabs[2]:
            st.markdown(_section_header('Price Predictions & Seasonality'), unsafe_allow_html=True)
            
            # Calculate price targets
            ind = analysis.get('indicators', {})
            atr_val = ind.get('atr', None)
            price_targets = calculate_price_targets(data, price, atr_val)
            
            # Price targets section - build HTML string then render
            if price_targets:
                _bg = T['bg']
                _muted = T['muted']
                _text2 = T['text2']
                _red = T['red']
                _green = T['green']
                _accent = T['accent']
                _amber = T['amber']
                _card = T['card']
                _border = T['border']

                def _mk_target(label, price, pct, rr, tf, color):
                    return (
                        "<div style='background:" + _bg + ";padding:12px;border-radius:4px;"
                        "border-left:3px solid " + color + ";'>"
                        "<div style='font-size:0.65rem;color:" + _muted + ";text-transform:uppercase;letter-spacing:0.06em;'>" + str(label) + "</div>"
                        "<div style='font-family:IBM Plex Mono;font-size:1.1rem;font-weight:600;color:" + color + ";'>$" + f"{price:.2f}" + "</div>"
                        "<div style='font-size:0.72rem;color:" + _text2 + ";'>+" + f"{pct:.1f}" + "% · R:R " + str(rr) + "</div>"
                        "<div style='font-size:0.65rem;color:" + _muted + ";'>" + str(tf) + "</div>"
                        "</div>"
                    )
                def _mk_stop(label, price, pct, highlight=False):
                    border = "border:1px solid " + _red + ";" if highlight else ""
                    return (
                        "<div style='background:rgba(192,57,43,0.08);padding:10px;border-radius:4px;"
                        "text-align:center;" + border + "'>"
                        "<div style='font-size:0.65rem;color:" + _muted + ";text-transform:uppercase;'>" + str(label) + "</div>"
                        "<div style='font-family:IBM Plex Mono;font-weight:600;color:" + _red + ";'>$" + f"{price:.2f}" + "</div>"
                        "<div style='font-size:0.65rem;color:" + _red + ";'>" + f"{pct:.1f}" + "%</div>"
                        "</div>"
                    )
                t1 = _mk_target(price_targets['target_1']['label'], price_targets['target_1']['price'], price_targets['target_1']['pct'], price_targets['target_1']['risk_reward'], price_targets['target_1']['timeframe'], T['green'])
                t2 = _mk_target(price_targets['target_2']['label'], price_targets['target_2']['price'], price_targets['target_2']['pct'], price_targets['target_2']['risk_reward'], price_targets['target_2']['timeframe'], T['accent'])
                t3 = _mk_target(price_targets['target_3']['label'], price_targets['target_3']['price'], price_targets['target_3']['pct'], price_targets['target_3']['risk_reward'], price_targets['target_3']['timeframe'], T['amber'])
                s1 = _mk_stop('Tight', price_targets['stop_tight']['price'], price_targets['stop_tight']['pct'])
                s2 = _mk_stop('Normal ★', price_targets['stop_normal']['price'], price_targets['stop_normal']['pct'], True)
                s3 = _mk_stop('Wide', price_targets['stop_wide']['price'], price_targets['stop_wide']['pct'])
                atr_val = f"{price_targets['atr']:.2f}"
                pt_html = (
                    "<div style='background:" + _card + ";border:1px solid " + _border + ";border-radius:4px;padding:16px;margin-bottom:16px;'>"
                    "<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;'>"
                    "<div style='font-size:0.65rem;font-weight:700;color:" + _muted + ";text-transform:uppercase;letter-spacing:0.1em;'>Price Targets</div>"
                    "<div style='font-size:0.75rem;color:" + _muted + ";font-family:IBM Plex Mono;'>ATR: " + atr_val + "</div>"
                    "</div>"
                    "<div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-bottom:14px;'>" + t1 + t2 + t3 + "</div>"
                    "<div style='font-size:0.65rem;font-weight:700;color:" + _red + ";text-transform:uppercase;letter-spacing:0.08em;margin-bottom:8px;'>Stop Loss Levels</div>"
                    "<div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;'>" + s1 + s2 + s3 + "</div>"
                    "</div>"
                )
                st.markdown(pt_html, unsafe_allow_html=True)
            
            # Support/Resistance levels
            sr_levels = calculate_support_resistance(data, price)
            
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;color:{T['green']};'>📈 Resistance Levels</div>", unsafe_allow_html=True)
                if sr_levels['resistances']:
                    for r in sr_levels['resistances']:
                        st.markdown(f"""
                        <div class='data-row' style='border-left:3px solid {T["red"]};'>
                            <span style='font-family:IBM Plex Mono;font-weight:600;'>${r['price']:.2f}</span>
                            <span style='color:{T["red"]};font-size:0.85rem;'>+{r['pct']:.1f}%</span>
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    st.markdown(f"<div style='color:{T['muted']};font-size:0.85rem;'>No nearby resistance levels detected</div>", unsafe_allow_html=True)
            
            with col2:
                st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;color:{T['red']};'>📉 Support Levels</div>", unsafe_allow_html=True)
                if sr_levels['supports']:
                    for s in sr_levels['supports']:
                        st.markdown(f"""
                        <div class='data-row' style='border-left:3px solid {T["green"]};'>
                            <span style='font-family:IBM Plex Mono;font-weight:600;'>${s['price']:.2f}</span>
                            <span style='color:{T["green"]};font-size:0.85rem;'>{s['pct']:.1f}%</span>
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    st.markdown(f"<div style='color:{T['muted']};font-size:0.85rem;'>No nearby support levels detected</div>", unsafe_allow_html=True)
            
            st.markdown("<br>", unsafe_allow_html=True)
            
            # Seasonality section
            st.markdown(_section_header('Seasonality Analysis'), unsafe_allow_html=True)
            
            seasonality = calculate_seasonality_cached(ticker, len(data))
            
            if seasonality:
                # Current month signal
                signal_colors = {'bullish': T['green'], 'bearish': T['red'], 'neutral': T['text2']}
                signal_icons = {'bullish': '🟢', 'bearish': '🔴', 'neutral': '⚪'}
                
                st.markdown(f"""
                <div class='card' style='border-left:4px solid {signal_colors.get(seasonality["signal"], T["text2"])};margin-bottom:16px;'>
                    <div style='display:flex;justify-content:space-between;align-items:center;'>
                        <div>
                            <div style='font-size:0.75rem;color:{T["muted"]};text-transform:uppercase;'>Current Month Seasonality</div>
                            <div style='font-size:1.2rem;font-weight:700;color:{signal_colors.get(seasonality["signal"], T["text2"])};'>
                                {signal_icons.get(seasonality["signal"], "⚪")} {seasonality['signal'].upper()}
                            </div>
                            <div style='font-size:0.85rem;color:{T["text2"]};'>{seasonality['signal_text']}</div>
                        </div>
                        <div style='text-align:right;'>
                            <div style='font-family:IBM Plex Mono;font-size:1.5rem;font-weight:700;color:{signal_colors.get(seasonality["signal"], T["text2"])};'>
                                {seasonality['current_month']['avg_return']:+.1f}%
                            </div>
                            <div style='font-size:0.75rem;color:{T["muted"]};'>Historical Avg</div>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                # Seasonality chart
                season_chart = create_seasonality_chart(seasonality)
                if season_chart:
                    st.plotly_chart(season_chart, use_container_width=True, config={'displayModeBar': False})
                
                # Best and worst months
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"<div style='font-weight:600;margin-bottom:8px;color:{T['green']};'>🏆 Best Months</div>", unsafe_allow_html=True)
                    for m in seasonality['best_months']:
                        st.markdown(f"""
                        <div class='data-row'>
                            <span>{m['name']}</span>
                            <span style='color:{T["green"]};font-family:IBM Plex Mono;font-weight:600;'>{m['avg_return']:+.1f}%</span>
                        </div>
                        """, unsafe_allow_html=True)
                
                with col2:
                    st.markdown(f"<div style='font-weight:600;margin-bottom:8px;color:{T['red']};'>📉 Worst Months</div>", unsafe_allow_html=True)
                    for m in seasonality['worst_months']:
                        st.markdown(f"""
                        <div class='data-row'>
                            <span>{m['name']}</span>
                            <span style='color:{T["red"]};font-family:IBM Plex Mono;font-weight:600;'>{m['avg_return']:+.1f}%</span>
                        </div>
                        """, unsafe_allow_html=True)
            else:
                st.info("Not enough historical data for seasonality analysis (need 1+ year)")
        
        # ===== VALUATION TAB (Enhanced in v7.1!) =====
        with tabs[3]:
            if overview:
                # Get historical P/E data
                _pe_ratio_val = safe_float(overview.get('TrailingPE', 0))
                pe_data = get_historical_pe_data_cached(ticker, _pe_ratio_val)
                
                # Valuation verdict banner
                if pe_data:
                    verdict_colors = {'expensive': T['red'], 'cheap': T['green'], 'fair': T['text2']}
                    verdict_icons = {'expensive': '📈', 'cheap': '📉', 'fair': '➖'}
                    v_color = verdict_colors.get(pe_data['valuation_verdict'], T['text2'])
                    v_icon = verdict_icons.get(pe_data['valuation_verdict'], '➖')
                    
                    st.markdown(f"""
                    <div class='card' style='border-left:4px solid {v_color};margin-bottom:20px;'>
                        <div style='display:flex;justify-content:space-between;align-items:center;'>
                            <div>
                                <div style='font-size:0.75rem;color:{T["muted"]};text-transform:uppercase;margin-bottom:4px;'>Is {ticker} Expensive?</div>
                                <div style='font-size:1.4rem;font-weight:700;color:{v_color};'>{v_icon} {pe_data['valuation_verdict'].upper()}</div>
                                <div style='font-size:0.85rem;color:{T["text2"]};margin-top:4px;'>{pe_data['verdict_text']}</div>
                            </div>
                            <div style='text-align:right;'>
                                <div style='font-family:IBM Plex Mono;font-size:2rem;font-weight:700;color:{v_color};'>{pe_data['current_pe']:.1f}x</div>
                                <div style='font-size:0.75rem;color:{T["muted"]};'>Current P/E</div>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                
                # Two column layout
                col1, col2 = st.columns([1.5, 1])
                
                with col1:
                    # Historical P/E Chart
                    st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;'>📈 Historical P/E Ratio (24 Months)</div>", unsafe_allow_html=True)
                    if pe_data:
                        pe_chart = create_pe_history_chart(pe_data)
                        if pe_chart:
                            st.plotly_chart(pe_chart, use_container_width=True, config={'displayModeBar': False})
                        
                        # Comparison stats
                        st.markdown(f"""
                        <div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-top:12px;'>
                            <div class='metric-card'>
                                <div class='metric-value' style='color:{v_color};'>{pe_data['current_pe']:.1f}x</div>
                                <div class='metric-label'>Current P/E</div>
                            </div>
                            <div class='metric-card'>
                                <div class='metric-value' style='color:{T["text2"]};'>{pe_data['avg_pe']:.1f}x</div>
                                <div class='metric-label'>2Y Average</div>
                            </div>
                            <div class='metric-card'>
                                <div class='metric-value' style='color:{T["muted"]};'>{pe_data['sector_avg']}x</div>
                                <div class='metric-label'>{pe_data['sector'][:12]} Avg</div>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                    else:
                        st.info("P/E history not available for this stock")
                
                with col2:
                    # Current valuation metrics
                    st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;'>💰 Valuation Metrics</div>", unsafe_allow_html=True)
                    
                    val_metrics = [
                        ("P/E Ratio", overview.get('PERatio', 'N/A')),
                        ("Forward P/E", overview.get('ForwardPE', 'N/A')),
                        ("PEG Ratio", overview.get('PEGRatio', 'N/A')),
                        ("P/B Ratio", overview.get('PriceToBookRatio', 'N/A')),
                        ("P/S Ratio", overview.get('PriceToSalesRatioTTM', 'N/A')),
                        ("EV/EBITDA", overview.get('EVToEBITDA', 'N/A')),
                    ]
                    
                    for label, value in val_metrics:
                        st.markdown(f"<div class='data-row'><span>{label}</span><strong style='font-family:IBM Plex Mono;'>{value}</strong></div>", unsafe_allow_html=True)
                    
                    # Profitability
                    st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin:20px 0 12px;'>📊 Profitability</div>", unsafe_allow_html=True)
                    profit_metrics = [
                        ("Profit Margin", f"{safe_float(overview.get('ProfitMargin'))*100:.1f}%"),
                        ("ROE", f"{safe_float(overview.get('ReturnOnEquityTTM'))*100:.1f}%"),
                        ("ROA", f"{safe_float(overview.get('ReturnOnAssetsTTM'))*100:.1f}%"),
                    ]
                    for label, value in profit_metrics:
                        st.markdown(f"<div class='data-row'><span>{label}</span><strong style='font-family:IBM Plex Mono;'>{value}</strong></div>", unsafe_allow_html=True)
                
                # Analysis summary
                st.markdown(f"""
                <div class='analysis-block' style='margin-top:20px;'>
                    <div class='analysis-title'>Valuation Summary</div>
                    <div class='analysis-text'>
                        <strong>{ticker}</strong> trades at a P/E of <strong>{overview.get('PERatio', 'N/A')}</strong> 
                        (forward: <strong>{overview.get('ForwardPE', 'N/A')}</strong>).
                        {f"This is <strong>{pe_data['vs_sector']}</strong> the {pe_data['sector']} sector average of {pe_data['sector_avg']}x." if pe_data else ""}
                        {'<br><br>The forward P/E being lower than trailing suggests analysts expect earnings growth.' if safe_float(overview.get('ForwardPE'), 999) < safe_float(overview.get('PERatio'), 0) else ''}
                        {f"<br><br><strong>Historical:</strong> {pe_data['verdict_text']}." if pe_data else ""}
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.info("Valuation data not available. Try a larger cap stock.")
        
        # ===== SHOULD I BUY TAB =====
        with tabs[4]:
            # Use 52-week adjusted score
            base_score = analysis['score']
            bullish = len([s for s in analysis['signals'] if s['type'] == 'bullish'])
            bearish = len([s for s in analysis['signals'] if s['type'] == 'bearish'])
            is_bullish = bullish > bearish
            w52_adj, w52_reason = calculate_52week_score_adjustment(w52, is_bullish)
            score = max(0, min(10, base_score + w52_adj))
            
            # Verdict
            if score >= 7: verdict, vc = "Strong Buy", T['green']
            elif score >= 5: verdict, vc = "Buy", T['green']
            elif score >= 4: verdict, vc = "Hold", T['accent']
            else: verdict, vc = "Avoid", T['red']
            
            st.markdown(f"""
            <div class='verdict-box' style='border-color:{vc};'>
                <div class='verdict-label'>Should You Buy {ticker}?</div>
                <div class='verdict-text' style='color:{vc};'>{verdict}</div>
                <div class='verdict-sub'>AI Score: {score:.1f}/10 (includes 52W context: {w52_adj:+.1f})</div>
            </div>
            """, unsafe_allow_html=True)
            
            # Metrics row
            cols = st.columns(5)
            metrics = [
                ("Conclusion", verdict, vc),
                ("Price", f"${price:,.2f}", T['text']),
                ("1D Change", f"{chg_pct:+.2f}%", T['green'] if chg_pct > 0 else T['red']),
                ("52W Position", f"{w52['position']:.0f}%", zone_colors.get(w52['zone'], T['text2'])),
                ("Updated", datetime.now().strftime('%Y/%m/%d'), T['muted']),
            ]
            for i, (label, value, color) in enumerate(metrics):
                with cols[i]:
                    st.markdown(f"<div class='metric-card'><div class='metric-value' style='color:{color};'>{value}</div><div class='metric-label'>{label}</div></div>", unsafe_allow_html=True)
            
            # Analysis
            analysis_text = generate_analysis_text(ticker, analysis, overview)
            st.markdown(analysis_text)
            
            # Signals
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"<div style='font-weight:700;color:{T['green']};margin:16px 0 10px;'>✅ Bullish Signals ({bullish})</div>", unsafe_allow_html=True)
                for sig in [s for s in analysis['signals'] if s['type'] == 'bullish'][:5]:
                    st.markdown(f"<div class='signal-card bullish'><strong>{sig['signal']}</strong><div style='font-size:0.82rem;color:{T['text2']};'>{sig.get('reason', '')}</div></div>", unsafe_allow_html=True)
            with col2:
                st.markdown(f"<div style='font-weight:700;color:{T['red']};margin:16px 0 10px;'>⚠️ Bearish Signals ({bearish})</div>", unsafe_allow_html=True)
                for sig in [s for s in analysis['signals'] if s['type'] == 'bearish'][:5]:
                    st.markdown(f"<div class='signal-card bearish'><strong>{sig['signal']}</strong><div style='font-size:0.82rem;color:{T['text2']};'>{sig.get('reason', '')}</div></div>", unsafe_allow_html=True)
        
        # ===== NEWS TAB =====
        with tabs[5]:
            st.markdown(f"<div style='font-weight:700;margin-bottom:16px;'>Latest News for {ticker}</div>", unsafe_allow_html=True)
            news = get_news(ticker, 8)
            for n in news:
                sc = T['green'] if n['sentiment'] == 'positive' else T['red'] if n['sentiment'] == 'negative' else T['muted']
                bc = "badge-bullish" if n['sentiment'] == 'positive' else "badge-bearish" if n['sentiment'] == 'negative' else "badge-neutral"
                st.markdown(f"""
                <div class='card' style='border-left:4px solid {sc};'>
                    <div style='font-weight:600;margin-bottom:6px;'>{n['headline']}</div>
                    <div style='display:flex;justify-content:space-between;align-items:center;'>
                        <span style='font-size:0.8rem;color:{T["muted"]};'>{n['source']} • {n['time']}</span>
                        <span class='badge {bc}'>{n['sentiment'].title()}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)

# ==================== HOME PAGE ====================
elif st.session_state.page == 'home':
    # ══════════════════════════════════════════════════════════════
    # HUB 1: MARKETS  (Dashboard + Signals + Picks)
    # ══════════════════════════════════════════════════════════════
    st.markdown(_section_header('Markets'), unsafe_allow_html=True)

    mkt_tab1, mkt_tab2, mkt_tab3 = st.tabs(["📊 Dashboard", "📡 Signals", "🎯 AI Picks"])

    with mkt_tab1:
        # ── Data ──────────────────────────────────────────────────────────────
        indices  = get_indices()
        picks    = get_picks(5)
        signals  = get_signals(5)
        news     = get_news(limit=4)
        pf_pnl_pct = (pf_pnl / pf_cost * 100) if pf_cost > 0 else 0
        day_pnl = sum(
            (pf_quotes.get(p['ticker'], {}).get('change', 0) or 0) * p['shares']
            for p in st.session_state.portfolio
        )

        # ── HERO MARKET BAR ────────────────────────────────────────────────────
        # Large ticker-tape style index cards
        idx_cols = st.columns(len(indices))
        for _ci, (_idx, _col) in enumerate(zip(indices, idx_cols)):
            _pct  = _idx['change_pct']
            _clr  = T['green'] if _pct >= 0 else T['red']
            _bg   = T['green'] + '12' if _pct >= 0 else T['red'] + '10'
            _arr  = "▲" if _pct >= 0 else "▼"
            _price = _idx.get('price', 0)
            with _col:
                st.markdown(
                    f"<div style='background:linear-gradient(160deg,{T['card']}F8,{T['card2']}EE);"
                    f"border:1px solid {T['border']};border-radius:14px;padding:18px 16px;"
                    f"position:relative;overflow:hidden;text-align:center;'>"
                    f"<div style='position:absolute;inset:0;background:radial-gradient(ellipse at 50% 120%,{_clr}18,transparent 70%);'></div>"
                    f"<div style='position:absolute;top:0;left:0;right:0;height:2px;"
                    f"background:linear-gradient(90deg,transparent,{_clr}88,transparent);'></div>"
                    f"<div style='font-size:0.58rem;color:{T['muted']};text-transform:uppercase;"
                    f"letter-spacing:0.14em;margin-bottom:6px;position:relative;'>{_idx['name']}</div>"
                    f"<div style='font-family:IBM Plex Mono;font-size:1.35rem;font-weight:700;"
                    f"color:{T['text']};letter-spacing:-0.02em;margin-bottom:4px;position:relative;'>"
                    f"{'${:,.0f}'.format(_price) if _price else '—'}</div>"
                    f"<div style='font-family:IBM Plex Mono;font-size:0.95rem;font-weight:600;"
                    f"color:{_clr};position:relative;'>{_arr} {abs(_pct):.2f}%</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

        # ── MAIN GRID: left wide column + right column ─────────────────────────
        col_left, col_right = st.columns([1.6, 1])

        with col_left:
            # ── Portfolio snapshot hero card ───────────────────────────────────
            _pf_clr  = T['green'] if pf_pnl >= 0 else T['red']
            _day_clr = T['green'] if day_pnl >= 0 else T['red']
            _pnl_sign = '+' if pf_pnl >= 0 else ''
            _day_sign = '+' if day_pnl >= 0 else ''
            st.markdown(
                f"<div style='background:linear-gradient(135deg,{T['card']}F8,{T['card2']}EE);"
                f"border:1px solid {T['border']};border-radius:16px;padding:22px 24px;"
                f"margin-bottom:14px;position:relative;overflow:hidden;'>"
                f"<div style='position:absolute;top:-30px;right:-30px;width:160px;height:160px;"
                f"border-radius:50%;background:radial-gradient(circle,{_pf_clr}15,transparent 70%);'></div>"
                f"<div style='font-size:0.58rem;color:{T['muted']};text-transform:uppercase;"
                f"letter-spacing:0.14em;margin-bottom:14px;'>Portfolio Overview</div>"
                f"<div style='display:flex;align-items:flex-end;gap:20px;flex-wrap:wrap;'>"
                f"<div>"
                f"<div style='font-family:IBM Plex Mono;font-size:2rem;font-weight:700;"
                f"color:{T['text']};letter-spacing:-0.03em;line-height:1;'>${pf_value:,.0f}</div>"
                f"<div style='font-size:0.72rem;color:{T['text2']};margin-top:6px;'>Total Value</div>"
                f"</div>"
                f"<div style='padding-left:20px;border-left:1px solid {T['border']};'>"
                f"<div style='font-family:IBM Plex Mono;font-size:1.3rem;font-weight:700;color:{_pf_clr};'>"
                f"{_pnl_sign}${abs(pf_pnl):,.0f}</div>"
                f"<div style='font-size:0.72rem;color:{T['text2']};margin-top:6px;'>"
                f"All-time P&amp;L &nbsp;<span style='color:{_pf_clr};font-weight:600;'>"
                f"({_pnl_sign}{abs(pf_pnl_pct):.1f}%)</span></div>"
                f"</div>"
                f"<div style='padding-left:20px;border-left:1px solid {T['border']};'>"
                f"<div style='font-family:IBM Plex Mono;font-size:1.3rem;font-weight:700;color:{_day_clr};'>"
                f"{_day_sign}${abs(day_pnl):,.0f}</div>"
                f"<div style='font-size:0.72rem;color:{T['text2']};margin-top:6px;'>Today's P&amp;L</div>"
                f"</div>"
                f"</div>"
                f"</div>",
                unsafe_allow_html=True
            )

            # ── Position mini-cards row ────────────────────────────────────────
            if st.session_state.portfolio:
                _pos_cols = st.columns(min(len(st.session_state.portfolio), 4))
                for _pc, _pos in zip(_pos_cols, st.session_state.portfolio[:4]):
                    _q   = pf_quotes.get(_pos['ticker'], {})
                    _pr  = _q.get('price', _pos['avg_cost'])
                    _chd = _q.get('change_pct', 0)
                    _ret = (_pr / _pos['avg_cost'] - 1) * 100 if _pos['avg_cost'] > 0 else 0
                    _rc  = T['green'] if _ret >= 0 else T['red']
                    _logo = render_stock_logo(_pos['ticker'], size=28)
                    with _pc:
                        st.markdown(
                            f"<div style='background:linear-gradient(135deg,{T['card']}F0,{T['card2']}E0);"
                            f"border:1px solid {T['border']};border-radius:12px;padding:12px 14px;"
                            f"position:relative;overflow:hidden;cursor:pointer;'>"
                            f"<div style='position:absolute;top:0;left:0;right:0;height:2px;"
                            f"background:{_rc}77;'></div>"
                            f"<div style='display:flex;align-items:center;gap:8px;margin-bottom:8px;'>"
                            f"{_logo}"
                            f"<span style='font-family:IBM Plex Mono;font-weight:700;font-size:0.85rem;color:{T['text']};'>{_pos['ticker']}</span>"
                            f"</div>"
                            f"<div style='font-family:IBM Plex Mono;font-size:0.95rem;font-weight:600;color:{T['text']};'>${_pr:,.2f}</div>"
                            f"<div style='font-family:IBM Plex Mono;font-size:0.75rem;color:{_rc};margin-top:2px;'>"
                            f"{'↑' if _ret >= 0 else '↓'} {abs(_ret):.1f}%</div>"
                            f"</div>",
                            unsafe_allow_html=True
                        )
                        # click handled via Research nav - no stray button

            st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
            if st.button("Open Portfolio →", key="dash_port_btn", use_container_width=True):
                st.session_state.page = 'portfolio'
                st.rerun()

            st.markdown("<div style='height:20px;'></div>", unsafe_allow_html=True)

            # ── News strip ─────────────────────────────────────────────────────
            st.markdown(
                f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
                f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:12px;"
                f"display:flex;align-items:center;gap:8px;'>"
                f"<span style='color:{T['accent']};'>▍</span> Latest News"
                f"<div style='flex:1;height:1px;"
                f"background:linear-gradient(90deg,{T['accent']}44,transparent);margin-left:8px;'></div>"
                f"</div>",
                unsafe_allow_html=True
            )
            for _n in news[:4]:
                _sc = T['green'] if _n['sentiment'] == 'positive' else T['red'] if _n['sentiment'] == 'negative' else T['muted']
                _sent_label = '↑ Positive' if _n['sentiment'] == 'positive' else '↓ Negative' if _n['sentiment'] == 'negative' else '— Neutral'
                st.markdown(
                    f"<div style='background:linear-gradient(135deg,{T['card']}F0,{T['card2']}E0);"
                    f"border:1px solid {T['border']};border-left:3px solid {_sc};"
                    f"border-radius:0 10px 10px 0;padding:12px 16px;margin-bottom:8px;"
                    f"display:flex;align-items:center;justify-content:space-between;gap:16px;'>"
                    f"<div style='flex:1;min-width:0;'>"
                    f"<div style='font-size:0.85rem;font-weight:600;color:{T['text']};line-height:1.4;"
                    f"white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'>{_n['headline'][:72]}…</div>"
                    f"<div style='font-size:0.67rem;color:{T['muted']};margin-top:4px;'>{_n['source']} · {_n['time']}</div>"
                    f"</div>"
                    f"<div style='font-size:0.65rem;font-weight:600;color:{_sc};white-space:nowrap;"
                    f"background:{_sc}15;padding:3px 8px;border-radius:99px;'>{_sent_label}</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

        with col_right:
            # ── AI Top Picks ───────────────────────────────────────────────────
            st.markdown(
                f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
                f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:12px;"
                f"display:flex;align-items:center;gap:8px;'>"
                f"<span style='color:{T['accent']};'>▍</span> AI Top Picks"
                f"<div style='flex:1;height:1px;"
                f"background:linear-gradient(90deg,{T['accent']}44,transparent);margin-left:8px;'></div>"
                f"</div>",
                unsafe_allow_html=True
            )
            for _p in picks[:5]:
                _sc_clr  = T['green'] if _p['score'] >= 80 else T['accent'] if _p['score'] >= 60 else T['amber']
                _p_chg   = _p.get('change_pct', 0)
                _chg_clr = T['green'] if _p_chg >= 0 else T['red']
                _logo    = render_stock_logo(_p['ticker'], size=26)
                st.markdown(
                    f"<div style='background:linear-gradient(135deg,{T['card']}F0,{T['card2']}E0);"
                    f"border:1px solid {T['border']};border-radius:12px;padding:12px 14px;"
                    f"margin-bottom:8px;display:flex;align-items:center;gap:10px;'>"
                    f"<div style='position:relative;flex-shrink:0;'>"
                    f"{_logo}"
                    f"<div style='position:absolute;bottom:-2px;right:-2px;width:10px;height:10px;"
                    f"border-radius:50%;background:{_sc_clr};"
                    f"border:2px solid {T['card']};'></div>"
                    f"</div>"
                    f"<div style='flex:1;min-width:0;'>"
                    f"<div style='font-family:IBM Plex Mono;font-weight:700;font-size:0.88rem;"
                    f"color:{T['text']};'>{_p['ticker']}</div>"
                    f"<div style='font-size:0.65rem;color:{T['muted']};margin-top:1px;"
                    f"white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'>{_p['signal']}</div>"
                    f"</div>"
                    f"<div style='text-align:right;flex-shrink:0;'>"
                    f"<div style='font-family:IBM Plex Mono;font-size:0.88rem;font-weight:700;"
                    f"color:{_sc_clr};'>{_p['score']}%</div>"
                    f"<div style='font-family:IBM Plex Mono;font-size:0.7rem;color:{_chg_clr};'>"
                    f"{_p_chg:+.1f}%</div>"
                    f"</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )
                # click handled via Research nav - no stray button

            st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

            # ── Hot Signals ────────────────────────────────────────────────────
            st.markdown(
                f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
                f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:12px;"
                f"display:flex;align-items:center;gap:8px;'>"
                f"<span style='color:{T['green']};'>▍</span> Hot Signals"
                f"<div style='flex:1;height:1px;"
                f"background:linear-gradient(90deg,{T['green']}44,transparent);margin-left:8px;'></div>"
                f"</div>",
                unsafe_allow_html=True
            )
            for _s in signals[:4]:
                _conf_clr = T['green'] if _s['confidence'] >= 80 else T['accent'] if _s['confidence'] >= 60 else T['amber']
                _logo     = render_stock_logo(_s['ticker'], size=24)
                # Mini confidence bar width
                _bar_w    = _s['confidence']
                st.markdown(
                    f"<div style='background:linear-gradient(135deg,{T['card']}F0,{T['card2']}E0);"
                    f"border:1px solid {T['border']};border-radius:10px;padding:10px 12px;"
                    f"margin-bottom:7px;'>"
                    f"<div style='display:flex;align-items:center;gap:8px;margin-bottom:6px;'>"
                    f"{_logo}"
                    f"<div style='flex:1;'>"
                    f"<div style='font-family:IBM Plex Mono;font-weight:700;font-size:0.85rem;"
                    f"color:{T['text']};'>{_s['ticker']}</div>"
                    f"<div style='font-size:0.62rem;color:{T['muted']};'>{_s['signal_type']}</div>"
                    f"</div>"
                    f"<div style='text-align:right;'>"
                    f"<div style='font-family:IBM Plex Mono;font-size:0.85rem;font-weight:700;"
                    f"color:{_conf_clr};'>{_s['confidence']}%</div>"
                    f"<div style='font-size:0.65rem;color:{T['green']};'>+{_s['potential_pct']}%</div>"
                    f"</div>"
                    f"</div>"
                    f"<div style='width:100%;height:2px;background:{T['border']};border-radius:1px;'>"
                    f"<div style='width:{_bar_w}%;height:2px;background:linear-gradient(90deg,{_conf_clr},{_conf_clr}88);border-radius:1px;'></div>"
                    f"</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

            # ── Performance strip (if data exists) ────────────────────────────
            if st.session_state.picks_performance:
                hs = get_performance_stats()
                if hs:
                    st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)
                    st.markdown(
                        f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
                        f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:10px;"
                        f"display:flex;align-items:center;gap:8px;'>"
                        f"<span style='color:{T['amber']};'>▍</span> My Performance"
                        f"<div style='flex:1;height:1px;"
                        f"background:linear-gradient(90deg,{T['amber']}44,transparent);margin-left:8px;'></div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )
                    _wr_clr = T['green'] if hs['win_rate'] >= 50 else T['red']
                    _ar_clr = T['green'] if hs['avg_pct'] >= 0 else T['red']
                    st.markdown(
                        f"<div style='background:linear-gradient(135deg,{T['card']}F0,{T['card2']}E0);"
                        f"border:1px solid {T['border']};border-radius:12px;padding:14px;"
                        f"display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;'>"
                        f"<div>"
                        f"<div style='font-family:IBM Plex Mono;font-size:1.1rem;font-weight:700;color:{T['accent']};'>{hs['total']}</div>"
                        f"<div style='font-size:0.6rem;color:{T['muted']};margin-top:3px;text-transform:uppercase;letter-spacing:0.08em;'>Picks</div>"
                        f"</div>"
                        f"<div style='border-left:1px solid {T['border']};border-right:1px solid {T['border']};'>"
                        f"<div style='font-family:IBM Plex Mono;font-size:1.1rem;font-weight:700;color:{_wr_clr};'>{hs['win_rate']:.0f}%</div>"
                        f"<div style='font-size:0.6rem;color:{T['muted']};margin-top:3px;text-transform:uppercase;letter-spacing:0.08em;'>Win Rate</div>"
                        f"</div>"
                        f"<div>"
                        f"<div style='font-family:IBM Plex Mono;font-size:1.1rem;font-weight:700;color:{_ar_clr};'>{hs['avg_pct']:+.1f}%</div>"
                        f"<div style='font-size:0.6rem;color:{T['muted']};margin-top:3px;text-transform:uppercase;letter-spacing:0.08em;'>Avg Return</div>"
                        f"</div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )


    with mkt_tab2:
        st.markdown(_section_header('Signals'), unsafe_allow_html=True)

        sigs = get_signals(10)
        cols = st.columns(4)
        with cols[0]: st.metric("Active", len(sigs))
        with cols[1]: st.metric("Avg Confidence", f"{np.mean([s['confidence'] for s in sigs]):.0f}%")
        with cols[2]: st.metric("Avg Potential", f"+{np.mean([s['potential_pct'] for s in sigs]):.1f}%")
        with cols[3]: st.metric("Tracked", len(st.session_state.signal_history))

        st.markdown("---")

        for i, s in enumerate(sigs):
            conf_c = T['green'] if s['confidence'] >= 80 else T['accent']
            st.markdown(f"""
            <div class='signal-card' style='border-left-color:{T["accent"]};'>
                <div style='display:flex;justify-content:space-between;'>
                    <div>
                        <strong style='font-size:1.1rem;'>{s['ticker']}</strong>
                        <span style='color:{T["accent"]};margin-left:8px;'>{s['signal_type']}</span>
                        <div style='font-size:0.85rem;color:{T["muted"]};margin-top:4px;'>{s['reason']}</div>
                    </div>
                    <div style='text-align:right;'>
                        <div style='font-size:1.5rem;font-weight:800;color:{conf_c};'>{s['confidence']}%</div>
                        <div style='color:{T["green"]};font-weight:600;'>+{s['potential_pct']}%</div>
                    </div>
                </div>
                <div style='display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px;'>
                    <div class='metric-card'><div style='color:{T["accent"]};font-weight:700;'>${s['price']:,.2f}</div><div class='metric-label'>Entry</div></div>
                    <div class='metric-card'><div style='color:{T["green"]};font-weight:700;'>${s['target_1']:,.2f}</div><div class='metric-label'>Target 1</div></div>
                    <div class='metric-card'><div style='color:{T["green"]};font-weight:700;'>${s['target_2']:,.2f}</div><div class='metric-label'>Target 2</div></div>
                    <div class='metric-card'><div style='color:{T["red"]};font-weight:700;'>${s['stop_loss']:,.2f}</div><div class='metric-label'>Stop</div></div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            sc1, sc2, sc3 = st.columns(3)
            with sc1:
                if st.button(f"📊 Analyze {s['ticker']}", key=f"sig_{i}", use_container_width=True):
                    st.session_state.ticker = s['ticker']
                    st.session_state.page = 'stock'
                    st.rerun()
            with sc2:
                if st.button(f"📌 Track Signal", key=f"track_{i}", use_container_width=True):
                    track_signal({
                        'ticker': s['ticker'], 'signal_type': s['signal_type'],
                        'entry': s['price'], 'target_1': s['target_1'],
                        'target_2': s['target_2'], 'stop_loss': s['stop_loss'],
                        'confidence': s['confidence']
                    })
                    st.success(f"Tracking {s['ticker']}!")
            with sc3:
                already_perf = any(p['ticker'] == s['ticker'] for p in st.session_state.picks_performance)
                perf_label = "✅ In Tracker" if already_perf else "📈 Track vs Benchmarks"
                if st.button(perf_label, key=f"sig_perf_{i}", use_container_width=True, disabled=already_perf):
                    log_pick_to_performance(
                        s['ticker'], 'swing_signals', s['signal_type'],
                        s['target_2'], s['stop_loss'], s['price'], '1-3 weeks'
                    )
                    st.success(f"{s['ticker']} added to Performance Tracker!")
                    st.rerun()

        # ==================== PICKS PAGE ====================

    with mkt_tab3:
        st.markdown(_section_header('AI Stock Picks'), unsafe_allow_html=True)

        already_tracked = {p['ticker'] for p in st.session_state.picks_performance}

        for p in get_picks(10):
            is_tracked = p['ticker'] in already_tracked
            score_c = T['green'] if p['score'] >= 85 else T['accent'] if p['score'] >= 75 else T['text2']
            st.markdown(f"""
            <div class='card' style='border-left:3px solid {score_c};'>
                <div style='display:flex;justify-content:space-between;align-items:center;'>
                    <div style='display:flex;align-items:center;gap:12px;'>
                        <span style='font-family:IBM Plex Mono;font-size:1.3rem;font-weight:900;color:{T["accent"]};'>#{p['rank']}</span>
                        <div>
                            <strong style='font-size:1.05rem;'>{p['ticker']}</strong>
                            <span style='font-size:0.75rem;color:{T["muted"]};margin-left:8px;'>{p['name'][:28]}</span>
                            <div style='font-size:0.75rem;color:{T["muted"]};margin-top:2px;'>{p.get('sector','')}</div>
                        </div>
                    </div>
                    <div style='text-align:right;'>
                        <div style='font-family:IBM Plex Mono;font-size:1.4rem;font-weight:800;color:{score_c};'>{p['score']}%</div>
                        <div class='{cclass(p["change_pct"])}' style='font-size:0.8rem;'>{p['change_pct']:+.2f}% today</div>
                    </div>
                </div>
                <div style='display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px;'>
                    <div style='background:{T["bg"]};padding:8px;border-radius:3px;text-align:center;'>
                        <div style='font-family:IBM Plex Mono;font-size:0.9rem;color:{T["text"]};font-weight:600;'>${p['price']:,.2f}</div>
                        <div style='font-size:0.6rem;color:{T["muted"]};text-transform:uppercase;'>Entry</div>
                    </div>
                    <div style='background:{T["bg"]};padding:8px;border-radius:3px;text-align:center;'>
                        <div style='font-family:IBM Plex Mono;font-size:0.9rem;color:{T["green"]};font-weight:600;'>${p['target']:,.2f}</div>
                        <div style='font-size:0.6rem;color:{T["muted"]};text-transform:uppercase;'>Target</div>
                    </div>
                    <div style='background:{T["bg"]};padding:8px;border-radius:3px;text-align:center;'>
                        <div style='font-family:IBM Plex Mono;font-size:0.9rem;color:{T["red"]};font-weight:600;'>${p['stop']:,.2f}</div>
                        <div style='font-size:0.6rem;color:{T["muted"]};text-transform:uppercase;'>Stop</div>
                    </div>
                    <div style='background:{T["bg"]};padding:8px;border-radius:3px;text-align:center;'>
                        <div style='font-family:IBM Plex Mono;font-size:0.9rem;color:{T["accent"]};font-weight:600;'>{p['risk_reward']}</div>
                        <div style='font-size:0.6rem;color:{T["muted"]};text-transform:uppercase;'>R:R</div>
                    </div>
                </div>
                <div style='margin-top:8px;font-size:0.78rem;color:{T["muted"]};'>{p['signal']} · {p.get("timeframe","")}</div>
            </div>
            """, unsafe_allow_html=True)

            btn_c1, btn_c2, btn_c3 = st.columns(3)
            with btn_c1:
                if st.button(f"📊 Analyze {p['ticker']}", key=f"pick_analyze_{p['ticker']}", use_container_width=True):
                    st.session_state.ticker = p['ticker']
                    st.session_state.page = 'stock'
                    st.rerun()
            with btn_c2:
                track_label = "✅ Tracked" if is_tracked else "📌 Track Performance"
                if st.button(track_label, key=f"pick_track_{p['ticker']}", use_container_width=True, disabled=is_tracked):
                    log_pick_to_performance(
                        p['ticker'], 'ai_picks', p['signal'],
                        p['target'], p['stop'], p['price'], p.get('timeframe', '1-2 weeks')
                    )
                    st.success(f"Now tracking {p['ticker']} performance vs S&P 500 & QQQ!")
                    st.rerun()
            with btn_c3:
                if st.button("📈 View Performance", key=f"pick_perf_{p['ticker']}", use_container_width=True):
                    st.session_state.page = 'portfolio'
                    st.rerun()

elif st.session_state.page == 'portfolio':
    # ══════════════════════════════════════════════════════════════
    # HUB 2: PORTFOLIO  (Portfolio + Performance + Risk)
    # ══════════════════════════════════════════════════════════════
    st.markdown(_section_header('Portfolio'), unsafe_allow_html=True)

    port_tab1, port_tab2, port_tab3 = st.tabs(["💼 Holdings", "📈 Performance", "⚡ Risk"])

    with port_tab1:
        pf_pnl_pct = (pf_pnl / pf_cost * 100) if pf_cost > 0 else 0
        day_pnl = sum(
            (pf_quotes.get(p['ticker'], {}).get('change', 0) or 0) * p['shares']
            for p in st.session_state.portfolio
        )
        day_pnl_pct = (day_pnl / pf_value * 100) if pf_value > 0 else 0


        # ── KPI strip ─────────────────────────────────────────────────────────
        # KPI strip
        kpi_data = [
            ("Portfolio Value",  f"${pf_value:,.2f}",       T['text']),
            ("Total Cost Basis", f"${pf_cost:,.2f}",        T['muted']),
            ("Total P&L",        f"${pf_pnl:+,.2f}",        T['green'] if pf_pnl >= 0 else T['red']),
            ("Total Return",     f"{pf_pnl_pct:+.2f}%",     T['green'] if pf_pnl_pct >= 0 else T['red']),
            ("Day P&L",          f"${day_pnl:+,.2f}",       T['green'] if day_pnl >= 0 else T['red']),
        ]
        kpi_cols = st.columns(5)
        for col, (lbl, val, color) in zip(kpi_cols, kpi_data):
            with col:
                st.markdown(
                    f"<div style='background:linear-gradient(135deg,{T['card']}F8,{T['card2']}EE);"
                    f"border:1px solid {T['border']};border-radius:14px;padding:22px 18px;"
                    f"position:relative;overflow:hidden;'>"
                    f"<div style='position:absolute;top:0;left:0;right:0;height:2px;"
                    f"background:linear-gradient(90deg,{color}88,transparent);'></div>"
                    f"<div style='font-size:0.58rem;color:{T['muted']};text-transform:uppercase;"
                    f"letter-spacing:0.1em;margin-bottom:12px;font-weight:600;'>{lbl}</div>"
                    f"<div style='font-family:IBM Plex Mono;font-size:1.3rem;font-weight:700;"
                    f"color:{color};letter-spacing:-0.02em;'>{val}</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        
        # Portfolio value chart (30-day)
        _pf_chart_key = str(sorted([(p['ticker'], p['shares']) for p in st.session_state.portfolio]))
        chart_data = get_portfolio_chart_data(_pf_chart_key)
        
        if chart_data is not None and len(chart_data) > 2:
            chart_color = T['green'] if float(chart_data.iloc[-1]) >= float(chart_data.iloc[0]) else T['red']
            fill_color = '#1a3a2a' if chart_color == T['green'] else '#3a1a1a'
            fig_pf = go.Figure()
            fig_pf.add_trace(go.Scatter(
                x=list(chart_data.index), y=list(chart_data.values),
                mode='lines', line=dict(color=chart_color, width=2.5),
                fill='tozeroy', fillcolor=fill_color,
                hovertemplate='<b>%{x|%b %d}</b><br>$%{y:,.0f}<extra></extra>'
            ))
            fig_pf.update_layout(
                height=200, margin=dict(l=0, r=0, t=8, b=0),
                paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                xaxis=dict(showgrid=False, showline=False, zeroline=False,
                           tickfont=dict(size=9, color=T['muted']), tickformat='%b %d'),
                yaxis=dict(showgrid=True, gridcolor=T['border'], showline=False, zeroline=False,
                           tickformat='$,.0f', tickfont=dict(size=9, color=T['muted'])),
                showlegend=False, hoverlabel=dict(bgcolor=T['card2'], bordercolor=T['border'])
            )
            st.plotly_chart(fig_pf, use_container_width=True, config={'displayModeBar': False})
        else:
            st.markdown(f"<div style='text-align:center;padding:40px;color:{T['muted']};font-size:0.85rem;background:{T['card']};border-radius:4px;border:1px solid {T['border']};'>30-day chart will appear once data loads</div>", unsafe_allow_html=True)
        
        # Allocation breakdown
        if st.session_state.portfolio and pf_value > 0:
            st.markdown(f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin:16px 0 10px;'>Position Breakdown</div>", unsafe_allow_html=True)
            alloc_cols = st.columns(min(len(st.session_state.portfolio), 6))
            for col, pos in zip(alloc_cols, st.session_state.portfolio):
                q = pf_quotes.get(pos['ticker'], {})
                pr = q.get('price', pos['avg_cost'])
                pos_val = pr * pos['shares']
                pct = (pos_val / pf_value * 100) if pf_value > 0 else 0
                pos_ret = (pr / pos['avg_cost'] - 1) * 100 if pos['avg_cost'] > 0 else 0
                bar_color = T['green'] if pos_ret >= 0 else T['red']
                with col:
                    st.markdown(
                        f"<div style='background:linear-gradient(135deg,{T['card']}F8,{T['card2']}EE);"
                        f"border:1px solid {T['border']};border-radius:14px;"
                        f"padding:20px 16px;text-align:center;position:relative;overflow:hidden;'>"
                        f"<div style='position:absolute;top:0;left:0;right:0;height:2px;"
                        f"background:linear-gradient(90deg,{bar_color}77,transparent);'></div>"
                        f"<div style='font-family:IBM Plex Mono;font-weight:700;font-size:1rem;"
                        f"color:{T['text']};margin-bottom:6px;'>{pos['ticker']}</div>"
                        f"<div style='font-size:0.68rem;color:{T['muted']};margin-bottom:12px;'>{pct:.1f}% of portfolio</div>"
                        f"<div style='width:100%;height:4px;background:{T['border']};border-radius:2px;margin-bottom:12px;'>"
                        f"<div style='width:{min(pct,100):.0f}%;height:4px;background:{bar_color};border-radius:2px;'></div></div>"
                        f"<div style='font-family:IBM Plex Mono;font-size:0.9rem;color:{bar_color};"
                        f"font-weight:700;margin-bottom:4px;'>{pos_ret:+.1f}%</div>"
                        f"<div style='font-size:0.7rem;color:{T['text2']};'>${pos_val:,.0f}</div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )
        
        # ─── TAB 2: POSITIONS (live table + per-position AI guidance) ────

        st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)

        # ── Positions section header ───────────────────────────────────────────
        st.markdown(
        f"<div style='font-size:0.6rem;font-weight:700;color={T['accent']};text-transform:uppercase;"
        f"letter-spacing:0.15em;margin-bottom:12px;display:flex;align-items:center;gap:8px;'>"
        f"<span style='color:{T['accent']};'>▍</span> Positions"
        f"<div style='flex:1;height:1px;background:linear-gradient(90deg,{T['accent']}44,transparent);margin-left:8px;'></div>"
        f"</div>",
        unsafe_allow_html=True
        )
        # Add position
        with st.expander("＋ Add New Position"):
            ac1, ac2, ac3, ac4, ac5 = st.columns([1.5, 1, 1, 1.5, 1])
            with ac1: nt = st.text_input("Ticker", key="new_t", placeholder="NVDA").upper().strip()
            with ac2: ns = st.number_input("Shares", min_value=0.001, value=10.0, step=1.0, key="new_s")
            with ac3: nc = st.number_input("Avg Cost ($)", min_value=0.01, value=100.0, step=1.0, key="new_c")
            with ac4: nd = st.text_input("Date Purchased (optional)", key="new_d", placeholder="2025-01-15")
            with ac5:
                st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
                if st.button("Add Position", key="add_pos", use_container_width=True) and nt:
                    db.add_position(_uid, nt, ns, nc,
                                    date_added=nd or datetime.now().strftime('%Y-%m-%d'))
                    st.session_state.portfolio = db.get_portfolio(_uid)
                    st.rerun()
        
        if not st.session_state.portfolio:
            st.markdown(f"<div style='text-align:center;padding:48px;color:{T['muted']};'>No positions yet. Add one above.</div>", unsafe_allow_html=True)
        else:
            # Table header
            st.markdown(f"""
            <div style='display:grid;grid-template-columns:1.2fr 0.9fr 0.9fr 0.8fr 1fr 1fr 0.8fr;gap:6px;
                        padding:7px 14px;background:{T['card2']};border-radius:3px 3px 0 0;margin-bottom:1px;'>
                {''.join(f"<div style='font-size:0.58rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.09em;'>{h}</div>"
                         for h in ['Ticker', 'Price / Day %', 'Avg Cost', 'Shares', 'Value', 'P&L', 'Actions'])}
            </div>
            """, unsafe_allow_html=True)
        
            for i, pos in enumerate(st.session_state.portfolio):
                q = pf_quotes.get(pos['ticker'], {})
                pr = q.get('price', pos['avg_cost'])
                chg_d = q.get('change_pct', 0)
                pos_val = pr * pos['shares']
                pos_pnl = (pr - pos['avg_cost']) * pos['shares']
                pos_ret = (pr / pos['avg_cost'] - 1) * 100 if pos['avg_cost'] > 0 else 0
                pc = T['green'] if pos_pnl >= 0 else T['red']
                dc = T['green'] if chg_d >= 0 else T['red']
        
                row_main, row_btns = st.columns([7, 2])
                with row_main:
                    _pos_logo_html = render_stock_logo(pos['ticker'], size=28)
                    st.markdown(f"""
                    <div style='display:grid;grid-template-columns:1.2fr 0.9fr 0.9fr 0.8fr 1fr 1fr 0.8fr;gap:6px;
                                padding:12px 14px;background:{T['card']};border:1px solid {T['border']};
                                border-left:3px solid {pc};border-radius:0;margin-bottom:1px;align-items:center;'>
                        <div style='display:flex;align-items:center;gap:8px;'>
                            {_pos_logo_html}
                            <div>
                                <div style='font-family:IBM Plex Mono;font-weight:700;font-size:0.95rem;color:{T['text']};'>{pos['ticker']}</div>
                                <div style='font-size:0.65rem;color:{T['muted']};'>{pos.get('date_added','')}</div>
                            </div>
                        </div>
                        <div>
                            <div style='font-family:IBM Plex Mono;font-size:0.88rem;color:{T['text']};'>${pr:,.2f}</div>
                            <div style='font-size:0.68rem;color:{dc};font-family:IBM Plex Mono;'>{chg_d:+.2f}%</div>
                        </div>
                        <div style='font-family:IBM Plex Mono;font-size:0.88rem;color:{T['text2']};'>${pos['avg_cost']:,.2f}</div>
                        <div style='font-family:IBM Plex Mono;font-size:0.88rem;color:{T['text2']};'>{pos['shares']}</div>
                        <div style='font-family:IBM Plex Mono;font-size:0.88rem;font-weight:600;color:{T['text']};'>${pos_val:,.0f}</div>
                        <div>
                            <div style='font-family:IBM Plex Mono;font-size:0.88rem;font-weight:700;color:{pc};'>{pos_ret:+.1f}%</div>
                            <div style='font-size:0.68rem;color:{pc};font-family:IBM Plex Mono;'>${pos_pnl:+,.0f}</div>
                        </div>
                        <div></div>
                    </div>
                    """, unsafe_allow_html=True)
        
                with row_btns:
                    b1, b2, b3 = st.columns(3)
                    with b1:
                        if st.button("📊", key=f"pos_chart_{i}", help=f"Analyze {pos['ticker']}"):
                            st.session_state.ticker = pos['ticker']
                            st.session_state.page = 'stock'
                            st.rerun()
                    with b2:
                        ai_key = f'pos_ai_{pos["ticker"]}_{i}'
                        if st.button("🤖", key=f"pos_ai_{i}", help="Get AI guidance on this position"):
                            with st.spinner(f"Analyzing {pos['ticker']}..."):
                                try:
                                    d_pos = get_stock_data(pos['ticker'], "1y")
                                    a_pos = get_analysis_cached(pos['ticker'], str(len(d_pos)))
                                    if a_pos and ai_engine and ai_engine.is_available():
                                        ai_ctx = {
                                            'quote': q, 'indicators': a_pos.get('indicators', {}),
                                            'signals': a_pos.get('signals', []),
                                            'overview': get_overview_av(pos['ticker']),
                                        }
                                        prompt = (
                                            f"Portfolio position review for {pos['ticker']}: "
                                            f"I hold {pos['shares']} shares bought at ${pos['avg_cost']:.2f}. "
                                            f"Current price: ${pr:.2f} ({pos_ret:+.1f}% return, ${pos_pnl:+,.0f} P&L). "
                                            f"Based on current technicals and market conditions, give me a concise action recommendation: "
                                            f"Hold / Add more / Trim / Sell. Include specific price levels to watch and your reasoning in 3-4 sentences."
                                        )
                                        res = ai_engine.chat(pos['ticker'], ai_ctx, prompt)
                                        if res['success']:
                                            st.session_state[ai_key] = res['response']
                                        else:
                                            st.session_state[ai_key] = "AI unavailable — check API key."
                                    else:
                                        st.session_state[ai_key] = "Insufficient data for analysis."
                                except Exception as e:
                                    st.session_state[ai_key] = f"Error: {str(e)[:80]}"
                    with b3:
                        if st.button("🗑️", key=f"pos_del_{i}", help="Remove position"):
                            db.remove_position(pos['id'])
                            st.session_state.portfolio = db.get_portfolio(_uid)
                            if ai_key in st.session_state:
                                del st.session_state[ai_key]
                            st.rerun()
        
                # AI guidance block (shows below the row when fetched)
                ai_key = f'pos_ai_{pos["ticker"]}_{i}'
                if st.session_state.get(ai_key):
                    note = st.session_state[ai_key]
                    note_lower = note.lower()
                    if any(w in note_lower for w in ['sell', 'exit', 'cut', 'reduce', 'trim']):
                        nc = T['red']
                    elif any(w in note_lower for w in ['add', 'buy', 'accumulate', 'increase']):
                        nc = T['green']
                    else:
                        nc = T['accent']
                    st.markdown(f"""
                    <div style='background:{T['card2']};border-left:3px solid {nc};padding:10px 14px;
                                margin:1px 0 6px 0;border-radius:0 0 4px 0;font-size:0.83rem;
                                color:{T['text2']};line-height:1.65;'>
                        <div style='font-size:0.58rem;font-weight:700;color:{T['muted']};
                                    text-transform:uppercase;letter-spacing:0.1em;margin-bottom:6px;'>
                            🤖 AI Guidance · {pos['ticker']}
                        </div>
                        {note}
                    </div>
                    """, unsafe_allow_html=True)
        
        # ─── TAB 3: AI ADVISOR (budget allocator) ────────────────────────

        st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)

        # ── AI Advisor section header ──────────────────────────────────────────
        st.markdown(
        f"<div style='font-size:0.6rem;font-weight:700;color:{T['accent']};text-transform:uppercase;"
        f"letter-spacing:0.15em;margin-bottom:12px;display:flex;align-items:center;gap:8px;'>"
        f"<span style='color:{T['accent']};'>▍</span> AI Portfolio Advisor"
        f"<div style='flex:1;height:1px;background:linear-gradient(90deg,{T['accent']}44,transparent);margin-left:8px;'></div>"
        f"</div>",
        unsafe_allow_html=True
        )
        st.markdown(f"""
        <div style='background:{T['card']};border:1px solid {T['border']};border-left:3px solid {T['accent']};
                    border-radius:0 4px 4px 0;padding:16px 20px;margin-bottom:20px;'>
            <div style='font-size:0.65rem;font-weight:700;color:{T['accent']};text-transform:uppercase;
                        letter-spacing:0.1em;margin-bottom:6px;'>AI Budget Allocation Advisor</div>
            <div style='font-size:0.85rem;color:{T['text2']};'>
                Enter a dollar amount and your trading style. AI will scan current signals and build a specific
                allocation plan with entry, target, stop, and position sizing for each pick.
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        adv_r1c1, adv_r1c2, adv_r1c3 = st.columns([1.5, 2, 1.5])
        with adv_r1c1:
            adv_budget = st.number_input("Available Budget ($)", min_value=100.0, max_value=1_000_000.0,
                                          value=float(st.session_state.advisor_budget), step=500.0, key="adv_budget")
            st.session_state.advisor_budget = adv_budget
            db.save_prefs(_uid, advisor_budget=adv_budget)
        with adv_r1c2:
            style_map = {
                "Swing Trading (1-4 weeks)": "swing",
                "Day / Short-term (Days)": "short_term",
                "Long-term Investing (Months+)": "long_term",
                "Dividend & Income": "dividend",
                "High Growth / Aggressive": "aggressive",
            }
            style_label = st.selectbox("Trading Style", list(style_map.keys()), key="adv_style")
            adv_style = style_map[style_label]
        with adv_r1c3:
            risk_map = {"Conservative (3%)": 0.03, "Moderate (5%)": 0.05, "Aggressive (8%)": 0.08}
            risk_label = st.selectbox("Max Risk / Trade", list(risk_map.keys()), key="adv_risk")
            adv_risk = risk_map[risk_label]
        
        adv_r2c1, adv_r2c2 = st.columns(2)
        with adv_r2c1:
            adv_min_p = st.number_input("Min Stock Price ($)", min_value=1.0, value=10.0, step=5.0, key="adv_min_p")
        with adv_r2c2:
            adv_max_p = st.number_input("Max Stock Price ($)", min_value=5.0, value=600.0, step=50.0, key="adv_max_p")
        
        adv_sectors = st.multiselect(
            "Focus Sectors (empty = any)",
            ["Technology", "Healthcare", "Financials", "Consumer Discretionary", "Energy",
             "Industrials", "Materials", "Utilities", "Real Estate", "Consumer Staples", "Communication Services"],
            key="adv_sectors"
        )
        
        run_adv = st.button("🤖 Generate Allocation Plan", key="run_advisor", use_container_width=True)
        
        if run_adv:
            if not ai_engine or not ai_engine.is_available():
                st.error("AI engine not available. Check your Anthropic API key.")
            else:
                with st.spinner("Scanning signals and building your allocation plan..."):
                    candidates = get_signals(20)
                    ai_picks_cands = get_picks(10)
        
                    candidate_lines = []
                    for s in candidates:
                        if adv_min_p <= s['price'] <= adv_max_p:
                            if not adv_sectors or s.get('sector', '') in adv_sectors:
                                candidate_lines.append(
                                    f"  - {s['ticker']} @ ${s['price']:.2f} | {s['signal_type']} | "
                                    f"Confidence {s['confidence']}% | Potential +{s['potential_pct']}% | "
                                    f"Stop ${s['stop_loss']:.2f} | Sector: {s.get('sector','?')}"
                                )
                    for p in ai_picks_cands:
                        if adv_min_p <= p['price'] <= adv_max_p:
                            if not adv_sectors or p.get('sector', '') in adv_sectors:
                                candidate_lines.append(
                                    f"  - {p['ticker']} @ ${p['price']:.2f} | AI Score {p['score']}% | "
                                    f"{p['signal']} | Sector: {p.get('sector','?')}"
                                )
        
                    holdings_str = ', '.join(p['ticker'] for p in st.session_state.portfolio) or 'None'
        
                    style_desc = {
                        "swing": "swing trading (1-4 week holds, technical momentum setups, tight stops)",
                        "short_term": "short-term trading (1-5 days, high volatility acceptable, very strict stops)",
                        "long_term": "long-term investing (months to years, fundamentals over technicals, quality businesses)",
                        "dividend": "dividend and income investing (yield, dividend growth rate, payout sustainability, stability)",
                        "aggressive": "high-growth aggressive (higher risk/reward, emerging themes, smaller caps acceptable)",
                    }[adv_style]
        
                    prompt = f"""You are a professional portfolio advisor. A trader has ${adv_budget:,.0f} to deploy.
        
        PARAMETERS:
        - Style: {style_desc}
        - Max risk per trade: {adv_risk*100:.0f}% of position size
        - Price range: ${adv_min_p:.0f} – ${adv_max_p:.0f}
        - Sector focus: {', '.join(adv_sectors) if adv_sectors else 'Any'}
        - Currently holding: {holdings_str}
        
        CURRENT MARKET CANDIDATES (from live signal scanner):
        {chr(10).join(candidate_lines[:12]) if candidate_lines else '  No filtered candidates — use your market knowledge.'}
        
        Build a SPECIFIC allocation plan. Format exactly like this:
        
        **ALLOCATION STRATEGY**
        [2-3 sentences on how to split the money and why — number of positions, sizing logic]
        
        **PICKS**
        
        **1. [TICKER]** — [Company Name]
        - Allocate: $X,XXX (XX shares)
        - Entry zone: $XX.XX – $XX.XX
        - Target: $XX.XX (+XX%)
        - Stop loss: $XX.XX (-X%)
        - Risk/Reward: 1:X.X
        - Why: [2-3 sentences specific to the style and current setup]
        
        [Repeat for 3-5 total picks]
        
        **EXECUTION NOTES**
        [Timing, order types, any macro conditions to watch]
        
        Be specific with every number. No fluff."""
        
                    result = ai_engine.chat("ADVISOR", {'quote': {}, 'overview': {}, 'indicators': {}}, prompt)
                    if result['success']:
                        st.session_state.advisor_result = result['response']
                    else:
                        st.error(f"AI error: {result.get('error', 'Unknown')}")
        
        if st.session_state.get('advisor_result'):
            st.markdown(f"""
            <div style='background:{T['card']};border:1px solid {T['border']};border-left:3px solid {T['accent']};
                        border-radius:0 4px 4px 0;padding:20px;margin-top:16px;'>
                <div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;'>
                    <div style='font-size:0.6rem;font-weight:700;color:{T['accent']};text-transform:uppercase;letter-spacing:0.1em;'>
                        AI Allocation Plan · ${adv_budget:,.0f} · {style_label}
                    </div>
                </div>
                <div style='font-size:0.88rem;line-height:1.8;color:{T['text2']};white-space:pre-wrap;'>{st.session_state.advisor_result}</div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Clear Plan", key="clear_advisor"):
                st.session_state.advisor_result = None
                st.rerun()
        
        
        # ==================== PERFORMANCE TRACKER PAGE (v9.0) ====================
    with port_tab2:
        st.markdown(
            f"<div style='background:linear-gradient(135deg,{T['card']}F8,{T['card2']}EE);"
            f"border:1px solid {T['border']};border-radius:16px;padding:36px;text-align:center;"
            f"margin:20px 0;'>"
            f"<div style='font-size:2rem;margin-bottom:12px;'>📡</div>"
            f"<div style='font-family:IBM Plex Mono;font-size:1.1rem;font-weight:700;"
            f"color:{T['text']};margin-bottom:10px;'>Performance Scorecard has moved!</div>"
            f"<div style='font-size:0.85rem;color:{T['muted']};max-width:440px;margin:0 auto;'>"
            f"The Live Performance Scorecard now has its own dedicated hub.</div>"
            f"</div>",
            unsafe_allow_html=True
        )
        if st.button("→ Open Scorecard", key="port_goto_scorecard", use_container_width=False):
            st.session_state.page = 'scorecard'
            st.rerun()

    with port_tab3:
        st.markdown(_section_header('Risk Dashboard'), unsafe_allow_html=True)

        c_g = T['green']; c_r = T['red']; c_a = T['accent']
        c_c = T['card'];  c_b = T['border']; c_m = T['muted']
        c_t = T['text'];  c_t2 = T['text2']; c_c2 = T['card2']
        c_amb = T['amber']

        portfolio = st.session_state.portfolio
        if not portfolio:
            st.info("Add positions to your portfolio to see risk analytics.")
            st.stop()

        # ── Fetch prices for all positions ───────────────────────────────────────
        with st.spinner("Loading risk data..."):
            pos_data = {}
            for pos in portfolio:
                t = pos['ticker']
                try:
                    q   = get_quote(t)
                    d   = get_stock_data(t, "1y")
                    ov  = get_overview_av(t)
                    pos_data[t] = {
                        'price':    q.get('price', pos['avg_cost']),
                        'shares':   pos['shares'],
                        'avg_cost': pos['avg_cost'],
                        'data':     d,
                        'beta':     safe_float(ov.get('Beta', 1.0)) or 1.0,
                        'sector':   ov.get('Sector', 'Unknown'),
                    }
                except:
                    pos_data[t] = {
                        'price': pos['avg_cost'], 'shares': pos['shares'],
                        'avg_cost': pos['avg_cost'], 'data': None,
                        'beta': 1.0, 'sector': 'Unknown'
                    }

        # ── Compute portfolio-level metrics ──────────────────────────────────────
        total_value = sum(d['price'] * d['shares'] for d in pos_data.values())
        total_cost  = sum(d['avg_cost'] * d['shares'] for d in pos_data.values())
        total_pnl   = total_value - total_cost
        total_pnl_pct = (total_pnl / total_cost * 100) if total_cost > 0 else 0

        # Weighted beta
        w_beta = sum(
            (d['price'] * d['shares'] / total_value) * d['beta']
            for d in pos_data.values()
        ) if total_value > 0 else 1.0

        # Concentration risk (Herfindahl index)
        weights  = [(d['price'] * d['shares'] / total_value) for d in pos_data.values()] if total_value > 0 else []
        hhi      = sum(w**2 for w in weights)  # 1.0 = fully concentrated, 1/n = equal weight
        conc_pct = hhi * 100

        # Max drawdown from historical data
        import numpy as np
        daily_returns = []
        for t, d in pos_data.items():
            if d['data'] is not None and not d['data'].empty and len(d['data']) > 10:
                w = d['price'] * d['shares'] / total_value if total_value > 0 else 0
                rets = d['data']['Close'].pct_change().dropna()
                if len(rets) > 0:
                    daily_returns.append(rets * w)

        if daily_returns:
            port_rets = sum(daily_returns)
            cum = (1 + port_rets).cumprod()
            roll_max = cum.cummax()
            drawdowns = (cum - roll_max) / roll_max
            max_dd = drawdowns.min() * 100
            # Volatility (annualized)
            ann_vol = port_rets.std() * (252 ** 0.5) * 100
            # Sharpe (approx, using 5% risk-free)
            sharpe = (port_rets.mean() * 252 - 0.05) / (port_rets.std() * (252**0.5) + 1e-9)
            # VaR 95%
            var_95 = float(np.percentile(port_rets.dropna(), 5)) * total_value
        else:
            max_dd = ann_vol = sharpe = 0
            var_95 = 0

        # ── Top metric row ────────────────────────────────────────────────────────
        rm1, rm2, rm3, rm4, rm5, rm6 = st.columns(6)
        def _rm(col, label, val, color=None):
            col.markdown(
                f"<div class='metric-card'>"
                f"<div class='metric-value' style='color:{color or c_t};'>{val}</div>"
                f"<div class='metric-label'>{label}</div></div>",
                unsafe_allow_html=True
            )

        _rm(rm1, "Portfolio Value",  f"${total_value:,.0f}")
        _rm(rm2, "Total P&L",        f"{total_pnl_pct:+.1f}%",   c_g if total_pnl >= 0 else c_r)
        _rm(rm3, "Portfolio Beta",   f"{w_beta:.2f}",             c_r if w_beta > 1.3 else c_g if w_beta < 0.8 else c_amb)
        _rm(rm4, "Annualized Vol",   f"{ann_vol:.1f}%",           c_r if ann_vol > 30 else c_g if ann_vol < 15 else c_amb)
        _rm(rm5, "Max Drawdown",     f"{max_dd:.1f}%",            c_r if max_dd < -20 else c_g if max_dd > -10 else c_amb)
        _rm(rm6, "Sharpe Ratio",     f"{sharpe:.2f}",             c_g if sharpe > 1 else c_r if sharpe < 0 else c_amb)

        st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

        r_col1, r_col2 = st.columns([1.4, 1])

        with r_col1:
            # ── Position weights chart ──────────────────────────────────────────
            st.markdown(
                f"<div style='font-size:0.62rem;font-weight:700;color:{c_m};"
                f"text-transform:uppercase;letter-spacing:0.1em;margin-bottom:10px;'>Position Weights</div>",
                unsafe_allow_html=True
            )
            sorted_pos = sorted(pos_data.items(), key=lambda x: x[1]['price']*x[1]['shares'], reverse=True)
            for t, d in sorted_pos:
                val = d['price'] * d['shares']
                w   = val / total_value * 100 if total_value > 0 else 0
                pnl_pos = (d['price'] - d['avg_cost']) * d['shares']
                pnl_pct = (d['price'] - d['avg_cost']) / d['avg_cost'] * 100 if d['avg_cost'] > 0 else 0
                bar_clr = c_g if pnl_pos >= 0 else c_r
                logo_html = render_stock_logo(t, size=24)

                st.markdown(
                    f"<div style='background:{c_c};border:1px solid {c_b};border-radius:3px;"
                    f"padding:10px 12px;margin-bottom:6px;'>"
                    f"<div style='display:flex;align-items:center;gap:10px;margin-bottom:6px;'>"
                    f"{logo_html}"
                    f"<div style='flex:1;'>"
                    f"<div style='display:flex;justify-content:space-between;'>"
                    f"<span style='font-family:IBM Plex Mono,monospace;font-weight:700;color:{c_t};'>{t}</span>"
                    f"<span style='font-size:0.8rem;color:{c_t2};'>${val:,.0f} ({w:.1f}%)</span>"
                    f"</div>"
                    f"<div style='display:flex;justify-content:space-between;margin-top:2px;'>"
                    f"<span style='font-size:0.7rem;color:{c_m};'>β {d['beta']:.2f} · {d['sector'][:18]}</span>"
                    f"<span style='font-size:0.72rem;font-weight:600;color:{bar_clr};'>{pnl_pct:+.1f}%</span>"
                    f"</div></div></div>"
                    f"<div style='background:{c_c2};border-radius:2px;height:3px;'>"
                    f"<div style='background:{bar_clr};width:{min(w*2,100):.0f}%;height:3px;border-radius:2px;'></div>"
                    f"</div></div>",
                    unsafe_allow_html=True
                )

            # ── Sector breakdown ───────────────────────────────────────────────
            st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
            st.markdown(
                f"<div style='font-size:0.62rem;font-weight:700;color:{c_m};"
                f"text-transform:uppercase;letter-spacing:0.1em;margin-bottom:10px;'>Sector Exposure</div>",
                unsafe_allow_html=True
            )
            sector_vals = {}
            for t, d in pos_data.items():
                sec = d['sector'] or 'Unknown'
                sector_vals[sec] = sector_vals.get(sec, 0) + d['price'] * d['shares']

            sector_colors = [c_a, c_g, c_amb, '#8B5CF6', '#EC4899', '#14B8A6', '#F97316', '#64748B']
            for i, (sec, val) in enumerate(sorted(sector_vals.items(), key=lambda x: x[1], reverse=True)):
                sw = val / total_value * 100 if total_value > 0 else 0
                sc = sector_colors[i % len(sector_colors)]
                st.markdown(
                    f"<div style='display:flex;align-items:center;gap:10px;margin-bottom:7px;'>"
                    f"<div style='width:8px;height:8px;border-radius:50%;background:{sc};flex-shrink:0;'></div>"
                    f"<div style='flex:1;font-size:0.78rem;color:{c_t2};'>{sec}</div>"
                    f"<div style='font-size:0.78rem;color:{c_t};font-family:IBM Plex Mono,monospace;'>${val:,.0f}</div>"
                    f"<div style='width:80px;background:{c_c2};border-radius:2px;height:4px;'>"
                    f"<div style='background:{sc};width:{sw:.0f}%;height:4px;border-radius:2px;'></div>"
                    f"</div>"
                    f"<div style='width:36px;text-align:right;font-size:0.72rem;color:{c_m};'>{sw:.0f}%</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

        with r_col2:
            # ── Risk metrics detail ────────────────────────────────────────────
            st.markdown(
                f"<div style='font-size:0.62rem;font-weight:700;color:{c_m};"
                f"text-transform:uppercase;letter-spacing:0.1em;margin-bottom:10px;'>Risk Metrics</div>",
                unsafe_allow_html=True
            )

            # VaR card
            var_clr = c_r if abs(var_95) > total_value * 0.03 else c_amb
            st.markdown(
                f"<div style='background:{c_c};border:1px solid {c_b};"
                f"border-left:3px solid {var_clr};border-radius:3px;padding:12px;margin-bottom:10px;'>"
                f"<div style='font-size:0.62rem;color:{c_m};text-transform:uppercase;letter-spacing:0.08em;margin-bottom:4px;'>Value at Risk (95%, 1-day)</div>"
                f"<div style='font-family:IBM Plex Mono,monospace;font-size:1.4rem;font-weight:700;color:{var_clr};'>${abs(var_95):,.0f}</div>"
                f"<div style='font-size:0.72rem;color:{c_t2};margin-top:3px;'>There is a 5% chance of losing more than this in a single day</div>"
                f"</div>",
                unsafe_allow_html=True
            )

            # Concentration card
            conc_clr = c_r if conc_pct > 40 else c_amb if conc_pct > 20 else c_g
            conc_label = "High Concentration" if conc_pct > 40 else "Moderate" if conc_pct > 20 else "Well Diversified"
            st.markdown(
                f"<div style='background:{c_c};border:1px solid {c_b};"
                f"border-left:3px solid {conc_clr};border-radius:3px;padding:12px;margin-bottom:10px;'>"
                f"<div style='font-size:0.62rem;color:{c_m};text-transform:uppercase;letter-spacing:0.08em;margin-bottom:4px;'>Concentration Risk</div>"
                f"<div style='font-family:IBM Plex Mono,monospace;font-size:1.4rem;font-weight:700;color:{conc_clr};'>{conc_label}</div>"
                f"<div style='font-size:0.72rem;color:{c_t2};margin-top:3px;'>HHI: {conc_pct:.0f} — Lower is more diversified</div>"
                f"</div>",
                unsafe_allow_html=True
            )

            # Beta interpretation
            beta_label = ("Aggressive — moves more than market" if w_beta > 1.3
                          else "Defensive — moves less than market" if w_beta < 0.8
                          else "Market-like exposure")
            beta_clr = c_r if w_beta > 1.3 else c_g if w_beta < 0.8 else c_amb
            st.markdown(
                f"<div style='background:{c_c};border:1px solid {c_b};"
                f"border-left:3px solid {beta_clr};border-radius:3px;padding:12px;margin-bottom:10px;'>"
                f"<div style='font-size:0.62rem;color:{c_m};text-transform:uppercase;letter-spacing:0.08em;margin-bottom:4px;'>Portfolio Beta</div>"
                f"<div style='font-family:IBM Plex Mono,monospace;font-size:1.4rem;font-weight:700;color:{beta_clr};'>{w_beta:.2f}</div>"
                f"<div style='font-size:0.72rem;color:{c_t2};margin-top:3px;'>{beta_label}</div>"
                f"</div>",
                unsafe_allow_html=True
            )

            # Worst position
            if pos_data:
                worst_t, worst_d = min(
                    pos_data.items(),
                    key=lambda x: (x[1]['price'] - x[1]['avg_cost']) / x[1]['avg_cost']
                )
                worst_pct = (worst_d['price'] - worst_d['avg_cost']) / worst_d['avg_cost'] * 100
                st.markdown(
                    f"<div style='background:{c_c};border:1px solid {c_b};"
                    f"border-left:3px solid {c_r};border-radius:3px;padding:12px;margin-bottom:10px;'>"
                    f"<div style='font-size:0.62rem;color:{c_m};text-transform:uppercase;letter-spacing:0.08em;margin-bottom:4px;'>Weakest Position</div>"
                    f"<div style='font-family:IBM Plex Mono,monospace;font-size:1.2rem;font-weight:700;color:{c_r};'>{worst_t}</div>"
                    f"<div style='font-size:0.72rem;color:{c_t2};margin-top:3px;'>{worst_pct:+.1f}% vs cost basis</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

            # Correlation warning (if ≥2 same sector)
            crowded_sectors = {s: v for s, v in sector_vals.items()
                               if v / total_value > 0.3 if total_value > 0}
            if crowded_sectors:
                for sec, val in crowded_sectors.items():
                    pct = val / total_value * 100
                    st.markdown(
                        f"<div style='background:{c_r}11;border:1px solid {c_r}44;"
                        f"border-radius:3px;padding:10px 12px;margin-bottom:8px;font-size:0.78rem;'>"
                        f"⚠️ <strong style='color:{c_r};'>{sec}</strong> represents {pct:.0f}% of portfolio — consider diversifying"
                        f"</div>",
                        unsafe_allow_html=True
                    )


        # ==================== BACKTESTING PAGE (Update 5) ====================

elif st.session_state.page == 'playbook':
    # ══════════════════════════════════════════════════════════════
    # HUB 3: PLAYBOOK  (Alerts + Journal + Backtest + Tracked)
    # ══════════════════════════════════════════════════════════════
    st.markdown(_section_header('Playbook'), unsafe_allow_html=True)

    play_tab1, play_tab2, play_tab3, play_tab4 = st.tabs(["🔔 Alerts", "📓 Journal", "🔬 Backtest", "📌 Tracked"])

    with play_tab1:
        st.markdown(_section_header('Price Alerts'), unsafe_allow_html=True)

        c_g = T['green']; c_r = T['red']; c_a = T['accent']
        c_c = T['card'];  c_b = T['border']; c_m = T['muted']
        c_t = T['text'];  c_t2 = T['text2']; c_c2 = T['card2']
        c_amb = T['amber']

        # ── Check active alerts against live prices ──────────────────────────────
        active_alerts = db.get_alerts(_uid, status='active')
        just_triggered = []
        for al in active_alerts:
            try:
                q = get_quote(al['ticker'])
                price = q.get('price', 0)
                rsi   = 50  # placeholder — would need full analysis
                hit   = False
                if al['alert_type'] == 'price_above'  and price >= al['threshold']: hit = True
                if al['alert_type'] == 'price_below'  and price <= al['threshold']: hit = True
                if al['alert_type'] == 'volume_spike':
                    vol = q.get('volume', 0); avg = q.get('avg_volume', 1)
                    if avg > 0 and vol / avg >= al['threshold']: hit = True
                if hit:
                    db.trigger_alert(al['id'])
                    just_triggered.append({**al, 'current_price': price})
            except:
                pass

        if just_triggered:
            for jt in just_triggered:
                ttype = jt['alert_type'].replace('_', ' ').title()
                st.success(f"🔔 **{jt['ticker']}** — {ttype} alert triggered! "
                           f"Threshold: {jt['threshold']} | Label: {jt.get('label','')}")

        # ── Create new alert ─────────────────────────────────────────────────────
        st.markdown(
            f"<div style='font-size:0.62rem;font-weight:700;color:{c_m};"
            f"text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;'>"
            f"Create Alert</div>",
            unsafe_allow_html=True
        )
        al_c1, al_c2, al_c3, al_c4, al_c5 = st.columns([1.2, 1.5, 1.2, 1.5, 1])
        with al_c1:
            al_ticker = st.text_input("Ticker", placeholder="AAPL", key="al_ticker").upper().strip()
        with al_c2:
            al_type = st.selectbox("Type", [
                "price_above", "price_below", "volume_spike"
            ], key="al_type", format_func=lambda x: {
                "price_above": "📈 Price Above",
                "price_below": "📉 Price Below",
                "volume_spike": "⚡ Volume Spike (×)"
            }[x])
        with al_c3:
            al_thresh = st.number_input("Threshold", min_value=0.01, value=100.0, step=0.5, key="al_thresh")
        with al_c4:
            al_label = st.text_input("Label (optional)", placeholder="Breakout level", key="al_label")
        with al_c5:
            st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
            if st.button("Add Alert", key="al_add", use_container_width=True):
                if al_ticker:
                    db.add_alert(_uid, al_ticker, al_type, al_thresh, al_label)
                    st.success(f"Alert set for {al_ticker}")
                    st.rerun()
                else:
                    st.error("Enter a ticker")

        st.markdown("<hr style='margin:20px 0;'>", unsafe_allow_html=True)

        # ── Active alerts ────────────────────────────────────────────────────────
        all_alerts = db.get_alerts(_uid)
        active  = [a for a in all_alerts if a['status'] == 'active']
        trigged = [a for a in all_alerts if a['status'] == 'triggered']
        dismd   = [a for a in all_alerts if a['status'] == 'dismissed']

        # Summary row
        sum_c1, sum_c2, sum_c3 = st.columns(3)
        with sum_c1:
            st.markdown(
                f"<div class='metric-card'><div class='metric-value' style='color:{c_a};'>{len(active)}</div>"
                f"<div class='metric-label'>Active</div></div>", unsafe_allow_html=True)
        with sum_c2:
            st.markdown(
                f"<div class='metric-card'><div class='metric-value' style='color:{c_g};'>{len(trigged)}</div>"
                f"<div class='metric-label'>Triggered</div></div>", unsafe_allow_html=True)
        with sum_c3:
            st.markdown(
                f"<div class='metric-card'><div class='metric-value' style='color:{c_m};'>{len(dismd)}</div>"
                f"<div class='metric-label'>Dismissed</div></div>", unsafe_allow_html=True)

        st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

        # Alert list
        type_icons = {
            'price_above': '📈', 'price_below': '📉', 'volume_spike': '⚡',
            'rsi_above': '🔴', 'rsi_below': '🟢'
        }
        status_colors = {'active': c_a, 'triggered': c_g, 'dismissed': c_m}

        for al in all_alerts:
            sc   = status_colors.get(al['status'], c_m)
            icon = type_icons.get(al['alert_type'], '🔔')
            ttype = al['alert_type'].replace('_', ' ').title()
            try:
                live = get_quote(al['ticker']).get('price', 0)
                live_str = f"${live:,.2f}"
            except:
                live_str = "—"

            row_l, row_r = st.columns([4, 1])
            with row_l:
                _al_label_html = (
                    f"<span style='font-size:0.72rem;color:{c_t2};font-style:italic;'>· {al['label']}</span>"
                    if al.get('label') else ""
                )
                _al_triggered_html = (
                    f"&nbsp;·&nbsp; Triggered: {al['triggered_at'][:16]}"
                    if al.get('triggered_at') else ""
                )
                st.markdown(
                    f"<div style='background:{c_c};border:1px solid {c_b};"
                    f"border-left:3px solid {sc};border-radius:3px;"
                    f"padding:10px 14px;display:flex;align-items:center;gap:16px;'>"
                    f"<div style='font-size:1.2rem;'>{icon}</div>"
                    f"<div style='flex:1;'>"
                    f"<div style='display:flex;align-items:center;gap:10px;'>"
                    f"<span style='font-family:IBM Plex Mono,monospace;font-weight:700;"
                    f"font-size:0.95rem;color:{c_t};'>{al['ticker']}</span>"
                    f"<span style='font-size:0.72rem;color:{c_t2};'>{ttype}</span>"
                    f"{_al_label_html}"
                    f"</div>"
                    f"<div style='font-size:0.72rem;color:{c_m};margin-top:3px;'>"
                    f"Threshold: <strong style='color:{sc};'>{al['threshold']}</strong>"
                    f" &nbsp;·&nbsp; Live: {live_str}"
                    f"{_al_triggered_html}"
                    f"</div></div>"
                    f"<div style='font-size:0.65rem;padding:2px 8px;background:{sc}22;"
                    f"border:1px solid {sc}44;border-radius:10px;color:{sc};'>"
                    f"{al['status'].upper()}</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )
            with row_r:
                bc1, bc2 = st.columns(2)
                with bc1:
                    if al['status'] == 'active':
                        if st.button("Dismiss", key=f"al_dis_{al['id']}", use_container_width=True):
                            db.dismiss_alert(al['id']); st.rerun()
                with bc2:
                    if st.button("Delete", key=f"al_del_{al['id']}", use_container_width=True):
                        db.delete_alert(al['id']); st.rerun()

            st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)


        # ==================== TRADE JOURNAL PAGE (Update 4) ====================

    with play_tab2:
        st.markdown(_section_header('Trade Journal'), unsafe_allow_html=True)

        c_g = T['green']; c_r = T['red']; c_a = T['accent']
        c_c = T['card'];  c_b = T['border']; c_m = T['muted']
        c_t = T['text'];  c_t2 = T['text2']; c_c2 = T['card2']

        j_tabs = st.tabs(["📓 Log Trade", "📊 Journal", "🤖 AI Pattern Analysis"])

        # ── TAB 1: Log new trade ──────────────────────────────────────────────────
        with j_tabs[0]:
            st.markdown(
                f"<div style='font-size:0.62rem;font-weight:700;color:{c_m};"
                f"text-transform:uppercase;letter-spacing:0.1em;margin-bottom:14px;'>"
                f"Record a Trade</div>",
                unsafe_allow_html=True
            )
            jl_c1, jl_c2, jl_c3, jl_c4 = st.columns(4)
            with jl_c1: jl_ticker = st.text_input("Ticker", placeholder="NVDA", key="jl_t").upper().strip()
            with jl_c2: jl_action = st.selectbox("Action", ["Buy", "Sell", "Short", "Cover"], key="jl_a")
            with jl_c3: jl_price  = st.number_input("Price", min_value=0.01, value=100.0, step=0.01, key="jl_p")
            with jl_c4: jl_shares = st.number_input("Shares", min_value=0.01, value=10.0, step=1.0, key="jl_s")

            jl_thesis = st.text_area("Trade Thesis", placeholder="Why are you taking this trade? What's the setup?",
                                      key="jl_thesis", height=90)

            jl_ec1, jl_ec2 = st.columns(2)
            with jl_ec1:
                jl_emotion = st.selectbox("Emotional State", [
                    "Calm / Confident", "Slightly anxious", "FOMO", "Revenge trading",
                    "Overconfident", "Uncertain", "Disciplined"
                ], key="jl_emotion")
            with jl_ec2:
                jl_tags = st.text_input("Tags (comma-separated)",
                                         placeholder="breakout, earnings, trend-follow", key="jl_tags")

            if st.button("📓 Log Trade", key="jl_submit", use_container_width=False):
                if jl_ticker and jl_price > 0:
                    db.add_journal_entry(
                        _uid, jl_ticker, jl_action, jl_price, jl_shares,
                        jl_thesis, jl_emotion, tags=jl_tags
                    )
                    st.success(f"Trade logged: {jl_action} {jl_shares} {jl_ticker} @ ${jl_price:.2f}")
                    st.rerun()
                else:
                    st.error("Ticker and price are required.")

        # ── TAB 2: View journal ───────────────────────────────────────────────────
        with j_tabs[1]:
            entries = db.get_journal(_uid, limit=50)
            if not entries:
                st.info("No trades logged yet. Use the 'Log Trade' tab to start your journal.")
            else:
                # Summary stats
                buys   = [e for e in entries if e['action'] in ('Buy', 'Cover')]
                sells  = [e for e in entries if e['action'] in ('Sell', 'Short')]
                wins   = [e for e in entries if e.get('outcome') == 'win']
                losses = [e for e in entries if e.get('outcome') == 'loss']
                wr = len(wins) / (len(wins)+len(losses)) * 100 if (wins or losses) else 0

                sm1, sm2, sm3, sm4 = st.columns(4)
                with sm1: st.markdown(f"<div class='metric-card'><div class='metric-value' style='color:{c_a};'>{len(entries)}</div><div class='metric-label'>Total Entries</div></div>", unsafe_allow_html=True)
                with sm2: st.markdown(f"<div class='metric-card'><div class='metric-value' style='color:{c_g};'>{len(buys)}</div><div class='metric-label'>Buys</div></div>", unsafe_allow_html=True)
                with sm3: st.markdown(f"<div class='metric-card'><div class='metric-value' style='color:{c_r};'>{len(sells)}</div><div class='metric-label'>Sells</div></div>", unsafe_allow_html=True)
                with sm4: st.markdown(f"<div class='metric-card'><div class='metric-value' style='color:{c_g if wr>=50 else c_r};'>{wr:.0f}%</div><div class='metric-label'>Win Rate</div></div>", unsafe_allow_html=True)

                st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

                action_colors = {'Buy': c_g, 'Sell': c_r, 'Short': c_r, 'Cover': c_g}
                for e in entries:
                    ac = action_colors.get(e['action'], c_a)
                    oc = c_g if e.get('outcome') == 'win' else c_r if e.get('outcome') == 'loss' else c_a
                    total_val = e.get('price', 0) * e.get('shares', 0)

                    with st.expander(
                        f"{e['action'].upper()} {e['ticker']} — ${e.get('price',0):.2f} × {e.get('shares',0):.0f} = ${total_val:,.0f}   |   {str(e.get('entry_date',''))[:10]}",
                        expanded=False
                    ):
                        ex_c1, ex_c2 = st.columns([3, 1])
                        with ex_c1:
                            if e.get('thesis'):
                                st.markdown(f"**Thesis:** {e['thesis']}")
                            if e.get('emotion'):
                                em_color = c_r if e['emotion'] in ('FOMO', 'Revenge trading', 'Overconfident') else c_g
                                st.markdown(
                                    f"**Emotional State:** <span style='color:{em_color};'>{e['emotion']}</span>",
                                    unsafe_allow_html=True
                                )
                            if e.get('tags'):
                                tag_html = " ".join(
                                    f"<span style='padding:1px 7px;background:{c_c2};border:1px solid {c_b};"
                                    f"border-radius:10px;font-size:0.68rem;color:{c_t2};'>{t.strip()}</span>"
                                    for t in e['tags'].split(',') if t.strip()
                                )
                                st.markdown(f"**Tags:** {tag_html}", unsafe_allow_html=True)
                        with ex_c2:
                            outcome_options = ["—", "win", "loss", "breakeven"]
                            cur_outcome = e.get('outcome') or "—"
                            new_outcome = st.selectbox(
                                "Outcome", outcome_options,
                                index=outcome_options.index(cur_outcome) if cur_outcome in outcome_options else 0,
                                key=f"jl_out_{e['id']}"
                            )
                            if new_outcome != cur_outcome and new_outcome != "—":
                                db.update_journal_outcome(e['id'], new_outcome)
                                st.rerun()

        # ── TAB 3: AI Pattern Analysis ────────────────────────────────────────────
        with j_tabs[2]:
            entries = db.get_journal(_uid, limit=50)
            if len(entries) < 3:
                st.info("Log at least 3 trades to unlock AI pattern analysis.")
            elif not ai_engine or not ai_engine.is_available():
                st.warning("AI engine not available. Set your ANTHROPIC_API_KEY to use this feature.")
            else:
                if st.button("🤖 Analyze My Trading Patterns", key="jl_ai_analyze", use_container_width=False):
                    with st.spinner("Analyzing your trades..."):
                        # Build a compact summary for the AI
                        summary_lines = []
                        for e in entries[:30]:
                            line = (f"{e.get('entry_date','')[:10]} | {e['action']} {e['ticker']} "
                                    f"@ ${e.get('price',0):.2f} x{e.get('shares',0):.0f} | "
                                    f"Emotion: {e.get('emotion','?')} | "
                                    f"Outcome: {e.get('outcome','pending')} | "
                                    f"Thesis: {(e.get('thesis') or '')[:80]}")
                            summary_lines.append(line)

                        wins_ct   = len([e for e in entries if e.get('outcome') == 'win'])
                        losses_ct = len([e for e in entries if e.get('outcome') == 'loss'])

                        prompt = f"""You are an expert trading coach analyzing a trader's journal.

        Here are their recent trades ({len(summary_lines)} entries):
        {chr(10).join(summary_lines)}

        Win/Loss record: {wins_ct} wins, {losses_ct} losses

        Please analyze their trading patterns and provide:

        1. **Emotional Edge or Weakness** — What emotional patterns appear? When do they trade best/worst?
        2. **Setup Quality** — What types of setups tend to work vs fail based on their thesis notes?
        3. **Risk Behavior** — Any patterns in position sizing or how they handle trades?
        4. **3 Specific Improvements** — Concrete, actionable advice to improve their win rate.
        5. **Strengths to Reinforce** — What are they doing right that they should keep doing?

        Be direct, specific, and use their actual data. No generic advice."""

                        response = ai_engine.chat("JOURNAL_ANALYST", {
                            'quote': {}, 'indicators': {}, 'overview': {}
                        }, prompt)

                        st.markdown(response)


        # ==================== RISK DASHBOARD PAGE (Update 5) ====================

    with play_tab3:
        st.markdown(_section_header('Strategy Backtester'), unsafe_allow_html=True)

        c_g = T['green']; c_r = T['red']; c_a = T['accent']
        c_c = T['card'];  c_b = T['border']; c_m = T['muted']
        c_t = T['text'];  c_t2 = T['text2']; c_c2 = T['card2']
        c_amb = T['amber']

        bt_tabs = st.tabs(["⚡ Run Backtest", "📋 History"])

        with bt_tabs[0]:
            st.markdown(
                f"<div style='font-size:0.62rem;font-weight:700;color:{c_m};"
                f"text-transform:uppercase;letter-spacing:0.1em;margin-bottom:14px;'>Configure Strategy</div>",
                unsafe_allow_html=True
            )

            bt_c1, bt_c2, bt_c3 = st.columns(3)
            with bt_c1:
                bt_ticker  = st.text_input("Ticker", value="AAPL", key="bt_tick").upper().strip()
                bt_period  = st.selectbox("Data Period", ["6mo", "1y", "2y", "5y"], index=1, key="bt_per")
            with bt_c2:
                bt_strategy = st.selectbox("Strategy", [
                    "RSI Mean Reversion",
                    "EMA Crossover (9/21)",
                    "EMA Crossover (21/50)",
                    "MACD Signal Cross",
                    "Bollinger Band Bounce",
                    "Breakout (52W High)",
                ], key="bt_strat")
            with bt_c3:
                bt_stop  = st.slider("Stop Loss %", 1, 15, 5, key="bt_stop")
                bt_take  = st.slider("Take Profit %", 2, 30, 10, key="bt_take")

            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

            if st.button("▶  Run Backtest", key="bt_run", use_container_width=False):
                if not bt_ticker:
                    st.error("Enter a ticker.")
                else:
                    with st.spinner(f"Backtesting {bt_strategy} on {bt_ticker} ({bt_period})..."):
                        import numpy as np
                        try:
                            raw_data = get_stock_data(bt_ticker, bt_period)
                            if raw_data.empty or len(raw_data) < 30:
                                st.error("Not enough data for this ticker/period.")
                                st.stop()

                            df = raw_data.copy()
                            df['ret'] = df['Close'].pct_change()

                            # ── Compute indicators ────────────────────────────
                            close = df['Close']
                            # EMA
                            df['ema9']  = close.ewm(span=9,  adjust=False).mean()
                            df['ema21'] = close.ewm(span=21, adjust=False).mean()
                            df['ema50'] = close.ewm(span=50, adjust=False).mean()
                            # RSI
                            delta = close.diff()
                            gain  = delta.clip(lower=0).rolling(14).mean()
                            loss  = (-delta.clip(upper=0)).rolling(14).mean()
                            df['rsi'] = 100 - (100 / (1 + gain / (loss + 1e-9)))
                            # MACD
                            df['macd']   = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
                            df['signal'] = df['macd'].ewm(span=9, adjust=False).mean()
                            # Bollinger
                            df['sma20'] = close.rolling(20).mean()
                            df['bb_std'] = close.rolling(20).std()
                            df['bb_upper'] = df['sma20'] + 2 * df['bb_std']
                            df['bb_lower'] = df['sma20'] - 2 * df['bb_std']
                            # 52W high
                            df['hi52'] = close.rolling(252).max()

                            df.dropna(inplace=True)
                            if len(df) < 10:
                                st.error("Not enough data after computing indicators.")
                                st.stop()

                            # ── Generate trade signals ────────────────────────
                            entries_idx = []
                            if bt_strategy == "RSI Mean Reversion":
                                # Buy when RSI crosses above 30 from below
                                entries_idx = df.index[(df['rsi'] < 30) & (df['rsi'].shift(1) >= 30)].tolist()
                            elif bt_strategy == "EMA Crossover (9/21)":
                                cross_up = (df['ema9'] > df['ema21']) & (df['ema9'].shift(1) <= df['ema21'].shift(1))
                                entries_idx = df.index[cross_up].tolist()
                            elif bt_strategy == "EMA Crossover (21/50)":
                                cross_up = (df['ema21'] > df['ema50']) & (df['ema21'].shift(1) <= df['ema50'].shift(1))
                                entries_idx = df.index[cross_up].tolist()
                            elif bt_strategy == "MACD Signal Cross":
                                cross_up = (df['macd'] > df['signal']) & (df['macd'].shift(1) <= df['signal'].shift(1))
                                entries_idx = df.index[cross_up].tolist()
                            elif bt_strategy == "Bollinger Band Bounce":
                                entries_idx = df.index[close < df['bb_lower']].tolist()
                            elif bt_strategy == "Breakout (52W High)":
                                entries_idx = df.index[(close >= df['hi52'] * 0.999) & (close.shift(1) < df['hi52'].shift(1) * 0.999)].tolist()

                            # ── Simulate trades ───────────────────────────────
                            trades = []
                            used = set()
                            stop_frac  = bt_stop  / 100
                            take_frac  = bt_take  / 100

                            for entry_dt in entries_idx:
                                if entry_dt in used:
                                    continue
                                entry_price = float(df.loc[entry_dt, 'Close'])
                                stop_price  = entry_price * (1 - stop_frac)
                                take_price  = entry_price * (1 + take_frac)

                                # Walk forward
                                future = df.loc[entry_dt:].iloc[1:]
                                outcome, exit_price, exit_dt, hold_days = 'open', entry_price, entry_dt, 0

                                for fwd_dt, row in future.iterrows():
                                    hold_days += 1
                                    lo = float(row['Low']); hi = float(row['High'])
                                    if lo <= stop_price:
                                        outcome, exit_price, exit_dt = 'loss', stop_price, fwd_dt; break
                                    if hi >= take_price:
                                        outcome, exit_price, exit_dt = 'win', take_price, fwd_dt; break
                                    if hold_days >= 20:  # max hold 20 days
                                        outcome, exit_price, exit_dt = 'timeout', float(row['Close']), fwd_dt; break

                                pct = (exit_price - entry_price) / entry_price * 100
                                trades.append({
                                    'entry_dt':    str(entry_dt)[:10],
                                    'exit_dt':     str(exit_dt)[:10],
                                    'entry_price': entry_price,
                                    'exit_price':  exit_price,
                                    'pct':         pct,
                                    'outcome':     outcome,
                                    'hold_days':   hold_days,
                                })
                                # Mark days as used to avoid overlapping trades
                                for d2 in future.index[:hold_days]:
                                    used.add(d2)

                            if not trades:
                                st.warning("No trade signals generated for this strategy/period combination.")
                                st.stop()

                            # ── Compute results ────────────────────────────────
                            wins_bt  = [t for t in trades if t['outcome'] == 'win']
                            losses_bt = [t for t in trades if t['outcome'] == 'loss']
                            timeouts = [t for t in trades if t['outcome'] == 'timeout']
                            total_tr = len(trades)
                            win_rate_bt = len(wins_bt) / total_tr * 100 if total_tr > 0 else 0

                            avg_win  = np.mean([t['pct'] for t in wins_bt])  if wins_bt  else 0
                            avg_loss = np.mean([t['pct'] for t in losses_bt]) if losses_bt else 0
                            avg_ret  = np.mean([t['pct'] for t in trades])
                            rr_ratio = abs(avg_win / avg_loss) if avg_loss != 0 else 0

                            # Equity curve (compound)
                            equity = [1.0]
                            for t in trades:
                                equity.append(equity[-1] * (1 + t['pct'] / 100))
                            total_ret = (equity[-1] - 1) * 100
                            eq_arr = np.array(equity)
                            eq_max = np.maximum.accumulate(eq_arr)
                            dd_arr = (eq_arr - eq_max) / eq_max * 100
                            bt_max_dd = dd_arr.min()

                            avg_hold = np.mean([t['hold_days'] for t in trades])

                            results = {
                                'total_trades': total_tr,
                                'win_rate':     round(win_rate_bt, 1),
                                'avg_win':      round(avg_win, 2),
                                'avg_loss':     round(avg_loss, 2),
                                'rr_ratio':     round(rr_ratio, 2),
                                'avg_ret':      round(avg_ret, 2),
                                'total_return': round(total_ret, 2),
                                'max_drawdown': round(bt_max_dd, 2),
                                'avg_hold_days': round(avg_hold, 1),
                                'equity':       [round(e, 4) for e in equity],
                                'trades':       trades[-20:],  # last 20 for display
                            }

                            # Save to DB
                            db.save_backtest(_uid, bt_ticker, bt_strategy, bt_period,
                                             {'stop': bt_stop, 'take': bt_take}, results)

                            # ── Display results ────────────────────────────────
                            st.markdown(
                                f"<div style='background:{c_c};border:1px solid {c_b};"
                                f"border-left:4px solid {c_a};border-radius:4px;"
                                f"padding:14px 18px;margin-bottom:18px;'>"
                                f"<div style='font-size:0.7rem;color:{c_m};text-transform:uppercase;"
                                f"letter-spacing:0.1em;margin-bottom:6px;'>Backtest Results — {bt_strategy} on {bt_ticker}</div>"
                                f"<div style='font-size:0.8rem;color:{c_t2};'>{bt_period} · Stop {bt_stop}% · Target {bt_take}%</div>"
                                f"</div>",
                                unsafe_allow_html=True
                            )

                            rc1, rc2, rc3, rc4, rc5, rc6, rc7 = st.columns(7)
                            def _bm(col, label, val, clr=None):
                                col.markdown(
                                    f"<div class='metric-card'>"
                                    f"<div class='metric-value' style='color:{clr or c_t};font-size:1.1rem;'>{val}</div>"
                                    f"<div class='metric-label'>{label}</div></div>",
                                    unsafe_allow_html=True
                                )
                            _bm(rc1, "Trades",        total_tr)
                            _bm(rc2, "Win Rate",       f"{win_rate_bt:.0f}%",     c_g if win_rate_bt>=50 else c_r)
                            _bm(rc3, "Avg Win",        f"{avg_win:+.1f}%",        c_g)
                            _bm(rc4, "Avg Loss",       f"{avg_loss:+.1f}%",       c_r)
                            _bm(rc5, "R:R Ratio",      f"{rr_ratio:.2f}",         c_g if rr_ratio>=1.5 else c_amb)
                            _bm(rc6, "Total Return",   f"{total_ret:+.1f}%",      c_g if total_ret>=0 else c_r)
                            _bm(rc7, "Max Drawdown",   f"{bt_max_dd:.1f}%",       c_r if bt_max_dd<-20 else c_amb)

                            # Equity curve chart
                            import plotly.graph_objects as go
                            fig = go.Figure()
                            fig.add_trace(go.Scatter(
                                y=equity, mode='lines',
                                line=dict(color=c_g if total_ret >= 0 else c_r, width=2),
                                fill='tonexty', fillcolor=f"rgba(38,166,91,0.08)" if total_ret >= 0 else f"rgba(192,57,43,0.08)",
                                name='Equity Curve'
                            ))
                            fig.add_hline(y=1.0, line_dash='dot',
                                          line_color='rgba(255,255,255,0.2)')
                            fig.update_layout(
                                paper_bgcolor='rgba(0,0,0,0)',
                                plot_bgcolor=c_c,
                                font=dict(color=c_t2, size=11),
                                showlegend=False,
                                height=240,
                                margin=dict(l=0, r=0, t=20, b=0),
                                xaxis=dict(showgrid=False, zeroline=False, title='Trade #'),
                                yaxis=dict(showgrid=True, gridcolor=c_b, zeroline=False, title='Equity (×1.0 = start)')
                            )
                            st.plotly_chart(fig, use_container_width=True)

                            # Trade log
                            st.markdown(
                                f"<div style='font-size:0.62rem;font-weight:700;color:{c_m};"
                                f"text-transform:uppercase;letter-spacing:0.1em;margin:16px 0 10px;'>Recent Trades</div>",
                                unsafe_allow_html=True
                            )
                            hdr = (
                                f"<div style='display:grid;grid-template-columns:1fr 1fr 1fr 1fr 1fr 1fr;"
                                f"gap:4px;padding:6px 10px;background:{c_c2};"
                                f"border-radius:3px 3px 0 0;font-size:0.6rem;color:{c_m};"
                                f"text-transform:uppercase;letter-spacing:0.08em;'>"
                                f"<span>Entry</span><span>Exit</span>"
                                f"<span>Entry $</span><span>Exit $</span>"
                                f"<span>Return</span><span>Days</span>"
                                f"</div>"
                            )
                            st.markdown(hdr, unsafe_allow_html=True)
                            for tr in results['trades'][-15:]:
                                rc = c_g if tr['outcome'] == 'win' else c_r if tr['outcome'] == 'loss' else c_amb
                                st.markdown(
                                    f"<div style='display:grid;grid-template-columns:1fr 1fr 1fr 1fr 1fr 1fr;"
                                    f"gap:4px;padding:7px 10px;background:{c_c};"
                                    f"border-bottom:1px solid {c_b};"
                                    f"font-size:0.75rem;font-family:IBM Plex Mono,monospace;'>"
                                    f"<span style='color:{c_t2};'>{tr['entry_dt']}</span>"
                                    f"<span style='color:{c_t2};'>{tr['exit_dt']}</span>"
                                    f"<span style='color:{c_t};'>${tr['entry_price']:.2f}</span>"
                                    f"<span style='color:{c_t};'>${tr['exit_price']:.2f}</span>"
                                    f"<span style='color:{rc};font-weight:700;'>{tr['pct']:+.1f}%</span>"
                                    f"<span style='color:{c_m};'>{tr['hold_days']}d</span>"
                                    f"</div>",
                                    unsafe_allow_html=True
                                )

                            # Summary verdict
                            if win_rate_bt >= 55 and rr_ratio >= 1.5 and total_ret > 0:
                                verdict_txt = "✅ This strategy looks viable. Consistent win rate with good R:R."
                                verdict_clr = c_g
                            elif win_rate_bt >= 45 and total_ret > 0:
                                verdict_txt = "⚠️ Marginally positive. Needs refinement or tighter stop management."
                                verdict_clr = c_amb
                            else:
                                verdict_txt = "❌ Strategy underperforms on this ticker/period. Try adjusting parameters."
                                verdict_clr = c_r

                            st.markdown(
                                f"<div style='background:{verdict_clr}11;border:1px solid {verdict_clr}44;"
                                f"border-radius:3px;padding:12px 16px;margin-top:14px;"
                                f"font-size:0.85rem;color:{verdict_clr};'>{verdict_txt}</div>",
                                unsafe_allow_html=True
                            )

                        except Exception as e:
                            st.error(f"Backtest error: {str(e)}")

        with bt_tabs[1]:
            history = db.get_backtests(_uid)
            if not history:
                st.info("No backtests run yet.")
            else:
                for bh in history:
                    r = bh.get('results', {})
                    tr = r.get('total_return', 0)
                    wr = r.get('win_rate', 0)
                    trds = r.get('total_trades', 0)
                    rc = c_g if tr >= 0 else c_r
                    with st.expander(
                        f"{bh['ticker']} — {bh['strategy']} ({bh['period']}) · {str(bh.get('created_at',''))[:10]}",
                        expanded=False
                    ):
                        h1, h2, h3, h4 = st.columns(4)
                        h1.metric("Total Return", f"{tr:+.1f}%")
                        h2.metric("Win Rate", f"{wr:.0f}%")
                        h3.metric("Trades", trds)
                        h4.metric("R:R", r.get('rr_ratio', 0))


        # ==================== FOOTER ====================
        st.markdown("---")
        st.markdown(f"<div style='text-align:center;color:{T['muted']};font-size:0.75rem;padding:16px 0;'>⚠️ For educational purposes only. Not financial advice. • 🧈 ButterTrade Pro v9.4 · Alerts · Journal · Risk · Backtesting</div>", unsafe_allow_html=True)

    with play_tab4:
        st.markdown(_section_header('Tracked Signals'), unsafe_allow_html=True)

        # Update results
        update_signal_results()

        # Stats
        total = len(st.session_state.signal_history)
        wins = len([s for s in st.session_state.signal_history if s.get('result') == 'win'])
        losses = len([s for s in st.session_state.signal_history if s.get('result') == 'loss'])
        active = len([s for s in st.session_state.signal_history if s.get('status') == 'active'])
        win_rate = (wins / (wins + losses) * 100) if (wins + losses) > 0 else 0

        cols = st.columns(5)
        with cols[0]: st.metric("Total Tracked", total)
        with cols[1]: st.metric("Active", active)
        with cols[2]: st.metric("Wins", wins)
        with cols[3]: st.metric("Losses", losses)
        with cols[4]: st.metric("Win Rate", f"{win_rate:.1f}%")

        st.markdown("---")

        if not st.session_state.signal_history:
            st.info("No signals tracked yet. Go to the Signals page to track some!")
        else:
            # Active signals
            active_sigs = [s for s in st.session_state.signal_history if s.get('status') == 'active']
            if active_sigs:
                st.markdown(f"<div style='font-size:0.65rem;font-weight:700;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;color:{T['accent']};'>🔴 Active Signals</div>", unsafe_allow_html=True)
                for i, sig in enumerate(active_sigs):
                    current_quote = get_quote(sig['ticker'])
                    current_price = current_quote.get('price', 0)
                    entry = sig.get('entry', sig.get('price', 0))
                    pnl = ((current_price - entry) / entry * 100) if entry > 0 else 0

                    st.markdown(f"""
                    <div class='card' style='border-left:3px solid {T["accent"]};'>
                        <div style='display:flex;justify-content:space-between;align-items:center;'>
                            <div>
                                <strong style='font-size:1.1rem;'>{sig['ticker']}</strong>
                                <span style='color:{T["muted"]};margin-left:8px;'>{sig.get('signal_type', 'Signal')}</span>
                                <div style='font-size:0.8rem;color:{T["muted"]};'>Tracked: {sig.get('tracked_date', 'N/A')} • Entry: ${entry:.2f}</div>
                            </div>
                            <div style='text-align:right;'>
                                <div style='font-size:0.8rem;color:{T["muted"]};'>Current: ${current_price:.2f}</div>
                                <div style='font-size:1.2rem;font-weight:700;' class='{cclass(pnl)}'>{pnl:+.2f}%</div>
                            </div>
                        </div>
                        <div style='display:flex;gap:12px;margin-top:10px;font-size:0.8rem;color:{T["muted"]};'>
                            <span>Target: <span style='color:{T["green"]};'>${sig.get("target_1", 0):.2f}</span></span>
                            <span>Stop: <span style='color:{T["red"]};'>${sig.get("stop_loss", 0):.2f}</span></span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

            # Closed signals
            closed_sigs = [s for s in st.session_state.signal_history if s.get('status') == 'closed']
            if closed_sigs:
                st.markdown(f"<div style='font-weight:700;margin:24px 0 12px;'>✅ Closed Signals</div>", unsafe_allow_html=True)
                for sig in closed_sigs:
                    result_color = T['green'] if sig.get('result') == 'win' else T['red']
                    st.markdown(f"""
                    <div class='card' style='border-left:3px solid {result_color};opacity:0.8;'>
                        <div style='display:flex;justify-content:space-between;align-items:center;'>
                            <div>
                                <strong>{sig['ticker']}</strong>
                                <span class='badge {"badge-bullish" if sig.get("result") == "win" else "badge-bearish"}' style='margin-left:8px;'>{sig.get('result', 'N/A').upper()}</span>
                            </div>
                            <div style='font-size:0.85rem;color:{T["muted"]};'>Exit: ${sig.get('exit_price', 0):.2f}</div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

        # Clear history button
        if st.session_state.signal_history:
            st.markdown("---")
            if st.button("🗑️ Clear All History", key="clear_history"):
                st.session_state.signal_history = []
                st.rerun()


        # ==================== ALERTS PAGE (Update 4) ====================



elif st.session_state.page == 'scorecard':
    # ── Static hero banner (loads instantly) ─────────────────────────────────
    _sc_spy_q  = get_quote("SPY")
    _sc_qqq_q  = get_quote("QQQ")
    _sc_dia_q  = get_quote("DIA")
    _sc_is_open = mkt.get('is_open', False)
    _sc_status_clr = T['green'] if _sc_is_open else T['amber'] if 'Pre' in mkt.get('status','') else T['muted']
    st.markdown(
        f"<div style='background:linear-gradient(135deg,{T['card']}F8,{T['card2']}F0);"
        f"border:1px solid {T['border']};border-radius:16px;padding:20px 28px;"
        f"margin-bottom:16px;position:relative;overflow:hidden;'>"
        f"<div style='position:absolute;top:-60px;right:-60px;width:220px;height:220px;"
        f"border-radius:50%;background:radial-gradient(circle,{T['accent']}10,transparent 65%);pointer-events:none;'></div>"
        f"<div style='display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:16px;'>"
        f"<div>"
        f"<div style='font-size:0.58rem;font-weight:700;color:{T['accent']};text-transform:uppercase;letter-spacing:0.15em;margin-bottom:6px;'>ButterTrade Pro</div>"
        f"<div style='font-family:IBM Plex Mono;font-size:1.5rem;font-weight:700;color:{T['text']};letter-spacing:-0.02em;'>AI Performance Scorecard</div>"
        f"<div style='font-size:0.72rem;color:{T['muted']};margin-top:4px;'>Live tracking of every AI pick &amp; signal vs S&amp;P 500 · QQQ · DOW</div>"
        f"</div>"
        f"<div style='display:flex;gap:20px;flex-wrap:wrap;align-items:center;'>"
        f"<div style='text-align:center;'>"
        f"<div style='font-size:0.55rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:4px;'>Market</div>"
        f"<div style='display:flex;align-items:center;gap:6px;'>"
        f"<span style='width:8px;height:8px;border-radius:50%;background:{_sc_status_clr};"
        f"{'animation:btPulse 2s ease-in-out infinite;' if _sc_is_open else ''}display:inline-block;'></span>"
        f"<span style='font-family:IBM Plex Mono;font-size:0.85rem;font-weight:600;color:{_sc_status_clr};'>{mkt.get('status','—')}</span>"
        f"</div></div>"
        + "".join([
            f"<div style='text-align:center;padding:0 16px;border-left:1px solid {T['border']};'>"
            f"<div style='font-size:0.55rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.1em;margin-bottom:4px;'>{_n}</div>"
            f"<div style='font-family:IBM Plex Mono;font-size:1rem;font-weight:700;"
            f"color:{T['green'] if _q.get('change_pct',0)>=0 else T['red']};'>"
            f"{'▲' if _q.get('change_pct',0)>=0 else '▼'} {abs(_q.get('change_pct',0)):.2f}%</div>"
            f"<div style='font-size:0.62rem;color:{T['muted']};'>${_q.get('price',0):,.2f}</div>"
            f"</div>"
            for _n, _q in [("S&P 500", _sc_spy_q), ("QQQ", _sc_qqq_q), ("DOW", _sc_dia_q)]
        ])
        + f"</div></div></div>",
        unsafe_allow_html=True
    )

    # ── Tabs: Live tracker vs Engine Analytics ───────────────────────────────
    _sc_main_tab1, _sc_main_tab2 = st.tabs(["📡 Live Tracker", "🧠 Engine Analytics"])

    with _sc_main_tab1:
        # Live fragment — reruns every 5 seconds on its own
        _live_scorecard_fragment()

    with _sc_main_tab2:
        # ── Engine analytics — full breakdown of closed picks ─────────────────
        _eng_stats = db.get_engine_stats(_uid)
        _eng_log   = db.get_engine_log(_uid)

        if not _eng_log:
            st.markdown(
                f"<div style='background:{T['card']};border:1px solid {T['border']};"
                f"border-radius:16px;padding:48px;text-align:center;margin:20px 0;'>"
                f"<div style='font-size:2.5rem;margin-bottom:16px;'>🧠</div>"
                f"<div style='font-size:1.1rem;font-weight:700;color:{T['text']};margin-bottom:8px;'>Engine Analytics unlocks after first closed picks</div>"
                f"<div style='font-size:0.85rem;color:{T['muted']};max-width:480px;margin:0 auto;line-height:1.7;'>"
                f"Every time a pick closes, ButterTrade logs the signal type, sector, market regime, VIX, "
                f"days held, R-multiple, and alpha vs SPY. Over time this builds a full picture of "
                f"exactly which conditions the engine performs best in — and where to improve."
                f"</div></div>",
                unsafe_allow_html=True
            )
        else:
            ov = _eng_stats.get('overall', {})
            _total   = ov.get('total', 0)
            _wins    = ov.get('wins', 0)
            _losses  = ov.get('losses', 0)
            _wr      = (_wins / _total * 100) if _total else 0
            _avg_pct = ov.get('avg_pct') or 0
            _avg_r   = ov.get('avg_r') or 0
            _avg_days= ov.get('avg_days') or 0
            _avg_alpha = ov.get('avg_alpha') or 0
            _exp     = _eng_stats.get('expectancy', 0)
            _best    = ov.get('best_pct') or 0
            _worst   = ov.get('worst_pct') or 0
            _tgt_hit = ov.get('target_hits', 0)
            _stp_hit = ov.get('stop_hits', 0)

            _wr_clr  = T['green'] if _wr  >= 50 else T['red']
            _ap_clr  = T['green'] if _avg_pct >= 0 else T['red']
            _ar_clr  = T['green'] if _avg_r >= 0 else T['red']
            _al_clr  = T['green'] if _avg_alpha >= 0 else T['red']
            _ex_clr  = T['green'] if _exp >= 0 else T['red']

            # ── KPI row ───────────────────────────────────────────────────────
            st.markdown(
                f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
                f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:10px;'>"
                f"<span style='color:{T['accent']};'>▍</span> Engine Performance Summary"
                f"</div>", unsafe_allow_html=True
            )
            _kpis = [
                ("Closed Picks",   str(_total),            T['text']),
                ("Win Rate",       f"{_wr:.1f}%",          _wr_clr),
                ("Avg Return",     f"{_avg_pct:+.2f}%",    _ap_clr),
                ("Avg R-Multiple", f"{_avg_r:+.2f}R",      _ar_clr),
                ("Avg Alpha",      f"{_avg_alpha:+.2f}%",  _al_clr),
                ("Expectancy",     f"{_exp:+.3f}",         _ex_clr),
                ("Avg Days Held",  f"{_avg_days:.1f}d",    T['text']),
                ("Target Hit %",   f"{(_tgt_hit/_total*100) if _total else 0:.0f}%", T['accent']),
            ]
            _kpi_cols = st.columns(len(_kpis))
            for _kc, (_kl, _kv, _kclr) in zip(_kpi_cols, _kpis):
                with _kc:
                    st.markdown(
                        f"<div style='background:{T['card']};border:1px solid {T['border']};"
                        f"border-radius:10px;padding:12px 10px;text-align:center;'>"
                        f"<div style='font-size:0.52rem;color:{T['muted']};text-transform:uppercase;"
                        f"letter-spacing:0.1em;margin-bottom:6px;'>{_kl}</div>"
                        f"<div style='font-family:IBM Plex Mono;font-size:1.05rem;font-weight:700;"
                        f"color:{_kclr};'>{_kv}</div></div>",
                        unsafe_allow_html=True
                    )

            st.markdown("<div style='height:20px;'></div>", unsafe_allow_html=True)

            # ── Breakdown charts row ──────────────────────────────────────────
            _ana_c1, _ana_c2 = st.columns(2)

            # Signal type breakdown
            with _ana_c1:
                _by_sig = _eng_stats.get('by_signal', [])
                if _by_sig:
                    st.markdown(
                        f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
                        f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:8px;'>"
                        f"<span style='color:{T['accent']};'>▍</span> By Signal Type</div>",
                        unsafe_allow_html=True
                    )
                    for _sg in _by_sig:
                        _sg_wr  = (_sg['wins'] / _sg['total'] * 100) if _sg['total'] else 0
                        _sg_clr = T['green'] if (_sg.get('avg_pct') or 0) >= 0 else T['red']
                        _bar_w  = min(100, max(0, _sg_wr))
                        st.markdown(
                            f"<div style='background:{T['card']};border:1px solid {T['border']};"
                            f"border-radius:8px;padding:10px 14px;margin-bottom:6px;'>"
                            f"<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;'>"
                            f"<div style='font-size:0.78rem;color:{T['text']};font-weight:600;'>{_sg.get('signal_type','')[:28]}</div>"
                            f"<div style='font-family:IBM Plex Mono;font-size:0.82rem;color:{_sg_clr};font-weight:700;'>{(_sg.get('avg_pct') or 0):+.2f}%</div>"
                            f"</div>"
                            f"<div style='display:flex;gap:8px;align-items:center;'>"
                            f"<div style='flex:1;height:4px;background:{T['card2']};border-radius:2px;'>"
                            f"<div style='width:{_bar_w:.0f}%;height:100%;background:{_sg_clr};border-radius:2px;'></div></div>"
                            f"<div style='font-size:0.62rem;color:{T['muted']};white-space:nowrap;'>"
                            f"{_sg['wins']}W/{_sg['total']-_sg['wins']}L · {_sg_wr:.0f}% WR · "
                            f"{(_sg.get('avg_r') or 0):+.2f}R</div>"
                            f"</div></div>",
                            unsafe_allow_html=True
                        )

            # Sector breakdown
            with _ana_c2:
                _by_sec = _eng_stats.get('by_sector', [])
                if _by_sec:
                    st.markdown(
                        f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
                        f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:8px;'>"
                        f"<span style='color:{T['accent']};'>▍</span> By Sector</div>",
                        unsafe_allow_html=True
                    )
                    for _sec in _by_sec:
                        _sec_wr  = (_sec['wins'] / _sec['total'] * 100) if _sec['total'] else 0
                        _sec_clr = T['green'] if (_sec.get('avg_pct') or 0) >= 0 else T['red']
                        _bar_w   = min(100, max(0, _sec_wr))
                        st.markdown(
                            f"<div style='background:{T['card']};border:1px solid {T['border']};"
                            f"border-radius:8px;padding:10px 14px;margin-bottom:6px;'>"
                            f"<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;'>"
                            f"<div style='font-size:0.78rem;color:{T['text']};font-weight:600;'>{_sec.get('sector','Unknown')}</div>"
                            f"<div style='font-family:IBM Plex Mono;font-size:0.82rem;color:{_sec_clr};font-weight:700;'>{(_sec.get('avg_pct') or 0):+.2f}%</div>"
                            f"</div>"
                            f"<div style='display:flex;gap:8px;align-items:center;'>"
                            f"<div style='flex:1;height:4px;background:{T['card2']};border-radius:2px;'>"
                            f"<div style='width:{_bar_w:.0f}%;height:100%;background:{_sec_clr};border-radius:2px;'></div></div>"
                            f"<div style='font-size:0.62rem;color:{T['muted']};white-space:nowrap;'>"
                            f"{_sec['wins']}W/{_sec['total']-_sec['wins']}L · {_sec_wr:.0f}% WR</div>"
                            f"</div></div>",
                            unsafe_allow_html=True
                        )

            st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)

            # ── Market regime + Score band row ────────────────────────────────
            _ana_c3, _ana_c4 = st.columns(2)

            with _ana_c3:
                _by_regime = _eng_stats.get('by_regime', [])
                if _by_regime:
                    st.markdown(
                        f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
                        f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:8px;'>"
                        f"<span style='color:{T['accent']};'>▍</span> By Market Regime</div>",
                        unsafe_allow_html=True
                    )
                    _regime_icons = {'bull':'🐂','bear':'🐻','volatile':'⚡','neutral':'➖'}
                    for _rg in _by_regime:
                        _rg_name = _rg.get('market_regime','') or 'unknown'
                        _rg_wr   = (_rg['wins'] / _rg['total'] * 100) if _rg['total'] else 0
                        _rg_clr  = T['green'] if (_rg.get('avg_pct') or 0) >= 0 else T['red']
                        st.markdown(
                            f"<div style='background:{T['card']};border:1px solid {T['border']};"
                            f"border-radius:8px;padding:10px 14px;margin-bottom:6px;"
                            f"display:flex;justify-content:space-between;align-items:center;'>"
                            f"<div style='font-size:0.8rem;color:{T['text']};font-weight:600;'>"
                            f"{_regime_icons.get(_rg_name,'📊')} {_rg_name.title()}</div>"
                            f"<div style='text-align:right;'>"
                            f"<div style='font-family:IBM Plex Mono;font-size:0.85rem;color:{_rg_clr};font-weight:700;'>"
                            f"{(_rg.get('avg_pct') or 0):+.2f}%</div>"
                            f"<div style='font-size:0.6rem;color:{T['muted']};'>"
                            f"{_rg['wins']}W/{_rg['total']-_rg['wins']}L · {_rg_wr:.0f}% WR</div>"
                            f"</div></div>",
                            unsafe_allow_html=True
                        )

            with _ana_c4:
                _by_score = _eng_stats.get('by_score_band', [])
                if _by_score:
                    st.markdown(
                        f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
                        f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:8px;'>"
                        f"<span style='color:{T['accent']};'>▍</span> Score vs Outcome</div>",
                        unsafe_allow_html=True
                    )
                    # Bar chart: does higher score actually = better results?
                    _score_labels = [r.get('score_band','?') for r in _by_score]
                    _score_wr     = [(r.get('wins',0)/r.get('total',1)*100) for r in _by_score]
                    _score_ret    = [r.get('avg_pct') or 0 for r in _by_score]
                    fig_sc = go.Figure()
                    fig_sc.add_trace(go.Bar(
                        x=_score_labels, y=_score_wr, name='Win Rate %',
                        marker_color=T['accent'], opacity=0.85,
                        hovertemplate='Score %{x}: %{y:.1f}% WR<extra></extra>'
                    ))
                    fig_sc.add_trace(go.Scatter(
                        x=_score_labels, y=_score_ret, name='Avg Return %',
                        line=dict(color=T['green'], width=2), yaxis='y2',
                        hovertemplate='Avg: %{y:.2f}%<extra></extra>'
                    ))
                    fig_sc.update_layout(
                        height=220, margin=dict(l=0,r=0,t=8,b=0),
                        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                        legend=dict(orientation='h', y=1.1, font=dict(size=9, color=T['text2']), bgcolor='rgba(0,0,0,0)'),
                        xaxis=dict(showgrid=False, tickfont=dict(size=9, color=T['muted'])),
                        yaxis=dict(showgrid=True, gridcolor=T['border'], ticksuffix='%', tickfont=dict(size=9, color=T['muted'])),
                        yaxis2=dict(overlaying='y', side='right', ticksuffix='%', tickfont=dict(size=9, color=T['muted']), showgrid=False),
                        barmode='group'
                    )
                    st.plotly_chart(fig_sc, use_container_width=True, config={'displayModeBar': False})
                    st.markdown(
                        f"<div style='font-size:0.68rem;color:{T['muted']};text-align:center;margin-top:-8px;'>"
                        f"Do higher AI scores actually predict better outcomes?</div>",
                        unsafe_allow_html=True
                    )

            # ── Full closed pick log ──────────────────────────────────────────
            st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)
            st.markdown(
                f"<div style='font-size:0.6rem;font-weight:700;color:{T['muted']};"
                f"text-transform:uppercase;letter-spacing:0.15em;margin-bottom:10px;'>"
                f"<span style='color:{T['accent']};'>▍</span> Full Engine Log"
                f"<div style='display:inline-block;margin-left:12px;font-size:0.6rem;"
                f"color:{T['muted']};font-weight:400;'>{len(_eng_log)} closed trades recorded</div>"
                f"</div>",
                unsafe_allow_html=True
            )
            # Header
            st.markdown(
                f"<div style='display:grid;grid-template-columns:70px 80px 1fr 65px 65px 65px 60px 60px 60px 55px;"
                f"gap:4px;padding:6px 12px;background:{T['card2']};border-radius:6px 6px 0 0;margin-bottom:1px;'>"
                + "".join(f"<div style='font-size:0.52rem;color:{T['muted']};text-transform:uppercase;letter-spacing:0.08em;'>{h}</div>"
                          for h in ['Date','Ticker','Signal','Entry','Exit','Return','R-Mult','Days','Alpha','Outcome'])
                + "</div>",
                unsafe_allow_html=True
            )
            for _el in _eng_log:
                _el_fp   = _el.get('final_pct') or 0
                _el_r    = _el.get('r_multiple')
                _el_a    = _el.get('alpha')
                _el_clr  = T['green'] if _el_fp >= 0 else T['red']
                _el_r_clr = T['green'] if (_el_r or 0) >= 0 else T['red']
                _el_a_clr = T['green'] if (_el_a or 0) >= 0 else T['red']
                _el_muted = T['muted']
                _el_text2 = T['text2']
                _el_text  = T['text']
                _el_oc   = _el.get('outcome','')
                _el_badge = (f"<span style='color:{T['green']};font-weight:700;font-size:0.62rem;'>WIN</span>"   if _el_oc=='win'
                        else f"<span style='color:{T['red']};font-weight:700;font-size:0.62rem;'>LOSS</span>"  if _el_oc=='loss'
                        else f"<span style='color:{T['muted']};font-size:0.62rem;'>—</span>")
                st.markdown(
                    f"<div style='display:grid;grid-template-columns:70px 80px 1fr 65px 65px 65px 60px 60px 60px 55px;"
                    f"gap:4px;padding:9px 12px;background:{T['card']};border:1px solid {T['border']};"
                    f"border-left:3px solid {_el_clr};margin-bottom:2px;align-items:center;'>"
                    f"<div style='font-size:0.65rem;color:{T['muted']};font-family:IBM Plex Mono;'>{(_el.get('exit_date','') or '')[:10]}</div>"
                    f"<div style='font-family:IBM Plex Mono;font-weight:700;font-size:0.85rem;color:{T['text']};'>{_el.get('ticker','')}</div>"
                    f"<div style='font-size:0.65rem;color:{T['text2']};overflow:hidden;text-overflow:ellipsis;white-space:nowrap;'>{(_el.get('signal_type','') or '')[:24]}</div>"
                    f"<div style='font-family:IBM Plex Mono;font-size:0.72rem;color:{T['text2']};'>${(_el.get('entry_price') or 0):,.2f}</div>"
                    f"<div style='font-family:IBM Plex Mono;font-size:0.72rem;color:{T['text']};'>${(_el.get('exit_price') or 0):,.2f}</div>"
                    f"<div style='font-family:IBM Plex Mono;font-size:0.78rem;font-weight:700;color:{_el_clr};'>{_el_fp:+.2f}%</div>"
                    f"<div style='font-family:IBM Plex Mono;font-size:0.72rem;color:{_el_r_clr};'>{'—' if _el_r is None else f'{_el_r:+.2f}R'}</div>"
                    f"<div style='font-family:IBM Plex Mono;font-size:0.72rem;color:{_el_muted};'>{'—' if not _el.get('days_held') else str(_el['days_held'])+'d'}</div>"
                    f"<div style='font-family:IBM Plex Mono;font-size:0.72rem;color:{_el_a_clr};'>{'—' if _el_a is None else f'{_el_a:+.2f}%'}</div>"
                    f"<div>{_el_badge}</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )



elif st.session_state.page == 'intelligence':
    # ══════════════════════════════════════════════════════════════
    # HUB 4: INTELLIGENCE  (AI Picks + Congress)
    # ══════════════════════════════════════════════════════════════
    st.markdown(_section_header('Intelligence'), unsafe_allow_html=True)

    intel_tab1, intel_tab2 = st.tabs(["🤖 AI Picks", "🏛️ Congress"])

    with intel_tab1:
        st.markdown(_section_header('AI Stock Picks'), unsafe_allow_html=True)

        already_tracked = {p['ticker'] for p in st.session_state.picks_performance}

        for p in get_picks(10):
            is_tracked = p['ticker'] in already_tracked
            score_c = T['green'] if p['score'] >= 85 else T['accent'] if p['score'] >= 75 else T['text2']
            st.markdown(f"""
            <div class='card' style='border-left:3px solid {score_c};'>
                <div style='display:flex;justify-content:space-between;align-items:center;'>
                    <div style='display:flex;align-items:center;gap:12px;'>
                        <span style='font-family:IBM Plex Mono;font-size:1.3rem;font-weight:900;color:{T["accent"]};'>#{p['rank']}</span>
                        <div>
                            <strong style='font-size:1.05rem;'>{p['ticker']}</strong>
                            <span style='font-size:0.75rem;color:{T["muted"]};margin-left:8px;'>{p['name'][:28]}</span>
                            <div style='font-size:0.75rem;color:{T["muted"]};margin-top:2px;'>{p.get('sector','')}</div>
                        </div>
                    </div>
                    <div style='text-align:right;'>
                        <div style='font-family:IBM Plex Mono;font-size:1.4rem;font-weight:800;color:{score_c};'>{p['score']}%</div>
                        <div class='{cclass(p["change_pct"])}' style='font-size:0.8rem;'>{p['change_pct']:+.2f}% today</div>
                    </div>
                </div>
                <div style='display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px;'>
                    <div style='background:{T["bg"]};padding:8px;border-radius:3px;text-align:center;'>
                        <div style='font-family:IBM Plex Mono;font-size:0.9rem;color:{T["text"]};font-weight:600;'>${p['price']:,.2f}</div>
                        <div style='font-size:0.6rem;color:{T["muted"]};text-transform:uppercase;'>Entry</div>
                    </div>
                    <div style='background:{T["bg"]};padding:8px;border-radius:3px;text-align:center;'>
                        <div style='font-family:IBM Plex Mono;font-size:0.9rem;color:{T["green"]};font-weight:600;'>${p['target']:,.2f}</div>
                        <div style='font-size:0.6rem;color:{T["muted"]};text-transform:uppercase;'>Target</div>
                    </div>
                    <div style='background:{T["bg"]};padding:8px;border-radius:3px;text-align:center;'>
                        <div style='font-family:IBM Plex Mono;font-size:0.9rem;color:{T["red"]};font-weight:600;'>${p['stop']:,.2f}</div>
                        <div style='font-size:0.6rem;color:{T["muted"]};text-transform:uppercase;'>Stop</div>
                    </div>
                    <div style='background:{T["bg"]};padding:8px;border-radius:3px;text-align:center;'>
                        <div style='font-family:IBM Plex Mono;font-size:0.9rem;color:{T["accent"]};font-weight:600;'>{p['risk_reward']}</div>
                        <div style='font-size:0.6rem;color:{T["muted"]};text-transform:uppercase;'>R:R</div>
                    </div>
                </div>
                <div style='margin-top:8px;font-size:0.78rem;color:{T["muted"]};'>{p['signal']} · {p.get("timeframe","")}</div>
            </div>
            """, unsafe_allow_html=True)

            btn_c1, btn_c2, btn_c3 = st.columns(3)
            with btn_c1:
                if st.button(f"📊 Analyze {p['ticker']}", key=f"pick_analyze_{p['ticker']}", use_container_width=True):
                    st.session_state.ticker = p['ticker']
                    st.session_state.page = 'stock'
                    st.rerun()
            with btn_c2:
                track_label = "✅ Tracked" if is_tracked else "📌 Track Performance"
                if st.button(track_label, key=f"pick_track_{p['ticker']}", use_container_width=True, disabled=is_tracked):
                    log_pick_to_performance(
                        p['ticker'], 'ai_picks', p['signal'],
                        p['target'], p['stop'], p['price'], p.get('timeframe', '1-2 weeks')
                    )
                    st.success(f"Now tracking {p['ticker']} performance vs S&P 500 & QQQ!")
                    st.rerun()
            with btn_c3:
                if st.button("📈 View Performance", key=f"pick_perf_{p['ticker']}", use_container_width=True):
                    st.session_state.page = 'portfolio'
                    st.rerun()

    with intel_tab2:
        st.markdown(_section_header('Congress Trading Tracker'), unsafe_allow_html=True)

        if st.session_state.selected_member is None:
            # List view
            st.markdown(f"<div style='color:{T['text2']};margin-bottom:20px;'>Track stock trades by members of Congress. Data based on STOCK Act disclosures.</div>", unsafe_allow_html=True)

            # Summary stats
            total_trades = sum(m['stats']['total_trades'] for m in CONGRESS_MEMBERS.values())
            avg_win = np.mean([m['stats']['win_rate'] for m in CONGRESS_MEMBERS.values()])
            cols = st.columns(4)
            with cols[0]: st.metric("Members Tracked", len(CONGRESS_MEMBERS))
            with cols[1]: st.metric("Total Trades", total_trades)
            with cols[2]: st.metric("Avg Win Rate", f"{avg_win:.1f}%")
            with cols[3]: st.metric("Top Performer", "Pelosi")

            st.markdown("---")

            for name, member in CONGRESS_MEMBERS.items():
                party_color = T['blue'] if member['party'] == 'D' else T['red']
                st.markdown(f"""
                <div class='card'>
                    <div style='display:flex;justify-content:space-between;align-items:center;'>
                        <div style='display:flex;align-items:center;gap:16px;'>
                            <div style='font-size:2.5rem;'>{member['photo']}</div>
                            <div>
                                <div style='font-weight:700;font-size:1.1rem;'>{name}</div>
                                <div style='font-size:0.85rem;color:{T["muted"]};'>
                                    <span style='background:{party_color};color:#fff;padding:2px 8px;border-radius:4px;font-size:0.7rem;margin-right:8px;'>{member['party']}</span>
                                    {member['chamber']} • {member['state']} • {member['years_in_office']} years
                                </div>
                            </div>
                        </div>
                        <div style='display:flex;gap:24px;'>
                            <div style='text-align:center;'>
                                <div style='font-size:1.3rem;font-weight:700;color:{T["accent"]};'>{member['stats']['total_trades']}</div>
                                <div style='font-size:0.7rem;color:{T["muted"]};'>Trades</div>
                            </div>
                            <div style='text-align:center;'>
                                <div style='font-size:1.3rem;font-weight:700;color:{T["green"]};'>{member['stats']['win_rate']}%</div>
                                <div style='font-size:0.7rem;color:{T["muted"]};'>Win Rate</div>
                            </div>
                            <div style='text-align:center;'>
                                <div style='font-size:1.3rem;font-weight:700;'>{member['stats']['avg_return']}%</div>
                                <div style='font-size:0.7rem;color:{T["muted"]};'>Avg Return</div>
                            </div>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                if st.button(f"View {name.split()[0]}'s Profile →", key=f"member_{name}", use_container_width=True):
                    st.session_state.selected_member = name
                    st.rerun()

        else:
            # Profile view
            member = CONGRESS_MEMBERS[st.session_state.selected_member]
            name = st.session_state.selected_member
            party_color = T['blue'] if member['party'] == 'D' else T['red']

            if st.button("← Back to All Members", key="back_members"):
                st.session_state.selected_member = None
                st.rerun()

            st.markdown(f"""
            <div class='card' style='margin-top:16px;'>
                <div style='display:flex;align-items:center;gap:20px;'>
                    <div style='font-size:4rem;'>{member['photo']}</div>
                    <div>
                        <div style='font-size:1.5rem;font-weight:800;'>{name}</div>
                        <div style='font-size:0.9rem;color:{T["muted"]};'>
                            <span style='background:{party_color};color:#fff;padding:2px 10px;border-radius:4px;font-size:0.75rem;margin-right:8px;'>{member['party']}</span>
                            {member['chamber']} • {member['state']} • {member['years_in_office']} years in office
                        </div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Stats
            cols = st.columns(4)
            with cols[0]: st.markdown(f"<div class='metric-card'><div class='metric-value' style='color:{T['accent']};'>{member['stats']['total_trades']}</div><div class='metric-label'>Total Trades</div></div>", unsafe_allow_html=True)
            with cols[1]: st.markdown(f"<div class='metric-card'><div class='metric-value' style='color:{T['green']};'>{member['stats']['win_rate']}%</div><div class='metric-label'>Win Rate</div></div>", unsafe_allow_html=True)
            with cols[2]: st.markdown(f"<div class='metric-card'><div class='metric-value'>{member['stats']['avg_return']}%</div><div class='metric-label'>Avg Return</div></div>", unsafe_allow_html=True)
            with cols[3]: st.markdown(f"<div class='metric-card'><div class='metric-value' style='color:{T['green']};'>{member['stats']['best_trade']}</div><div class='metric-label'>Best Trade</div></div>", unsafe_allow_html=True)

            st.markdown(f"<div style='margin-top:8px;font-size:0.85rem;color:{T['muted']};'>Top Sectors: {', '.join(member['stats']['sectors'])}</div>", unsafe_allow_html=True)

            # Trade history
            st.markdown(f"<div style='font-weight:700;margin:24px 0 12px;'>📊 Recent Trades</div>", unsafe_allow_html=True)

            for trade in member['trades']:
                gain_color = T['green'] if trade['current_gain'] > 0 else T['red']
                type_color = T['green'] if trade['type'] == 'Purchase' else T['red']

                col1, col2 = st.columns([4, 1])
                with col1:
                    st.markdown(f"""
                    <div class='card' style='border-left:3px solid {type_color};'>
                        <div style='display:flex;justify-content:space-between;align-items:center;'>
                            <div>
                                <strong style='font-size:1.1rem;'>{trade['ticker']}</strong>
                                <span style='background:{type_color}22;color:{type_color};padding:2px 8px;border-radius:4px;font-size:0.75rem;margin-left:8px;'>{trade['type']}</span>
                                <div style='font-size:0.8rem;color:{T["muted"]};margin-top:4px;'>{trade['date']} • {trade['amount']}</div>
                            </div>
                            <div style='text-align:right;'>
                                <div style='font-size:0.8rem;color:{T["muted"]};'>Entry: ${trade['price_at_trade']}</div>
                                <div style='font-size:1.1rem;font-weight:700;color:{gain_color};'>{trade['current_gain']:+.1f}%</div>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                with col2:
                    if st.button(f"📈", key=f"analyze_{trade['ticker']}_{trade['date']}", use_container_width=True):
                        st.session_state.ticker = trade['ticker']
                        st.session_state.page = 'stock'
                        st.rerun()

        # ==================== TRACKED SIGNALS PAGE ====================

