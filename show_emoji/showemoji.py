#!/usr/bin/env python3
"""
Emoji display system with Firebase integration and text-to-speech functionality.
"""

import tkinter as tk
import os
import json
import glob
import threading
from typing import Optional
from PIL import Image, ImageTk
from screeninfo import get_monitors

# Optional Firebase imports (handled gracefully if not installed)
try:
    import firebase_admin
    from firebase_admin import credentials, db
except Exception:
    firebase_admin = None
    credentials = None
    db = None

# Optional dotenv import to support .env files transparently
try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None

# Optional pyttsx3 import for text-to-speech
try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

def _script_dir() -> str:
    return os.path.dirname(os.path.abspath(__file__))

# Load .env early if available
if load_dotenv is not None:
    try:
        load_dotenv(os.path.join(_script_dir(), ".env"))
    except Exception:
        pass

def fetch_emoji_text_from_firebase(db_key: str = "emoji/currentText") -> Optional[str]:
    """Read a simple string text from Realtime Database at the given key path."""
    if not init_firebase_if_possible():
        return None
    try:
        ref = db.reference(db_key)
        value = ref.get()
        if isinstance(value, str) and value.strip():
            return value.strip()
        return None
    except Exception:
        return None

class MinimalGifDisplay:
    def __init__(self, gif_path, target_monitor_index=1, initial_name: Optional[str] = None):
        self.root = tk.Tk()
        self.gif_path = gif_path
        self.target_monitor_index = target_monitor_index
        self.current_name = initial_name
        self.current_text = None

        self.gif_frames = []
        self.current_frame = 0
        self.gif_loaded = False

        self.width = None
        self.height = None

        # Initialize text-to-speech engine
        self.tts_engine = None
        self.init_tts()

        self.setup_window()
        self.load_gif()
        self.start_animation()
        # start watcher for name/text changes
        self.schedule_name_watch()

    def _get_monitor_by_index(self, idx):
        mons = get_monitors()
        if len(mons) > idx:
            return mons[idx]
        # fallback: try a non-primary monitor
        non_primary = [m for m in mons if not getattr(m, "is_primary", False)]
        if non_primary:
            return non_primary[0]
        # final fallback: primary (single display)
        return mons[0]

    def setup_window(self):
        mon = self._get_monitor_by_index(self.target_monitor_index)

        self.root.overrideredirect(False)
        self.root.attributes('-fullscreen', False)
        self.root.title("Emoji Display - Screen 2")

        geometry = f"{mon.width}x{mon.height}+{mon.x}+{mon.y}"
        self.root.geometry(geometry)

        # Maximize on that monitor (works on Windows/Linux; macOS behavior may vary)
        self.root.state('zoomed')

        self.root.configure(bg='black')
        self.width, self.height = mon.width, mon.height

        self.root.bind('<Escape>', lambda e: self.root.quit())

        # GIF label positioned higher to make room for text
        self.gif_label = tk.Label(self.root, bg='black')
        self.gif_label.place(relx=0.5, rely=0.35, anchor='center')

        # Create a frame for better text layout
        self.text_frame = tk.Frame(self.root, bg='black')
        self.text_frame.place(relx=0.5, rely=0.75, anchor='center', 
                             width=int(self.width * 0.8), height=int(self.height * 0.25))

        # Calculate appropriate font size based on screen resolution
        base_font_size = max(16, min(48, self.width // 40))
        
        # Main text label with wrapping
        self.text_label = tk.Label(
            self.text_frame, 
            bg='black', 
            fg='white', 
            font=('Arial', base_font_size, 'normal'),
            wraplength=int(self.width * 0.75),  # Wrap at 75% of screen width
            justify='center',  # Center justify the text
            anchor='center'
        )
        self.text_label.pack(expand=True, fill='both')

    def init_tts(self):
        """Initialize the text-to-speech engine with optimal settings."""
        if pyttsx3 is None:
            print("pyttsx3 not available - text-to-speech disabled")
            return
        
        try:
            self.tts_engine = pyttsx3.init()
            
            # Configure voice settings
            voices = self.tts_engine.getProperty('voices')
            if voices:
                # Try to find a good voice (prefer female voices for friendlier sound)
                female_voices = [v for v in voices if 'female' in v.name.lower() or 'woman' in v.name.lower()]
                if female_voices:
                    self.tts_engine.setProperty('voice', female_voices[0].id)
                else:
                    self.tts_engine.setProperty('voice', voices[0].id)
            
            # Set speech rate (slower for better clarity)
            self.tts_engine.setProperty('rate', 160)  # Default is usually 200
            
            # Set volume
            self.tts_engine.setProperty('volume', 0.8)  # 80% volume
            
            print("✓ Text-to-speech initialized successfully")
            
        except Exception as e:
            print(f"Failed to initialize text-to-speech: {e}")
            self.tts_engine = None

    def speak_text(self, text):
        """Speak the given text in a separate thread to avoid blocking the GUI."""
        if not self.tts_engine or not text or not text.strip():
            return
        
        def speak_in_thread():
            try:
                # Clean the text for better speech
                clean_text = text.replace('!', '.').replace('?', '.')
                print(f"🔊 Speaking: {clean_text}")
                self.tts_engine.say(clean_text)
                self.tts_engine.runAndWait()
            except Exception as e:
                print(f"Error in text-to-speech: {e}")
        
        # Run TTS in a separate thread to avoid blocking the GUI
        tts_thread = threading.Thread(target=speak_in_thread, daemon=True)
        tts_thread.start()

    def load_gif(self):
        if not os.path.exists(self.gif_path):
            print(f"GIF not found: {self.gif_path}")
            return
        try:
            # clear prior frames
            self.gif_frames = []
            self.current_frame = 0

            gif_image = Image.open(self.gif_path)
            # Adjust GIF size to leave more room for text
            display_size = min(self.width, self.height) // 3

            frame_index = 0
            while True:
                try:
                    frame = gif_image.copy().convert("RGBA")
                    frame = frame.resize((display_size, display_size), Image.Resampling.LANCZOS)
                    self.gif_frames.append(ImageTk.PhotoImage(frame))
                    frame_index += 1
                    gif_image.seek(frame_index)
                except EOFError:
                    break

            if self.gif_frames:
                self.gif_loaded = True
                print(f"Loaded {len(self.gif_frames)} frames")
            else:
                print("Failed to load GIF frames")
        except Exception as e:
            print(f"Error loading GIF: {e}")

    def animate_gif(self):
        if not (self.gif_loaded and self.gif_frames):
            return
        self.gif_label.config(image=self.gif_frames[self.current_frame])
        self.current_frame = (self.current_frame + 1) % len(self.gif_frames)
        self.root.after(100, self.animate_gif)

    def start_animation(self):
        if self.gif_loaded:
            self.animate_gif()

    def schedule_name_watch(self):
        # poll every second
        self.root.after(1000, self._watch_name_once)

    def update_text_display(self, text, speak=False):
        """Update the text display with smart formatting and optional speech."""
        if not text:
            self.text_label.config(text="")
            return

        # Calculate optimal font size based on text length
        text_length = len(text)
        base_font_size = max(16, min(48, self.width // 40))
        
        if text_length > 100:
            font_size = max(16, int(base_font_size * 0.7))
        elif text_length > 50:
            font_size = max(20, int(base_font_size * 0.85))
        else:
            font_size = base_font_size

        # Update font and text
        self.text_label.config(
            text=text,
            font=('Arial', font_size, 'normal'),
            wraplength=int(self.width * 0.75)
        )
        
        # Speak the text if requested
        if speak:
            self.speak_text(text)

    def _watch_name_once(self):
        try:
            name = fetch_emoji_name_from_firebase() or read_recent_name() or self.current_name
            text = fetch_emoji_text_from_firebase() or ""
            
            if text != self.current_text:
                text_changed = self.current_text is not None  # Don't speak on first load
                self.current_text = text
                self.update_text_display(self.current_text, speak=text_changed)
                
            if name and name != self.current_name:
                new_path = resolve_gif_path_for_name(name)
                if new_path and os.path.abspath(new_path) != os.path.abspath(self.gif_path):
                    persist_recent_name(name)
                    self.current_name = name
                    self.gif_path = new_path
                    self.load_gif()
        except Exception as e:
            print(f"Error in watch: {e}")
        finally:
            self.schedule_name_watch()


# -----------------------------
# Firebase + name resolution
# -----------------------------

def _emojis_dir() -> str:
    # Emojis assumed to live alongside this script
    return _script_dir()

def _recent_name_path() -> str:
    return os.path.join(_emojis_dir(), "recent_emoji_name.txt")

def init_firebase_if_possible() -> bool:
    """Initialize Firebase Admin SDK if available. Returns True if initialized/usable."""
    if firebase_admin is None:
        return False
    if firebase_admin._apps:
        return True

    # Load configuration
    service_account_path = os.environ.get("FIREBASE_SERVICE_ACCOUNT", os.path.join(_script_dir(), "serviceAccount.json"))
    database_url = os.environ.get("FIREBASE_DATABASE_URL", "")

    if not os.path.exists(service_account_path) or not database_url:
        return False

    try:
        cred = credentials.Certificate(service_account_path)
        firebase_admin.initialize_app(cred, {"databaseURL": database_url})
        return True
    except Exception:
        return False

def fetch_emoji_name_from_firebase(db_key: str = "emoji/currentName") -> Optional[str]:
    """Read a simple string name from Realtime Database at the given key path."""
    if not init_firebase_if_possible():
        return None
    try:
        ref = db.reference(db_key)
        value = ref.get()
        if isinstance(value, str) and value.strip():
            return value.strip()
        return None
    except Exception:
        return None

def read_recent_name() -> Optional[str]:
    try:
        path = _recent_name_path()
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                name = f.read().strip()
                return name if name else None
        return None
    except Exception:
        return None

def persist_recent_name(name: str) -> None:
    try:
        with open(_recent_name_path(), "w", encoding="utf-8") as f:
            f.write(name)
    except Exception:
        pass

def resolve_gif_path_for_name(name: str) -> Optional[str]:
    """Try to find a GIF file matching the emoji name in the emojis directory.
    Order of preference:
    1) Exact case-sensitive match: name.gif
    2) Exact case-insensitive match among files
    3) Any file starting with name and ending with .gif (case-insensitive), newest first
    """
    dir_path = _emojis_dir()
    # 1) exact
    exact = os.path.join(dir_path, f"{name}.gif")
    if os.path.exists(exact):
        return exact

    # 2) case-insensitive exact
    try:
        candidates = [p for p in glob.glob(os.path.join(dir_path, "*.gif")) if os.path.basename(p).lower() == f"{name.lower()}.gif"]
        if candidates:
            return candidates[0]
    except Exception:
        pass

    # 3) prefix-based search
    try:
        prefix_candidates = [p for p in glob.glob(os.path.join(dir_path, "*.gif")) if os.path.basename(p).lower().startswith(name.lower())]
        if prefix_candidates:
            prefix_candidates.sort(key=lambda p: os.path.getmtime(p), reverse=True)
            return prefix_candidates[0]
    except Exception:
        pass

    return None

def main():
    # Determine emoji name
    name = fetch_emoji_name_from_firebase() or read_recent_name() or "angry"
    gif_path = resolve_gif_path_for_name(name) or resolve_gif_path_for_name("angry")
    if not gif_path:
        print("No matching GIF found. Place '<name>.gif' next to this script.")
        return

    # persist last used name
    persist_recent_name(name)

    try:
        app = MinimalGifDisplay(gif_path, target_monitor_index=1, initial_name=name)  # 1 = second monitor
        app.root.mainloop()
    except ImportError as e:
        print("Missing package:", e)
        print("Install with: pip install screeninfo pillow firebase-admin pyttsx3")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()