import sqlite3
from pathlib import Path

DATABASE = Path(__file__).parent / "streetlight.db"

with sqlite3.connect(DATABASE) as conn:

    cursor = conn.cursor()

    print("Database Location:", DATABASE.resolve())

    # Total stored records
    cursor.execute("""
        SELECT COUNT(*)
        FROM streetlight_data
    """)

    print("Total Records:", cursor.fetchone()[0])

    # Records from the updated system
    cursor.execute("""
        SELECT COUNT(*)
        FROM streetlight_data
        WHERE report_id IS NOT NULL
    """)

    print("New System Records:", cursor.fetchone()[0])

    # Recovered offline reports
    cursor.execute("""
        SELECT COUNT(*)
        FROM streetlight_data
        WHERE replayed = 1
        AND report_id IS NOT NULL
    """)

    print("Recovered Offline Reports:", cursor.fetchone()[0])

    # Display latest records
    cursor.execute("""
        SELECT timestamp,
               report_id,
               light_value,
               brightness,
               status,
               lamp_fault,
               sensor_fault,
               replayed
        FROM streetlight_data
        WHERE report_id IS NOT NULL
        ORDER BY id DESC
        LIMIT 10
    """)

    print("\nLatest Records:\n")

    for row in cursor.fetchall():

        print(row)