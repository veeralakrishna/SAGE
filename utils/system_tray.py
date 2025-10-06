import logging
from pathlib import Path
import threading
try:
    from pystray import Icon, Menu, MenuItem
    from PIL import Image, ImageDraw
    PYSTRAY_AVAILABLE = True
except ImportError:
    PYSTRAY_AVAILABLE = False
    logging.warning("pystray not available - system tray disabled")

logger = logging.getLogger(__name__)

class SystemTrayIcon:
    """System tray icon for S.A.G.E."""
    
    def __init__(self, app_name="S.A.G.E."):
        self.app_name = app_name
        self.icon = None
        self.is_running = False
        
        # Callbacks
        self.on_show = None
        self.on_hide = None
        self.on_settings = None
        self.on_quit = None
        
    def create_icon_image(self):
        """Create a simple icon image"""
        # Create a 64x64 image with a brain emoji representation
        width = 64
        height = 64
        
        image = Image.new('RGB', (width, height), color=(0, 217, 255))
        dc = ImageDraw.Draw(image)
        
        # Draw a simple brain-like shape
        # Outer circle
        dc.ellipse([8, 8, 56, 56], fill=(30, 30, 40), outline=(0, 217, 255), width=2)
        
        # Inner details (simplified brain)
        dc.arc([16, 20, 32, 40], 180, 360, fill=(0, 217, 255), width=2)
        dc.arc([32, 20, 48, 40], 180, 360, fill=(0, 217, 255), width=2)
        dc.arc([20, 28, 44, 48], 0, 180, fill=(0, 217, 255), width=2)
        
        return image
    
    def create_menu(self):
        """Create system tray menu"""
        return Menu(
            MenuItem(
                '🧠 Show S.A.G.E.',
                self._on_show_clicked,
                default=True
            ),
            MenuItem(
                '− Hide S.A.G.E.',
                self._on_hide_clicked
            ),
            Menu.SEPARATOR,
            MenuItem(
                '⚙️ Settings',
                self._on_settings_clicked
            ),
            MenuItem(
                '💻 Code Assistant',
                self._on_code_clicked
            ),
            Menu.SEPARATOR,
            MenuItem(
                '❌ Quit',
                self._on_quit_clicked
            )
        )
    
    def _on_show_clicked(self, icon, item):
        """Handle show menu item"""
        if self.on_show:
            self.on_show()
    
    def _on_hide_clicked(self, icon, item):
        """Handle hide menu item"""
        if self.on_hide:
            self.on_hide()
    
    def _on_settings_clicked(self, icon, item):
        """Handle settings menu item"""
        if self.on_settings:
            self.on_settings()
    
    def _on_code_clicked(self, icon, item):
        """Handle code assistant menu item"""
        # This will be connected to code panel
        pass
    
    def _on_quit_clicked(self, icon, item):
        """Handle quit menu item"""
        if self.on_quit:
            self.on_quit()
    
    def start(self):
        """Start system tray icon"""
        if not PYSTRAY_AVAILABLE:
            logger.warning("System tray not available (pystray not installed)")
            return False
        
        try:
            image = self.create_icon_image()
            menu = self.create_menu()
            
            self.icon = Icon(
                self.app_name,
                image,
                self.app_name,
                menu
            )
            
            self.is_running = True
            
            # Run in separate thread
            tray_thread = threading.Thread(target=self.icon.run, daemon=True)
            tray_thread.start()
            
            logger.info("System tray icon started")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start system tray: {e}")
            return False
    
    def stop(self):
        """Stop system tray icon"""
        if self.icon and self.is_running:
            try:
                self.icon.stop()
                self.is_running = False
                logger.info("System tray icon stopped")
            except Exception as e:
                logger.error(f"Error stopping system tray: {e}")
    
    def update_tooltip(self, text):
        """Update tray icon tooltip"""
        if self.icon:
            self.icon.title = text