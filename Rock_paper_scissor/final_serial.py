import time
import serial

PORT = "COM9"
BAUD = 115200

cmd = "n"  # or "p", "s", "n", "i"

with serial.Serial(PORT, BAUD, timeout=1) as ser:
    # give Arduino time to reset after the port opens
    time.sleep(2.0)
    # clear any boot messages
    ser.reset_input_buffer()

    # send the command + newline so readStringUntil('\n') completes
    ser.write((cmd + "\n").encode("ascii"))
    ser.flush()

    # (optional) read Arduino's response line
    line = ser.readline().decode(errors="ignore").strip()
    print("Arduino:", line)
