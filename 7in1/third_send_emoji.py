import serial
import time
import re
from datetime import datetime
import csv
from openai import OpenAI
import os
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, firestore
import random

# Load environment variables from .env file
load_dotenv()

# Initialize Firestore (run once)
if not firebase_admin._apps:
    cred = credentials.Certificate("file.json")
    firebase_admin.initialize_app(cred)
db = firestore.client()

# Set your OpenAI API key from environment variable loaded by dotenv
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

SERIAL_PORT = "COM9"
BAUD_RATE = 115200

# Emoji lists
HAPPY_EMOJIS = ["joy.gif"]
SAD_EMOJIS = ["angry.gif"]

patterns = {
    "moisture": re.compile(r"Moisture:\s*([\d.]+)"),
    "temperature": re.compile(r"Temperature:\s*([\d.]+)"),
    "conductivity": re.compile(r"EC:\s*([\d.]+)"),
    "ph": re.compile(r"pH:\s*([\d.]+)"),
    "nitrogen": re.compile(r"Nitrogen:\s*([\d.]+)"),
    "phosphorus": re.compile(r"Phosphorus:\s*([\d.]+)"),
    "potassium": re.compile(r"Potassium:\s*([\d.]+)")
}

def parse_line(line, data):
    for key, pattern in patterns.items():
        match = pattern.search(line)
        if match:
            data[key] = float(match.group(1))
    return data

def update_latest_reading(db, data):
    try:
        doc_ref = db.collection('soil_data').document('latest_reading')
        doc_ref.set(data)
        print(f"Updated latest_reading document.")
    except Exception as e:
        print(f"Error updating latest reading: {e}")

def upload_emoji_response(db, data, response, emoji):
    """Uploads all sensor data, emoji response, and emoji name to Firestore."""
    try:
        doc_ref = db.collection('soil_data').document('emoji_response')
        upload_data = dict(data)  # Copy all sensor values
        upload_data.update({
            'response': response,
            'emoji': emoji,
            'timestamp': datetime.now().isoformat()
        })
        doc_ref.set(upload_data)
        print("Uploaded emoji response and sensor data to Firestore.")
    except Exception as e:
        print(f"Error uploading emoji response: {e}")

def load_ranges(csv_path):
    """Load all parameter ranges for each plant from CSV."""
    ranges = []
    with open(csv_path, newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            plant = {"name": row["name"]}
            for param in ["temperature", "conductivity", "ph", "nitrogen", "phosphorus", "potassium"]:
                plant[f"{param}_min"] = float(row.get(f"{param}_min", "-inf"))
                plant[f"{param}_max"] = float(row.get(f"{param}_max", "inf"))
            ranges.append(plant)
    return ranges

def all_params_in_range(data, ranges):
    """Check if all sensor values are in range for all plants."""
    for plant in ranges:
        for param in ["temperature", "conductivity", "ph", "nitrogen", "phosphorus", "potassium"]:
            value = data.get(param)
            if value is not None:
                if not (plant[f"{param}_min"] <= value <= plant[f"{param}_max"]):
                    return False
    return True

def get_random_happy_emoji():
    """Returns a random happy emoji from the happy emoji list."""
    return random.choice(HAPPY_EMOJIS)

def get_random_sad_emoji():
    """Returns a random sad emoji from the sad emoji list."""
    return random.choice(SAD_EMOJIS)

def call_claude_api_for_sarcasm():
    """
    Calls the OpenAI API with a sarcastic prompt and returns the response text and emoji.
    """
    emoji = get_random_sad_emoji()
    prompt = (
        f"The soil sensor values are out of the acceptable range for all plants. "
        f"Please reply with a short, witty, and sarcastic remark about this situation. "
        f"Your response should be in the format: response, emoji_filename. "
        f"Choose the emoji filename from these available files: {', '.join(SAD_EMOJIS)}."
    )
    model = "gpt-4o"
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a sarcastic assistant."},
                {"role": "user", "content": prompt}
            ]
        )
        answer = response.choices[0].message.content
        # Try to split response and emoji if model follows instructions
        if ',' in answer:
            resp, emj = answer.rsplit(',', 1)
            return resp.strip(), emj.strip()
        else:
            return answer, emoji
    except Exception as e:
        return f"Error: {e}", emoji

def main():
    plant_ranges = load_ranges("database.csv")
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    time.sleep(2)
    print("Connected to", SERIAL_PORT)
    data = {}
    previous_state_in_range = None  # Track previous state to avoid spamming
    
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
                    update_latest_reading(db, data)
                    
                    current_state_in_range = all_params_in_range(data, plant_ranges)
                    
                    # Only send emoji response when state changes
                    if previous_state_in_range != current_state_in_range:
                        if current_state_in_range:
                            print("All sensor values are within range for all plants.")
                            happy_emoji = get_random_happy_emoji()
                            upload_emoji_response(db, data, "Your plant is so healthy", happy_emoji)
                        else:
                            response, emoji = call_claude_api_for_sarcasm()
                            print(response, emoji)
                            upload_emoji_response(db, data, response, emoji)
                    else:
                        # State hasn't changed, just print status without emoji response
                        if current_state_in_range:
                            print("All sensor values remain within range.")
                        else:
                            print("Sensor values still out of range.")
                    
                    previous_state_in_range = current_state_in_range
                    data = {}
        except KeyboardInterrupt:
            print("Exiting...")
            break
        except Exception as e:
            print("Error:", e)
    ser.close()

if __name__ == "__main__":
    main()