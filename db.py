import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

@st.cache_resource
def get_client():
    creds_dict = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
    return gspread.authorize(creds)

def get_sheet(tab_name):
    client = get_client()
    return client.open("Solar_Pilot_Data").worksheet(tab_name)

def init_db():
    # Pre-seed users if the 'users' tab only has the header row
    ws = get_sheet("users")
    if len(ws.get_all_values()) <= 1:
        ws.append_rows([
            ["friend_1", "Friend 1 (Home A)", 12.0022, 8.5920, 1200.0, 2.4, 0.78],
            ["friend_2", "Friend 2 (Home B)", 12.0022, 8.5920, 2000.0, 4.8, 0.80],
            ["friend_3", "Friend 3 (Home C)", 12.0022, 8.5920, 800.0,  1.2, 0.75],
        ])
    app_ws = get_sheet("appliances")
    if len(app_ws.get_all_values()) <= 1:
        app_ws.append_rows([
            [1, "friend_1", "Standing Fan (x2)", 110, 6.0],
            [2, "friend_1", "Chest Freezer", 180, 4.0],
            [3, "friend_1", "Water Pump (0.5HP)", 370, 0.5],
            [4, "friend_1", "Pressing Iron", 1000, 0.5],
            [5, "friend_2", "Fridge / Freezer", 200, 6.0],
            [6, "friend_2", "TV & Decoder", 120, 4.0],
            [7, "friend_2", "Water Pump (1HP)", 750, 0.5],
            [8, "friend_3", "Ceiling Fan + Lights", 90, 8.0],
            [9, "friend_3", "Laptop & Router", 65, 5.0],
        ])

def seed_default_users():
    pass  # Handled inside init_db()

def get_users():
    ws = get_sheet("users")
    return pd.DataFrame(ws.get_all_records())

def get_appliances(user_id):
    ws = get_sheet("appliances")
    df = pd.DataFrame(ws.get_all_records())
    if df.empty:
        return df
    return df[df["user_id"] == user_id]

def add_log(user_id, log_type, item_name, estimated_wh=0.0, voltage=None, percent=None, photo_path="", notes=""):
    ws = get_sheet("logs")
    ws.append_row([
        datetime.now().isoformat(timespec='seconds'),
        user_id,
        log_type,
        item_name,
        float(estimated_wh or 0.0),
        float(voltage) if voltage is not None else "",
        float(percent) if percent is not None else "",
        notes
    ])

def get_logs(user_id=None):
    ws = get_sheet("logs")
    df = pd.DataFrame(ws.get_all_records())
    if df.empty:
        return pd.DataFrame(columns=["timestamp", "user_id", "log_type", "item_name", "estimated_wh", "battery_voltage", "battery_percent", "notes"])
    if user_id:
        df = df[df["user_id"] == user_id]
    return df.iloc[::-1]