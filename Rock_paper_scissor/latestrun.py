import cv2, time, random, sys, math
import numpy as np
import mediapipe as mp
from collections import deque
import serial
import tkinter as tk
from tkinter import font as tkfont
import threading
import pyttsx3

# ====================== TEXT-TO-SPEECH SETUP ======================
def init_tts():
    """Initialize text-to-speech engine"""
    try:
        engine = pyttsx3.init()
        voices = engine.getProperty('voices')
        # Try to set a different voice (optional)
        if len(voices) > 1:
            engine.setProperty('voice', voices[1].id)  # Use second voice if available
        engine.setProperty('rate', 180)  # Speed of speech
        engine.setProperty('volume', 0.9)  # Volume level (0.0 to 1.0)
        return engine
    except Exception as e:
        print(f"TTS Error: {e}")
        return None

def speak_text(text, engine=None):
    """Speak the given text"""
    if engine is None:
        engine = init_tts()
    if engine:
        try:
            engine.say(text)
            engine.runAndWait()
        except Exception as e:
            print(f"TTS Error: {e}")

# ====================== SERIAL SETUP ======================
SERIAL_PORT = "COM9"         # Change this to match your Arduino COM port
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

# ====================== EMOJI TAUNT SYSTEM ======================
def get_taunt_emoji_for_loss(your_move, cpu_move):
    """Returns a sarcastic emoji based on how the user lost"""
    taunt_map = {
        ('R', 'P'): "📄",  # Paper covers rock
        ('P', 'S'): "✂️",  # Scissors cuts paper  
        ('S', 'R'): "🪨",  # Rock crushes scissors
    }
    return taunt_map.get((your_move, cpu_move), "😈")

def get_victory_emoji():
    """Returns celebration emojis for when user wins"""
    return random.choice(["🎉", "🏆", "🎊", "🥳", "✨", "🌟"])

def get_sarcastic_taunt(your_move, cpu_move, game_count):
    """Generate sarcastic taunts based on the loss"""
    move_names = {'R': 'Rock', 'P': 'Paper', 'S': 'Scissors'}
    
    taunts = [
        f"Really? {move_names[your_move]}? I saw that coming from a mile away!",
        f"{move_names[cpu_move]} beats {move_names[your_move]}... did you skip kindergarten?",
        f"That was almost too easy! My {move_names[cpu_move]} demolishes your {move_names[your_move]}!",
        f"Another perfect victory! {move_names[cpu_move]} dominates {move_names[your_move]}!",
        f"Error 404: Your gaming skills not found! {move_names[cpu_move]} wins again!",
        f"Ladies and gentlemen, watch as I make this player's hopes disappear!",
        f"Perhaps try thinking next time? {move_names[cpu_move]} was the obvious choice!",
        f"Bullseye! Another predictable human falls to my {move_names[cpu_move]}!",
        f"Aww, does someone need practice? Don't worry, losing builds character!",
        f"Even a broken clock is right twice a day... you're not even close!",
        f"Victory tastes so sweet! Especially when it's this easy!",
        f"Pop! There goes another one of your dreams of beating me!",
        f"Celebration time! Another human defeated by superior AI logic!",
        f"I could beat you with my circuits tied behind my back!"
    ]
    
    # Add escalating taunts based on loss count
    if game_count >= 3:
        streak_taunts = [
            f"On fire! That's {game_count} losses in a row! Maybe try a different hobby?",
            f"Your loss streak is more consistent than the stock market!",
            f"{game_count} straight losses! I should start charging admission!",
            f"You're running out of dignity faster than you're losing games!",
            f"Statistical analysis: You have a 100 percent loss rate. Impressive consistency!"
        ]
        taunts.extend(streak_taunts)
    
    return random.choice(taunts)

def get_victory_praise():
    """Generate praise when user wins (rare occurrence)"""
    praises = [
        "Wow! You actually won! I must have glitched!",
        "Impressive! Even a broken clock is right twice a day!",
        "Not bad, human! You're learning!",
        "Lucky shot! Don't let it go to your head!",
        "Beginner's luck? Or are you finally getting good?",
        "Well played! I'll have to recalibrate my algorithms!",
        "You got me this time! Enjoy it while it lasts!",
        "Outstanding! Maybe you do have some potential after all!"
    ]
    return random.choice(praises)

class GameResultWindow:
    def __init__(self):
        self.root = None
        self.loss_count = 0
        self.win_count = 0
        self.tts_engine = init_tts()
        
    def show_result(self, result_type, your_move, cpu_move):
        """Show result window for wins, losses, or ties"""
        if self.root:
            self.root.destroy()
            
        if result_type == "loss":
            self.loss_count += 1
            self.show_loss_window(your_move, cpu_move)
        elif result_type == "win":
            self.win_count += 1
            self.loss_count = 0  # Reset loss streak
            self.show_win_window(your_move, cpu_move)
        elif result_type == "tie":
            self.show_tie_window(your_move, cpu_move)
    
    def show_loss_window(self, your_move, cpu_move):
        """Show sarcastic taunt window when user loses"""
        self.root = tk.Tk()  # Use Tk() instead of Toplevel()
        self.root.title("🤖 AI DOMINATION COMPLETE! 🤖")
        self.root.geometry("700x700")
        self.root.configure(bg="#1a1a1a")
        self.root.attributes('-topmost', True)
        self.root.resizable(False, False)
        
        # Center the window
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width // 2) - 350
        y = (screen_height // 2) - 350
        self.root.geometry(f"700x700+{x}+{y}")
        
        # Force window to appear
        self.root.lift()
        self.root.focus_force()
        
        self.create_loss_content(your_move, cpu_move)
        
        # Speak the taunt
        taunt_text = get_sarcastic_taunt(your_move, cpu_move, self.loss_count)
        threading.Thread(target=lambda: speak_text(taunt_text, self.tts_engine), daemon=True).start()
        
        print(f"LOSS WINDOW CREATED - Should be visible now!")
        
    def show_win_window(self, your_move, cpu_move):
        """Show celebration window when user wins"""
        self.root = tk.Tk()
        self.root.title("🎉 HUMAN VICTORY! 🎉")
        self.root.geometry("600x600")
        self.root.configure(bg="#0a4a0a")
        self.root.attributes('-topmost', True)
        self.root.resizable(False, False)
        
        # Center the window
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width // 2) - 300
        y = (screen_height // 2) - 300
        self.root.geometry(f"600x600+{x}+{y}")
        
        self.root.lift()
        self.root.focus_force()
        
        self.create_win_content(your_move, cpu_move)
        
        # Speak the praise
        praise_text = get_victory_praise()
        threading.Thread(target=lambda: speak_text(praise_text, self.tts_engine), daemon=True).start()
        
    def show_tie_window(self, your_move, cpu_move):
        """Show tie window"""
        self.root = tk.Tk()
        self.root.title("🤝 TIE GAME! 🤝")
        self.root.geometry("500x400")
        self.root.configure(bg="#2a2a2a")
        self.root.attributes('-topmost', True)
        self.root.resizable(False, False)
        
        # Center the window
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width // 2) - 250
        y = (screen_height // 2) - 200
        self.root.geometry(f"500x400+{x}+{y}")
        
        self.root.lift()
        self.root.focus_force()
        
        self.create_tie_content(your_move, cpu_move)
        
        # Speak tie message
        tie_text = "It's a tie! Great minds think alike!"
        threading.Thread(target=lambda: speak_text(tie_text, self.tts_engine), daemon=True).start()
    
    def create_loss_content(self, your_move, cpu_move):
        """Create content for loss window"""
        main_frame = tk.Frame(self.root, bg="#1a1a1a")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Animated title
        title_font = tkfont.Font(family="Helvetica", size=28, weight="bold")
        title_label = tk.Label(main_frame, text="🤖 AI DOMINATION COMPLETE! 🤖", 
                              font=title_font, bg="#1a1a1a", fg="#FF4444")
        title_label.pack(pady=20)
        
        # Taunt emoji display
        taunt_emoji = get_taunt_emoji_for_loss(your_move, cpu_move)
        emoji_font = tkfont.Font(family="Apple Color Emoji", size=100)
        emoji_label = tk.Label(main_frame, text=f"{taunt_emoji}😈{taunt_emoji}", 
                              font=emoji_font, bg="#1a1a1a")
        emoji_label.pack(pady=20)
        
        # Loss counter
        counter_font = tkfont.Font(family="Helvetica", size=18, weight="bold")
        counter_text = f"💀 CONSECUTIVE DEFEATS: {self.loss_count} 💀"
        counter_label = tk.Label(main_frame, text=counter_text, font=counter_font,
                                bg="#1a1a1a", fg="#FF4444")
        counter_label.pack(pady=10)
        
        # Sarcastic taunt text
        taunt_text = get_sarcastic_taunt(your_move, cpu_move, self.loss_count)
        taunt_font = tkfont.Font(family="Helvetica", size=16, weight="bold")
        taunt_label = tk.Label(main_frame, text=taunt_text, font=taunt_font,
                              bg="#1a1a1a", fg="#00FF88", wraplength=650, justify=tk.CENTER)
        taunt_label.pack(pady=20)
        
        # Game result
        move_names = {'R': 'Rock', 'P': 'Paper', 'S': 'Scissors'}
        result_font = tkfont.Font(family="Helvetica", size=18)
        result_text = f"Your {move_names[your_move]} vs My {move_names[cpu_move]}"
        result_label = tk.Label(main_frame, text=result_text, font=result_font,
                               bg="#1a1a1a", fg="#FFFFFF")
        result_label.pack(pady=10)
        
        # Buttons
        button_frame = tk.Frame(main_frame, bg="#1a1a1a")
        button_frame.pack(pady=30)
        
        rematch_button = tk.Button(button_frame, text="🔥 TRY AGAIN (IF YOU DARE) 🔥", 
                                  font=("Helvetica", 14, "bold"), bg="#FF4444", fg="white", 
                                  padx=30, pady=15, command=self.close_window, 
                                  relief="flat", cursor="hand2")
        rematch_button.pack(side=tk.LEFT, padx=10)
        
        quit_button = tk.Button(button_frame, text="🏳️ SURRENDER", 
                               font=("Helvetica", 12, "bold"), bg="#666666", fg="white", 
                               padx=20, pady=15, command=self.quit_game, 
                               relief="flat", cursor="hand2")
        quit_button.pack(side=tk.RIGHT, padx=10)
        
        # Auto close timer
        self.start_auto_close(10)
        
    def create_win_content(self, your_move, cpu_move):
        """Create content for win window"""
        main_frame = tk.Frame(self.root, bg="#0a4a0a")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Victory title
        title_font = tkfont.Font(family="Helvetica", size=26, weight="bold")
        title_label = tk.Label(main_frame, text="🎉 HUMAN VICTORY! 🎉", 
                              font=title_font, bg="#0a4a0a", fg="#00FF00")
        title_label.pack(pady=20)
        
        # Victory emoji
        victory_emoji = get_victory_emoji()
        emoji_font = tkfont.Font(family="Apple Color Emoji", size=100)
        emoji_label = tk.Label(main_frame, text=f"{victory_emoji}🏆{victory_emoji}", 
                              font=emoji_font, bg="#0a4a0a")
        emoji_label.pack(pady=20)
        
        # Win counter
        counter_font = tkfont.Font(family="Helvetica", size="16", weight="bold")
        counter_text = f"🏆 TOTAL VICTORIES: {self.win_count} 🏆"
        counter_label = tk.Label(main_frame, text=counter_text, font=counter_font,
                                bg="#0a4a0a", fg="#00FF00")
        counter_label.pack(pady=10)
        
        # Victory praise
        praise_text = get_victory_praise()
        praise_font = tkfont.Font(family="Helvetica", size=16, weight="bold")
        praise_label = tk.Label(main_frame, text=praise_text, font=praise_font,
                               bg="#0a4a0a", fg="#FFFF00", wraplength=550, justify=tk.CENTER)
        praise_label.pack(pady=20)
        
        # Game result
        move_names = {'R': 'Rock', 'P': 'Paper', 'S': 'Scissors'}
        result_font = tkfont.Font(family="Helvetica", size=16)
        result_text = f"Your {move_names[your_move]} beats My {move_names[cpu_move]}!"
        result_label = tk.Label(main_frame, text=result_text, font=result_font,
                               bg="#0a4a0a", fg="#FFFFFF")
        result_label.pack(pady=10)
        
        # Button
        continue_button = tk.Button(main_frame, text="🎮 CONTINUE PLAYING 🎮", 
                                   font=("Helvetica", 14, "bold"), bg="#00AA00", fg="white", 
                                   padx=40, pady=15, command=self.close_window, 
                                   relief="flat", cursor="hand2")
        continue_button.pack(pady=30)
        
        self.start_auto_close(8)
        
    def create_tie_content(self, your_move, cpu_move):
        """Create content for tie window"""
        main_frame = tk.Frame(self.root, bg="#2a2a2a")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        title_font = tkfont.Font(family="Helvetica", size=24, weight="bold")
        title_label = tk.Label(main_frame, text="🤝 TIE GAME! 🤝", 
                              font=title_font, bg="#2a2a2a", fg="#FFAA00")
        title_label.pack(pady=30)
        
        emoji_font = tkfont.Font(family="Apple Color Emoji", size=80)
        emoji_label = tk.Label(main_frame, text="🤝🎯🤝", 
                              font=emoji_font, bg="#2a2a2a")
        emoji_label.pack(pady=20)
        
        move_names = {'R': 'Rock', 'P': 'Paper', 'S': 'Scissors'}
        result_font = tkfont.Font(family="Helvetica", size=16)
        result_text = f"Both chose {move_names[your_move]}!"
        result_label = tk.Label(main_frame, text=result_text, font=result_font,
                               bg="#2a2a2a", fg="#FFFFFF")
        result_label.pack(pady=20)
        
        continue_button = tk.Button(main_frame, text="🔄 PLAY AGAIN 🔄", 
                                   font=("Helvetica", 14, "bold"), bg="#FFAA00", fg="black", 
                                   padx=30, pady=15, command=self.close_window, 
                                   relief="flat", cursor="hand2")
        continue_button.pack(pady=30)
        
        self.start_auto_close(5)
    
    def start_auto_close(self, seconds):
        """Auto-close the window after specified seconds"""
        def countdown():
            for i in range(seconds, 0, -1):
                if self.root and self.root.winfo_exists():
                    self.root.title(f"Auto-close in {i}s...")
                    time.sleep(1)
                else:
                    return
            self.close_window()
        
        threading.Thread(target=countdown, daemon=True).start()
    
    def close_window(self):
        """Close the result window"""
        if self.root:
            self.root.destroy()
            self.root = None
    
    def quit_game(self):
        """Quit the entire game"""
        self.close_window()
        cv2.destroyAllWindows()
        sys.exit()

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

def detect_single_finger(pts, calib, margin=12.0):
    """Detect if only a single finger is extended"""
    if pts is None or calib is None:
        return None
    
    ext = {}
    for f in FINGERS:
        ext[f] = finger_extended_angles(pts, f) >= (calib[f] - margin)
    
    # Check for only thumb extended
    if ext['thumb'] and not ext['index'] and not ext['middle'] and not ext['ring'] and not ext['pinky']:
        return 'thumb_only'
    
    # Check for only index extended
    if not ext['thumb'] and ext['index'] and not ext['middle'] and not ext['ring'] and not ext['pinky']:
        return 'index_only'
    
    return None

def beats(a, b):
    return (a == 'R' and b == 'S') or (a == 'P' and b == 'R') or (a == 'S' and b == 'P')

def name(x):
    return {'R': 'Rock', 'P': 'Paper', 'S': 'Scissors'}.get(x, '?')

# ======================== MAIN ============================
def main():
    open_serial()
    
    # Initialize the result window system
    result_window = GameResultWindow()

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
    
    # Gesture timing variables
    thumb_start_time = None
    index_start_time = None

    print("==============================================")
    print("    ROCK PAPER SCISSORS WITH AI TAUNTS")
    print("==============================================")
    print("Voice feedback enabled - make sure speakers on!")
    print("Lose to hear some savage AI commentary!")
    print("==============================================")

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
                    print("[SUCCESS] Calibration complete! Ready to play!")
            else:
                if len(samples) > 0: samples.pop()

        elif state == READY:
            if pts is not None and calib:
                pose = classify_strict(pts, calib)
                single_finger = detect_single_finger(pts, calib)
                
                # Handle thumb gesture for starting game
                if single_finger == 'thumb_only':
                    if thumb_start_time is None:
                        thumb_start_time = time.time()
                    thumb_duration = time.time() - thumb_start_time
                    cv2.putText(frame, f"Thumb detected: {thumb_duration:.1f}s (2s to start)", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,255), 2); y+=24
                    
                    if thumb_duration >= 2.0:
                        countdown_start = time.time()
                        result_text = ""
                        state = COUNT
                        thumb_start_time = None
                        index_start_time = None
                        print("[GAME] Starting new game!")
                else:
                    thumb_start_time = None
                
                # Handle index gesture for terminating program
                if single_finger == 'index_only':
                    if index_start_time is None:
                        index_start_time = time.time()
                    index_duration = time.time() - index_start_time
                    cv2.putText(frame, f"Index detected: {index_duration:.1f}s (3s to quit)", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,100,100), 2); y+=24
                    
                    if index_duration >= 3.0:
                        print("[EXIT] Terminating program via gesture...")
                        break
                else:
                    index_start_time = None
                
                if pose and single_finger is None:
                    cv2.putText(frame, f"Detected: {name(pose)}", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2); y+=28
            
            cv2.putText(frame, "Thumb (2s) = Start | Index (3s) = Quit | SPACE = Play", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 2); y+=24
            cv2.putText(frame, "Voice responses enabled!", (10,y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,255,255), 2); y+=24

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
                    result_text = "No gesture detected!"
                    print("[ERROR] No gesture detected!")
                elif you == cpu:
                    result_text = f"Tie! You: {name(you)} | CPU: {name(cpu)}"
                    print(f"[TIE] {result_text}")
                    # Show tie window
                    threading.Thread(target=lambda: result_window.show_result("tie", you, cpu), daemon=True).start()
                elif beats(you, cpu):
                    result_text = f"You WIN! You: {name(you)} | CPU: {name(cpu)}"
                    print(f"[WIN] {result_text}")
                    # Show victory window
                    threading.Thread(target=lambda: result_window.show_result("win", you, cpu), daemon=True).start()
                else:
                    result_text = f"You LOSE! You: {name(you)} | CPU: {name(cpu)}"
                    print(f"[LOSS] {result_text}")
                    # Show sarcastic taunt window
                    threading.Thread(target=lambda: result_window.show_result("loss", you, cpu), daemon=True).start()
                    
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
                print("[GAME] Starting new game via spacebar!")
        elif key == ord('c'):
            calib = None
            samples.clear()
            state = CAL
            thumb_start_time = None
            index_start_time = None
            print("[RECAL] Recalibrating hand detection...")
        elif key == ord('m'):
            mode = 'react' if mode == 'fair' else 'fair'
            print(f"[MODE] Changed to: {mode.upper()}")

    hands.close()
    cap.release()
    cv2.destroyAllWindows()
    if ser: ser.close()
    print("[EXIT] Game session ended!")

if __name__ == "__main__":
    main()