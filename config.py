import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

class Config:
    # API
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    
    # Models
    MODEL = "llama-3.3-70b-versatile"
    TEMPERATURE = 0.3
    
    # RAG - Enhanced
    EMBEDDING_MODEL = "all-MiniLM-L6-v2"
    RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"  # For reranking
    DOCS_PATH = Path("./documents")
    VECTOR_DB_PATH = Path("./vector_db")
    TOP_K_RESULTS = 5  # Retrieve more, then rerank
    RERANK_TOP_K = 3  # Final top results after reranking
    CHUNK_SIZE = 400  # Smaller chunks for better precision
    CHUNK_OVERLAP = 50
    USE_HYBRID_SEARCH = True  # Combine semantic + keyword search
    
    # Audio - Enhanced
    SAMPLE_RATE = 16000
    CHUNK_SIZE = 1024
    SILENCE_THRESHOLD = 1.5
    MIN_SPEECH_DURATION = 0.5  # Minimum seconds of speech
    NOISE_REDUCTION = True  # Enable noise reduction
    
    # Response Generation
    STREAMING = True  # Stream responses for faster UX
    MAX_TOKENS = 2048
    CONTEXT_WINDOW = 6000  # Max context tokens
    AUTO_SUMMARIZE_THRESHOLD = 10  # Summarize after N messages
    
    # Caching
    ENABLE_CACHE = True
    CACHE_PATH = Path("./cache")
    CACHE_TTL = 3600  # 1 hour
    
    # Session Management
    SESSIONS_PATH = Path("./sessions")
    AUTO_SAVE = True
    
    # UI
    # Overlay positioning
    OVERLAY_WIDTH = 500
    OVERLAY_HEIGHT = 700
    OVERLAY_POSITION = "top-right"
    OVERLAY_OPACITY = 0.95
    SHOW_HISTORY = True
    SHOW_CONFIDENCE = True
    
    


    # Fallback: Position outside typical screen share area
    # Set to True to position on secondary monitor if available
    USE_SECONDARY_MONITOR = True  # ADD THIS
    
    # Stealth
    # STEALTH_ENABLED = True
    # HIDE_FROM_APPS = ["teams", "zoom", "meet", "webex", "obs", "discord"]
    
    # NEW: Window-level stealth (built into overlay)
    OVERLAY_STEALTH = True  # Exclude overlay from screen capture
    
    # Hotkeys
    TOGGLE_HOTKEY = "<ctrl>+<shift>+s"
    CODE_PANEL_HOTKEY = "<ctrl>+<shift>+c"
    CLEAR_HOTKEY = "<ctrl>+<shift>+x"
    SETTINGS_HOTKEY = "<ctrl>+<shift>+p"
    
    # Query Modes
    QUERY_MODES = {
        "quick": {"temp": 0.2, "max_tokens": 512, "system": "Give a brief, focused answer."},
        "detailed": {"temp": 0.3, "max_tokens": 2048, "system": "Provide a comprehensive, detailed explanation."},
        "code": {"temp": 0.1, "max_tokens": 2048, "system": "Focus on code implementation with examples."}
    }
    DEFAULT_MODE = "detailed"
    
    # Performance
    MAX_RETRIES = 3
    RETRY_DELAY = 1.0  # seconds
    REQUEST_TIMEOUT = 30
    
    @classmethod
    def validate(cls):
        if not cls.GROQ_API_KEY:
            raise ValueError("❌ GROQ_API_KEY not found in .env")
        
        # Create directories
        for path in [cls.DOCS_PATH, cls.VECTOR_DB_PATH, cls.CACHE_PATH, cls.SESSIONS_PATH]:
            path.mkdir(exist_ok=True, parents=True)
        
        Path("logs").mkdir(exist_ok=True)