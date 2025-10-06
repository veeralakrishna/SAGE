import json
from pathlib import Path
from datetime import datetime
import logging
from typing import List, Dict

logger = logging.getLogger(__name__)

class SessionManager:
    """Manage conversation sessions"""
    
    def __init__(self, sessions_path: Path):
        self.sessions_path = sessions_path
        self.current_session = {
            "id": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "started_at": datetime.now().isoformat(),
            "messages": []
        }
    
    def add_message(self, role: str, content: str, metadata: dict = None):
        """Add message to current session"""
        self.current_session["messages"].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        })
    
    def save_session(self):
        """Save current session"""
        try:
            session_file = self.sessions_path / f"{self.current_session['id']}.json"
            with open(session_file, 'w') as f:
                json.dump(self.current_session, f, indent=2)
            logger.info(f"Session saved: {session_file.name}")
        except Exception as e:
            logger.error(f"Failed to save session: {e}")
    
    def load_session(self, session_id: str) -> bool:
        """Load a session"""
        try:
            session_file = self.sessions_path / f"{session_id}.json"
            with open(session_file, 'r') as f:
                self.current_session = json.load(f)
            logger.info(f"Session loaded: {session_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to load session: {e}")
            return False
    
    def list_sessions(self) -> List[Dict]:
        """List all sessions"""
        sessions = []
        for file in self.sessions_path.glob("*.json"):
            try:
                with open(file, 'r') as f:
                    session = json.load(f)
                    sessions.append({
                        "id": session["id"],
                        "started_at": session["started_at"],
                        "message_count": len(session["messages"])
                    })
            except:
                pass
        
        return sorted(sessions, key=lambda x: x["started_at"], reverse=True)
    
    def get_messages(self) -> List[Dict]:
        """Get messages from current session"""
        return self.current_session["messages"]
    
    def clear_session(self):
        """Start new session"""
        self.save_session()
        self.current_session = {
            "id": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "started_at": datetime.now().isoformat(),
            "messages": []
        }