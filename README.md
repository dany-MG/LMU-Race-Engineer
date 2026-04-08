# Le Mans Ultimate Race Engineer 🏎️🎙️

A fully local, bidirectional AI Race Engineer for the *Le Mans Ultimate* World Endurance Championship simulator. 

This project uses a C++ telemetry extractor to read live shared memory from the game and feeds it into a Python-based voice agent. Powered by **Ollama (Llama 3.2)**, **Faster-Whisper (STT)**, and **Edge-TTS**, this engineer can autonomously warn you about track hazards and directly answer your questions via a Push-to-Talk (PTT) radio system.

## ✨ Features

* **Real-Time Telemetry Tracking:** Monitors tire temperatures, fuel levels, track limits, and impacts at 60 FPS.
* **Proactive Alerts:** The engineer will independently radio you to warn you about:
  * Locking tires or extreme oversteer.
  * Blue flags and yellow flag sectors.
  * Incoming rain (based on ambient cloud tracking).
  * Invalidated lap times (track limits).
  * Severe car damage after impacts.
* **Push-to-Talk (PTT) Two-Way Radio:** Hold the radio button and ask questions like *"Do I have enough fuel for the end of the race?"* or *"How are my tire temperatures?"*. The AI will analyze the live telemetry and respond instantly.
* **100% Local Processing:** The LLM and STT models run directly on your hardware to minimize latency and ensure privacy.

## 🛠️ Prerequisites

1. **[Le Mans Ultimate](https://lemansultimate.com/):** The simulator must be running for the telemetry extractor to hook into the memory map.
2. **[Ollama](https://ollama.com/):** Required to run the local LLM.
   * After installing Ollama, open your terminal and run: `ollama run llama3.2:3b` to download the brain of the engineer.
3. **Python 3.10+:** Required to run the main logic and audio processing pipelines.
4. **C++ Compiler (Required):** You need a C++ compiler to build the telemetry extractor. We recommend **MinGW-w64 (GCC)** for Windows.
   * *How to get it:* Download and install [MSYS2](https://www.msys2.org/). Open the MSYS2 terminal and run `pacman -S mingw-w64-ucrt-x86_64-gcc` to install the compiler, then add it to your Windows PATH. Alternatively, you can use Microsoft Visual Studio Build Tools.

## 🚀 Installation

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/dany-MG/ai-race-engineer.git](https://github.com/dany-MG/ai-race-engineer.git)
   cd ai-race-engineer
   ```

2. **Download the AI Brain:**
Make sure you have Ollama installed on your system. Then, open your terminal and run this command to download the Llama 3.2 model (this might take a few minutes depending on your internet speed):
   ```bash
   ollama run llama3.2:3b
   ```

3. **Compile the Telemetry Extractor:**
Before running the Python script, you must compile the C++ file into an executable so it can read the game's memory. Open your terminal in the project folder and run:
 ```bash
   g++ extractingData.cpp -o telemetry.exe
   ```

4. **Create and Activate a Python Virtual Environment:**
   * **Windows:**
     ```bash
     python -m venv .venv
     .venv\Scripts\activate
     ```

5. **Install the dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

## 🎮 Usage & Setup
1. **Map your Steering Wheel Button**
By default, the Python script listens to the ```]``` key on your keyboard for the Push-to-Talk radio.
To avoid taking your hands off the wheel, use your wheel base's native software (e.g., Logitech G Hub, FanaLab, Moza Pit House) or a free tool like JoyToKey to map a physical button on your steering wheel to the ```]``` keystroke.

2. **Start the Engine**
    1. Launch Le Mans Ultimate and load into a session (Practice, Qualy, or Race).
    2. Open your terminal as Administrator (See security notes below).
    3. Activate your virtual environment and run the script:
    
        ```bash
        python raceEng.py

    4. You will hear the engineer say: *"Race engineer online. Radio check complete."*
    5. Hit the track! Hold your mapped PTT button, wait a fraction of a second, ask your question, and release the button to hear the response.

## ⚠️ Security Notes & Administrator Privileges

Why does this script need to run as Administrator in Windows?
To achieve a seamless Sim Racing experience, this project uses the keyboard Python library to detect the Push-To-Talk key globally, even when Le Mans Ultimate is the active, fullscreen window. Windows OS security protocols strictly require elevated (Administrator) privileges to read global keyboard inputs from background applications.

*Disclaimer: Running applications with third-party dependencies as Administrator carries inherent system risks. Please review the requirements.txt and the source code. Use at your own risk.*

## 🏗️ Architecture
* ```extractingData.cpp```: Connects to the ```LMU_Data_Event``` mapped file to read the ```SharedMemoryLayout```. It sanitizes strings and streams a clean JSON object to standard output.
* ```raceEng.py```: Spawns the C++ executable as a subprocess, reads the JSON stream continuously, tracks state changes (edge detection for flags/crashes/desyncs), and manages the asynchronous audio pipeline (```sounddevice``` -> ```Faster-Whisper``` -> ```Ollama``` -> ```Edge-TTS``` -> ```Pygame```).
