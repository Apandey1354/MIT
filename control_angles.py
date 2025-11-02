import serial, time

PORT = "COM9"  # e.g., macOS/Linux: "/dev/tty.usbmodem14101" or "/dev/ttyACM0"
BAUD = 115200

def main():
    with serial.Serial(PORT, BAUD, timeout=1) as ser:
        time.sleep(2)
        print("Type commands:  SET <0> <90>   or   ALL <a0> <a1> <a2> <a3>")
        while True:
            try:
                line = input("> ").strip()
                if not line: 
                    continue
                if line.lower() in ("q","quit","exit"):
                    break
                ser.write((line+"\n").encode())
            except (EOFError, KeyboardInterrupt):
                break

if __name__ == "__main__":
    main()
