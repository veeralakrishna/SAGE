import psutil
import threading
import time
import logging
from typing import Callable, List

logger = logging.getLogger(__name__)

class StealthMode:
    """Simple screen share detection"""
    
    def __init__(self, monitored_apps: List[str]):
        self.monitored_apps = [app.lower() for app in monitored_apps]
        self.is_monitoring = False
        self.is_screen_sharing = False
        self.on_state_change: Callable = None
        
    def start(self):
        """Start monitoring"""
        self.is_monitoring = True
        threading.Thread(target=self._monitor_loop, daemon=True).start()
        logger.info("🕵️ Stealth mode activated")
    
    def stop(self):
        """Stop monitoring"""
        self.is_monitoring = False
    
    def _monitor_loop(self):
        """Monitor for screen sharing apps"""
        while self.is_monitoring:
            try:
                sharing = False
                
                for proc in psutil.process_iter(['name']):
                    proc_name = proc.info['name'].lower() if proc.info['name'] else ""
                    if any(app in proc_name for app in self.monitored_apps):
                        sharing = True
                        break
                
                # State changed
                if sharing != self.is_screen_sharing:
                    self.is_screen_sharing = sharing
                    if self.on_state_change:
                        self.on_state_change(sharing)
                    
                    if sharing:
                        logger.warning("⚠️ Screen sharing detected - hiding overlay")
                    else:
                        logger.info("✅ Screen sharing ended")
                
            except Exception as e:
                logger.error(f"Monitoring error: {e}")
            
            time.sleep(1.0)