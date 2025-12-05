import paho.mqtt.client as mqtt
import serial
import time

# ----------------- CONFIG -----------------
MQTT_BROKER = "localhost"    # Mosquitto broker running on the Pi
MQTT_PORT = 1883
MQTT_TOPIC = "led/control"

SERIAL_PORT = "/dev/ttyUSB0"  # GPIO-connected Arduino (via USB)
SERIAL_BAUD = 115200
# ------------------------------------------

# Connect to Arduino over serial
arduino = serial.Serial(SERIAL_PORT, SERIAL_BAUD, timeout=1)
time.sleep(2)  # Give Arduino time to reset

def on_connect(client, userdata, flags, rc):
    print("Connected to MQTT broker with result code "+str(rc))
    client.subscribe(MQTT_TOPIC)

def on_message(client, userdata, msg):
    try:
        # Payload expected as CSV: index,R,G,B,WW,CW,brightness
        command = msg.payload.decode('utf-8').strip()
        print(f"Received command: {command}")
        arduino.write((command + "\n").encode('utf-8'))
    except Exception as e:
        print(f"Error processing message: {e}")

# Set up MQTT client
client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message
client.connect(MQTT_BROKER, MQTT_PORT, 60)

# ----------------- EXAMPLE RUN -----------------
def send_test_led():
    """
    Example: Set LED 0 to full R,G,B, WW, CW and 50% brightness.
    """
    led_index = 0
    r, g, b, ww, cw = 255, 128, 64, 200, 100
    brightness = 128  # 0-255
    command = f"{led_index},{r},{g},{b},{ww},{cw},{brightness}"
    print(f"Sending test LED command: {command}")
    arduino.write((command + "\n").encode('utf-8'))
    time.sleep(2)  # Wait for command to be processed

# Send example once on startup
send_test_led()

# Start MQTT loop (will continue running)
client.loop_forever()
