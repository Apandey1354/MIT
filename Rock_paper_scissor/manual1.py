# rps_send.py
import argparse, time
import serial
from serial.tools import list_ports
import math

DEFAULT_BAUD = 115200
FALLBACK_PORT = "COM9"  

ALIASES = {
    "r":"rock", "p":"paper", "s":"scissors", "n":"neutral",
    "rock":"rock", "paper":"paper", "scissors":"scissors", "neutral":"neutral",
    "i":"i", "id":"i"  # identify
}

def autodetect_port(preferred=None):
    if preferred:
        return preferred
    ports = list(list_ports.comports())
    # Prefer boards that look like Arduino/USB-serial bridges
    for p in ports:
        d = (p.description or "").lower()
        if any(k in d for k in ("arduino", "ch340", "silabs", "usb serial")):
            return p.device
    return ports[0].device if ports else FALLBACK_PORT

def send_command(cmd, port=None, baud=DEFAULT_BAUD):
    cmd = ALIASES.get(cmd.lower())
    if not cmd:
        raise SystemExit("Command must be one of: n/r/p/s/i or neutral/rock/paper/scissors")

    dev = autodetect_port(port)
    print(f"Using port: {dev} @ {baud}")
    with serial.Serial(dev, baud, timeout=2) as ser:
        # Many Arduinos reset on open — give them a moment
        time.sleep(1.8)
        ser.write((cmd + "\n").encode("utf-8"))
        ser.flush()

        # Read a couple lines (e.g., "OK paper", "CMD ...")
        t0 = time.time()
        while time.time() - t0 < 2.5:
            line = ser.readline().decode("utf-8", "ignore").strip()
            if line:
                print("Arduino:", line)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("command", help="n/r/p/s/i or neutral/rock/paper/scissors")
    ap.add_argument("--port", help="e.g., COM9 or /dev/ttyACM0")
    ap.add_argument("--baud", type=int, default=DEFAULT_BAUD)
    args = ap.parse_args()
    send_command(args.command, port=args.port, baud=args.baud)
