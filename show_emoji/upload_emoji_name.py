#!/usr/bin/env python3
import tkinter as tk
import os, glob, threading
from typing import Optional
from PIL import Image, ImageTk
from screeninfo import get_monitors
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, firestore
import pyttsx3

# ------------------------
# Firebase initialization
# ------------------------
def init_firestore():
    if not firebase_admin._apps:
        cred = credentials.Certificate("file.json")  # your Firestore service account
        firebase_admin.initialize_app(cred)
    return firestore.client()

db = init_firestore()

# ------------------------
# Utility functions
# ------------------------
def _script_dir() -> str:
    return os.path.dirname(os.path.abspath(__file__))

def resolve_gif_path_for_name(name: str) -> Optional[str]:
    dir_path = _script_dir()
    exact = os.path.join(dir_path, f"{name}.gif")
    if os.path.exists(exact):
        return exact
    candidates = [p for p in glob.glob(os.path.join(dir_path, "*.gif")) if os.path.basename(p).lower().startswith(name.lower())]
    if candidates:
        candidates.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        return candidates[0]
    return None

# ------------------------
# Main GUI class
# ------------------------
class MinimalGifDisplay:
    def __init__(self, gif_path, target_monitor_index=1):
        self.root = tk.Tk()
        self.gif_path = gif_path
        self.target_monitor_index = target_monitor_index
        self.current_text = None

        self.gif_frames = []
        self.current_frame = 0
        self.gif_loaded = False
        self.width = None
        self.height = None

        # Init TTS
        self.tts_engine = self.init_tts()

        self.setup_window()
        self.load_gif()
        self.start_animation()

        # Firestore listener
        self.listen_to_firestore()

    def _get_monitor_by_index(self, idx):
        mons = get_monitors()
        return mons[idx] if idx < len(mons) else mons[0]

    def setup_window(self):
        mon = self._get_monitor_by_index(self.target_monitor_index)
        self.root.overrideredirect(False)
        self.root.title("Emoji Display - Screen 2")

        geometry = f"{mon.width}x{mon.height}+{mon.x}+{mon.y}"
        self.root.geometry(geometry)
        self.root.configure(bg='black')

        self.width, self.height = mon.width, mon.height
        self.root.bind('<Escape>', lambda e: self.root.quit())

        # Display areas
        self.gif_label = tk.Label(self.root, bg='black')
        self.gif_label.place(relx=0.5, rely=0.35, anchor='center')

        self.text_label = tk.Label(self.root, bg='black', fg='white',
                                   font=('Arial', 32, 'normal'),
                                   wraplength=int(self.width*0.75),
                                   justify='center')
        self.text_label.place(relx=0.5, rely=0.75, anchor='center')

    def init_tts(self):
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 160)
            engine.setProperty('volume', 0.9)
            return engine
        except Exception as e:
            print("TTS init failed:", e)
            return None

    def speak_text(self, text):
        if not self.tts_engine or not text: return
        def _speak():
            self.tts_engine.say(text)
            self.tts_engine.runAndWait()
        threading.Thread(target=_speak, daemon=True).start()

    def load_gif(self):
        if not os.path.exists(self.gif_path): return
        self.gif_frames = []
        self.current_frame = 0
        gif_image = Image.open(self.gif_path)
        size = min(self.width, self.height) // 3
        while True:
            try:
                frame = gif_image.copy().convert("RGBA")
                frame = frame.resize((size, size), Image.Resampling.LANCZOS)
                self.gif_frames.append(ImageTk.PhotoImage(frame))
                gif_image.seek(len(self.gif_frames))
            except EOFError:
                break
        self.gif_loaded = bool(self.gif_frames)

    def animate_gif(self):
        if not self.gif_loaded: return
        self.gif_label.config(image=self.gif_frames[self.current_frame])
        self.current_frame = (self.current_frame + 1) % len(self.gif_frames)
        self.root.after(100, self.animate_gif)

    def start_animation(self):
        if self.gif_loaded:
            self.animate_gif()

    def update_display(self, text, emoji_name):
        # Update text
        self.text_label.config(text=text)
        if text != self.current_text:
            self.current_text = text
            self.speak_text(text)

        # Update emoji
        new_path = resolve_gif_path_for_name(emoji_name)
        if new_path and os.path.abspath(new_path) != os.path.abspath(self.gif_path):
            self.gif_path = new_path
            self.load_gif()

    def listen_to_firestore(self):
        doc_ref = db.collection("soil_data").document("emoji_response")

        def on_snapshot(doc_snapshot, changes, read_time):
            for doc in doc_snapshot:
                data = doc.to_dict()
                if not data: continue
                text = data.get("response", "")
                emoji = data.get("emoji", "angry")
                print("Firestore update:", text, emoji)
                self.update_display(text, emoji)

        doc_ref.on_snapshot(on_snapshot)

# ------------------------
# Main entrypoint
# ------------------------
def main():
    gif_path = resolve_gif_path_for_name("angry") or ""
    app = MinimalGifDisplay(gif_path, target_monitor_index=1)
    app.root.mainloop()

if __name__ == "__main__":
    main()
