import os
import io
import wave
import queue
import sys
import time
import threading
import asyncio
import logging
from typing import Optional, Tuple
from dataclasses import dataclass
from contextlib import contextmanager
import json

# Set UTF-8 encoding for Windows
if sys.platform.startswith('win'):
    import locale
    try:
        locale.setlocale(locale.LC_ALL, 'en_US.UTF-8')
    except locale.Error:
        try:
            locale.setlocale(locale.LC_ALL, 'C.UTF-8')
        except locale.Error:
            pass  # Use system default

import numpy as np
import sounddevice as sd
import webrtcvad
import pyttsx3
from dotenv import load_dotenv

from openai import OpenAI
from langchain_community.tools import DuckDuckGoSearchRun
from langchain.agents import initialize_agent, AgentType
from langchain_openai import ChatOpenAI

# Configuration
@dataclass
class Config:
    sample_rate: int = 16000
    frame_ms: int = 30
    channels: int = 1
    vad_aggressiveness: int = 2
    max_silence_ms: int = 800
    timeout_s: int = 10
    max_queue_size: int = 1000
    stt_model: str = "whisper-1"
    llm_model: str = "gpt-4o-mini"
    tts_rate: int = 200
    tts_volume: float = 0.9
    max_retries: int = 3
    retry_delay: float = 1.0

# Setup logging with UTF-8 encoding
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('voice_assistant.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class VoiceAssistantError(Exception):
    """Custom exception for voice assistant errors"""
    pass

class AudioManager:
    """Manages audio recording and playback with proper resource handling"""
    
    def __init__(self, config: Config):
        self.config = config
        self.frame_size = int(config.sample_rate * config.frame_ms / 1000)
        self.audio_queue = queue.Queue(maxsize=config.max_queue_size)
        self.vad = webrtcvad.Vad(config.vad_aggressiveness)
        self.stream = None
        self.is_recording = False
        self.is_speaking = False  # Add flag to track TTS state
        self.lock = threading.Lock()
        
        # Adaptive silence detection
        self.speech_energy_history = []
        self.noise_floor = 0.01
        
    def _audio_callback(self, indata, frames, time_info, status):
        """Audio callback with proper error handling"""
        if status:
            logger.warning(f"Audio callback status: {status}")
            
        # Skip processing if TTS is active
        if self.is_speaking:
            return
            
        try:
            # Convert to PCM16
            pcm16 = (indata[:, 0] * 32767).astype(np.int16).tobytes()
            
            # Add to queue if not full
            if not self.audio_queue.full():
                self.audio_queue.put(pcm16, block=False)
            else:
                logger.warning("Audio queue full, dropping frame")
                
        except Exception as e:
            logger.error(f"Error in audio callback: {e}")
    
    def start_stream(self):
        """Start the audio stream"""
        try:
            if self.stream is not None:
                self.stop_stream()
                
            self.stream = sd.InputStream(
                samplerate=self.config.sample_rate,
                blocksize=self.frame_size,
                channels=self.config.channels,
                dtype="float32",
                callback=self._audio_callback,
            )
            self.stream.start()
            self.is_recording = True
            logger.info("Audio stream started")
            
        except Exception as e:
            logger.error(f"Failed to start audio stream: {e}")
            raise VoiceAssistantError(f"Audio initialization failed: {e}")
    
    def stop_stream(self):
        """Stop the audio stream"""
        if self.stream:
            try:
                self.stream.stop()
                self.stream.close()
                self.is_recording = False
                self.stream = None
                logger.info("Audio stream stopped")
            except Exception as e:
                logger.error(f"Error stopping audio stream: {e}")
    
    def pause_recording(self):
        """Pause recording for TTS"""
        with self.lock:
            self.is_speaking = True
            # Clear the queue to avoid processing old audio
            while not self.audio_queue.empty():
                try:
                    self.audio_queue.get_nowait()
                except queue.Empty:
                    break
    
    def resume_recording(self):
        """Resume recording after TTS"""
        with self.lock:
            self.is_speaking = False
            # Clear any remaining audio in the queue
            while not self.audio_queue.empty():
                try:
                    self.audio_queue.get_nowait()
                except queue.Empty:
                    break
            # Longer delay to ensure TTS audio is fully cleared and system is ready
            time.sleep(0.8)
    
    def _is_speech_adaptive(self, frame_bytes: bytes) -> bool:
        """Adaptive speech detection with noise floor estimation"""
        try:
            # Use VAD for primary detection
            vad_result = self.vad.is_speech(frame_bytes, self.config.sample_rate)
            
            # Calculate energy for adaptive thresholding
            pcm_data = np.frombuffer(frame_bytes, dtype=np.int16)
            energy = np.mean(pcm_data.astype(np.float32) ** 2)
            
            # Update noise floor estimate
            if not vad_result:
                self.speech_energy_history.append(energy)
                if len(self.speech_energy_history) > 50:
                    self.speech_energy_history.pop(0)
                    self.noise_floor = np.percentile(self.speech_energy_history, 75)
            
            # Adaptive threshold
            adaptive_threshold = max(self.noise_floor * 3, 0.001)
            energy_speech = energy > adaptive_threshold
            
            return vad_result or energy_speech
            
        except Exception as e:
            logger.error(f"Error in speech detection: {e}")
            return False
    
    def record_utterance(self) -> bytes:
        """Record utterance with improved silence detection"""
        if not self.is_recording or self.is_speaking:
            return b""
            
        voiced_frames = []
        silence_duration = 0
        start_time = time.time()
        speech_started = False
        
        # Clear queue before recording
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break
        
        logger.debug("Waiting for speech...")
        
        # Wait for speech to start with minimum audio length check
        while not speech_started and (time.time() - start_time) < self.config.timeout_s:
            if self.is_speaking:  # Check if TTS started
                return b""
                
            try:
                frame = self.audio_queue.get(timeout=0.1)
                if self._is_speech_adaptive(frame):
                    voiced_frames.append(frame)
                    speech_started = True
                    logger.debug("Speech detected, recording started")
                    
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Error waiting for speech: {e}")
                return b""
        
        if not speech_started:
            logger.debug("No speech detected within timeout")
            return b""
        
        # Continue recording until silence
        while time.time() - start_time < self.config.timeout_s:
            if self.is_speaking:  # Check if TTS started during recording
                break
                
            try:
                frame = self.audio_queue.get(timeout=0.5)
                
                if self._is_speech_adaptive(frame):
                    voiced_frames.append(frame)
                    silence_duration = 0
                else:
                    silence_duration += self.config.frame_ms
                    if silence_duration >= self.config.max_silence_ms:
                        logger.debug("Silence detected, recording stopped")
                        break
                        
            except queue.Empty:
                logger.debug("Queue empty, stopping recording")
                break
            except Exception as e:
                logger.error(f"Error during recording: {e}")
                break
        
        result = b"".join(voiced_frames)
        
        # Check if audio is long enough (minimum 0.1 seconds = 1600 bytes at 16kHz)
        min_audio_bytes = int(self.config.sample_rate * 0.15 * 2)  # 0.15 seconds minimum
        if len(result) < min_audio_bytes:
            logger.debug(f"Audio too short ({len(result)} bytes, need {min_audio_bytes}), skipping")
            return b""
            
        logger.debug(f"Recorded {len(result)} bytes of audio")
        return result

class TTSManager:
    """Text-to-speech manager with proper resource handling"""
    
    def __init__(self, config: Config):
        self.config = config
        self.tts = None
        self.lock = threading.Lock()
        self.tts_queue = queue.Queue()
        self.tts_thread = None
        self.running = False
        self._initialize_tts()
    
    def _initialize_tts(self):
        """Initialize TTS engine with error handling"""
        try:
            self.tts = pyttsx3.init()
            
            # Configure TTS settings
            voices = self.tts.getProperty('voices')
            if voices:
                self.tts.setProperty('voice', voices[0].id)
            
            self.tts.setProperty('rate', self.config.tts_rate)
            self.tts.setProperty('volume', self.config.tts_volume)
            
            self.running = True
            self.tts_thread = threading.Thread(target=self._tts_worker, daemon=True)
            self.tts_thread.start()
            
            logger.info("TTS engine initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize TTS: {e}")
            self.tts = None
    
    def _tts_worker(self):
        """Background worker thread for TTS processing"""
        while self.running:
            try:
                # Get text from queue with timeout
                text, audio_manager = self.tts_queue.get(timeout=1.0)
                
                if text is None:  # Shutdown signal
                    break
                
                # Signal that TTS is starting
                audio_manager.pause_recording()
                
                try:
                    logger.info(f"Speaking: {text[:50]}...")
                    
                    # Use the main TTS engine
                    self.tts.say(text)
                    self.tts.runAndWait()
                    
                    logger.info("TTS playback completed")
                    
                except Exception as e:
                    logger.error(f"TTS playback error: {e}")
                    # Try to reinitialize TTS if it fails
                    try:
                        self.tts.stop()
                        self.tts = pyttsx3.init()
                        voices = self.tts.getProperty('voices')
                        if voices:
                            self.tts.setProperty('voice', voices[0].id)
                        self.tts.setProperty('rate', self.config.tts_rate)
                        self.tts.setProperty('volume', self.config.tts_volume)
                    except Exception as reinit_error:
                        logger.error(f"TTS reinitialization failed: {reinit_error}")
                
                finally:
                    # Always resume recording
                    audio_manager.resume_recording()
                    self.tts_queue.task_done()
                    
            except queue.Empty:
                continue  # Keep running, just check for shutdown
            except Exception as e:
                logger.error(f"Error in TTS worker: {e}")
    
    def speak(self, text: str, audio_manager: AudioManager):
        """Speak text with proper audio coordination"""
        if not text or not self.tts or not self.running:
            return
            
        try:
            # Add to queue for background processing
            self.tts_queue.put((text, audio_manager), timeout=1.0)
        except queue.Full:
            logger.warning("TTS queue full, skipping speech")
    
    def shutdown(self):
        """Shutdown the TTS manager"""
        self.running = False
        if self.tts_queue:
            try:
                self.tts_queue.put((None, None), timeout=1.0)  # Shutdown signal
            except queue.Full:
                pass
        if self.tts_thread and self.tts_thread.is_alive():
            self.tts_thread.join(timeout=2.0)
        if self.tts:
            try:
                self.tts.stop()
            except Exception:
                pass

class APIManager:
    """Manages API calls with retry logic and error handling"""
    
    def __init__(self, config: Config):
        self.config = config
        load_dotenv()
        
        # Initialize OpenAI client
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise VoiceAssistantError("OPENAI_API_KEY not found in environment")
            
        self.client = OpenAI(api_key=api_key)
        
        # Initialize LangChain components
        try:
            self.search = DuckDuckGoSearchRun()
            self.llm = ChatOpenAI(model=config.llm_model, temperature=0.2)
            self.agent = initialize_agent(
                tools=[self.search],
                llm=self.llm,
                agent=AgentType.OPENAI_FUNCTIONS,
                verbose=False,
            )
            logger.info("API components initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize LangChain components: {e}")
            raise VoiceAssistantError(f"LangChain initialization failed: {e}")
    
    def _pcm16_to_wav_bytes(self, pcm16: bytes) -> io.BytesIO:
        """Convert PCM16 to WAV format"""
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(self.config.channels)
            wf.setsampwidth(2)
            wf.setframerate(self.config.sample_rate)
            wf.writeframes(pcm16)
        buf.seek(0)
        return buf
    
    def _retry_api_call(self, func, *args, **kwargs):
        """Retry API calls with exponential backoff"""
        for attempt in range(self.config.max_retries):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                logger.warning(f"API call attempt {attempt + 1} failed: {e}")
                if attempt == self.config.max_retries - 1:
                    raise
                time.sleep(self.config.retry_delay * (2 ** attempt))
    
    def transcribe_audio(self, pcm16: bytes) -> str:
        """Transcribe audio with retry logic"""
        if not pcm16:
            return ""
            
        try:
            wav_buf = self._pcm16_to_wav_bytes(pcm16)
            wav_buf.name = "audio.wav"
            
            def _transcribe():
                response = self.client.audio.transcriptions.create(
                    model=self.config.stt_model,
                    file=wav_buf,
                    response_format="text"
                )
                return getattr(response, "text", str(response)).strip()
            
            result = self._retry_api_call(_transcribe)
            logger.debug(f"Transcription result: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return ""
    
    def process_query(self, user_text: str) -> str:
        """Process user query with the agent"""
        system_directive = (
            "You are a concise voice assistant. "
            "Use DuckDuckGo for fresh facts. "
            "Cite source names briefly. "
            "Keep responses under 100 words for voice interaction."
        )
        
        try:
            def _process():
                result = self.agent.invoke({
                    "input": f"{system_directive}\nUser: {user_text}\nAssistant:"
                })
                return result["output"].strip()
            
            response = self._retry_api_call(_process)
            logger.debug(f"Agent response: {response[:100]}...")
            return response
            
        except Exception as e:
            logger.error(f"Query processing failed: {e}")
            return "I'm sorry, I encountered an error processing your request. Please try again."

class VoiceAssistant:
    """Main voice assistant class orchestrating all components"""
    
    def __init__(self, config: Config = None):
        self.config = config or Config()
        
        # Initialize components
        self.audio_manager = AudioManager(self.config)
        self.tts_manager = TTSManager(self.config)
        self.api_manager = APIManager(self.config)
        
        self.running = False
        
        logger.info("Voice Assistant initialized successfully")
    
    def _handle_user_input(self, user_text: str) -> bool:
        """Handle user input and return whether to continue"""
        stop_words = {"stop", "quit", "exit", "goodbye", "bye"}
        if user_text.lower().strip() in stop_words:
            self.tts_manager.speak("Goodbye!", self.audio_manager)
            return False
        return True
    
    async def process_audio_async(self, pcm_data: bytes) -> Optional[str]:
        """Process audio asynchronously"""
        loop = asyncio.get_event_loop()
        
        # Run transcription in thread pool
        transcription = await loop.run_in_executor(
            None, self.api_manager.transcribe_audio, pcm_data
        )
        
        if not transcription:
            return None
        
        # Safe logging for non-ASCII characters
        try:
            logger.info(f"User said: {transcription}")
        except UnicodeEncodeError:
            logger.info(f"User said: {transcription.encode('ascii', 'ignore').decode('ascii')}")
        
        # Check for stop commands
        if not self._handle_user_input(transcription):
            return None
        
        # Process query in thread pool
        response = await loop.run_in_executor(
            None, self.api_manager.process_query, transcription
        )
        
        return response
    
    def run(self):
        """Main run loop with proper error handling"""
        self.running = True
        print("🎙️ Voice Assistant ready! Say 'stop' to quit.")
        
        try:
            # Start the audio stream
            self.audio_manager.start_stream()
            
            while self.running:
                try:
                    print("🔔 Listening...")
                    
                    # Record audio
                    pcm_data = self.audio_manager.record_utterance()
                    if not pcm_data:
                        continue
                    
                    print("📝 Processing...")
                    
                    # Process asynchronously
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    
                    try:
                        response = loop.run_until_complete(
                            self.process_audio_async(pcm_data)
                        )
                    finally:
                        loop.close()
                    
                    if response is None:
                        break
                        
                    print(f"🤖 Assistant: {response}")
                    
                    # Speak response
                    self.tts_manager.speak(response, self.audio_manager)
                    
                except KeyboardInterrupt:
                    print("\nShutting down...")
                    break
                    
                except Exception as e:
                    logger.error(f"Error in main loop: {e}")
                    error_msg = "I encountered an error. Please try again."
                    print(f"🤖 Assistant: {error_msg}")
                    self.tts_manager.speak(error_msg, self.audio_manager)
                    continue
                    
        except Exception as e:
            logger.error(f"Critical error: {e}")
            print(f"Critical error: {e}")
            
        finally:
            self.running = False
            self.audio_manager.stop_stream()
            self.tts_manager.shutdown()
            print("Voice Assistant stopped.")

def main():
    """Entry point with configuration"""
    try:
        # Load configuration from file if exists
        config_file = "voice_assistant_config.json"
        config = Config()
        
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r') as f:
                    config_dict = json.load(f)
                    for key, value in config_dict.items():
                        if hasattr(config, key):
                            setattr(config, key, value)
                logger.info(f"Loaded configuration from {config_file}")
            except Exception as e:
                logger.warning(f"Failed to load config file: {e}")
        
        # Create and run assistant
        assistant = VoiceAssistant(config)
        assistant.run()
        
    except VoiceAssistantError as e:
        print(f"Assistant Error: {e}")
        sys.exit(1)
        
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        print(f"Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()