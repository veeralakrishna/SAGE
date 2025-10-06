import logging
import ctypes
from ctypes import wintypes
import sys
import time

logger = logging.getLogger(__name__)

# Windows API constants
WDA_EXCLUDEFROMCAPTURE = 0x00000011
WDA_MONITOR = 0x00000001
WDA_NONE = 0x00000000

# DWM constants
DWMWA_EXCLUDED_FROM_PEEK = 12
DWMWA_CLOAK = 13
DWMWA_WINDOW_CORNER_PREFERENCE = 33

# Window styles
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

# Load Windows DLLs
try:
    user32 = ctypes.windll.user32
    dwmapi = ctypes.windll.dwmapi
    kernel32 = ctypes.windll.kernel32
    
    # Define function signatures
    user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.SetWindowDisplayAffinity.restype = wintypes.BOOL
    
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = wintypes.LONG
    
    user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
    user32.SetWindowLongW.restype = wintypes.LONG
    
except Exception as e:
    logger.error(f"Failed to load Windows DLLs: {e}")
    user32 = None
    dwmapi = None
    kernel32 = None

class WindowStealth:
    """Make window invisible to screen capture/sharing"""
    
    @staticmethod
    def get_windows_build():
        """Get Windows build number"""
        try:
            if not WindowStealth.is_windows():
                return 0
            
            import platform
            build = platform.version()
            # Extract build number from version string like "10.0.19041"
            parts = build.split('.')
            if len(parts) >= 3:
                return int(parts[2])
            return 0
        except:
            return 0
    
    @staticmethod
    def is_windows():
        """Check if running on Windows"""
        return sys.platform == 'win32'
    
    @staticmethod
    def is_supported():
        """Check if Windows version supports screen capture exclusion"""
        build = WindowStealth.get_windows_build()
        # Windows 10 2004 (build 19041) or newer required
        supported = build >= 19041
        
        if not supported:
            logger.warning(f"Windows build {build} detected. Build 19041+ required for stealth mode.")
        
        return supported
    
    @staticmethod
    def get_window_handle_from_tk(tk_window):
        """
        Get Windows window handle from Tkinter/CustomTkinter window
        
        Args:
            tk_window: Tkinter or CustomTkinter window object
        
        Returns:
            int: Window handle (HWND) or None
        """
        try:
            # Method 1: Direct winfo_id (works for customtkinter)
            hwnd = tk_window.winfo_id()
            if hwnd and hwnd > 0:
                logger.debug(f"Got window handle: {hwnd}")
                return hwnd
        except Exception as e:
            logger.debug(f"Method 1 failed: {e}")
        
        try:
            # Method 2: Try frame attribute
            if hasattr(tk_window, 'frame'):
                hwnd = tk_window.frame.winfo_id()
                if hwnd and hwnd > 0:
                    logger.debug(f"Got window handle from frame: {hwnd}")
                    return hwnd
        except Exception as e:
            logger.debug(f"Method 2 failed: {e}")
        
        try:
            # Method 3: Get from window geometry
            tk_window.update_idletasks()
            hwnd = tk_window.winfo_id()
            if hwnd and hwnd > 0:
                logger.debug(f"Got window handle after update: {hwnd}")
                return hwnd
        except Exception as e:
            logger.debug(f"Method 3 failed: {e}")
        
        logger.error("Failed to get window handle")
        return None
    
    @staticmethod
    def make_window_non_capturable(window_handle, retry_count=3):
        """
        Make window invisible to screen capture using Windows API
        
        Args:
            window_handle: The window handle (HWND)
            retry_count: Number of retry attempts
        
        Returns:
            bool: True if successful
        """
        if not WindowStealth.is_windows():
            logger.warning("Screen capture exclusion only works on Windows")
            return False
        
        if not user32 or not dwmapi:
            logger.error("Windows API not available")
            return False
        
        if not WindowStealth.is_supported():
            logger.warning("Windows version doesn't support SetWindowDisplayAffinity")
            # Try alternative methods anyway
        
        try:
            hwnd = int(window_handle)
            
            if hwnd <= 0:
                logger.error(f"Invalid window handle: {hwnd}")
                return False
            
            logger.info(f"Attempting to make window non-capturable (HWND: {hwnd})")
            
            # Try multiple times with delays
            for attempt in range(retry_count):
                if attempt > 0:
                    logger.debug(f"Retry attempt {attempt + 1}/{retry_count}")
                    time.sleep(0.2)
                
                # Method 1: SetWindowDisplayAffinity (Primary method for Windows 10+)
                try:
                    result = user32.SetWindowDisplayAffinity(
                        wintypes.HWND(hwnd),
                        wintypes.DWORD(WDA_EXCLUDEFROMCAPTURE)
                    )
                    
                    if result:
                        # Verify it was set
                        verify = user32.GetWindowDisplayAffinity(
                            wintypes.HWND(hwnd),
                            ctypes.byref(wintypes.DWORD())
                        )
                        
                        logger.info("✓ Window excluded from screen capture (SetWindowDisplayAffinity)")
                        return True
                    else:
                        error_code = kernel32.GetLastError() if kernel32 else 0
                        logger.debug(f"SetWindowDisplayAffinity failed with error code: {error_code}")
                        
                except Exception as e:
                    logger.debug(f"SetWindowDisplayAffinity exception: {e}")
                
                # Method 2: WS_EX_LAYERED style (Alternative for older Windows)
                try:
                    # Get current window style
                    current_style = user32.GetWindowLongW(
                        wintypes.HWND(hwnd),
                        GWL_EXSTYLE
                    )
                    
                    # Add WS_EX_LAYERED and WS_EX_TOOLWINDOW
                    new_style = current_style | WS_EX_LAYERED | WS_EX_TOOLWINDOW
                    
                    result = user32.SetWindowLongW(
                        wintypes.HWND(hwnd),
                        GWL_EXSTYLE,
                        new_style
                    )
                    
                    if result != 0:
                        logger.info("✓ Window style modified (WS_EX_LAYERED)")
                        return True
                        
                except Exception as e:
                    logger.debug(f"Window style modification failed: {e}")
                
                # Method 3: DWM attributes
                try:
                    # Try DWMWA_EXCLUDED_FROM_PEEK
                    exclude = ctypes.c_int(1)
                    result = dwmapi.DwmSetWindowAttribute(
                        wintypes.HWND(hwnd),
                        wintypes.DWORD(DWMWA_EXCLUDED_FROM_PEEK),
                        ctypes.byref(exclude),
                        ctypes.sizeof(exclude)
                    )
                    
                    if result == 0:
                        logger.info("✓ Window excluded via DWM attribute")
                        return True
                        
                except Exception as e:
                    logger.debug(f"DWM attribute method failed: {e}")
            
            logger.warning("All stealth methods failed")
            return False
            
        except Exception as e:
            logger.error(f"Error making window non-capturable: {e}")
            return False
    
    @staticmethod
    def make_window_capturable(window_handle):
        """
        Make window visible to screen capture again
        
        Args:
            window_handle: The window handle (HWND)
        
        Returns:
            bool: True if successful
        """
        if not WindowStealth.is_windows() or not user32:
            return False
        
        try:
            hwnd = int(window_handle)
            
            # Remove display affinity
            result = user32.SetWindowDisplayAffinity(
                wintypes.HWND(hwnd),
                wintypes.DWORD(WDA_NONE)
            )
            
            if result:
                logger.info("Window now visible to screen capture")
                return True
            else:
                logger.warning("Failed to make window capturable")
                return False
                
        except Exception as e:
            logger.error(f"Error making window capturable: {e}")
            return False
    
    @staticmethod
    def apply_stealth_to_tk_window(tk_window, enable=True, retry_count=3):
        """
        Convenience method to apply/remove stealth from Tk window
        
        Args:
            tk_window: Tkinter/CustomTkinter window
            enable: True to enable stealth, False to disable
            retry_count: Number of retry attempts
        
        Returns:
            bool: True if successful
        """
        # Ensure window is fully rendered
        tk_window.update_idletasks()
        tk_window.update()
        
        # Small delay to ensure window is ready
        time.sleep(0.1)
        
        hwnd = WindowStealth.get_window_handle_from_tk(tk_window)
        
        if not hwnd:
            logger.error("Could not get window handle")
            return False
        
        if enable:
            return WindowStealth.make_window_non_capturable(hwnd, retry_count)
        else:
            return WindowStealth.make_window_capturable(hwnd)