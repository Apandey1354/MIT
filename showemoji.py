import tkinter as tk
import os
from PIL import Image, ImageTk
from screeninfo import get_monitors

class MinimalGifDisplay:
    def __init__(self, gif_path, target_monitor_index=1):
        self.root = tk.Tk()
        self.gif_path = gif_path
        self.target_monitor_index = target_monitor_index

        self.gif_frames = []
        self.current_frame = 0
        self.gif_loaded = False

        self.width = None
        self.height = None

        self.setup_window()
        self.load_gif()
        self.start_animation()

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

        self.gif_label = tk.Label(self.root, bg='black')
        self.gif_label.place(relx=0.5, rely=0.5, anchor='center')

    def load_gif(self):
        if not os.path.exists(self.gif_path):
            print(f"GIF not found: {self.gif_path}")
            return
        try:
            gif_image = Image.open(self.gif_path)
            display_size = min(self.width, self.height) // 2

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

def main():
    gif_path = "angry.gif"
    if not os.path.exists(gif_path):
        print(f"Please update gif_path to your actual GIF file")
        print(f"Current path: {gif_path}")
        return

    try:
        app = MinimalGifDisplay(gif_path, target_monitor_index=1)  # 1 = second monitor
        app.root.mainloop()
    except ImportError as e:
        print("Missing package:", e)
        print("Install with: pip install screeninfo pillow")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
