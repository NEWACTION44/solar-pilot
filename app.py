import os
import requests
import pandas as pd
import streamlit as st
from datetime import date
import db

st.set_page_config(page_title="Solar Usage & Verification Lab", layout="centered")

# Initialize database & photo upload folder
os.makedirs("inverter_photos", exist_ok=True)
db.init_db()
db.seed_default_users()

@st.cache_data(ttl=3600)
def fetch_solar_forecast(lat, lon):
    url = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={lat}&longitude={lon}"
        f"&hourly=shortwave_radiation,cloud_cover,temperature_2m"
        f"&forecast_days=1&timezone=auto"
    )
    res = requests.get(url, timeout=10)
    res.raise_for_status()
    data = res.json()["hourly"]
    df = pd.DataFrame({
        "time": pd.to_datetime(data["time"]),
        "ghi_wm2": data["shortwave_radiation"],
        "cloud_pct": data["cloud_cover"],
        "temp_c": data["temperature_2m"]
    })
    df["hour"] = df["time"].dt.strftime("%H:%M")
    return df

# --- SIDEBAR: MODE SWITCHER ---
mode = st.sidebar.radio("Workspace Mode", ["Friend Dashboard", "Admin & Data Export"])
users_df = db.get_users()

if mode == "Friend Dashboard":
    selected_name = st.selectbox("Select Your Profile", users_df["name"])
    user = users_df[users_df["name"] == selected_name].iloc[0]
    
    st.title(f"☀️ {user['name']}")
    st.caption(f"Configured Setup: {int(user['panel_watts'])}W Panels | {user['battery_kwh']} kWh Battery")

    # 1. Solar Forecast & Energy Budget
    try:
        forecast = fetch_solar_forecast(user["lat"], user["lon"])
        # Expected Wh per hour = (GHI / 1000) * Panel_Watts * System_Efficiency
        forecast["expected_wh"] = (forecast["ghi_wm2"] / 1000.0) * user["panel_watts"] * user["system_efficiency"]
        
        total_expected_wh = forecast["expected_wh"].sum()
        peak_hours = forecast[forecast["ghi_wm2"] >= 450]["hour"].tolist()
        window_str = f"{peak_hours[0]} – {peak_hours[-1]}" if peak_hours else "Low sun today"

        # Calculate already logged Wh today
        logs_df = db.get_logs(user["user_id"])
        today_str = date.today().isoformat()
        today_logs = logs_df[logs_df["timestamp"].str.startswith(today_str)]
        used_wh = today_logs["estimated_wh"].sum()
        remaining_wh = max(0, total_expected_wh - used_wh)

        col1, col2, col3 = st.columns(3)
        col1.metric("Predicted Harvest", f"{total_expected_wh/1000:.2f} kWh")
        col2.metric("Peak Sun Window", window_str)
        col3.metric("Safe Energy Left", f"{remaining_wh/1000:.2f} kWh")

        with st.expander("View Hourly Solar Curve"):
            st.bar_chart(forecast.set_index("hour")["expected_wh"])

    except Exception as e:
        st.error(f"Could not fetch live weather data: {e}")
        remaining_wh = 0

    st.divider()

    # 2. One-Tap Appliance Logger (Zero-Friction Usage Verification)
    st.subheader("1. Tap What You Used Today")
    st.caption("One tap logs the standard run time and updates your safe energy budget.")
    appliances = db.get_appliances(user["user_id"])

    cols = st.columns(2)
    for idx, app in appliances.iterrows():
        est_wh = app["watts"] * app["default_hours"]
        safe_hours = remaining_wh / app["watts"] if app["watts"] > 0 else 0
        btn_label = f"⚡ {app['name']} ({app['default_hours']}h | {int(est_wh)}Wh)"
        
        with cols[idx % 2]:
            if st.button(btn_label, key=f"app_{app['id']}", use_container_width=True):
                db.add_log(user["user_id"], "appliance_tap", app["name"], estimated_wh=est_wh)
                st.success(f"Logged {app['name']} (-{int(est_wh)} Wh)")
                st.rerun()
            st.caption(f"Safe budget left for this item: ~{safe_hours:.1f} hrs")

    st.divider()

    # 3. Ground-Truth Inverter Verification Check
    st.subheader("2. Quick Inverter Screen Check")
    st.caption("Submit morning or night readings to verify battery accuracy.")
    with st.form("inverter_check_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        voltage = c1.number_input("Battery Voltage (V)", min_value=10.0, max_value=60.0, value=25.4, step=0.1)
        percent = c2.number_input("Battery Level (%)", min_value=0, max_value=100, value=80, step=5)
        photo = st.file_uploader("Upload Inverter LCD Photo (Optional)", type=["jpg", "jpeg", "png"])
        note = st.text_input("Quick Note (e.g., 'Grid came back for 2 hrs' or 'Pumped water')")
        
        if st.form_submit_button("Save Verification Check", use_container_width=True):
            photo_path = ""
            if photo is not None:
                photo_path = os.path.join("inverter_photos", f"{user['user_id']}_{date.today()}_{photo.name}")
                with open(photo_path, "wb") as f:
                    f.write(photo.getbuffer())
            db.add_log(user["user_id"], "inverter_check", "LCD Reading", voltage=voltage, percent=percent, photo_path=photo_path, notes=note)
            st.success("Verification check saved!")

else:
    # --- ADMIN & DATA LAB VIEW ---
    st.title("🔬 Pilot Data Lab & Hardware Config")
    
    st.subheader("Collected Verification & Usage Logs")
    all_logs = db.get_logs()
    st.dataframe(all_logs, use_container_width=True)
    
    csv_data = all_logs.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download Dataset (CSV) for Colab Analysis",
        data=csv_data,
        file_name=f"solar_pilot_logs_{date.today()}.csv",
        mime="text/csv"
    )

    st.divider()
    st.subheader("Edit Friend Hardware Specs")
    st.info("Update each friend's exact panel wattage, battery capacity (kWh), and GPS coordinates below.")
    edited_users = st.data_editor(users_df, num_rows="dynamic", use_container_width=True)
    if st.button("Save Hardware Changes"):
        import sqlite3
        conn = sqlite3.connect(db.DB_PATH)
        edited_users.to_sql("users", conn, if_exists="replace", index=False)
        conn.close()
        st.success("Hardware profiles updated!")