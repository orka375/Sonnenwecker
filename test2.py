import serial
import time

# ----------------- CONFIG -----------------
SERIAL_PORT = "/dev/serial0"  # UART on GPIO14/15
SERIAL_BAUD = 115200
LED_COUNT = 10                # Number of LEDs to test
BRIGHTNESS = 128              # 0-255 brightness
# ------------------------------------------

# Open UART
arduino = serial.Serial(SERIAL_PORT, SERIAL_BAUD, timeout=1)
time.sleep(2)  # Give Arduino time to reset

def send_command(command, max_retries=3):
    """Send command to Arduino with retry logic."""
    for attempt in range(max_retries):
        try:
            arduino.write((command + "\n").encode('utf-8'))
            return True
        except Exception as e:
            print(f"Attempt {attempt + 1} failed: {e}")
            if attempt < max_retries - 1:
                time.sleep(0.5)
            else:
                print(f"Failed to send command after {max_retries} attempts")
                return False

# Test colors: R,G,B,WW,CW
colors = [
    (255, 0, 0, 0, 0),   # Red
    (0, 255, 0, 0, 0),   # Green
    (0, 0, 255, 0, 0),   # Blue
    (0, 0, 0, 255, 0),   # Warm White
    (0, 0, 0, 0, 255),   # Cold White
]

print("Starting LED test over UART (GPIO14/15)...")

for i in range(LED_COUNT):
    color = colors[i % len(colors)]
    command = f"{i},{i},{color[0]},{color[1]},{color[2]},{color[3]},{color[4]},{BRIGHTNESS}"

    print("Sending:", command)
    send_command(command)

    time.sleep(0.2)  # Slight delay

time.sleep(2)
send_command("CLEAR")
print("LED test completed. Cleared all LEDs.")