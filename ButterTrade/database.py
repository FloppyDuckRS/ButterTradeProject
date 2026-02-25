"""
🧈 ButterTrade Pro - Database Layer (v9.2)

Dual-backend: Postgres when DATABASE_URL is set (Railway/production),
SQLite otherwise (local dev). All public functions have identical signatures.
"""

import json
import os
import uuid
from datetime import datetime
from contextlib import contextmanager
from typing import Optional

# ── Backend detection ──────────────────────────────────────────────────────────
DATABASE_URL = os.environ.get("DATABASE_URL", "")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
USE_POSTGRES = bool(DATABASE_URL)

if USE_POSTGRES:
    import psycopg2
    import psycopg2.extras
else:
    import sqlite3

# ── SQLite path (local only) ───────────────────────────────────────────────────
_DOCKER_DATA = "/app/data"
_LOCAL_DATA  = os.path.join(os.path.dirname(__file__), "data")
DATA_DIR     = _DOCKER_DATA if os.path.exists("/app") else _LOCAL_DATA
DB_PATH      = os.path.join(DATA_DIR, "buttertrade.db")
os.makedirs(DATA_DIR, exist_ok=True)


@contextmanager
def _conn():
    if USE_POSTGRES:
        con = psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor)
        con.autocommit = False
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
    else:
        con = sqlite3.connect(DB_PATH, check_same_thread=False)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA foreign_keys=ON")
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()


def _q(sql):
    """Translate SQLite SQL to Postgres: ? -> %s, datetime() -> NOW()."""
    if not USE_POSTGRES:
        return sql
    sql = sql.replace("?", "%s")
    sql = sql.replace("datetime('now')", "NOW()")
    sql = sql.replace("INSERT OR IGNORE", "INSERT")
    return sql


def _rows(cur):
    rows = cur.fetchall()
    return [dict(r) for r in rows]


def _row(cur):
    r = cur.fetchone()
    return dict(r) if r else None


# ── Schema ─────────────────────────────────────────────────────────────────────
_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id           TEXT PRIMARY KEY,
    username     TEXT UNIQUE NOT NULL,
    display_name TEXT,
    pin_hash     TEXT,
    theme        TEXT DEFAULT 'dark',
    created_at   TEXT DEFAULT (datetime('now')),
    last_seen    TEXT
);
CREATE TABLE IF NOT EXISTS portfolio (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users(id),
    ticker      TEXT NOT NULL,
    shares      REAL NOT NULL,
    avg_cost    REAL NOT NULL,
    date_added  TEXT,
    notes       TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS watchlist (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users(id),
    ticker      TEXT NOT NULL,
    position    INTEGER DEFAULT 0,
    added_at    TEXT DEFAULT (datetime('now')),
    UNIQUE(user_id, ticker)
);
CREATE TABLE IF NOT EXISTS picks_performance (
    id                TEXT PRIMARY KEY,
    user_id           TEXT NOT NULL REFERENCES users(id),
    ticker            TEXT NOT NULL,
    date              TEXT NOT NULL,
    time              TEXT,
    entry_price       REAL NOT NULL,
    target            REAL,
    stop              REAL,
    signal            TEXT,
    timeframe         TEXT,
    source            TEXT,
    spy_price_at_pick REAL,
    qqq_price_at_pick REAL,
    dow_price_at_pick REAL DEFAULT 0,
    status            TEXT DEFAULT 'active',
    exit_price        REAL,
    outcome           TEXT DEFAULT 'open',
    current_price     REAL,
    current_pct       REAL,
    spy_current       REAL,
    qqq_current       REAL,
    dow_current       REAL DEFAULT 0,
    spy_pct           REAL,
    qqq_pct           REAL,
    dow_pct           REAL DEFAULT 0,
    vix_at_pick       REAL DEFAULT 0,
    score             INTEGER DEFAULT 0,
    sector            TEXT,
    r_multiple        REAL,
    mae               REAL,
    mfe               REAL,
    days_held         INTEGER,
    hit_target        INTEGER DEFAULT 0,
    hit_stop          INTEGER DEFAULT 0,
    market_regime     TEXT,
    updated_at        TEXT DEFAULT (datetime('now')),
    created_at        TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS signal_history (
    id           TEXT PRIMARY KEY,
    user_id      TEXT NOT NULL REFERENCES users(id),
    ticker       TEXT NOT NULL,
    signal_type  TEXT,
    entry        REAL,
    target_1     REAL,
    target_2     REAL,
    stop_loss    REAL,
    confidence   INTEGER,
    tracked_date TEXT,
    status       TEXT DEFAULT 'active',
    result       TEXT,
    exit_price   REAL,
    created_at   TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS trade_journal (
    id         TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL REFERENCES users(id),
    ticker     TEXT,
    action     TEXT,
    price      REAL,
    shares     REAL,
    thesis     TEXT,
    emotion    TEXT,
    outcome    TEXT,
    tags       TEXT,
    entry_date TEXT DEFAULT (datetime('now')),
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS user_prefs (
    user_id        TEXT PRIMARY KEY REFERENCES users(id),
    theme          TEXT DEFAULT 'dark',
    advisor_budget REAL DEFAULT 1000.0,
    advisor_style  TEXT DEFAULT 'swing',
    data           TEXT DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS alerts (
    id           TEXT PRIMARY KEY,
    user_id      TEXT NOT NULL REFERENCES users(id),
    ticker       TEXT NOT NULL,
    alert_type   TEXT NOT NULL,
    threshold    REAL NOT NULL,
    label        TEXT,
    status       TEXT DEFAULT 'active',
    triggered_at TEXT,
    created_at   TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS engine_log (
    id                     TEXT PRIMARY KEY,
    pick_id                TEXT REFERENCES picks_performance(id),
    user_id                TEXT NOT NULL,
    ticker                 TEXT NOT NULL,
    source                 TEXT,
    signal_type            TEXT,
    sector                 TEXT,
    entry_price            REAL,
    target                 REAL,
    stop                   REAL,
    risk_reward            REAL,
    score                  INTEGER,
    timeframe              TEXT,
    vix_at_pick            REAL,
    spy_pct_at_pick        REAL,
    qqq_pct_at_pick        REAL,
    market_regime          TEXT,
    sector_pct_at_pick     REAL,
    exit_price             REAL,
    exit_date              TEXT,
    days_held              INTEGER,
    final_pct              REAL,
    outcome                TEXT,
    hit_target             INTEGER DEFAULT 0,
    hit_stop               INTEGER DEFAULT 0,
    r_multiple             REAL,
    mae                    REAL,
    mfe                    REAL,
    spy_return_same_period REAL,
    alpha                  REAL,
    created_at             TEXT DEFAULT (datetime('now')),
    closed_at              TEXT
);
CREATE TABLE IF NOT EXISTS backtests (
    id         TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL REFERENCES users(id),
    ticker     TEXT NOT NULL,
    strategy   TEXT NOT NULL,
    period     TEXT NOT NULL,
    params     TEXT DEFAULT '{}',
    results    TEXT DEFAULT '{}',
    created_at TEXT DEFAULT (datetime('now'))
);
"""


def init_db():
    if USE_POSTGRES:
        pg_schema = _SCHEMA.replace("datetime('now')", "NOW()")
        with _conn() as con:
            cur = con.cursor()
            for stmt in pg_schema.split(";"):
                stmt = stmt.strip()
                if stmt and "CREATE TABLE" in stmt:
                    try:
                        cur.execute(stmt)
                    except Exception:
                        con.rollback()
    else:
        with _conn() as con:
            con.executescript(_SCHEMA)
            for _tbl, _col, _typ in [
                ("picks_performance", "dow_price_at_pick", "REAL DEFAULT 0"),
                ("picks_performance", "dow_current",       "REAL DEFAULT 0"),
                ("picks_performance", "dow_pct",           "REAL DEFAULT 0"),
                ("picks_performance", "vix_at_pick",       "REAL DEFAULT 0"),
                ("picks_performance", "score",             "INTEGER DEFAULT 0"),
                ("picks_performance", "sector",            "TEXT"),
                ("picks_performance", "r_multiple",        "REAL"),
                ("picks_performance", "mae",               "REAL"),
                ("picks_performance", "mfe",               "REAL"),
                ("picks_performance", "days_held",         "INTEGER"),
                ("picks_performance", "hit_target",        "INTEGER DEFAULT 0"),
                ("picks_performance", "hit_stop",          "INTEGER DEFAULT 0"),
                ("picks_performance", "market_regime",     "TEXT"),
            ]:
                try:
                    con.execute(f"ALTER TABLE {_tbl} ADD COLUMN {_col} {_typ}")
                except Exception:
                    pass
    return DB_PATH if not USE_POSTGRES else "postgres"


# ══════════════════════════════════════════════════════════════════════════════
# USERS
# ══════════════════════════════════════════════════════════════════════════════

def create_user(username, display_name="", pin=""):
    uid = str(uuid.uuid4())[:12]
    pin_hash = str(hash(pin)) if pin else ""
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("INSERT INTO users (id, username, display_name, pin_hash, last_seen) VALUES (?,?,?,?,?)"),
                    (uid, username.lower().strip(), display_name or username, pin_hash, datetime.now().isoformat()))
        cur.execute(_q("INSERT INTO user_prefs (user_id) VALUES (?)"), (uid,))
    return get_user(uid)

def get_user(user_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM users WHERE id=?"), (user_id,))
        return _row(cur)

def get_user_by_username(username):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM users WHERE username=?"), (username.lower().strip(),))
        return _row(cur)

def list_users():
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM users ORDER BY last_seen DESC"))
        return _rows(cur)

def touch_user(user_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("UPDATE users SET last_seen=? WHERE id=?"), (datetime.now().isoformat(), user_id))

def verify_pin(user_id, pin):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT pin_hash FROM users WHERE id=?"), (user_id,))
        row = _row(cur)
        if not row: return False
        stored = row.get("pin_hash", "")
        if not stored: return True
        return stored == str(hash(pin))


# ══════════════════════════════════════════════════════════════════════════════
# USER PREFS
# ══════════════════════════════════════════════════════════════════════════════

def get_prefs(user_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM user_prefs WHERE user_id=?"), (user_id,))
        row = _row(cur)
        if not row:
            return {"theme": "dark", "advisor_budget": 1000.0, "advisor_style": "swing", "data": {}}
        row["data"] = json.loads(row.get("data") or "{}")
        return row

def save_prefs(user_id, theme=None, advisor_budget=None, advisor_style=None, extra=None):
    prefs = get_prefs(user_id)
    if theme is not None:           prefs["theme"] = theme
    if advisor_budget is not None:  prefs["advisor_budget"] = advisor_budget
    if advisor_style is not None:   prefs["advisor_style"] = advisor_style
    if extra:                       prefs["data"].update(extra)
    with _conn() as con:
        cur = con.cursor()
        if USE_POSTGRES:
            cur.execute("""
                INSERT INTO user_prefs (user_id, theme, advisor_budget, advisor_style, data)
                VALUES (%s,%s,%s,%s,%s)
                ON CONFLICT (user_id) DO UPDATE SET
                    theme=EXCLUDED.theme, advisor_budget=EXCLUDED.advisor_budget,
                    advisor_style=EXCLUDED.advisor_style, data=EXCLUDED.data
            """, (user_id, prefs["theme"], prefs["advisor_budget"], prefs["advisor_style"], json.dumps(prefs["data"])))
        else:
            cur.execute("""
                INSERT INTO user_prefs (user_id, theme, advisor_budget, advisor_style, data)
                VALUES (?,?,?,?,?)
                ON CONFLICT(user_id) DO UPDATE SET
                    theme=excluded.theme, advisor_budget=excluded.advisor_budget,
                    advisor_style=excluded.advisor_style, data=excluded.data
            """, (user_id, prefs["theme"], prefs["advisor_budget"], prefs["advisor_style"], json.dumps(prefs["data"])))


# ══════════════════════════════════════════════════════════════════════════════
# PORTFOLIO
# ══════════════════════════════════════════════════════════════════════════════

def get_portfolio(user_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM portfolio WHERE user_id=? ORDER BY created_at"), (user_id,))
        return _rows(cur)

def add_position(user_id, ticker, shares, avg_cost, date_added="", notes=""):
    pid = str(uuid.uuid4())[:12]
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("INSERT INTO portfolio (id, user_id, ticker, shares, avg_cost, date_added, notes) VALUES (?,?,?,?,?,?,?)"),
                    (pid, user_id, ticker.upper(), shares, avg_cost, date_added or datetime.now().strftime("%Y-%m-%d"), notes))
    return pid

def update_position(position_id, shares=None, avg_cost=None, notes=None):
    with _conn() as con:
        cur = con.cursor()
        if shares is not None:    cur.execute(_q("UPDATE portfolio SET shares=? WHERE id=?"), (shares, position_id))
        if avg_cost is not None:  cur.execute(_q("UPDATE portfolio SET avg_cost=? WHERE id=?"), (avg_cost, position_id))
        if notes is not None:     cur.execute(_q("UPDATE portfolio SET notes=? WHERE id=?"), (notes, position_id))

def remove_position(position_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("DELETE FROM portfolio WHERE id=?"), (position_id,))


# ══════════════════════════════════════════════════════════════════════════════
# WATCHLIST
# ══════════════════════════════════════════════════════════════════════════════

def get_watchlist(user_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT ticker FROM watchlist WHERE user_id=? ORDER BY position, added_at"), (user_id,))
        return [r["ticker"] for r in _rows(cur)]

def add_to_watchlist(user_id, ticker):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT COALESCE(MAX(position),0) AS mp FROM watchlist WHERE user_id=?"), (user_id,))
        row = _row(cur)
        max_pos = (row.get("mp") or 0) if row else 0
        try:
            if USE_POSTGRES:
                cur.execute("INSERT INTO watchlist (id, user_id, ticker, position) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                            (str(uuid.uuid4())[:12], user_id, ticker.upper(), max_pos + 1))
            else:
                cur.execute("INSERT OR IGNORE INTO watchlist (id, user_id, ticker, position) VALUES (?,?,?,?)",
                            (str(uuid.uuid4())[:12], user_id, ticker.upper(), max_pos + 1))
        except Exception:
            pass

def remove_from_watchlist(user_id, ticker):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("DELETE FROM watchlist WHERE user_id=? AND ticker=?"), (user_id, ticker.upper()))

def set_watchlist(user_id, tickers):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("DELETE FROM watchlist WHERE user_id=?"), (user_id,))
        for i, t in enumerate(tickers):
            cur.execute(_q("INSERT INTO watchlist (id, user_id, ticker, position) VALUES (?,?,?,?)"),
                        (str(uuid.uuid4())[:12], user_id, t.upper(), i))


# ══════════════════════════════════════════════════════════════════════════════
# PICKS PERFORMANCE
# ══════════════════════════════════════════════════════════════════════════════

def log_pick(user_id, ticker, source, signal, target, stop, price,
             timeframe="1-2 weeks", spy_price=0, qqq_price=0, dow_price=0):
    pid = str(uuid.uuid4())[:8]
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("""INSERT INTO picks_performance
            (id, user_id, ticker, date, time, entry_price, target, stop,
             signal, timeframe, source, spy_price_at_pick, qqq_price_at_pick, dow_price_at_pick)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)"""),
            (pid, user_id, ticker.upper(),
             datetime.now().strftime("%Y-%m-%d"), datetime.now().strftime("%H:%M"),
             price, target, stop, signal, timeframe, source, spy_price, qqq_price, dow_price))
    return pid

def get_picks_performance(user_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM picks_performance WHERE user_id=? ORDER BY created_at DESC"), (user_id,))
        return _rows(cur)

def update_pick(pick_id, **kwargs):
    if not kwargs: return
    kwargs["updated_at"] = datetime.now().isoformat()
    ph = "%s" if USE_POSTGRES else "?"
    cols = ", ".join(f"{k}={ph}" for k in kwargs)
    vals = list(kwargs.values()) + [pick_id]
    sql  = f"UPDATE picks_performance SET {cols} WHERE id={ph}"
    with _conn() as con:
        cur = con.cursor()
        cur.execute(sql, vals)

def close_pick(pick_id, exit_price, outcome, mae=None, mfe=None):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM picks_performance WHERE id=?"), (pick_id,))
        pick = _row(cur)
        if not pick: return

        entry      = pick.get("entry_price") or 0
        stop_price = pick.get("stop") or 0
        target     = pick.get("target") or 0
        final_pct  = ((exit_price - entry) / entry * 100) if entry else 0
        risk_pct   = ((entry - stop_price) / entry * 100) if entry and stop_price else 0
        r_multiple = (final_pct / risk_pct) if risk_pct else None
        hit_target = 1 if target and exit_price >= target else 0
        hit_stop   = 1 if stop_price and exit_price <= stop_price else 0

        try:
            from datetime import date as _date
            d0 = _date.fromisoformat(pick.get("date", str(_date.today())))
            days_held = (_date.today() - d0).days
        except Exception:
            days_held = None

        spy_base = pick.get("spy_price_at_pick") or 0
        spy_now  = pick.get("spy_current") or 0
        spy_period_pct = ((spy_now - spy_base) / spy_base * 100) if spy_base else None
        alpha = (final_pct - spy_period_pct) if spy_period_pct is not None else None

        cur.execute(_q("""UPDATE picks_performance
            SET status='closed', exit_price=?, outcome=?, updated_at=?,
                r_multiple=?, hit_target=?, hit_stop=?, days_held=?, mae=?, mfe=?
            WHERE id=?"""),
            (exit_price, outcome, datetime.now().isoformat(),
             r_multiple, hit_target, hit_stop, days_held, mae, mfe, pick_id))

        log_id = str(uuid.uuid4())[:12]
        fields = "(id,pick_id,user_id,ticker,source,signal_type,sector,entry_price,target,stop,score,timeframe,vix_at_pick,spy_pct_at_pick,market_regime,exit_price,exit_date,days_held,final_pct,outcome,hit_target,hit_stop,r_multiple,mae,mfe,spy_return_same_period,alpha,closed_at)"
        vals28 = (log_id, pick_id,
                  pick.get("user_id",""), pick.get("ticker",""),
                  pick.get("source",""), pick.get("signal",""),
                  pick.get("sector",""), entry, target, stop_price,
                  pick.get("score",0), pick.get("timeframe",""),
                  pick.get("vix_at_pick"), None, pick.get("market_regime",""),
                  exit_price, str(datetime.now().date()),
                  days_held, final_pct, outcome,
                  hit_target, hit_stop, r_multiple, mae, mfe,
                  spy_period_pct, alpha, datetime.now().isoformat())
        if USE_POSTGRES:
            ph28 = ",".join(["%s"]*28)
            cur.execute(f"INSERT INTO engine_log {fields} VALUES ({ph28}) ON CONFLICT (id) DO NOTHING", vals28)
        else:
            ph28 = ",".join(["?"]*28)
            cur.execute(f"INSERT OR IGNORE INTO engine_log {fields} VALUES ({ph28})", vals28)

def is_pick_tracked(user_id, ticker):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT id FROM picks_performance WHERE user_id=? AND ticker=? AND status='active'"),
                    (user_id, ticker.upper()))
        return _row(cur) is not None


# ══════════════════════════════════════════════════════════════════════════════
# ENGINE ANALYTICS
# ══════════════════════════════════════════════════════════════════════════════

def get_engine_log(user_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM engine_log WHERE user_id=? ORDER BY closed_at DESC"), (user_id,))
        return _rows(cur)

def get_engine_stats(user_id):
    with _conn() as con:
        cur = con.cursor()
        ph = "%s" if USE_POSTGRES else "?"

        cur.execute(f"""SELECT COUNT(*) AS total,
            SUM(CASE WHEN outcome='win'  THEN 1 ELSE 0 END) AS wins,
            SUM(CASE WHEN outcome='loss' THEN 1 ELSE 0 END) AS losses,
            AVG(final_pct) AS avg_pct, AVG(r_multiple) AS avg_r,
            AVG(days_held) AS avg_days, AVG(alpha) AS avg_alpha,
            SUM(CASE WHEN hit_target=1 THEN 1 ELSE 0 END) AS target_hits,
            SUM(CASE WHEN hit_stop=1   THEN 1 ELSE 0 END) AS stop_hits,
            MAX(final_pct) AS best_pct, MIN(final_pct) AS worst_pct
            FROM engine_log WHERE user_id={ph}""", (user_id,))
        overall = _row(cur) or {}

        cur.execute(f"""SELECT signal_type, COUNT(*) AS total,
            SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END) AS wins,
            AVG(final_pct) AS avg_pct, AVG(r_multiple) AS avg_r
            FROM engine_log WHERE user_id={ph}
            GROUP BY signal_type ORDER BY avg_pct DESC""", (user_id,))
        by_signal = _rows(cur)

        cur.execute(f"""SELECT sector, COUNT(*) AS total,
            SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END) AS wins,
            AVG(final_pct) AS avg_pct, AVG(r_multiple) AS avg_r
            FROM engine_log WHERE user_id={ph} AND sector IS NOT NULL
            GROUP BY sector ORDER BY avg_pct DESC""", (user_id,))
        by_sector = _rows(cur)

        cur.execute(f"""SELECT source, COUNT(*) AS total,
            SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END) AS wins,
            AVG(final_pct) AS avg_pct, AVG(r_multiple) AS avg_r, AVG(days_held) AS avg_days
            FROM engine_log WHERE user_id={ph} GROUP BY source""", (user_id,))
        by_source = _rows(cur)

        cur.execute(f"""SELECT market_regime, COUNT(*) AS total,
            SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END) AS wins, AVG(final_pct) AS avg_pct
            FROM engine_log WHERE user_id={ph} AND market_regime IS NOT NULL
            GROUP BY market_regime ORDER BY avg_pct DESC""", (user_id,))
        by_regime = _rows(cur)

        cur.execute(f"""SELECT timeframe, COUNT(*) AS total,
            SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END) AS wins,
            AVG(final_pct) AS avg_pct, AVG(days_held) AS avg_days
            FROM engine_log WHERE user_id={ph} AND timeframe IS NOT NULL
            GROUP BY timeframe ORDER BY avg_pct DESC""", (user_id,))
        by_timeframe = _rows(cur)

        cur.execute(f"""SELECT
            CASE WHEN score>=90 THEN '90-100' WHEN score>=80 THEN '80-89'
                 WHEN score>=70 THEN '70-79' ELSE '<70' END AS score_band,
            COUNT(*) AS total,
            SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END) AS wins,
            AVG(final_pct) AS avg_pct
            FROM engine_log WHERE user_id={ph} AND score IS NOT NULL
            GROUP BY score_band ORDER BY score_band DESC""", (user_id,))
        by_score_band = _rows(cur)

        cur.execute(f"""SELECT
            AVG(CASE WHEN outcome='win'  THEN final_pct ELSE 0 END) AS avg_win,
            AVG(CASE WHEN outcome='loss' THEN ABS(final_pct) ELSE 0 END) AS avg_loss,
            1.0*SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END)/NULLIF(COUNT(*),0) AS wr
            FROM engine_log WHERE user_id={ph}""", (user_id,))
        exp = _row(cur) or {}

        wr = exp.get("wr") or 0
        avg_win  = exp.get("avg_win")  or 0
        avg_loss = exp.get("avg_loss") or 1
        expectancy = (wr * avg_win) - ((1 - wr) * avg_loss)

        return {
            "overall": overall, "by_signal": by_signal, "by_sector": by_sector,
            "by_source": by_source, "by_regime": by_regime, "by_timeframe": by_timeframe,
            "by_score_band": by_score_band,
            "expectancy": round(expectancy, 3),
            "win_rate": round(wr * 100, 1) if wr else 0,
        }

def log_pick_context(pick_id, vix, market_regime, score=None, sector=None, spy_day_pct=None):
    updates = {"vix_at_pick": vix, "market_regime": market_regime}
    if score is not None:  updates["score"] = score
    if sector is not None: updates["sector"] = sector
    ph = "%s" if USE_POSTGRES else "?"
    cols = ", ".join(f"{k}={ph}" for k in updates)
    sql  = f"UPDATE picks_performance SET {cols} WHERE id={ph}"
    with _conn() as con:
        cur = con.cursor()
        cur.execute(sql, list(updates.values()) + [pick_id])


# ══════════════════════════════════════════════════════════════════════════════
# SIGNAL HISTORY
# ══════════════════════════════════════════════════════════════════════════════

def add_signal(user_id, signal_data):
    sid = str(uuid.uuid4())[:12]
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("""INSERT INTO signal_history
            (id, user_id, ticker, signal_type, entry, target_1, target_2,
             stop_loss, confidence, tracked_date, status)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)"""),
            (sid, user_id, signal_data.get("ticker",""), signal_data.get("signal_type",""),
             signal_data.get("entry",0), signal_data.get("target_1",0),
             signal_data.get("target_2",0), signal_data.get("stop_loss",0),
             signal_data.get("confidence",0), datetime.now().strftime("%Y-%m-%d"), "active"))
    return sid

def get_signal_history(user_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM signal_history WHERE user_id=? ORDER BY created_at DESC"), (user_id,))
        return _rows(cur)

def update_signal(signal_id, status, result=None, exit_price=None):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("UPDATE signal_history SET status=?, result=?, exit_price=? WHERE id=?"),
                    (status, result, exit_price, signal_id))


# ══════════════════════════════════════════════════════════════════════════════
# TRADE JOURNAL
# ══════════════════════════════════════════════════════════════════════════════

def add_journal_entry(user_id, ticker, action, price, shares, thesis, emotion="", tags=""):
    jid = str(uuid.uuid4())[:12]
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("INSERT INTO trade_journal (id,user_id,ticker,action,price,shares,thesis,emotion,tags) VALUES (?,?,?,?,?,?,?,?,?)"),
                    (jid, user_id, ticker.upper(), action, price, shares, thesis, emotion, tags))
    return jid

def get_journal(user_id, limit=50):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM trade_journal WHERE user_id=? ORDER BY entry_date DESC LIMIT ?"), (user_id, limit))
        return _rows(cur)

def update_journal_outcome(journal_id, outcome):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("UPDATE trade_journal SET outcome=? WHERE id=?"), (outcome, journal_id))


# ══════════════════════════════════════════════════════════════════════════════
# ALERTS
# ══════════════════════════════════════════════════════════════════════════════

def add_alert(user_id, ticker, alert_type, threshold, label=""):
    aid = str(uuid.uuid4())[:12]
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("INSERT INTO alerts (id,user_id,ticker,alert_type,threshold,label) VALUES (?,?,?,?,?,?)"),
                    (aid, user_id, ticker.upper(), alert_type, threshold, label))
    return aid

def get_alerts(user_id, status=None):
    with _conn() as con:
        cur = con.cursor()
        if status:
            cur.execute(_q("SELECT * FROM alerts WHERE user_id=? AND status=? ORDER BY created_at DESC"), (user_id, status))
        else:
            cur.execute(_q("SELECT * FROM alerts WHERE user_id=? ORDER BY created_at DESC"), (user_id,))
        return _rows(cur)

def trigger_alert(alert_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("UPDATE alerts SET status='triggered', triggered_at=? WHERE id=?"), (datetime.now().isoformat(), alert_id))

def dismiss_alert(alert_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("UPDATE alerts SET status='dismissed' WHERE id=?"), (alert_id,))

def delete_alert(alert_id):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("DELETE FROM alerts WHERE id=?"), (alert_id,))


# ══════════════════════════════════════════════════════════════════════════════
# BACKTESTS
# ══════════════════════════════════════════════════════════════════════════════

def save_backtest(user_id, ticker, strategy, period, params, results):
    bid = str(uuid.uuid4())[:12]
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("INSERT INTO backtests (id,user_id,ticker,strategy,period,params,results) VALUES (?,?,?,?,?,?,?)"),
                    (bid, user_id, ticker.upper(), strategy, period, json.dumps(params), json.dumps(results)))
    return bid

def get_backtests(user_id, limit=20):
    with _conn() as con:
        cur = con.cursor()
        cur.execute(_q("SELECT * FROM backtests WHERE user_id=? ORDER BY created_at DESC LIMIT ?"), (user_id, limit))
        rows = _rows(cur)
        for d in rows:
            d["params"]  = json.loads(d.get("params")  or "{}")
            d["results"] = json.loads(d.get("results") or "{}")
        return rows


# ══════════════════════════════════════════════════════════════════════════════
# SESSION MIGRATION HELPER
# ══════════════════════════════════════════════════════════════════════════════

def migrate_session_to_db(user_id, session_state):
    summary = {"portfolio": 0, "watchlist": 0, "picks": 0, "signals": 0}
    existing_tickers = {p["ticker"] for p in get_portfolio(user_id)}
    for pos in getattr(session_state, "portfolio", []):
        if pos["ticker"] not in existing_tickers:
            add_position(user_id, pos["ticker"], pos["shares"], pos["avg_cost"],
                         pos.get("date_added",""), pos.get("notes",""))
            summary["portfolio"] += 1
    existing_wl = set(get_watchlist(user_id))
    for t in getattr(session_state, "watchlist", []):
        if t not in existing_wl:
            add_to_watchlist(user_id, t)
            summary["watchlist"] += 1
    existing_pick_ids = {p["id"] for p in get_picks_performance(user_id)}
    for pick in getattr(session_state, "picks_performance", []):
        if pick.get("id") not in existing_pick_ids:
            pid = log_pick(user_id, pick["ticker"], pick.get("source","unknown"),
                           pick.get("signal",""), pick.get("target",0), pick.get("stop",0),
                           pick["entry_price"], pick.get("timeframe",""),
                           pick.get("spy_price_at_pick",0), pick.get("qqq_price_at_pick",0))
            if pick.get("status") == "closed":
                close_pick(pid, pick.get("exit_price",0), pick.get("outcome","open"))
            summary["picks"] += 1
    existing_sig_tickers = {s["ticker"] for s in get_signal_history(user_id)}
    for sig in getattr(session_state, "signal_history", []):
        if sig.get("ticker") not in existing_sig_tickers:
            add_signal(user_id, sig)
            summary["signals"] += 1
    return summary


# ── Init on import ─────────────────────────────────────────────────────────────
init_db()
