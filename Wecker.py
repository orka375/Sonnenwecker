import time
import json
import threading
from datetime import datetime, timedelta
import paho.mqtt.client as mqtt
from smbus2 import SMBus
from gpiozero import Button

I2C_BUS = 1
ADDR = 0x10
bus = SMBus(I2C_BUS)

# -------------------------------------------------------------
# PERSISTENT STORAGE
# -------------------------------------------------------------
ALARM_FILE = "/home/pi/alarm_config.json"

def save_alarm_config(alarm_time_str):
    """Save alarm configuration to file"""
    try:
        data = {"alarm_time": alarm_time_str, "last_updated": datetime.now().isoformat()}
        with open(ALARM_FILE, 'w') as f:
            json.dump(data, f)
        print(f"[STORAGE] Saved alarm: {alarm_time_str}")
    except Exception as e:
        print(f"[STORAGE] Error saving alarm: {e}")

def load_alarm_config():
    """Load alarm configuration from file"""
    try:
        with open(ALARM_FILE, 'r') as f:
            data = json.load(f)
        print(f"[STORAGE] Loaded alarm: {data.get('alarm_time', 'None')}")
        return data.get('alarm_time')
    except FileNotFoundError:
        print("[STORAGE] No saved alarm found")
        return None
    except Exception as e:
        print(f"[STORAGE] Error loading alarm: {e}")
        return None

# Brightness configuration file
BRIGHTNESS_FILE = "/home/pi/brightness_config.json"
default_brightness = 128  # Default 50% brightness

def save_brightness(brightness_value):
    """Save brightness configuration to file"""
    global default_brightness
    try:
        # Validate brightness (0-255)
        brightness_value = max(0, min(255, int(brightness_value)))
        data = {"brightness": brightness_value, "last_updated": datetime.now().isoformat()}
        with open(BRIGHTNESS_FILE, 'w') as f:
            json.dump(data, f)
        default_brightness = brightness_value
        print(f"[STORAGE] Saved brightness: {brightness_value}")
    except Exception as e:
        print(f"[STORAGE] Error saving brightness: {e}")

def load_brightness():
    """Load brightness configuration from file"""
    global default_brightness
    try:
        with open(BRIGHTNESS_FILE, 'r') as f:
            data = json.load(f)
        brightness_value = data.get('brightness', 128)
        default_brightness = brightness_value
        print(f"[STORAGE] Loaded brightness: {brightness_value}")
        return brightness_value
    except FileNotFoundError:
        print("[STORAGE] No saved brightness found, using default")
        return default_brightness
    except Exception as e:
        print(f"[STORAGE] Error loading brightness: {e}")
        return default_brightness

# Fade-in duration configuration file
FADEIN_FILE = "/home/pi/fadein_config.json"
default_fadein_duration = 20  # Default 20 seconds
fadein_value = 20  # Number part
fadein_unit = "seconds"  # Unit part

def save_fadein_config():
    """Save fade-in duration configuration (value + unit) to file"""
    global default_fadein_duration
    try:
        # Convert to seconds
        if fadein_unit.lower() == "minutes":
            seconds = fadein_value * 60
        else:  # default to seconds
            seconds = fadein_value
        
        # Validate duration (1-3600 seconds)
        seconds = max(1, min(3600, int(seconds)))
        
        data = {
            "fadein_value": fadein_value,
            "fadein_unit": fadein_unit,
            "fadein_duration_seconds": seconds,
            "last_updated": datetime.now().isoformat()
        }
        with open(FADEIN_FILE, 'w') as f:
            json.dump(data, f)
        default_fadein_duration = seconds
        print(f"[STORAGE] Saved fade-in duration: {fadein_value} {fadein_unit} ({seconds} seconds)")
    except Exception as e:
        print(f"[STORAGE] Error saving fade-in config: {e}")

def load_fadein_duration():
    """Load fade-in duration configuration from file"""
    global default_fadein_duration, fadein_value, fadein_unit
    try:
        with open(FADEIN_FILE, 'r') as f:
            data = json.load(f)
        fadein_value = data.get('fadein_value', 20)
        fadein_unit = data.get('fadein_unit', 'seconds')
        duration_value = data.get('fadein_duration_seconds', 20)
        default_fadein_duration = duration_value
        print(f"[STORAGE] Loaded fade-in duration: {fadein_value} {fadein_unit} ({duration_value} seconds)")
        return duration_value
    except FileNotFoundError:
        print("[STORAGE] No saved fade-in duration found, using default")
        return default_fadein_duration
    except Exception as e:
        print(f"[STORAGE] Error loading fade-in duration: {e}")
        return default_fadein_duration

# GPIO CONFIGURATION
# Buttons configured with pull_up=True (default for gpiozero)
button_light = Button(19,pull_up=False)  # Toggle all LEDs on/off
button_status = Button(26,pull_up=False)  # Show alarm status

# State variables
leds_on = False
alarm_scheduled = False
alarm_timestamp = None
fadein_thread_active = False  # Track if a fade-in task is running
fadein_thread_lock = threading.Lock()  # Prevent concurrent fade-in tasks

# -------------------------------------------------------------
# LED ORDER CONFIGURATION
# -------------------------------------------------------------

LED_ORDER = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21]

# -------------------------------------------------------------
# I2C send function (given in prompt)
# -------------------------------------------------------------
def send_cmd(cmd):
    print(f"[SEND] {cmd}")
    msg = bytearray(cmd + "\n", "utf-8")
    for byte in msg:
        try:
            bus.write_byte(ADDR, byte)
            time.sleep(0.001)
        except Exception as e:
            print(f"Error sending byte {byte}: {e}")
            time.sleep(0.001)

# -------------------------------------------------------------
# LED ACTIONS
# -------------------------------------------------------------
def clear_leds():
    send_cmd("CLEAR")

def demo_sequence():
    colors = [
        (255,0,0,0,0),
        (0,255,0,0,0),
        (0,0,255,0,0),
        (0,0,0,255,0),
        (0,0,0,0,255),
    ]

    print("[DEMO] Running LED demo")
    for i in range(22):
        r,g,b,ww,cw = colors[i % len(colors)]
        cmd = f"{i},{i},{r},{g},{b},{ww},{cw},255"
        send_cmd(cmd)
        time.sleep(0.15)
    clear_leds()

def demo_sequence_thread():
    thread = threading.Thread(target=demo_sequence, daemon=True)
    thread.start()

def panic_flash():
    print("[PANIC] Flashing all LEDs RED")

    for _ in range(20):  # flash ~10 seconds
        # turn red
        
        send_cmd(f"{0},{21},255,0,0,0,0,255")
        time.sleep(0.25)

        # off
        clear_leds()
        time.sleep(0.25)

def panic_flash_thread():
    thread = threading.Thread(target=panic_flash, daemon=True)
    thread.start()

def gradual_start(final_timestamp):
    global fadein_thread_active
    
    with fadein_thread_lock:
        if fadein_thread_active:
            print("[FINALTIME] Fade-in already running, skipping new request")
            return
        fadein_thread_active = True
    
    try:
        print(f"[FINALTIME] Preparing gradual wake-up until {final_timestamp}")

        now = datetime.now()
        finaltime_dt = datetime.fromtimestamp(final_timestamp)
        start_time = finaltime_dt - timedelta(seconds=default_fadein_duration)

        # Wait until the fade should start
        while datetime.now() < start_time:
            time.sleep(0.5)

        print(f"[FINALTIME] Starting {default_fadein_duration}-second fade-in")

        num_leds = len(LED_ORDER)
        total_duration = default_fadein_duration  # Use configurable duration
        
        # Calculate steps: gradually add more LEDs and increase brightness
        # We'll do num_leds phases, where each phase adds one more LED
        steps_per_phase = 40 // num_leds  # distribute 40 steps across LEDs
        if steps_per_phase < 1:
            steps_per_phase = 1
        
        total_steps = num_leds * steps_per_phase
        step_delay = total_duration / total_steps
        
        current_step = 0
        for phase in range(num_leds):
            # Number of LEDs lit in this phase
            num_lit = phase + 1
            
            for sub_step in range(steps_per_phase):
                current_step += 1
                # Calculate overall progress for brightness
                progress = current_step / total_steps
                max_intensity = int(progress * 255)
                
                # Light up LEDs with gradual brightness
                for i in range(num_lit):
                    led_index = LED_ORDER[i]  # Use the custom LED order
                    # Each LED gets progressively dimmer towards the end of the lit range
                    led_intensity = int(max_intensity * (1 - (i / (num_lit * 2))))
                    if led_intensity < 0:
                        led_intensity = 0
                        
                    # Use warm white (4th parameter)
                    cmd = f"{led_index},{led_index},0,0,0,{led_intensity},0,255"
                    send_cmd(cmd)
                
                time.sleep(step_delay)
        
        # Final state: all LEDs at max warm white
        for led_index in LED_ORDER:
            cmd = f"{led_index},{led_index},0,0,0,255,0,255"
            send_cmd(cmd)

        print("[FINALTIME] Fade-in complete at target time")
    finally:
        fadein_thread_active = False

def gradual_start_thread(final_timestamp):
    global alarm_scheduled, alarm_timestamp
    alarm_scheduled = True
    alarm_timestamp = final_timestamp
    thread = threading.Thread(target=gradual_start, args=(final_timestamp,), daemon=True)
    thread.start()

# -------------------------------------------------------------
# BUTTON HANDLERS
# -------------------------------------------------------------
def toggle_lights():
    global leds_on
    if leds_on:
        clear_leds()
        leds_on = False
        print("[BUTTON] LEDs OFF")
    else:
        # Turn on all LEDs at saved brightness level (warm white)
        cmd = f"0,21,0,0,0,{default_brightness},0,255"
        send_cmd(cmd)
        leds_on = True
        print(f"[BUTTON] LEDs ON (brightness: {default_brightness})")

def show_alarm_status():
    print("[BUTTON] Checking alarm status...")
    last_led_index = LED_ORDER[-1]
    
    if alarm_scheduled:
        # Show green (very dim) on last LED
        cmd = f"{last_led_index},{last_led_index},0,20,0,0,0,255"
        send_cmd(cmd)
        print("[STATUS] Alarm is SET (green)")
    else:
        # Show red (very dim) on last LED
        cmd = f"{last_led_index},{last_led_index},20,0,0,0,0,255"
        send_cmd(cmd)
        print("[STATUS] Alarm NOT set (red)")
    
    # Show for 2 seconds, then clear
    time.sleep(2)
    if not leds_on:  # Only clear if lights aren't manually on
        clear_leds()

def flash_time_code(hours, minutes):
    """Flash LEDs to show time: 10hours (cold white), hours (red), 10min (green), min (blue)"""
    print(f"[FLASH] Showing time code for {hours:02d}:{minutes:02d}")
    
    # Calculate digits
    tens_hours = hours // 10
    ones_hours = hours % 10
    tens_minutes = minutes // 10
    ones_minutes = minutes % 10
    
    brightness = 100  # 50% brightness
    flash_duration = 0.3
    gap_duration = 0.3
    
    # Flash 10-hours in cold white
    for _ in range(tens_hours):
        cmd = f"21,21,0,0,0,0,{brightness},255"
        send_cmd(cmd)
        time.sleep(flash_duration)
        clear_leds()
        time.sleep(gap_duration)
    
    time.sleep(0.5)  # Longer pause between groups
    
    # Flash single hours in red
    for _ in range(ones_hours):
        cmd = f"21,21,{brightness},0,0,0,0,255"
        send_cmd(cmd)
        time.sleep(flash_duration)
        clear_leds()
        time.sleep(gap_duration)
    
    time.sleep(0.5)  # Longer pause between groups
    
    # Flash 10-minutes in green
    for _ in range(tens_minutes):
        cmd = f"21,21,0,{brightness},0,0,0,255"
        send_cmd(cmd)
        time.sleep(flash_duration)
        clear_leds()
        time.sleep(gap_duration)
    
    time.sleep(0.5)  # Longer pause between groups
    
    # Flash single minutes in blue
    for _ in range(ones_minutes):
        cmd = f"21,21,0,0,{brightness},0,0,255"
        send_cmd(cmd)
        time.sleep(flash_duration)
        clear_leds()
        time.sleep(gap_duration)
    
    print("[FLASH] Time code complete")

def toggle_alarm():
    """Toggle alarm on/off using stored time"""
    global alarm_scheduled, alarm_timestamp
    
    if alarm_scheduled:
        # Turn off alarm
        alarm_scheduled = False
        alarm_timestamp = None
        print("[BUTTON] Alarm turned OFF")
    else:
        # Turn on alarm with last stored time
        saved_time = load_alarm_config()
        if saved_time:
            try:
                # Parse time format HH:MM:SS
                time_parts = saved_time.split(":")
                if len(time_parts) == 3:
                    hours, minutes, seconds = map(int, time_parts)
                    target_time = datetime.now().replace(hour=hours, minute=minutes, second=seconds, microsecond=0)
                    # If the time has already passed today, schedule for tomorrow
                    if target_time <= datetime.now():
                        target_time += timedelta(days=1)
                    final_ts = int(target_time.timestamp())
                    print(f"[BUTTON] Alarm turned ON for {target_time}")
                    gradual_start_thread(final_ts)
                    
                    # Flash the time code to show what time was set
                    flash_time_code(hours, minutes)
                else:
                    print("[BUTTON] Invalid stored time format")
            except Exception as e:
                print(f"[BUTTON] Error setting alarm: {e}")
        else:
            print("[BUTTON] No stored alarm time. Set via MQTT first.")
    
    # Show status after toggle
    threading.Thread(target=show_alarm_status, daemon=True).start()

def activate_alarm():
    """Activate alarm when button is pressed (rising edge)"""
    global alarm_scheduled, alarm_timestamp
    
    # Flash green once to indicate activation
    cmd = f"0,21,0,128,0,0,0,255"
    send_cmd(cmd)
    time.sleep(0.3)
    clear_leds()
    
    # Turn on alarm with last stored time
    saved_time = load_alarm_config()
    if saved_time:
        try:
            # Parse time format HH:MM:SS
            time_parts = saved_time.split(":")
            if len(time_parts) == 3:
                hours, minutes, seconds = map(int, time_parts)
                target_time = datetime.now().replace(hour=hours, minute=minutes, second=seconds, microsecond=0)
                # If the time has already passed today, schedule for tomorrow
                if target_time <= datetime.now():
                    target_time += timedelta(days=1)
                final_ts = int(target_time.timestamp())
                print(f"[BUTTON] Alarm activated for {target_time}")
                gradual_start_thread(final_ts)
                
                # Flash the time code to show what time was set
                time.sleep(0.5)
                flash_time_code(hours, minutes)
            else:
                print("[BUTTON] Invalid stored time format")
        except Exception as e:
            print(f"[BUTTON] Error activating alarm: {e}")
    else:
        print("[BUTTON] No stored alarm time. Set via MQTT first.")

def deactivate_alarm():
    """Deactivate alarm when button is released (falling edge)"""
    global alarm_scheduled, alarm_timestamp
    
    # Flash red once to indicate deactivation
    cmd = f"0,21,128,0,0,0,0,255"
    send_cmd(cmd)
    time.sleep(0.3)
    clear_leds()
    
    # Turn off alarm
    alarm_scheduled = False
    alarm_timestamp = None
    print("[BUTTON] Alarm deactivated")

def button_light_pressed():
    toggle_lights()

# Set up button event handlers

button_light.when_activated = button_light_pressed
button_light.when_deactivated = button_light_pressed

button_status.when_activated = activate_alarm
button_status.when_deactivated = deactivate_alarm
print("[GPIO] Button handlers configured")

# -------------------------------------------------------------
# MQTT CALLBACKS
# -------------------------------------------------------------
def on_connect(client, userdata, flags, rc):
    print("MQTT connected with code", rc)
    client.subscribe("wecker/#")

def on_message(client, userdata, msg):
    topic = msg.topic
    payload = msg.payload.decode()
    print(f"[MQTT] {topic} → {payload}")

    if topic == "wecker/demo":
        demo_sequence_thread()

    elif topic == "wecker/panic":
        panic_flash_thread()

    elif topic == "wecker/clear":
        global alarm_scheduled, alarm_timestamp, leds_on
        clear_leds()
        alarm_scheduled = False
        alarm_timestamp = None
        leds_on = False

    elif topic == "wecker/finaltime":
        try:
            # Parse time format HH:MM:SS
            time_parts = payload.split(":")
            if len(time_parts) == 3:
                hours, minutes, seconds = map(int, time_parts)
                # Create datetime for today with the specified time
                target_time = datetime.now().replace(hour=hours, minute=minutes, second=seconds, microsecond=0)
                # If the time has already passed today, schedule for tomorrow
                if target_time <= datetime.now():
                    target_time += timedelta(days=1)
                final_ts = int(target_time.timestamp())
                print(f"[FINALTIME] Scheduled for {target_time}")
                # Save the alarm time to file
                save_alarm_config(payload)
                gradual_start_thread(final_ts)
            else:
                # Fallback: try parsing as UNIX timestamp
                final_ts = int(payload)
                gradual_start_thread(final_ts)
        except ValueError:
            print("[ERROR] finaltime payload must be HH:MM:SS or UNIX timestamp")

    elif topic == "wecker/brightness":
        try:
            brightness = int(payload)
            save_brightness(brightness)
            print(f"[BRIGHTNESS] Set to {brightness}")
        except ValueError:
            print("[ERROR] brightness payload must be a number (0-255)")

    elif topic == "wecker/fadein_value":
        try:
            global fadein_value
            fadein_value = int(payload)
            save_fadein_config()
            print(f"[FADEIN] Value set to {fadein_value}")
        except ValueError:
            print("[ERROR] fadein_value payload must be a number")

    elif topic == "wecker/fadein_unit":
        try:
            global fadein_unit
            unit = payload.lower().strip()
            if unit in ["seconds", "minutes"]:
                fadein_unit = unit
                save_fadein_config()
                print(f"[FADEIN] Unit set to {fadein_unit}")
            else:
                print("[ERROR] fadein_unit must be 'seconds' or 'minutes'")
        except Exception as e:
            print(f"[ERROR] Error setting fadein_unit: {e}")

# -------------------------------------------------------------
# MAIN
# -------------------------------------------------------------
# Load saved configuration on startup
load_brightness()
load_fadein_duration()

client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message

client.connect("localhost", 1883, 60)

print("Listening for MQTT messages and button presses...")
client.loop_forever()
