import cv2, time, random, sys, math
import numpy as np
import mediapipe as mp
from collections import deque
import serial
from PTL import Image

# ====================== SERIAL SETUP ======================
SERIAL_PORT = "COM9"         # 🔁 Change this to match your Arduino COM port
SERIAL_BAUD = 115200

ser = None
def open_serial():
    global ser
    try:
        ser = serial.Serial(SERIAL_PORT, SERIAL_BAUD, timeout=1)
        time.sleep(2)  # Wait for Arduino reset
        ser.reset_input_buffer()
        print(f"[Serial] Connected to {SERIAL_PORT}")
    except Exception as e:
        print(f"[Serial] Error: {e}")
        ser = None

def send_cpu_serial(cpu):
    if ser is None or not ser.writable():
        return
    ch = {'R': b'r', 'P': b'p', 'S': b's'}.get(cpu, None)
    if ch:
        try:
            ser.write(ch + b'\n')
            print(f"[Serial] Sent: {ch.decode()}")
        except Exception as e:
            print(f"[Serial] Write error: {e}")
# ===========================================================

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

# ----------------- HAND LANDMARK HELPERS -------------------
FINGERS = {
    'thumb':  {'mcp': 2, 'pip': 3, 'tip': 4},
    'index':  {'mcp': 5, 'pip': 6, 'dip': 7, 'tip': 8},
    'middle': {'mcp': 9, 'pip':10, 'dip':11, 'tip':12},
    'ring':   {'mcp':13, 'pip':14, 'dip':15, 'tip':16},
    'pinky':  {'mcp':17, 'pip':18, 'dip':19, 'tip':20},
}

def angle_between(v1, v2):
    v1 = v1 / (np.linalg.norm(v1) + 1e-8)
    v2 = v2 / (np.linalg.norm(v2) + 1e-8)
    dot = np.clip(np.dot(v1, v2), -1.0, 1.0)
    return math.degrees(math.acos(dot))

def joint_angle(a, b, c):
    return angle_between(a - b, c - b)

def lm_to_np(lm):
    return np.array([[p.x, p.y, p.z] for p in lm], dtype=np.float32)

def finger_extended_angles(pts, finger):
    if finger == 'thumb':
        mcp = pts[FINGERS['thumb']['mcp']]
        ip  = pts[FINGERS['thumb']['pip']]
        tip = pts[FINGERS['thumb']['tip']]
        cmc = pts[1]
        return (joint_angle(mcp, ip, tip) + joint_angle(cmc, mcp, ip)) / 2
    else:
        mcp = pts[FINGERS[finger]['mcp']]
        pip = pts[FINGERS[finger]['pip']]
        dip = pts[FINGERS[finger]['dip']]
        tip = pts[FINGERS[finger]['tip']]
        return (joint_angle(mcp, pip, dip) + joint_angle(pip, dip, tip)) / 2

def classify_strict(pts, calib, margin=12.0):
    ext = {}
    for f in FINGERS:
        ext[f] = finger_extended_angles(pts, f) >= (calib[f] - margin)

    if not any(ext.values()):
        return 'R'
    if ext['index'] and ext['middle'] and not ext['thumb'] and not ext['ring'] and not ext['pinky']:
        return 'S'
    if all(ext.values()):
        return 'P'
    return None

def beats(a, b):
    return (a == 'R' and b == 'S') or (a == 'P' and b == 'R') or (a == 'S' and b == 'P')

def name(x):
    return {'R': 'Rock', 'P': 'Paper', 'S': 'Scissors'}.get(x, '?')

def get_response(value):
    """
    Calls OpenAI API to get a random encouraging response for when the user loses.
    """
    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    if value=="lost":
        data = {
            "model": "gpt-3.5-turbo",
            "messages": [
                {"role": "system", "content": "You are a helpful assistant that gives short, encouraging, and fun responses when someone loses a game."},
                {"role": "user", "content": "Give me one random, short, encouraging response for losing a game of rock paper scissors. Only the response, nothing else."}
            ],
            "max_tokens": 30,
            "temperature": 0.9,
            "n": 1

    }
    elif value=="win":
        data = {
            "model": "gpt-3.5-turbo",
            "messages": [
                {"role": "system", "content": "You are a helpful assistant that gives short, encouraging, and fun responses when someone loses a game."},
                {"role": "user", "content": "Give me one random, short, encouraging response for losing a game of rock paper scissors. Only the response, nothing else."}
            ],
            "max_tokens": 30,
            "temperature": 0.9,
            "n": 1

    }
    elif value=="neutral":
        show_gif_window("neutral.gif", "Please try again!")

    try:
        response = requests.post(url, headers=headers, json=data, timeout=10)
        response.raise_for_status()
        result = response.json()
        final_val=result["choices"][0]["message"]["content"].strip()
        return final_val
    except Exception as e:
        print(f"OpenAI API error: {e}")
        # Fallback message
        return "Better luck next time!"

def show_gif_window

# ======================== MAIN ============================
def main():
    open_serial()

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Camera error"); return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    hands = mp_hands.Hands(static_image_mode=False, max_num_hands=1,
                           min_detection_confidence=0.6, min_tracking_confidence=0.6)

    CAL, READY, COUNT = "cal", "ready", "count"
    state = CAL
    mode = 'fair'
    samples = deque(maxlen=60)
    calib = None
    result_text = ""
    countdown_start = 0
    status=""

    while True:
        ok, frame = cap.read()
        if not ok: continue
        frame = cv2.flip(frame, 1)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = hands.process(rgb)

        pts = None
        if res.multi_hand_landmarks:
            mp_drawing.draw_landmarks(frame, res.multi_hand_landmarks[0], mp_hands.HAND_CONNECTIONS)
            pts = lm_to_np(res.multi_hand_landmarks[0].landmark)

        y = 22
        cv2.putText(frame, f"Mode: {mode.upper()}", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,255), 2); y+=28

        if state == CAL:
            cv2.putText(frame, "Show OPEN hand to calibrate...", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,0), 2); y+=28
            if pts is not None:
                angles = {f: finger_extended_angles(pts, f) for f in FINGERS}
                samples.append(angles)
                filled = int(400 * len(samples) / samples.maxlen)
                cv2.rectangle(frame, (10,y), (410,y+20), (50,50,50), 2)
                cv2.rectangle(frame, (10,y), (10+filled, y+20), (0,255,0), -1)
                if len(samples) == samples.maxlen:
                    calib = {f: float(np.mean([s[f] for s in samples])) for f in FINGERS}
                    samples.clear()
                    state = READY
            else:
                if len(samples) > 0: samples.pop()

        elif state == READY:
            if pts is not None and calib:
                pose = classify_strict(pts, calib)
                if pose:
                    cv2.putText(frame, f"Detected: {name(pose)}", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2); y+=28
            cv2.putText(frame, "Press SPACE to play!", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 2); y+=24

        elif state == COUNT:
            elapsed = time.time() - countdown_start
            stage = ["Rock", "Paper", "Scissors", "Shoot!"]
            index = min(int(elapsed), 2)
            cv2.putText(frame, stage[index], (400, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0,255,0), 3)
            if elapsed >= 3.2:
                you = classify_strict(pts, calib) if pts is not None else None
                cpu = random.choice(['R', 'P', 'S']) if mode == 'fair' or you is None else {'R': 'P', 'P': 'S', 'S': 'R'}[you]

                send_cpu_serial(cpu)

                if you is None:
                    result_text = "No gesture!"
                    show_gif_window("Please Try again","neutal.gif")
                    
                elif you == cpu:
                    result_text = f"Tie! You: {name(you)} | CPU: {name(cpu)}"
                elif beats(you, cpu):
                    result_text = f"You WIN! You: {name(you)} | CPU: {name(cpu)}"
                    
                else:
                    result_text = f"You LOSE! You: {name(you)} | CPU: {name(cpu)}"
                print(result_text)
                state = READY

        if result_text:
            cv2.putText(frame, result_text, (10, 460), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0,200,255), 2)

        cv2.imshow("Rock-Paper-Scissors", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'): break
        elif key == ord(' '): 
            if state == READY and calib:
                countdown_start = time.time()
                result_text = ""
                state = COUNT
        elif key == ord('c'):
            calib = None
            samples.clear()
            state = CAL
        elif key == ord('m'):
            mode = 'react' if mode == 'fair' else 'fair'

    hands.close()
    cap.release()
    cv2.destroyAllWindows()
    if ser: ser.close()

if __name__ == "__main__":
    main()
