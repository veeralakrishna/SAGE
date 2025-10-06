import sys
import threading
import logging
from pathlib import Path
from pynput import keyboard
from groq import Groq

from config import Config
from core.audio_handler import EnhancedAudioHandler
from core.rag_engine import EnhancedRAGEngine
from core.stealth_mode import StealthMode
from ui.overlay import EnhancedOverlay
from ui.code_assistant import CodeAssistant
from utils.response_cache import ResponseCache
from utils.session_manager import SessionManager

# Setup logging - FIX for Windows Unicode
Path('logs').mkdir(exist_ok=True)

# Custom formatter without emojis for file
class SimpleFormatter(logging.Formatter):
    def format(self, record):
        # Remove emojis from message
        if hasattr(record, 'msg'):
            record.msg = str(record.msg).encode('ascii', 'ignore').decode('ascii')
        return super().format(record)

# File handler (no emojis)
file_handler = logging.FileHandler('logs/sage.log', encoding='utf-8')
file_handler.setFormatter(SimpleFormatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
))

# Console handler with UTF-8
import sys
if sys.stdout.encoding != 'utf-8':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
))

logging.basicConfig(
    level=logging.INFO,
    handlers=[file_handler, console_handler]
)

logger = logging.getLogger(__name__)


class EnhancedSAGE:
    """Enhanced S.A.G.E. Application"""
    
    def __init__(self):
        logger.info("Initializing S.A.G.E. v2.1 Enhanced")
        
        Config.validate()
        
        self.groq = Groq(api_key=Config.GROQ_API_KEY)
        
        logger.info("Loading enhanced RAG engine...")
        self.rag = EnhancedRAGEngine(
            docs_path=Config.DOCS_PATH,
            db_path=Config.VECTOR_DB_PATH,
            embedding_model=Config.EMBEDDING_MODEL,
            rerank_model=Config.RERANK_MODEL,
            chunk_size=Config.CHUNK_SIZE,
            chunk_overlap=Config.CHUNK_OVERLAP
        )
        
        self.cache = None
        if Config.ENABLE_CACHE:
            self.cache = ResponseCache(Config.CACHE_PATH, Config.CACHE_TTL)
        
        self.session = SessionManager(Config.SESSIONS_PATH)
        
        self.audio = EnhancedAudioHandler(
            groq_api_key=Config.GROQ_API_KEY,
            silence_threshold=Config.SILENCE_THRESHOLD,
            min_speech_duration=Config.MIN_SPEECH_DURATION,
            noise_reduction=Config.NOISE_REDUCTION
        )
        
        # UI - Overlay with built-in stealth
        self.overlay = EnhancedOverlay(
            width=Config.OVERLAY_WIDTH,
            height=Config.OVERLAY_HEIGHT,
            position=Config.OVERLAY_POSITION,
            opacity=Config.OVERLAY_OPACITY
        )
        
        self.audio.on_transcription = self.on_transcription
        self.audio.on_speech_start = lambda: self.overlay.set_status("listening")
        self.audio.on_speech_end = lambda: self.overlay.set_status("thinking")
        
        self.code_panel = CodeAssistant()
        self.code_panel.solve_callback = self.on_code_request
        
        # REMOVE THIS ENTIRE SECTION:
        # self.stealth = None
        # if Config.STEALTH_ENABLED:
        #     try:
        #         self.stealth = StealthMode(Config.HIDE_FROM_APPS)
        #         self.stealth.on_state_change = self.on_stealth_change
        #     except Exception as e:
        #         logger.warning(f"Stealth mode initialization failed: {e}")
        
        self.setup_hotkeys()
        
        if Config.AUTO_SAVE:
            self.auto_save_timer()
        
        logger.info("S.A.G.E. Enhanced ready!")


    def on_settings_changed(self, settings):
        """Handle settings changes"""
        logger.info("Settings changed")
        
        # Update config if needed
        if settings.get("audio_device"):
            # Restart audio with new device
            self.audio.stop()
            time.sleep(0.5)
            self.audio = EnhancedAudioHandler(
                groq_api_key=Config.GROQ_API_KEY,
                device_index=settings.get("audio_device")
            )
            self.audio.on_transcription = self.on_transcription
            threading.Thread(target=self.audio.start, daemon=True).start()
            
            self.code_panel = CodeAssistant()
            self.code_panel.solve_callback = self.on_code_request
            
            # Stealth Mode
            # self.stealth = None
            # if Config.STEALTH_ENABLED:
            #     self.stealth = StealthMode(Config.HIDE_FROM_APPS)
            #     self.stealth.on_state_change = self.on_stealth_change
            
            # Hotkeys
            self.setup_hotkeys()
            
            # Auto-save timer
            if Config.AUTO_SAVE:
                self.auto_save_timer()
            
            logger.info("S.A.G.E. Enhanced ready!")
    
    def setup_hotkeys(self):
        """Setup hotkeys"""
        self.current_keys = set()
        
        def on_press(key):
            try:
                key_name = key.char if hasattr(key, 'char') else str(key).replace('Key.', '')
                self.current_keys.add(key_name.lower() if key_name else '')
                
                if 'ctrl_l' in self.current_keys or 'ctrl_r' in self.current_keys:
                    if 'shift' in self.current_keys or 'shift_r' in self.current_keys:
                        if 's' in self.current_keys:
                            self.toggle_overlay()
                        elif 'c' in self.current_keys:
                            self.toggle_code_panel()
                        elif 'x' in self.current_keys:
                            self.clear_context()
                        elif 'p' in self.current_keys:
                            self.overlay.show_settings()
                        elif 'r' in self.current_keys:  # ADD THIS - Restore from hidden
                            self.overlay.restore_window()
            except:
                pass
        
        def on_release(key):
            try:
                key_name = key.char if hasattr(key, 'char') else str(key).replace('Key.', '')
                self.current_keys.discard(key_name.lower() if key_name else '')
            except:
                pass
        
        self.kb_listener = keyboard.Listener(on_press=on_press, on_release=on_release)
        self.kb_listener.start()

    def toggle_overlay(self):
        """Toggle overlay visibility"""
        try:
            self.overlay.toggle_minimize()
        except Exception as e:
            logger.error(f"Failed to toggle overlay: {e}")
    
    def on_transcription(self, text: str):
        """Handle transcription"""
        logger.info(f"Question: {text}")
        
        # Update UI
        self.overlay.show_question(text)
        
        # Add to session
        self.session.add_message("user", text)
        
        # Check cache first
        if self.cache:
            cached = self.cache.get(text)
            if cached:
                self.overlay.show_answer(
                    cached['answer'],
                    "Cache",
                    cached.get('tokens', 0),
                    cached.get('confidence', 0.95)
                )
                return
        
        # Get RAG context
        rag_context = self.rag.get_context(
            text,
            top_k=Config.TOP_K_RESULTS,
            rerank_top_k=Config.RERANK_TOP_K
        )
        
        # Process in background
        threading.Thread(
            target=self.get_llm_response,
            args=(text, rag_context),
            daemon=True
        ).start()
    
    def get_llm_response(self, query: str, context: str = ""):
        """Get LLM response with retry logic"""
        mode = self.overlay.current_mode
        mode_config = Config.QUERY_MODES.get(mode, Config.QUERY_MODES["detailed"])
        
        # Build messages
        messages = [
            {
                "role": "system",
                "content": f"""You are SAGE - a brilliant AI assistant for technical interviews.

{mode_config['system']}

Expertise: Data Science, ML, DL, NLP, GenAI, LLMs, RAG, Statistics, Python, SQL, Cloud

Guidelines:
- Be concise and accurate
- Use bullet points for clarity
- Include code when relevant
- Cite documents when used
- Focus on practical implementation"""
            }
        ]
        
        if context:
            messages.append({"role": "system", "content": f"Context:\n{context}"})
        
        messages.append({"role": "user", "content": query})
        
        # Retry logic
        for attempt in range(Config.MAX_RETRIES):
            try:
                if Config.STREAMING:
                    # Streaming response
                    response = self.groq.chat.completions.create(
                        model=Config.MODEL,
                        messages=messages,
                        temperature=mode_config['temp'],
                        max_tokens=mode_config['max_tokens'],
                        stream=True
                    )
                    
                    full_answer = ""
                    for chunk in response:
                        if chunk.choices[0].delta.content:
                            full_answer += chunk.choices[0].delta.content
                            self.overlay.update_streaming(full_answer)
                    
                    answer = full_answer
                    tokens = len(full_answer.split()) * 1.3  # Estimate
                    
                else:
                    # Regular response
                    response = self.groq.chat.completions.create(
                        model=Config.MODEL,
                        messages=messages,
                        temperature=mode_config['temp'],
                        max_tokens=mode_config['max_tokens']
                    )
                    
                    answer = response.choices[0].message.content
                    tokens = response.usage.total_tokens
                
                # Calculate confidence based on context match
                confidence = 0.85 if context else 0.7
                
                # Update UI
                source = "RAG + LLM" if context else "LLM Only"
                self.overlay.show_answer(answer, source, int(tokens), confidence)
                
                # Add to session
                self.session.add_message("assistant", answer, {
                    "source": source,
                    "tokens": int(tokens),
                    "confidence": confidence
                })
                
                # Cache response
                if self.cache:
                    self.cache.set(query, {
                        'answer': answer,
                        'tokens': int(tokens),
                        'confidence': confidence
                    }, context)
                
                logger.info(f"Answer ready ({int(tokens)} tokens, {confidence:.0%} confidence)")
                break
                
            except Exception as e:
                logger.error(f"Attempt {attempt + 1} failed: {e}")
                if attempt < Config.MAX_RETRIES - 1:
                    time.sleep(Config.RETRY_DELAY * (attempt + 1))
                else:
                    self.overlay.show_answer(f"Error: {str(e)}", "Error", 0, 0.0)
    
    def on_code_request(self, problem: str):
        """Handle code solution"""
        logger.info("Code solution requested")
        
        prompt = f"""Solve this coding problem:

{problem}

Provide:
1. **Approach**: Explain the algorithm
2. **Python Code**: Clean, commented implementation
3. **Complexity**: Time and space analysis
4. **Test Cases**: Example inputs/outputs

Use proper Python syntax and best practices."""
        
        def get_solution():
            try:
                response = self.groq.chat.completions.create(
                    model=Config.MODEL,
                    messages=[
                        {"role": "system", "content": "You are an expert Python programmer and algorithms specialist."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.1,
                    max_tokens=2048
                )
                
                solution = response.choices[0].message.content
                self.code_panel.show_solution(solution)
                
            except Exception as e:
                logger.error(f"Code generation error: {e}")
                self.code_panel.show_solution(f"Error: {str(e)}")
        
        threading.Thread(target=get_solution, daemon=True).start()
    
    # def on_stealth_change(self, is_sharing: bool):
    #     """Handle stealth mode"""
    #     if is_sharing:
    #         logger.warning("Screen sharing detected")
    #         self.overlay.hide()
    #         self.code_panel.hide()
    #     else:
    #         logger.info("Screen sharing ended")
    #         self.overlay.show()
    
    def toggle_overlay(self):
        try:
            if self.overlay.window.state() == 'withdrawn':
                self.overlay.show()
            else:
                self.overlay.hide()
        except:
            pass
    
    def toggle_code_panel(self):
        try:
            if self.code_panel.window.state() == 'withdrawn':
                self.code_panel.show()
            else:
                self.code_panel.hide()
        except:
            pass
    
    def clear_context(self):
        """Clear context"""
        self.session.save_session()
        self.session.clear_session()
        self.overlay.clear()
        if self.cache:
            self.cache.clear()
        logger.info("Context and cache cleared")
    
    def auto_save_timer(self):
        """Auto-save session periodically"""
        def save_loop():
            while True:
                time.sleep(300)  # Every 5 minutes
                self.session.save_session()
                logger.debug("Session auto-saved")
        
        threading.Thread(target=save_loop, daemon=True).start()
    
    
    # def enable_manual_input(self):
    #     """Enable manual text input as backup"""
    #     def input_loop():
    #         import sys
    #         print("\n" + "="*60)
    #         print("MANUAL INPUT MODE ENABLED")
    #         print("Type your questions and press Enter")
    #         print("Type 'quit' to exit")
    #         print("="*60 + "\n")
            
    #         while True:
    #             try:
    #                 question = input("\n💭 Question: ").strip()
    #                 if question:
    #                     if question.lower() in ['quit', 'exit', 'q']:
    #                         print("Exiting manual input mode...")
    #                         break
    #                     # Process the question
    #                     self.on_transcription(question)
    #             except (EOFError, KeyboardInterrupt):
    #                 break
    #             except Exception as e:
    #                 logger.error(f"Manual input error: {e}")
        
    #     threading.Thread(target=input_loop, daemon=True).start()
    
    def start(self):
        """Start application"""
        logger.info("Starting S.A.G.E. Enhanced")
        
        # Start audio
        threading.Thread(target=self.audio.start, daemon=True).start()
        
        # Start stealth
        # if self.stealth is not None:
        #     self.stealth.start()
        
        # Enable manual input as backup
        # self.enable_manual_input()  # ADD THIS LINE
        
        # Print startup info...
        print("""
    ========================================================
    S.A.G.E. Enhanced is Ready!

    Modes:
    🎤 Voice Input: Speak naturally (auto-detected)
    ⌨️  Manual Input: Type in console window
    
    Features:
    - Enhanced RAG with reranking
    - Response streaming
    - Smart caching
    - Session persistence
    - 3 query modes (Quick/Detailed/Code)

    Hotkeys:
    Ctrl+Shift+S - Toggle overlay
    Ctrl+Shift+C - Code assistant
    Ctrl+Shift+X - Clear context

    Available Microphones: 
    - Check above for detected devices
    - Using: Auto-selected best device

    Put your PDFs in 'documents/' folder.
    Type questions in console or speak naturally!
    ========================================================
        """)
        
        # Run
        self.overlay.mainloop()


def main():
    print("""
╔════════════════════════════════════════════════════════════╗
║                                                            ║
║         🧠 S.A.G.E. v2.1 - Enhanced Edition               ║
║           Smart Automated Guidance Engine                  ║
║                                                            ║
║    Advanced RAG • Streaming • Caching • Sessions          ║
║                                                            ║
╚════════════════════════════════════════════════════════════╝
    """)
    
    try:
        app = EnhancedSAGE()
        app.start()
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()