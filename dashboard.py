import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
import paho.mqtt.publish as publish
import json
import uuid

from pathlib import Path

# Configuration
DATABASE = Path(__file__).parent / "streetlight.db"

MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883

DEVICE_ID = "240ac4000110"

BASE_TOPIC = "smartstreet/lab-8f39c2a1/" + DEVICE_ID

COMMAND_TOPIC = BASE_TOPIC + "/commands"

# Configure Streamlit
st.set_page_config(
    page_title="Smart Street Lighting",
    page_icon="💡",
    layout="wide"
)

st.title("💡 Smart Street Lighting Dashboard")

st.caption(
    "IoT-Based Intelligent Street Lighting "
    "and Remote Monitoring System"
)

# Store pending command ID
if "pending_command" not in st.session_state:

    st.session_state.pending_command = None


# Load database records
def load_data():

    with sqlite3.connect(DATABASE, timeout=10) as conn:

        df = pd.read_sql_query("""
            SELECT * FROM streetlight_data
            WHERE device_id = ?
            AND report_id IS NOT NULL
            ORDER BY id DESC
            LIMIT 1000
        """, conn, params=(DEVICE_ID,))

    return df


# Send MQTT control commands
def send_command(command):

    try:

        command_id = uuid.uuid4().hex

        command["command_id"] = command_id

        publish.single(

            COMMAND_TOPIC,

            payload=json.dumps(command),

            hostname=MQTT_BROKER,
            port=MQTT_PORT,

            qos=1,
            retain=False
        )

        st.session_state.pending_command = command_id

        st.sidebar.success(
            "Command Published!"
        )

    except Exception as error:

        st.sidebar.error(
            "Command Failed: " + str(error)
        )


# Sidebar controls
st.sidebar.header("Remote Lamp Control")

mode = st.sidebar.radio(
    "Operating Mode",
    ["Automatic", "Manual"]
)

manual_brightness = st.sidebar.slider(
    "Manual Brightness (%)",
    min_value=0,
    max_value=100,
    value=75,
    disabled=(mode == "Automatic")
)

dim_level = st.sidebar.slider(
    "Nighttime Dim Level (%)",
    min_value=0,
    max_value=100,
    value=30
)

# Apply remote control settings
if st.sidebar.button("Apply Settings"):

    command = {

        "mode": "manual"
        if mode == "Manual" else "auto",

        "brightness": manual_brightness,

        "dim_level": dim_level
    }

    send_command(command)

st.sidebar.divider()

st.sidebar.write("Device ID:", DEVICE_ID)
st.sidebar.write("Broker:", MQTT_BROKER)

st.sidebar.caption(
    "Public MQTT broker — simulation only"
)


# Automatically refresh every five seconds
@st.fragment(run_every="5s")
def live_dashboard():

    try:

        df = load_data()

    except Exception as error:

        st.error("Database Error: " + str(error))

        st.info("Start logger.py first.")

        return

    if df.empty:

        st.warning("Waiting for new streetlight data...")

        return

    df["timestamp"] = pd.to_datetime(
        df["timestamp"]
    )

    # Separate live and recovered offline data
    live_data = df[df["replayed"] == 0]

    if live_data.empty:

        st.warning(
            "Waiting for a fresh live report."
        )

        st.dataframe(df)

        return

    # Latest live report
    latest = live_data.iloc[0]

    age = (
        pd.Timestamp.now() -
        latest["timestamp"]
    ).total_seconds()

    # Device connectivity status
    if 0 <= age <= 20:

        st.success("Device Online - Live Data Received")

    else:

        st.warning(
            "Device Offline or Data Stale"
        )

        st.caption(
            "Showing the last known live readings."
        )

    st.caption(
        "Last Live Report: " +
        str(latest["timestamp"])
    )

    # Confirm dashboard command execution
    pending = st.session_state.pending_command

    if pending:

        if latest["command_id"] == pending:

            st.success(
                "ESP32 confirmed receiving the command."
            )

            st.session_state.pending_command = None

        else:

            st.info(
                "Waiting for ESP32 command confirmation."
            )

    # Live monitoring
    st.subheader("Live Monitoring")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Light Sensor (ADC)",
        int(latest["light_value"])
    )

    col2.metric(
        "Lamp Brightness",
        f'{latest["brightness"]}%'
    )

    col3.metric(
        "Motion",
        "Detected"
        if latest["motion"] else "No Motion"
    )

    col4.metric(
        "Estimated Power Saving",
        f'{100 - latest["brightness"]}%'
    )

    # System health
    st.subheader("System Status")

    col1, col2, col3 = st.columns(3)

    col1.write("Operating Status")
    col1.info(latest["status"])

    col2.write("Lamp Health")

    if latest["lamp_fault"]:

        col2.error("Lamp Failure Detected!")

    else:

        col2.success("No Lamp Fault Reported")

    col3.write("Sensor Health")

    if latest["sensor_fault"]:

        col3.error("LDR Sensor Fault!")

    else:

        col3.success("No Sensor Fault Reported")

    st.write(
        "Current Mode:",
        "Manual"
        if latest["manual_mode"]
        else "Automatic"
    )

    st.write(
        "Current Nighttime Dim Level:",
        f'{latest["dim_level"]}%'
    )

    # Offline buffering statistics
    st.subheader("Data Communication and Recovery")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Loaded Records",
        len(df)
    )

    col2.metric(
        "Recovered Offline Reports",
        int(df["replayed"].sum())
    )

    col3.metric(
        "Dropped Reports",
        int(latest["dropped_reports"])
    )

    recovered_data = df[
        df["replayed"] == 1
    ]

    if not recovered_data.empty:

        with st.expander("View Recovered Offline Reports"):

            st.dataframe(
                recovered_data[
                    [
                        "timestamp",
                        "report_id",
                        "sample_ms",
                        "brightness",
                        "status",
                        "replayed"
                    ]
                ],
                use_container_width=True
            )

    # Historical analysis
    st.subheader("Historical Data Analysis")

    history = df.sort_values("id")

    col1, col2 = st.columns(2)

    # Light sensor graph
    light_chart = px.line(
        history,
        x="timestamp",
        y="light_value",
        title="Light Sensor Readings",
        markers=True
    )

    col1.plotly_chart(
        light_chart,
        use_container_width=True
    )

    # Brightness graph
    brightness_chart = px.line(
        history,
        x="timestamp",
        y="brightness",
        title="Lamp Brightness Over Time",
        markers=True
    )

    brightness_chart.update_yaxes(
        range=[0, 100]
    )

    col2.plotly_chart(
        brightness_chart,
        use_container_width=True
    )

    # Motion detection graph
    motion_chart = px.line(
        history,
        x="timestamp",
        y="motion",
        title="Motion Detection",
        line_shape="hv"
    )

    motion_chart.update_yaxes(
        tickvals=[0, 1],
        ticktext=["No Motion", "Detected"]
    )

    st.plotly_chart(
        motion_chart,
        use_container_width=True
    )

    st.caption(
        "Chart timestamps represent report reception "
        "times, including recovered reports."
    )

    # Fault history
    st.subheader("Fault History")

    fault_data = df[
        (df["lamp_fault"] == 1) |
        (df["sensor_fault"] == 1)
    ]

    if fault_data.empty:

        st.success("No fault reports in loaded data.")

    else:

        st.dataframe(
            fault_data[
                [
                    "timestamp",
                    "brightness",
                    "lamp_fault",
                    "sensor_fault",
                    "status"
                ]
            ],
            use_container_width=True
        )

    # Estimated power saving
    st.subheader("Estimated Power Saving")

    average_brightness = df["brightness"].mean()

    average_saving = 100 - average_brightness

    st.metric(
        "Average Estimated Power Saving",
        f"{average_saving:.2f}%"
    )

    st.caption(
        "Estimate assuming power consumption is "
        "proportional to PWM brightness. "
        "Not measured electrical consumption."
    )

    # Display stored data
    st.subheader("Stored Streetlight Records")

    st.dataframe(
        df,
        use_container_width=True
    )

    # Download CSV records
    st.download_button(
        "Download Records as CSV",
        data=df.to_csv(index=False),
        file_name="streetlight_records.csv",
        mime="text/csv"
    )


# Start dashboard
live_dashboard()