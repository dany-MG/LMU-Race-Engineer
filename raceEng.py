import asyncio
import numpy as np
import json as jsn
import psutil
from collections import deque
import time
import ollama as olm
import queue as q
import sounddevice as sd
import edge_tts
from faster_whisper import WhisperModel
import pygame
import keyboard
import os
import tempfile

# ==========================================
# INITIALIZATION
# ==========================================
pygame.mixer.init()
print("Loading transcription brain (Whisper tiny)...")
whisper_model = WhisperModel("tiny", device="cpu", compute_type="int8")
print("Voice model loaded.")
audio_queue = q.Queue()

# --- SHARED CAR STATE ---
car_state = {
    "driverName": "Unknown Driver",
    "throttle": 0.0,
    "brake": 0.0,
    "steering": 0.0,
    "speedKmh": 0,
    "gear": 0,
    "rpm": 0,
    "fuel": 0.0,
    "tires": [0, 0, 0, 0],
    "track": "Unknown",
    "lap": 0,
    "place": 0,
    "bestLap": 0.0,
    "lastLap": 0.0,
    "trackTemp": 0.0,
    "ambientTemp": 0.0,
    "raining": 0.0,
    "timeBehindNext": 0.0,
    "timeBehindLeader": 0.0,
    "countLapFlag" : 2,
    "carFinishStatus": 0,
    "darkCloud" : 0.0,
    "ambientTemp" : 0.0,
    "pitState" : 0,
}

# --- AI CONFIGURATION ---
client = olm.Client()
model_context = (
    "You are a Race Engineer on the radio with the driver DURING THE RACE. "
    "CONTEXT: You are speaking DIRECTLY TO THE DRIVER while they are driving. "
    "YOUR AUDIENCE: The DRIVER of the vehicle, NOT a mechanic. "
    "STYLE: Urgent, professional, PURE COMMAND. Short sentences. "
    "REMEMBER: Only give instructions the driver CAN DO WHILE DRIVING. "
    "Maximum 15 words. "
    "MANDATORY FORMAT: A SINGLE SENTENCE. "
    "NO LISTS. ONLY EXACT DATA AND ONE ACTION."
)
ai_model = "llama3.2:3b"

# --- GAME CONSTANTS ---
GAME_PROCESS_NAME = "Le Mans Ultimate"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TELEMETRY_EXE = os.path.join(BASE_DIR, "telemetry.exe")

# --- FILTER BUFFERS ---
tyre_fl_buf = deque(maxlen=10)
tyre_fr_buf = deque(maxlen=10)
tyre_rl_buf = deque(maxlen=10)
tyre_rr_buf = deque(maxlen=10)

# ==========================================
# HELPER FUNCTIONS & RADIO
# ==========================================
def get_game_pid(process_name):
    for proc in psutil.process_iter(['pid', 'name']):
        if proc.info['name'] and process_name.lower() in proc.info['name'].lower():
            return proc.info['pid']
    return None

def audio_callback(indata, frames, time, status):
    if status:
        print(status)
    audio_queue.put(indata.copy())

async def speak(text):
    print(f"[Race Engineer]: {text}\n")
    voice = "en-US-SteffanNeural" # English voice

    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
        output_file = fp.name

    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_file)

    pygame.mixer.music.load(output_file)
    pygame.mixer.music.play()

    while(pygame.mixer.music.get_busy()):
        await asyncio.sleep(0.1)

    pygame.mixer.music.unload()
    if os.path.exists(output_file):
        os.remove(output_file)

async def ptt():
    ptt_key = "]" # Change this to your desired PTT key 
    while not keyboard.is_pressed(ptt_key):
        await asyncio.sleep(0.05)

    print("\n[RADIO OPEN] Listening...")

    with sd.InputStream(samplerate=16000, channels=1, dtype='float32', callback=audio_callback):
        while keyboard.is_pressed(ptt_key):
            await asyncio.sleep(0.05)
            
    print("[RADIO CLOSED] Processing...")

    audio_data = []
    while not audio_queue.empty():
        audio_data.append(audio_queue.get())

    if audio_data:
        return np.concatenate(audio_data).flatten()
    return None

async def radio_listener():
    while 1:
        audio = await ptt()
        if audio is not None and len(audio) > 0:
            # Set STT to English
            segments, _ = whisper_model.transcribe(audio, beam_size=1, language="en")
            text = " ".join([segment.text for segment in segments]).strip()
            if text:
                print(f"[You]: {text}")
                asyncio.create_task(handle_voice_query(text))


# ==========================================
# AI & TELEMETRY LOGIC
# ==========================================
async def call_ai_model(context_data):
    """Handles automatic car alerts"""
    print(f"[Transmitting Alert to AI]: {context_data}")
    try:
        response = await asyncio.to_thread(
            olm.chat, 
            model = ai_model, 
            messages = [
                {'role': 'system', 'content': model_context},
                {'role': 'user', 'content': context_data},
            ],
            options={'temperature': 0.2, 'num_predict': 25, 'top_p': 0.2}
        )
        instruction = response['message']['content'].strip().replace('"', '')
        await speak(instruction)

    except Exception as e:
        print(f"Error calling AI model: {e}\n")

async def handle_voice_query(user_text):
    """Handles driver PTT questions"""
    context_data = (
        f"Driver's name: {car_state['driverName']}\n"
        f"Driver's question: '{user_text}'\n\n"
        "=== LIVE TELEMETRY ===\n"
        f"- Fuel Remaining: {car_state['fuel']:.1f}L\n"
        f"- Position: P{car_state['place']}\n"
        f"- Lap: {car_state['lap']}\n"
        f"- Speed: {car_state['speedKmh']} km/h\n"
        f"- Gear: {car_state['gear']}\n"
        f"- RPM: {car_state['rpm']}\n"
        f"- Tires (FL, FR, RL, RR): {car_state['tires']} °C\n"
        f"- Track Temp: {car_state['trackTemp']:.1f} °C\n"
        f"- Ambient Temp: {car_state['ambientTemp']:.1f} °C\n"
        f"- Rain: {car_state['raining']*100:.0f}%\n"
        f"- Clouds: {car_state['darkCloud']*100:.0f}%\n"
        f"- Best Lap: {car_state['bestLap']:.1f} s\n"
        f"- Last Lap: {car_state['lastLap']:.1f} s\n\n"
        "Answer the driver's question directly based on this data. DO NOT calculate, estimate, or invent data."
    )
    try:
        response = await asyncio.to_thread(
            olm.chat, 
            model=ai_model, 
            messages=[
                {'role': 'system', 'content': model_context},
                {'role': 'user', 'content': context_data},
            ],
            options={'temperature': 0.1, 'num_predict': 35, 'top_p': 0.2}
        )
        instruction = response['message']['content'].strip().replace('"', '')
        await speak(instruction)
    except Exception as e:
        print(f"Error handling voice query: {e}\n")


# ==========================================
# MAIN LOOP
# ==========================================
async def main():
    print("Initilizing AI Racing Engineer...\n")

    lmu_pid = get_game_pid(GAME_PROCESS_NAME)

    if not lmu_pid:
        print(f"LMU process not found. Please start the game and try again.\n")
        return
    
    print(f"LMU found. PID: {lmu_pid}. Starting telemetry access...\n")

    process = await asyncio.create_subprocess_exec(
        TELEMETRY_EXE, 
        str(lmu_pid), 
        stdout=asyncio.subprocess.PIPE, 
        stderr=asyncio.subprocess.PIPE
    )

    print("Telemetry access started. Listening for data...\n")
    
    asyncio.create_task(radio_listener())
    await speak("Race engineer online. Radio check complete.")

    last_ai_call_time = 0.0
    COOLDOWN_SECONDS = 10.0
    
    curr_lap = -1
    s1_init = False
    s2_init = False
    
    prev_flags_mem = [0,0,0]
    prev_blue_flag = 0
    prev_is_raining = False
    prev_lap_count = 2
    prev_last_impact_et = 0.0
    prev_dark_cloud = 0.0
    prev_last_lap = -1.0

    while 1:
        line = await process.stdout.readline()
        if not line:
            print("Telemetry process ended. Exiting...\n")
            break

        decoded_line = line.decode('utf-8').strip()

        try:
            data = jsn.loads(decoded_line)
            car_state["driverName"] = data.get('driverName', 'Unknown Driver')
            car_state["speedKmh"] = data.get('speedKmh', 0)
            car_state["gear"] = data.get('gear', 0)
            car_state["rpm"] = data.get('rpm', 0)
            car_state["fuel"] = data.get('fuel', 0.0)
            car_state["tires"] = data.get('tires', [0, 0, 0, 0])
            car_state["track"] = data.get('track', 'Unknown')
            car_state["lap"] = data.get('lapNumber', 0)
            car_state["place"] = data.get('place', 0)
            car_state["bestLap"] = data.get('bestLap', 0.0)
            car_state["lastLap"] = data.get('lastLapTime', 0.0)
            car_state["trackTemp"] = data.get('trackTemp', 0.0)
            car_state["ambientTemp"] = data.get('ambientTemp', 0.0)
            car_state["darkCloud"] = data.get('darkCloud', 0.0)
            car_state["raining"] = data.get('raining', 0.0)
            car_state["timeBehindNext"] = data.get('timeBehindNext', 0.0)
            car_state["timeBehindLeader"] = data.get('timeBehindLeader', 0.0)
            car_state["countLapFlag"] = data.get('countLapFlag', 2)
            car_state["carFinishStatus"] = data.get('carFinishStatus', 0)
            car_state["pitState"] = data.get('pitState', 0)

            temp_fl = data['tires'][0]
            temp_fr = data['tires'][1]
            temp_rl = data['tires'][2]
            temp_rr = data['tires'][3]

            speed = data.get('speedKmh',0)
            brake_pressure = data.get('brake', 0)

            tyre_fl_buf.append(temp_fl)
            tyre_fr_buf.append(temp_fr)
            tyre_rl_buf.append(temp_rl)
            tyre_rr_buf.append(temp_rr)

            last_impact_et = data.get('lastImpactET', 0.0)
            last_impact_magnitude = data.get('lastImpactMagnitude', 0.0)

            flag_shown = data.get('flagShown', 0)
            raining = data.get('raining', 0.0)
            race_phase = data.get('racePhase', 'Unknown')
            sector_flags = data.get('sectorFlags', [0, 0, 0])
            last_lap = data.get('lastLapTime', -1.0)
            best_lap = data.get('bestLap', -1.0)
            curr_s1 = data.get('curS1', -1.0)
            curr_s2 = data.get('curS2', -1.0)
            best_s1 = data.get('bestS1', -1.0)
            best_s2 = data.get('bestS2', -1.0)

            curr_time = time.time()
            if (curr_time - last_ai_call_time) > COOLDOWN_SECONDS:
                
                # --- TIRES ---
                if len(tyre_fl_buf) == tyre_fl_buf.maxlen:
                    avg_fl = np.mean(tyre_fl_buf)
                    avg_fr = np.mean(tyre_fr_buf)
                    avg_rl = np.mean(tyre_rl_buf)
                    avg_rr = np.mean(tyre_rr_buf)

                    max_temp = max(avg_fl, avg_fr, avg_rl, avg_rr)
                    if max_temp > 120.0 and brake_pressure > 0.7 and speed > 100.0:
                        locked_tire = ""
                        if max_temp == avg_fl: locked_tire = "Front Left"
                        elif max_temp == avg_fr: locked_tire = "Front Right"
                        elif max_temp == avg_rl: locked_tire = "Rear Left"
                        else: locked_tire = "Rear Right"

                        context_msg = f"Issue: {locked_tire} tire lockup detected (Temp: {max_temp:.1f}C). Warn the driver about it."
                        asyncio.create_task(call_ai_model(context_msg))
                        last_ai_call_time = curr_time

                # --- FUEL STATUS --- #
                fuel = car_state["fuel"]
                if fuel > 0 and fuel < 5.0:
                    context_msg = f"Issue: Critically low fuel: {fuel:.1f}L remaining. Urgently tell the driver to pit next lap."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time

                # --- BLUE FLAG ---
                if flag_shown == 6 and prev_blue_flag != 6:
                     context_msg = "Issue: blue flag shown. Faster traffic behind. Warn the driver."
                     asyncio.create_task(call_ai_model(context_msg))
                     last_ai_call_time = curr_time

                # --- DARK CLOUDS/RAIN PREDICTION --- #
                dark_cloud = car_state["darkCloud"]
                if dark_cloud > 0.7 and prev_dark_cloud <= 0.7:
                    context_msg = f"Issue: Dark clouds detected. Cloudiness {dark_cloud*100:.0f}%. High chance of rain. Warn the driver."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time

                # --- RAIN ---
                is_raining = raining > 0.10
                track_temp = car_state["trackTemp"]
                if is_raining and not prev_is_raining:
                    context_msg = f"Issue: Rain detected. Intensity {raining:.2f}. Track temp {track_temp:.1f} Celsius. Warn the driver."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time
                
                # --- YELLOW FLAGS ---
                for i in range(3):
                    if sector_flags[i] == 1 and prev_flags_mem[i] != 1:
                        yellow_sector = i + 1
                        context_msg = f"Issue: Yellow flag in sector {yellow_sector}. Warn the driver to be careful."
                        asyncio.create_task(call_ai_model(context_msg))
                        last_ai_call_time = curr_time
                
                # --- TIMES & SECTORS ---
                if curr_s1 < 0:
                    s1_init = False # El juego limpió el sector, armamos el gatillo
                elif curr_s1 > 0 and not s1_init:
                    if best_s1 > 0:
                        delta_s1 = curr_s1 - best_s1
                        if delta_s1 <= 0.005:
                            context_msg = "Issue: Improvement in sector 1. Tell them they are setting a good pace."
                        else:
                            context_msg = f"Issue: Slow sector 1. Delta: +{delta_s1:.3f}s. Tell them the time lost."
                        asyncio.create_task(call_ai_model(context_msg))
                        last_ai_call_time = curr_time
                    s1_init = True

                if curr_s2 < 0:
                    s2_init = False # El juego limpió el sector, armamos el gatillo
                elif curr_s2 > 0 and not s2_init:
                    if best_s2 > 0:
                        delta_s2 = curr_s2 - best_s2
                        if delta_s2 <= 0.005:
                            context_msg = "Issue: Improvement in sector 2. Tell them to keep pushing."
                        else:
                            context_msg = f"Issue: Slow sector 2. Delta: +{delta_s2:.3f}s. Tell them the time lost."
                        asyncio.create_task(call_ai_model(context_msg))
                        last_ai_call_time = curr_time
                    s2_init = True

                if last_lap > 0 and last_lap != prev_last_lap:
                    if best_lap > 0:
                        delta = last_lap - best_lap
                        if delta <= 0.01:
                            context_msg = f"Situation: Crossed the line. Time: {last_lap:.3f}s. Absolute best lap. Congratulate."
                        else:
                            context_msg = f"Situation: Crossed the line. Slow lap. Delta: +{delta:.3f}s. Demand more speed."
                        asyncio.create_task(call_ai_model(context_msg))
                        last_ai_call_time = curr_time

                # --- LAP COUNT --- #
                count_lap_flag = data.get('countLapFlag', 0)
                if count_lap_flag < 2 and prev_lap_count != 2:
                    context_msg = "Issue: Lap time invalidated due to track limits. Notify the driver and tell them to be careful with track limits."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time
                
                # --- FINISH STATUS --- #
                car_finish_status = car_state["carFinishStatus"]
                if car_finish_status == 2: # DNF
                    context_msg = f"Situation: The car has DNF status. Calmly inform the driver that they cannot continue and to return to the pits."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time
                if car_finish_status == 3: # DQ
                    context_msg = f"Situation: The car has been disqualified. Calmly inform the driver that they cannot continue and to return to the pits."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time
                if car_finish_status == 1: # Finished
                    context_msg = f"Situation: The car has finished the race. Congratulate the driver and ask them to do a cool down lap before returning to the pits."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time

                # --- IMPACTS --- #
                if last_impact_et > prev_last_impact_et:
                    if prev_last_impact_et > 0.0 and last_impact_magnitude > 100.0:
                        context_msg = f"Issue: Significant impact detected. Magnitude: {last_impact_magnitude:.1f}. Check on the driver and suggest entering the pits."
                        asyncio.create_task(call_ai_model(context_msg))
                        last_ai_call_time = curr_time
                
                # -- PIT STATE --- #
                pitState = car_state["pitState"]
                if pitState == 1: # Pit Requested
                    context_msg = "Situation: Pit request received. Instruct the driver to enter the pits."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time

                if pitState == 2: # Pitting
                    context_msg = "Situation: The car is pitting. Remind the driver to follow pit lane speed limits and be careful."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time

                if pitState == 3: # Stopped
                    context_msg = "Situation: The car is stopped in the pits. Remind the driver to wait for the pit crew and not to leave until they are ready."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time
                
                if pitState == 4: # Exiting
                    context_msg = "Situation: The car is exiting the pits. Remind the driver to be careful and follow pit exit rules."
                    asyncio.create_task(call_ai_model(context_msg))
                    last_ai_call_time = curr_time

                # --- GAME PHASES --- #
                if race_phase == 5: # Green Flag
                    speak("Green Green Green!")
                    
            if len(tyre_fl_buf) == tyre_fl_buf.maxlen:
                tyre_fl_buf.clear()
                tyre_fr_buf.clear()  
                tyre_rl_buf.clear()  
                tyre_rr_buf.clear()  

            prev_flags_mem = sector_flags
            prev_blue_flag = flag_shown
            prev_is_raining = (raining > 0.10)
            prev_lap_count = count_lap_flag
            prev_last_impact_et = last_impact_et
            prev_dark_cloud = dark_cloud
            prev_last_lap = last_lap

        except jsn.JSONDecodeError:
            if decoded_line:
                pass 

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nExiting AI Racing Engineer...\n")