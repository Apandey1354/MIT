import serial
import time
import re
from datetime import datetime

# Add Firestore imports
import firebase_admin
from firebase_admin import credentials, firestore

# Initialize Firestore (run once)
cred = credentials.Certificate("file.json")  # <-- update this path
firebase_admin.initialize_app(cred)
db = firestore.client()

SERIAL_PORT = "COM9"   
BAUD_RATE = 115200
patterns = {
    "moisture": re.compile(r"Moisture:\s*([\d.]+)"),
    "temperature": re.compile(r"Temperature:\s*([\d.]+)"),
    "conductivity": re.compile(r"EC:\s*([\d.]+)"),
    "ph": re.compile(r"pH:\s*([\d.]+)"),
    "nitrogen": re.compile(r"Nitrogen:\s*([\d.]+)"),
    "phosphorus": re.compile(r"Phosphorus:\s*([\d.]+)"),
    "potassium": re.compile(r"Potassium:\s*([\d.]+)")}

def parse_line(line, data):
    """Extract values from a serial line and update data dict."""
    for key, pattern in patterns.items():
        match = pattern.search(line)
        if match:
            data[key] = float(match.group(1))
    return data

def update_latest_reading(db, data):
    """Overwrites a specific document with the latest data."""
    try:
        doc_ref = db.collection('soil_data').document('latest_reading')
        doc_ref.set(data)
        print(f"Updated latest_reading document.")
    except Exception as e:
        print(f"Error updating latest reading: {e}")

def main():
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    time.sleep(2) 
    print("Connected to", SERIAL_PORT)
    data = {}
    while True:
        try:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if line:
                print(line)
                data = parse_line(line, data)
            if "Soil 7-in-1 Sensor" in line or "------" in line:
                if data:
                    data["timestamp"] = datetime.now().isoformat()
                    print("\nCurrent values:", data, "\n")
                    update_latest_reading(db, data)  # <-- Upload to Firestore
                    data = {} 
        except KeyboardInterrupt:
            print("Exiting...")
            break
        except Exception as e:
            print("Error:", e)
    ser.close()
if __name__ == "__main__":
    main()