# pip install opencv-python mediapipe numpy
import cv2, time, random, sys, math
import numpy as np
import mediapipe as mp
from collections import deque

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

# ---- geometry helpers (orientation-invariant via 3D angles) ----
def angle_between(v1, v2):
    v1 = v1 / (np.linalg.norm(v1) + 1e-8)
    v2 = v2 / (np.linalg.norm(v2) + 1e-8)
    dot = np.clip(np.dot(v1, v2), -1.0, 1.0)
    return math.degrees(math.acos(dot))

def joint_angle(a, b, c):
    # angle at joint b between BA and BC
    v1 = a - b
    v2 = c - b
    return angle_between(v1, v2)

def lm_to_np(lm):
    # convert mediapipe list of 21 landmarks to (21,3) numpy array
    arr = np.array([[p.x, p.y, p.z] for p in lm], dtype=np.float32)
    return arr

# indices per mediapipe hand
FINGERS = {
    'thumb':  {'mcp': 2, 'pip': 3, 'tip': 4},   # (use IP as PIP here)
    'index':  {'mcp': 5, 'pip': 6, 'dip': 7, 'tip': 8},
    'middle': {'mcp': 9, 'pip':10, 'dip':11, 'tip':12},
    'ring':   {'mcp':13, 'pip':14, 'dip':15, 'tip':16},
    'pinky':  {'mcp':17, 'pip':18, 'dip':19, 'tip':20},
}

def finger_extended_angles(pts, finger):
    """
    Return a robust 'straightness' measure using joint angles:
      - For index/middle/ring/pinky: average of angles at PIP and DIP (near 180 when straight)
      - For thumb: angle at IP (3) and MCP (2)
    """
    if finger == 'thumb':
        mcp = pts[FINGERS['thumb']['mcp']]
        ip  = pts[FINGERS['thumb']['pip']]
        tip = pts[FINGERS['thumb']['tip']]
        cmc = pts[1]  # thumb CMC (landmark 1)
        ang_ip  = joint_angle(mcp, ip, tip)
        ang_mcp = joint_angle(cmc, mcp, ip)
        return (ang_ip + ang_mcp) / 2.0
    else:
        mcp = pts[FINGERS[finger]['mcp']]
        pip = pts[FINGERS[finger]['pip']]
        dip = pts[FINGERS[finger]['dip']]
        tip = pts[FINGERS[finger]['tip']]
        ang_pip = joint_angle(mcp, pip, dip)
        ang_dip = joint_angle(pip, dip, tip)
        return (ang_pip + ang_dip) / 2.0

# ---- classification using calibrated thresholds ----
def classify_strict(pts, calib, margin=12.0):
    """
    calib: dict with 'thumb','index','middle','ring','pinky' -> open_angle (deg)
    margin: allowed drop from open (extended) angle to still consider extended
    Returns 'R','P','S' or None based on user’s strict rules.
    """
    ext = {}
    for f in ['thumb','index','middle','ring','pinky']:
        cur = finger_extended_angles(pts, f)
        ext[f] = cur >= (calib[f] - margin)

    # rules
    if not any(ext.values()):
        return 'R'
    if ext['index'] and ext['middle'] and (not ext['thumb']) and (not ext['ring']) and (not ext['pinky']):
        return 'S'
    if all(ext.values()):
        return 'P'
    return None

def beats(a, b):
    return (a=='R' and b=='S') or (a=='P' and b=='R') or (a=='S' and b=='P')

def name(x): return {'R':'Rock','P':'Paper','S':'Scissors'}.get(x, '?')

# ---- main app ----
def main():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Could not open camera."); sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    if hasattr(cv2, 'CAP_PROP_BUFFERSIZE'):
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    hands = mp_hands.Hands(static_image_mode=False, max_num_hands=1,
                           min_detection_confidence=0.6, min_tracking_confidence=0.6)

    CAL, READY, COUNT = "cal", "ready", "count"
    state = CAL
    mode = 'fair'  # or 'react'

    # calibration storage
    samples = deque(maxlen=60)  # ~1 second
    calib = None  # dict per finger -> open angle

    result_text = ""
    countdown_start = 0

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
        cv2.putText(frame, "RPS (Orientation-Calibrated)", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255,255,255), 2); y+=24
        cv2.putText(frame, "SPACE: start   C: recalibrate   M: fair/react   Q: quit", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255,255,255), 2); y+=24
        cv2.putText(frame, f"Mode: {mode.upper()}", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,255), 2); y+=28

        if state == CAL:
            cv2.putText(frame, "Calibration: SHOW PAPER (all fingers open) for ~1s", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (200,255,200), 2); y+=28
            if pts is not None:
                # collect per-finger open angles
                angles = {}
                for f in ['thumb','index','middle','ring','pinky']:
                    angles[f] = finger_extended_angles(pts, f)
                samples.append(angles)

                # progress bar
                filled = int(400 * (len(samples) / samples.maxlen))
                cv2.rectangle(frame, (10, y), (410, y+18), (80,80,80), 2)
                cv2.rectangle(frame, (10, y), (10+filled, y+18), (0,200,0), -1)

                if len(samples) == samples.maxlen:
                    # average open angles
                    calib = {}
                    for f in ['thumb','index','middle','ring','pinky']:
                        calib[f] = float(np.mean([s[f] for s in samples]))
                    samples.clear()
                    state = READY
            else:
                # drain samples if hand leaves view
                if len(samples) > 0:
                    samples.pop()

        elif state == READY:
            cv2.putText(frame, "Press SPACE to play. You can face any direction.", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 2); y+=28
            if pts is not None and calib is not None:
                pose = classify_strict(pts, calib)
                if pose:
                    cv2.putText(frame, f"Detected now: {name(pose)}", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200,255,200), 2); y+=28

        elif state == COUNT:
            elapsed = time.time() - countdown_start
            if elapsed < 1: text = "Rock"
            elif elapsed < 2: text = "Paper"
            elif elapsed < 3: text = "Scissors"
            else: text = "Shoot!"
            cv2.putText(frame, text, (400, 70), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0,255,0), 3)

            if elapsed >= 3.2:
                you = classify_strict(pts, calib) if (pts is not None and calib is not None) else None
                cpu = (random.choice(['R','P','S']) if (mode=='fair' or you is None)
                       else {'R':'P','P':'S','S':'R'}.get(you, random.choice(['R','P','S'])))
                if you is None:
                    result_text = "No clear hand detected!"
                elif you == cpu:
                    result_text = f"Tie! You: {name(you)} | CPU: {name(cpu)}"
                elif beats(you, cpu):
                    result_text = f"You WIN! You: {name(you)} | CPU: {name(cpu)}"
                else:
                    result_text = f"You LOSE! You: {name(you)} | CPU: {name(cpu)}"
                print(result_text)
                state = READY

        if result_text:
            cv2.putText(frame, result_text, (10, 465), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0,200,255), 2)

        cv2.imshow("RPS (Orientation-Calibrated)", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('m'):
            mode = 'react' if mode == 'fair' else 'fair'
        elif key == ord('c'):
            calib = None
            samples.clear()
            result_text = ""
            state = CAL
        elif key == ord(' '):
            if state == READY and calib is not None:
                state = COUNT
                countdown_start = time.time()
                result_text = ""

    hands.close()
    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
