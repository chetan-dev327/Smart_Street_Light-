import paho.mqtt.client as mqtt
import sqlite3
import json

from datetime import datetime
from pathlib import Path

# MQTT configuration
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883

DEVICE_ID = "240ac4000110"

BASE_TOPIC = "smartstreet/lab-8f39c2a1/" + DEVICE_ID

DATA_TOPIC = BASE_TOPIC + "/data"

# Database location
DATABASE = Path(__file__).parent / "streetlight.db"


# Initialize database
def initialize_database():

    with sqlite3.connect(DATABASE) as conn:

        conn.execute("PRAGMA journal_mode=WAL")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS streetlight_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                device_id TEXT,
                light_value INTEGER,
                motion INTEGER,
                is_night INTEGER,
                brightness INTEGER,
                lamp_feedback INTEGER,
                lamp_fault INTEGER,
                sensor_fault INTEGER,
                status TEXT,
                manual_mode INTEGER,
                dim_level INTEGER
            )
        """)

        # Check existing columns
        columns = [
            row[1] for row in
            conn.execute(
                "PRAGMA table_info(streetlight_data)"
            )
        ]

        # Add new columns without deleting old records
        new_columns = {
            "report_id": "TEXT",
            "sample_ms": "INTEGER",
            "replayed": "INTEGER DEFAULT 0",
            "command_id": "TEXT",
            "dropped_reports": "INTEGER DEFAULT 0"
        }

        for name, datatype in new_columns.items():

            if name not in columns:

                conn.execute(
                    f"ALTER TABLE streetlight_data "
                    f"ADD COLUMN {name} {datatype}"
                )

        # Prevent duplicate MQTT reports
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            unique_report_id
            ON streetlight_data(report_id)
        """)

    print("Database Initialized!")
    print("Database Location:", DATABASE.resolve())


# Save incoming reports
def save_data(data):

    timestamp = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    with sqlite3.connect(DATABASE, timeout=10) as conn:

        cursor = conn.execute("""
            INSERT OR IGNORE INTO streetlight_data (
                timestamp,
                device_id,
                light_value,
                motion,
                is_night,
                brightness,
                lamp_feedback,
                lamp_fault,
                sensor_fault,
                status,
                manual_mode,
                dim_level,
                report_id,
                sample_ms,
                replayed,
                command_id,
                dropped_reports
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?
            )
        """, (

            timestamp,
            data["device_id"],
            data["light_value"],
            data["motion"],
            int(data["is_night"]),
            data["brightness"],
            data["lamp_feedback"],
            int(data["lamp_fault"]),
            int(data["sensor_fault"]),
            data["status"],
            int(data["manual_mode"]),
            data["dim_level"],
            data["report_id"],
            data["sample_ms"],
            int(data["replayed"]),
            data.get("command_id", ""),
            data.get("dropped_reports", 0)
        ))

        inserted = cursor.rowcount

    if inserted:

        print("Data Saved Successfully!")

    else:

        print("Duplicate Report Ignored")


# MQTT connection callback
def on_connect(client, userdata, flags,
               reason_code, properties):

    if reason_code == 0:

        print("MQTT Broker Connected!")

        client.subscribe(
            DATA_TOPIC,
            qos=1
        )

        print("Subscribed to:", DATA_TOPIC)

    else:

        print("Connection Failed:", reason_code)


# MQTT disconnection callback
def on_disconnect(client, userdata, flags,
                  reason_code, properties):

    print("MQTT Disconnected:", reason_code)

    if reason_code != 0:

        print("Attempting Automatic Reconnection...")


# Receive MQTT messages
def on_message(client, userdata, message):

    try:

        data = json.loads(
            message.payload.decode()
        )

        if data["device_id"] != DEVICE_ID:

            return

        print("\n------ Streetlight Data ------")

        print("Device ID:", data["device_id"])
        print("Report ID:", data["report_id"])
        print("Light Value:", data["light_value"])
        print("Motion:", data["motion"])
        print("Brightness:", data["brightness"], "%")

        print("Status:", data["status"])
        print("Lamp Fault:", data["lamp_fault"])
        print("Sensor Fault:", data["sensor_fault"])

        print("Buffered Report:", data["replayed"])

        save_data(data)

    except Exception as error:

        print("Data Processing Error:", error)


# Initialize database
initialize_database()

# Initialize MQTT client
client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2
)

client.on_connect = on_connect
client.on_disconnect = on_disconnect
client.on_message = on_message

# Automatic reconnection delay
client.reconnect_delay_set(
    min_delay=2,
    max_delay=10
)

print("Connecting to MQTT Broker...")

client.connect_async(
    MQTT_BROKER,
    MQTT_PORT,
    keepalive=60
)

# Continuously receive data
try:

    client.loop_forever(
        retry_first_connection=True
    )

except KeyboardInterrupt:

    client.disconnect()

    print("Logger Stopped")