import sqlite3
from datetime import datetime
import pandas as pd

DB_PATH = "solar_pilot.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # 1. Static Hardware Profiles
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            name TEXT,
            lat REAL,
            lon REAL,
            panel_watts REAL,
            battery_kwh REAL,
            system_efficiency REAL DEFAULT 0.78
        )
    ''')
    
    # 2. Appliance Inventory per User
    c.execute('''
        CREATE TABLE IF NOT EXISTS appliances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            name TEXT,
            watts REAL,
            default_hours REAL
        )
    ''')
    
    # 3. Daily Usage & Inverter Verification Logs
    c.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            user_id TEXT,
            log_type TEXT,
            item_name TEXT,
            estimated_wh REAL,
            battery_voltage REAL,
            battery_percent REAL,
            photo_path TEXT,
            notes TEXT
        )
    ''')
    conn.commit()
    conn.close()

def seed_default_users():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        sample_users = [
            ("friend_1", "Friend 1 (Home A)", 12.0022, 8.5920, 1200.0, 2.4, 0.78),
            ("friend_2", "Friend 2 (Home B)", 12.0022, 8.5920, 2000.0, 4.8, 0.80),
            ("friend_3", "Friend 3 (Home C)", 12.0022, 8.5920, 800.0,  1.2, 0.75),
        ]
        c.executemany("INSERT INTO users VALUES (?, ?, ?, ?, ?, ?, ?)", sample_users)
        
        sample_appliances = [
            ("friend_1", "Standing Fan (x2)", 110, 6.0),
            ("friend_1", "Chest Freezer", 180, 4.0),
            ("friend_1", "Water Pump (0.5HP)", 370, 0.5),
            ("friend_1", "Pressing Iron", 1000, 0.5),
            ("friend_2", "Fridge / Freezer", 200, 6.0),
            ("friend_2", "TV & Decoder", 120, 4.0),
            ("friend_2", "Water Pump (1HP)", 750, 0.5),
            ("friend_3", "Ceiling Fan + Lights", 90, 8.0),
            ("friend_3", "Laptop & Router", 65, 5.0),
        ]
        c.executemany("INSERT INTO appliances (user_id, name, watts, default_hours) VALUES (?, ?, ?, ?)", sample_appliances)
        conn.commit()
    conn.close()

def get_users():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM users", conn)
    conn.close()
    return df

def get_appliances(user_id):
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM appliances WHERE user_id = ?", conn, params=(user_id,))
    conn.close()
    return df

def add_log(user_id, log_type, item_name, estimated_wh=0.0, voltage=None, percent=None, photo_path="", notes=""):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        INSERT INTO logs (timestamp, user_id, log_type, item_name, estimated_wh, battery_voltage, battery_percent, photo_path, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (datetime.now().isoformat(timespec='seconds'), user_id, log_type, item_name, estimated_wh, voltage, percent, photo_path, notes))
    conn.commit()
    conn.close()

def get_logs(user_id=None):
    conn = sqlite3.connect(DB_PATH)
    if user_id:
        df = pd.read_sql_query("SELECT * FROM logs WHERE user_id = ? ORDER BY timestamp DESC", conn, params=(user_id,))
    else:
        df = pd.read_sql_query("SELECT * FROM logs ORDER BY timestamp DESC", conn)
    conn.close()
    return df
