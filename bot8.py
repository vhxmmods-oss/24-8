from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import hashlib
import logging
import os
import secrets
import sqlite3
import string
import threading
import time

import requests
import telebot
from telebot import apihelper
from telebot.apihelper import ApiTelegramException
from telebot.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

# ==========================================
# ⚙️ CONFIGURATION (ALL 3 APIs + NEW TOKEN + EXACT PERIOD CONTINUITY)
# ==========================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "9297487729:AAFOFm-g7qIU14ccWBY7GgwdwlT0f_f0hac").strip()
ADMIN_ID = int(os.environ.get("ADMIN_ID", "7313956938"))
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "VHXM_OWNER_786")
TELEGRAM_CHANNEL_LINK = os.environ.get("TELEGRAM_CHANNEL_LINK", "https://t.me/+FIccYpyutxliMGU1").strip()
TELEGRAM_CHANNEL_ID = int(os.environ.get("TELEGRAM_CHANNEL_ID", "-1002529421903"))
BUY_KEY_USERNAME = os.environ.get("BUY_KEY_USERNAME", "@PromoterVijayOfficial").strip()

PROXY_URL = os.environ.get("PROXY_URL", "").strip()
SIGNAL_PHOTO_PATH = os.environ.get("SIGNAL_PHOTO_PATH", "153104.jpg").strip()
WIN_STICKER_ID = os.environ.get(
    "WIN_STICKER_ID",
    "CAACAgUAAxkBAAElcPZrGohAE3mvqZMMtAXZ_ugqXsJArwACJB0AAv6uSFQUxpCTg0Kz-T0E",
).strip()

API_30S = "https://draw.ar-lottery01.com/WinGo/WinGo_30S/GetHistoryIssuePage.json"
API_1M = "https://draw.ar-lottery01.com/WinGo/WinGo_1M/GetHistoryIssuePage.json"
API_K3_1M = "https://draw.ar-lottery01.com/K3/K3_1M/GetHistoryIssuePage.json"

API_URLS = {
    "30S": API_30S,
    "1M": API_1M,
    "K3_1M": API_K3_1M,
}

MODES = ["30S", "1M", "K3_1M"]
MAX_ADMIN_FAILED_ATTEMPTS = 5
ADMIN_LOCKOUT_SECONDS = 300
ADMIN_SESSION_TTL_SECONDS = 14400
IST = timezone(timedelta(hours=5, minutes=30))

# ==========================================
# 🌐 INSTANT RENDER / CLOUD PORT BINDING
# ==========================================
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"OK - PREDICTOR BOT RUNNING")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, format, *args):
        return

def start_keepalive_server():
    port = int(os.environ.get("PORT", "10000"))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    print(f"🌐 PORT SERVER LISTENING ON 0.0.0.0:{port}", flush=True)
    server.serve_forever()

threading.Thread(target=start_keepalive_server, daemon=True).start()

# ==========================================
# 🧠 1024-PATTERN DETERMINISTIC PREDICTION ENGINE
# ==========================================
CALCULATION_RULES = {
    "WINGO 30 SECOND CALCULATION": {
        "mode_code": "30S",
        "title": "WINGO 30S",
        "history_limit": 60,
        "max_level": 3,
        "dragon_min": 4,
        "streak_flip": 3,
        "big_threshold": 5,
        "w_pivot": 4.5,
        "w_margin": 0.22,
    },
    "WINGO 1 MINUTE CALCULATION": {
        "mode_code": "1M",
        "title": "WINGO 1M",
        "history_limit": 60,
        "max_level": 3,
        "dragon_min": 4,
        "streak_flip": 3,
        "big_threshold": 5,
        "w_pivot": 4.5,
        "w_margin": 0.22,
    },
    "K3 WINGO CALCULATION": {
        "mode_code": "K3_1M",
        "title": "K3 WINGO",
        "history_limit": 60,
        "max_level": 2,
        "dragon_min": 4,
        "streak_flip": 3,
        "big_threshold": 11,
        "w_pivot": 10.5,
        "w_margin": 0.35,
    },
}

CODE_TO_RULE_KEY = {
    cfg["mode_code"]: rule_name for rule_name, cfg in CALCULATION_RULES.items()
}

def build_1024_pattern_matrix():
    table = {}
    for code in range(1024):
        bits = [(code >> i) & 1 for i in range(10)]
        last_1 = bits[0]
        last_3_sum = sum(bits[:3])
        last_5_sum = sum(bits[:5])
        total_10_sum = sum(bits)

        streak = 1
        for b in bits[1:]:
            if b == last_1:
                streak += 1
            else:
                break

        alt_hits = sum(1 for i in range(5) if bits[i] != bits[i + 1])

        if streak >= 4:
            pred_bit = last_1
        elif streak == 3:
            pred_bit = 1 - last_1
        elif alt_hits >= 4:
            pred_bit = 1 - last_1
        elif bits[0] == bits[1] and bits[2] == bits[3] and bits[0] != bits[2]:
            pred_bit = 1 - last_1
        elif bits[0] == bits[1] and bits[1] != bits[2] and bits[2] == bits[3] and bits[3] == bits[4]:
            pred_bit = 1 - last_1
        elif total_10_sum >= 7:
            pred_bit = 0
        elif total_10_sum <= 3:
            pred_bit = 1
        elif last_5_sum >= 4:
            pred_bit = 0
        elif last_5_sum <= 1:
            pred_bit = 1
        elif last_3_sum == 2 and bits[0] == 0:
            pred_bit = 1
        elif last_3_sum == 1 and bits[0] == 1:
            pred_bit = 0
        else:
            weighted = (bits[0] * 4 + bits[1] * 3 + bits[2] * 2 + bits[3] + bits[5] + bits[7])
            pred_bit = 1 if (weighted % 2 == 1) else 0

        table[code] = "BIG" if pred_bit == 1 else "SMALL"
    return table

PATTERN_MATRIX_1024 = build_1024_pattern_matrix()

apihelper.CONNECT_TIMEOUT = 10
apihelper.READ_TIMEOUT = 25
telebot.logger.setLevel(logging.CRITICAL)

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML", threaded=True, num_threads=12)

api_session = requests.Session()
api_session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://www.ar-lottery01.com",
    "Referer": "https://www.ar-lottery01.com/",
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
})
if PROXY_URL:
    api_session.proxies.update({"http": PROXY_URL, "https": PROXY_URL})

photo_cache_lock = threading.Lock()
cached_photo_file_id = None
resolved_photo_path = None

security_lock = threading.Lock()
admin_logged_in_until = {}
admin_failed_attempts = {}
admin_locked_until = {}
user_states = {}

channel_active_mode = "30S"
channel_disabled_until = 0.0
channel_not_found_notified = False
channel_state_lock = threading.Lock()

# ==========================================
# 🗄️ SQLITE DATABASE SETUP (WAL MODE)
# ==========================================
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vhxm_complete_database.sqlite")
db_lock = threading.Lock()

def create_db_connection():
    c = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=20.0)
    c.execute("PRAGMA journal_mode=WAL;")
    c.execute("PRAGMA synchronous=NORMAL;")
    c.execute("PRAGMA temp_store=MEMORY;")
    return c

conn = create_db_connection()
cursor = conn.cursor()

def init_db():
    with db_lock:
        cursor.execute("""CREATE TABLE IF NOT EXISTS users (
                            user_id INTEGER PRIMARY KEY,
                            username TEXT,
                            expiry_date TEXT,
                            is_logged_in INTEGER DEFAULT 0,
                            active_mode TEXT DEFAULT 'NONE',
                            wins INTEGER DEFAULT 0,
                            losses INTEGER DEFAULT 0
                          )""")
        cursor.execute("PRAGMA table_info(users)")
        columns = [col[1] for col in cursor.fetchall()]
        if "is_logged_in" not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN is_logged_in INTEGER DEFAULT 0")

        cursor.execute("""CREATE TABLE IF NOT EXISTS license_keys (
                            key_code TEXT PRIMARY KEY,
                            days INTEGER,
                            is_used INTEGER DEFAULT 0,
                            used_by INTEGER
                          )""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS history (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            mode TEXT NOT NULL,
                            period TEXT NOT NULL,
                            number INTEGER NOT NULL,
                            size TEXT NOT NULL,
                            dice_info TEXT DEFAULT '',
                            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                            UNIQUE(mode, period)
                          )""")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_history_mode_id ON history(mode, id DESC)")
        cursor.execute("""CREATE TABLE IF NOT EXISTS signals_log (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            mode TEXT NOT NULL,
                            target_period TEXT NOT NULL,
                            prediction TEXT NOT NULL,
                            level_tag TEXT NOT NULL,
                            pattern_code INTEGER DEFAULT 0,
                            status TEXT DEFAULT 'PENDING',
                            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                            UNIQUE(mode, target_period)
                          )""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS mode_period_anchor (
                            mode TEXT PRIMARY KEY,
                            anchor_period TEXT NOT NULL,
                            anchor_ts REAL NOT NULL
                          )""")
        conn.commit()

init_db()

# ==========================================
# 🖼️ PHOTO HELPERS
# ==========================================
def find_local_photo(preferred_path=SIGNAL_PHOTO_PATH):
    global resolved_photo_path
    candidates = []
    if preferred_path:
        candidates.append(preferred_path)
        base_name = os.path.basename(preferred_path)
        candidates.extend([
            base_name,
            os.path.join(os.getcwd(), base_name),
            os.path.join("/sdcard/Download", base_name),
            os.path.join("/storage/emulated/0/Download", base_name),
            os.path.join("/sdcard/Pictures", base_name),
        ])
    for path in candidates:
        if path and os.path.isfile(path) and os.path.getsize(path) > 0:
            resolved_photo_path = path
            return path
    return None

def set_cached_photo_id(file_id):
    global cached_photo_file_id
    with photo_cache_lock:
        cached_photo_file_id = file_id

def get_cached_photo_id():
    with photo_cache_lock:
        return cached_photo_file_id

# ==========================================
# 🛡️ SAFE SEND HELPERS (WITH DEDUP & RETRY)
# ==========================================
last_sent_signature = {}
send_dedup_lock = threading.Lock()

def should_skip_duplicate_send(chat_id, mode, target_period):
    key = (str(chat_id), str(mode), str(target_period))
    now = time.time()
    with send_dedup_lock:
        prev = last_sent_signature.get(key)
        if prev and (now - prev) < 6.0:
            return True
        last_sent_signature[key] = now
        if len(last_sent_signature) > 5000:
            cutoff = now - 60.0
            for k in [k for k, ts in last_sent_signature.items() if ts < cutoff]:
                last_sent_signature.pop(k, None)
    return False

def get_channel_mode():
    with channel_state_lock:
        return channel_active_mode

def set_channel_mode(new_mode):
    global channel_active_mode
    with channel_state_lock:
        channel_active_mode = new_mode

def is_channel_ready(force_check=False):
    with channel_state_lock:
        if not TELEGRAM_CHANNEL_ID or channel_active_mode == "OFF":
            return False
        if force_check:
            return True
        return time.time() >= channel_disabled_until

def handle_channel_not_found():
    global channel_disabled_until, channel_not_found_notified
    with channel_state_lock:
        channel_disabled_until = time.time() + 120
        should_notify_admin = not channel_not_found_notified
        channel_not_found_notified = True

    print(f"ℹ️ CHANNEL {TELEGRAM_CHANNEL_ID} NOT ACCESSIBLE YET (BOT KO ADMIN BANAYEIN).", flush=True)
    if should_notify_admin:
        try:
            bot.send_message(
                ADMIN_ID,
                f"<b>✦ CHANNEL NOTICE ✦</b>\n"
                f"<b>◈ CHANNEL ID: <code>{TELEGRAM_CHANNEL_ID}</code></b>\n"
                f"<b>◈ CHANNEL MEIN BOT KO ADMIN (POST MESSAGES) BANAYEIN.</b>"
            )
        except Exception:
            pass

def mark_channel_healthy():
    global channel_not_found_notified
    with channel_state_lock:
        channel_not_found_notified = False

def safe_send_message(chat_id, text, reply_markup=None, retries=3, is_channel=False, force_channel=False):
    if is_channel and not is_channel_ready(force_check=force_channel):
        return None
    for attempt in range(1, retries + 1):
        try:
            msg = bot.send_message(chat_id, text, reply_markup=reply_markup)
            if is_channel:
                mark_channel_healthy()
            return msg
        except ApiTelegramException as e:
            if is_channel and e.error_code == 400 and "chat not found" in str(e).lower():
                handle_channel_not_found()
                return None
            if attempt == retries:
                return None
            time.sleep(0.5 * attempt)
        except Exception:
            if attempt == retries:
                return None
            time.sleep(0.5 * attempt)

def safe_send_sticker(chat_id, sticker_id, retries=2, is_channel=False, force_channel=False):
    if not sticker_id:
        return None
    if is_channel and not is_channel_ready(force_check=force_channel):
        return None
    for attempt in range(1, retries + 1):
        try:
            st = bot.send_sticker(chat_id, sticker_id)
            if is_channel:
                mark_channel_healthy()
            return st
        except ApiTelegramException as e:
            if is_channel and e.error_code == 400 and "chat not found" in str(e).lower():
                handle_channel_not_found()
                return None
            if attempt == retries:
                return None
            time.sleep(0.5 * attempt)
        except Exception:
            if attempt == retries:
                return None
            time.sleep(0.5 * attempt)

def safe_send_photo_caption(chat_id, caption, reply_markup=None, retries=3, is_channel=False, force_channel=False):
    if is_channel and not is_channel_ready(force_check=force_channel):
        return None
    cached_id = get_cached_photo_id()
    file_path = find_local_photo(SIGNAL_PHOTO_PATH) if not cached_id else None

    if not cached_id and not file_path:
        return safe_send_message(chat_id, caption, reply_markup=reply_markup, retries=retries, is_channel=is_channel, force_channel=force_channel)

    for attempt in range(1, retries + 1):
        try:
            if cached_id:
                msg = bot.send_photo(chat_id, cached_id, caption=caption, reply_markup=reply_markup)
            else:
                with open(file_path, "rb") as img_file:
                    msg = bot.send_photo(chat_id, img_file, caption=caption, reply_markup=reply_markup)
                if getattr(msg, "photo", None):
                    set_cached_photo_id(msg.photo[-1].file_id)
            if is_channel:
                mark_channel_healthy()
            return msg
        except ApiTelegramException as e:
            err_text = str(e).lower()
            if is_channel and e.error_code == 400 and "chat not found" in err_text:
                handle_channel_not_found()
                return None
            if cached_id and e.error_code == 400:
                set_cached_photo_id(None)
                file_path = find_local_photo(SIGNAL_PHOTO_PATH)
            if attempt == retries:
                return safe_send_message(chat_id, caption, reply_markup=reply_markup, retries=1, is_channel=is_channel, force_channel=force_channel)
            time.sleep(0.5 * attempt)
        except Exception:
            if attempt == retries:
                return safe_send_message(chat_id, caption, reply_markup=reply_markup, retries=1, is_channel=is_channel, force_channel=force_channel)
            time.sleep(0.5 * attempt)

# ==========================================
# ⚡ 1024-PATTERN + REAL HISTORY ENGINE
# ==========================================
def streak_length(sizes):
    if not sizes:
        return 0
    first = sizes[0]
    count = 0
    for s in sizes:
        if s == first:
            count += 1
        else:
            break
    return count

def compute_under_level(mode, sizes, max_level):
    capped_max = 3 if max_level >= 3 else 2
    with db_lock:
        cursor.execute(
            "SELECT status FROM signals_log WHERE mode=? AND status IN ('WIN','LOSS') ORDER BY id DESC LIMIT 3",
            (mode,)
        )
        recent_outcomes = [r[0] for r in cursor.fetchall()]

    consec_losses = 0
    for st in recent_outcomes:
        if st == "LOSS":
            consec_losses += 1
        else:
            break

    if consec_losses > 0:
        return min(capped_max, consec_losses + 1), capped_max

    if not sizes:
        return 1, capped_max
    if streak_length(sizes) >= 3:
        return min(capped_max, 2), capped_max
    return 1, capped_max

def run_unified_calculation(mode, live_period="", live_number=0, live_dice=""):
    rule_key = CODE_TO_RULE_KEY.get(mode, "WINGO 30 SECOND CALCULATION")
    cfg = CALCULATION_RULES[rule_key]

    limit = int(cfg.get("history_limit", 60))
    max_lvl = int(cfg.get("max_level", 3))
    dragon_min = int(cfg.get("dragon_min", 4))
    streak_flip = int(cfg.get("streak_flip", 3))
    w_pivot = float(cfg.get("w_pivot", 4.5))
    w_margin = float(cfg.get("w_margin", 0.22))

    with db_lock:
        cursor.execute(
            "SELECT number, size, dice_info FROM history WHERE mode=? ORDER BY id DESC LIMIT ?",
            (mode, limit)
        )
        rows = cursor.fetchall()

    lvl, cap = compute_under_level(mode, [str(r[1]) for r in rows] if rows else [], max_lvl)

    if len(rows) < 10:
        seed_str = f"VHXM_REAL_{mode}_{live_period}_{live_number}_{len(rows)}"
        digest = hashlib.sha256(seed_str.encode("utf-8")).digest()
        pattern_code = ((digest[0] << 8) | digest[1]) & 1023
        pred = PATTERN_MATRIX_1024[pattern_code]
        return pred, f"L{lvl}/{cap}", pattern_code

    vals = [int(r[0]) for r in rows]
    sizes = [str(r[1]) for r in rows]
    s_len = streak_length(sizes)

    latest_dice = str(rows[0][2] or live_dice or "")
    dice_parts = [int(p.strip()) for p in latest_dice.split(",") if p.strip().isdigit()]
    if mode == "K3_1M" and len(dice_parts) == 3 and len(set(dice_parts)) == 1:
        pred = "SMALL" if sizes[0] == "BIG" else "BIG"
        return pred, f"L{min(cap, max(2, lvl))}/{cap}", 999

    pattern_code = 0
    for idx in range(10):
        if sizes[idx] == "BIG":
            pattern_code |= (1 << idx)
    matrix_pred = PATTERN_MATRIX_1024[pattern_code]

    if s_len >= dragon_min:
        return sizes[0], f"L{lvl}/{cap}", pattern_code

    if s_len == streak_flip:
        flip_pred = "SMALL" if sizes[0] == "BIG" else "BIG"
        return flip_pred, f"L{min(cap, 2)}/{cap}", pattern_code

    weights = list(range(min(len(vals), 12), 0, -1))
    w_avg = sum(v * w for v, w in zip(vals[:len(weights)], weights)) / sum(weights)

    if abs(w_avg - w_pivot) >= (w_margin * 2.2):
        wma_pred = "BIG" if w_avg < w_pivot else "SMALL"
        if wma_pred == matrix_pred:
            return matrix_pred, f"L{lvl}/{cap}", pattern_code

    return matrix_pred, f"L{lvl}/{cap}", pattern_code

# ==========================================
# 🔑 KEY & SESSION FUNCTIONS
# ==========================================
def 