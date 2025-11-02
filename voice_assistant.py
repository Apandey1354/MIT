import queue, sys, time, struct
import numpy as np
import sounddevice as sd
import webrtcvad
import pyttsx3

from faster_whisper import WhisperModel

from langchain_community.tools import DuckDuckGoSearchRun
from langchain_core.messages import SystemMessage
from langchain_ollama import ChatOllama
from langchain.agents import initialize_agent, AgentType

# ---------- AUDIO CAPTURE WITH VAD ----------
SAMPLE_RATE = 16000
FRAME_DURATION_MS = 30  # 10/20/30ms allowed by webrtcvad
FRAME_SIZE = int(SAMPLE_RATE * FRAME_DURATION_MS / 1000)
CHANNELS = 1

vad = webrtcvad.Vad(2)  # 0-3, 3 = most aggressive
audio_q = queue.Queue()

def audio_callback(indata, frames, time_info, status):
    if status:
        print(status, file=sys.stderr)
    # Convert float32 (-1..1) to 16-bit PCM bytes as required by VAD
    pcm16 = (indata[:, 0] * 32767).astype(np.int16).tobytes()
    audio_q.put(pcm16)

stream = sd.InputStream(
    samplerate=SAMPLE_RATE,
    blocksize=FRAME_SIZE,
    channels=CHANNELS,
    dtype='float32',
    callback=audio_callback,
)

def is_speech(frame_bytes):
    return vad.is_speech(frame_bytes, SAMPLE_RATE)

def record_utterance(max_silence_ms=800):
    """Collect frames until a chunk of silence is detected."""
    voiced_frames = []
    silence_accum = 0
    started = False
    per_frame_ms = FRAME_DURATION_MS

    # Wait for speech start
    while True:
        frame = audio_q.get()
        if is_speech(frame):
            started = True
            voiced_frames.append(frame)
            break

    # Capture until silence tail
    while True:
        try:
            frame = audio_q.get(timeout=2)
        except queue.Empty:
            break
        if is_speech(frame):
            voiced_frames.append(frame)
            silence_accum = 0
        else:
            silence_accum += per_frame_ms
            if silence_accum >= max_silence_ms:
                break

    # Return concatenated PCM16 bytes
    return b"".join(voiced_frames)

# ---------- STT (Faster-Whisper) ----------
# Choose 'small', 'medium', 'large-v3' depending on your GPU/CPU
whisper = WhisperModel("small", device="cpu", compute_type="int8")

def transcribe_pcm16(pcm_bytes):
    # Convert PCM16 bytes into float32 numpy array for Faster-Whisper
    audio = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    segments, _ = whisper.transcribe(audio, language="en")
    text = "".join(seg.text for seg in segments).strip()
    return text

# ---------- TTS (pyttsx3 local) ----------
tts = pyttsx3.init()
def speak(text):
    tts.say(text)
    tts.runAndWait()

# ---------- LangChain + DuckDuckGo Agent ----------
search = DuckDuckGoSearchRun()
llm = ChatOllama(model="llama3.1:8b", temperature=0.2)

system_msg = SystemMessage(
    content=(
        "You are a helpful voice assistant. "
        "Use the DuckDuckGo search tool when a question requires up-to-date or factual info. "
        "Be concise and cite sources by mentioning the site names in plain text."
    )
)

agent = initialize_agent(
    tools=[search],
    llm=llm,
    agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION,  # works well with local models
    verbose=False,
)

# ---------- Main loop ----------
if __name__ == "__main__":
    print("🎙️ Voice agent ready. Speak after the beep; pause to finish.\nCtrl+C to exit.")
    with stream:
        while True:
            try:
                print("🔔 Listening...")
                pcm = record_utterance()
                if not pcm:
                    continue
                print("📝 Transcribing...")
                user_text = transcribe_pcm16(pcm)
                if not user_text:
                    continue
                print(f"👤 You: {user_text}")

                if user_text.lower() in {"exit", "quit", "stop"}:
                    speak("Goodbye!")
                    break

                print("🤖 Thinking...")
                # Give the system message on each run (simple approach)
                response = agent.invoke({"input": f"{system_msg.content}\nUser: {user_text}\nAssistant:"})
                answer = response["output"].strip()
                print(f"🤖 Agent: {answer}")
                speak(answer)

            except KeyboardInterrupt:
                print("\nBye!")
                break
            except Exception as e:
                print("Error:", e)
                speak("I hit an error. Check the console.")
