import pyaudio
import numpy as np
import threading
import time
from collections import deque
from groq import Groq
import tempfile
import wave
import logging
from typing import Callable, Optional
import noisereduce as nr

logger = logging.getLogger(__name__)

class EnhancedAudioHandler:
    """Enhanced audio with device selection"""
    
    def __init__(self, 
                 groq_api_key: str,
                 sample_rate: int = 16000,
                 silence_threshold: float = 1.5,
                 min_speech_duration: float = 0.5,
                 noise_reduction: bool = True,
                 device_index: int = None):
        
        self.sample_rate = sample_rate
        self.silence_threshold = silence_threshold
        self.min_speech_duration = min_speech_duration
        self.noise_reduction = noise_reduction
        self.device_index = device_index
        
        # Groq client
        self.groq = Groq(api_key=groq_api_key)
        
        # Audio setup
        self.audio = pyaudio.PyAudio()
        self.stream = None
        self.is_recording = False
        
        # Buffers
        self.audio_buffer = []
        self.noise_sample = None
        self.energy_history = deque(maxlen=30)
        
        # State
        self.is_speech = False
        self.speech_start_time = 0
        self.silence_duration = 0
        
        # Callbacks
        self.on_transcription: Optional[Callable] = None
        self.on_speech_start: Optional[Callable] = None
        self.on_speech_end: Optional[Callable] = None
    
    def list_devices(self):
        """List available audio input devices"""
        logger.info("Available audio input devices:")
        for i in range(self.audio.get_device_count()):
            info = self.audio.get_device_info_by_index(i)
            if info['maxInputChannels'] > 0:
                logger.info(f"  [{i}] {info['name']} - {info['maxInputChannels']} channels")
        return
    
    def select_device(self) -> int:
        """Auto-select best input device"""
        default_device = None
        
        try:
            # Try to get default input device
            default_info = self.audio.get_default_input_device_info()
            default_device = default_info['index']
            logger.info(f"Found default input device: {default_info['name']}")
            return default_device
        except:
            pass
        
        # If no default, find any input device
        for i in range(self.audio.get_device_count()):
            try:
                info = self.audio.get_device_info_by_index(i)
                if info['maxInputChannels'] > 0:
                    logger.info(f"Using input device: {info['name']}")
                    return i
            except:
                continue
        
        return None
    
    def start(self):
        """Start listening with better device handling"""
        try:
            # List available devices
            self.list_devices()
            
            # Select device
            if self.device_index is None:
                self.device_index = self.select_device()
            
            if self.device_index is None:
                raise Exception("No audio input device found! Please connect a microphone.")
            
            # Open stream
            self.stream = self.audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=self.sample_rate,
                input=True,
                input_device_index=self.device_index,
                frames_per_buffer=1024,
                stream_callback=self._audio_callback
            )
            
            self.is_recording = True
            self.stream.start_stream()
            
            # Collect noise sample
            if self.noise_reduction:
                logger.info("Collecting noise sample (2 seconds)...")
                time.sleep(2)
            
            # Start processing
            threading.Thread(target=self._process_loop, daemon=True).start()
            
            logger.info("Audio capture started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start audio: {e}")
            logger.warning("AUDIO DISABLED - You can still use the Code Panel (Ctrl+Shift+C)")
            # Don't raise - allow app to continue without audio
    
    def stop(self):
        """Stop listening"""
        self.is_recording = False
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
        self.audio.terminate()
        logger.info("Audio capture stopped")
    
    def _audio_callback(self, in_data, frame_count, time_info, status):
        """Receive audio data"""
        audio_chunk = np.frombuffer(in_data, dtype=np.int16)
        
        # Calculate energy
        energy = np.sqrt(np.mean(audio_chunk**2))
        self.energy_history.append(energy)
        
        # Adaptive threshold
        if len(self.energy_history) > 10:
            avg_energy = np.mean(self.energy_history)
            threshold = avg_energy * 2
        else:
            threshold = 500
        
        # Detect speech
        if energy > threshold:
            if not self.is_speech:
                self.is_speech = True
                self.speech_start_time = time.time()
                if self.on_speech_start:
                    try:
                        self.on_speech_start()
                    except:
                        pass
            
            self.audio_buffer.append(in_data)
            self.silence_duration = 0
            
            # Collect noise sample
            if self.noise_reduction and self.noise_sample is None:
                if len(self.audio_buffer) > 20:
                    noise_data = b''.join(self.audio_buffer[:10])
                    self.noise_sample = np.frombuffer(noise_data, dtype=np.int16)
        
        elif self.is_speech:
            self.audio_buffer.append(in_data)
            self.silence_duration += frame_count / self.sample_rate
        
        return (in_data, pyaudio.paContinue)
    
    def _process_loop(self):
        """Process audio buffer"""
        while self.is_recording:
            if (self.is_speech and 
                self.silence_duration >= self.silence_threshold and
                len(self.audio_buffer) > 0):
                
                speech_duration = time.time() - self.speech_start_time
                
                if speech_duration >= self.min_speech_duration:
                    audio_data = b''.join(self.audio_buffer)
                    
                    self.audio_buffer = []
                    self.is_speech = False
                    self.silence_duration = 0
                    
                    if self.on_speech_end:
                        try:
                            self.on_speech_end()
                        except:
                            pass
                    
                    threading.Thread(
                        target=self._transcribe, 
                        args=(audio_data,), 
                        daemon=True
                    ).start()
                else:
                    self.audio_buffer = []
                    self.is_speech = False
                    self.silence_duration = 0
            
            time.sleep(0.1)
    
    def _transcribe(self, audio_data: bytes):
        """Transcribe audio"""
        try:
            audio_np = np.frombuffer(audio_data, dtype=np.int16)
            
            # Noise reduction
            if self.noise_reduction and self.noise_sample is not None:
                try:
                    audio_np = nr.reduce_noise(
                        y=audio_np,
                        sr=self.sample_rate,
                        y_noise=self.noise_sample,
                        stationary=True
                    )
                except Exception as e:
                    logger.warning(f"Noise reduction failed: {e}")
            
            # Save to WAV
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
                with wave.open(f.name, 'wb') as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(self.sample_rate)
                    wav.writeframes(audio_np.tobytes())
                temp_path = f.name
            
            # Transcribe
            with open(temp_path, 'rb') as audio_file:
                transcription = self.groq.audio.transcriptions.create(
                    file=audio_file,
                    model="whisper-large-v3",
                    language="en"
                )
            
            text = transcription.text.strip()
            
            if text and len(text) > 3 and not self._is_garbage(text):
                logger.info(f"Transcribed: {text}")
                if self.on_transcription:
                    self.on_transcription(text)
            
            # Cleanup
            import os
            os.unlink(temp_path)
            
        except Exception as e:
            logger.error(f"Transcription error: {e}")
    
    def _is_garbage(self, text: str) -> bool:
        """Filter garbage"""
        text_lower = text.lower()
        garbage = ["thank you", "thanks for watching", "you", "thank", "bye", "uh", "um", "hmm"]
        
        if len(text) < 10 and any(g in text_lower for g in garbage):
            return True
        
        if len(set(text)) < len(text) / 4:
            return True
        
        return False