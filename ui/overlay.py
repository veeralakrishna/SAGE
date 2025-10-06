import customtkinter as ctk
from typing import Callable
import logging
import json
from pathlib import Path
from utils.window_stealth import WindowStealth
from utils.system_tray import SystemTrayIcon

logger = logging.getLogger(__name__)

class EnhancedOverlay:
    """Enhanced overlay with full settings control"""
    
    def __init__(self, width=550, height=750, position="top-right", opacity=0.95):
        self.width = width
        self.height = height
        self.opacity_value = opacity
        
        # Load settings
        self.settings_file = Path("settings.json")
        self.load_settings()
        
        # State
        self.current_mode = self.settings.get("mode", "detailed")
        self.show_confidence = self.settings.get("show_confidence", True)
        self.font_size = self.settings.get("font_size", 13)
        self.pinned_responses = []
        self.response_history = []
        
        # Stealth settings
        self.stealth_enabled = self.settings.get("stealth_mode", True)  # ADD THIS
        
        # Callbacks
        self.on_settings_change: Callable = None
        
        # Create window
        self.window = ctk.CTk()
        self.window.title("S.A.G.E.")
        
        ctk.set_appearance_mode(self.settings.get("theme", "dark"))
        ctk.set_default_color_theme("blue")
        
        # IMPORTANT: Keep window in taskbar even with overrideredirect
        self.window.overrideredirect(True)
        
        # ADD THIS: Create system tray icon
        self.tray_icon = SystemTrayIcon("S.A.G.E.")
        self.tray_icon.on_show = self.restore_window
        self.tray_icon.on_hide = self.hide_to_tray
        self.tray_icon.on_settings = self.show_settings
        self.tray_icon.on_quit = self.quit_app
        
        self.window.geometry(f"{width}x{height}")
        self.window.attributes('-topmost', self.settings.get("always_on_top", True))
        self.window.attributes('-alpha', opacity)
        self.window.overrideredirect(True)
        
        self.position_window(position)
        self.build_ui()
        
        # Apply screen capture exclusion AFTER window is created
        self.window.update_idletasks()  # Ensure window is fully created
        self.apply_stealth_mode()  # ADD THIS
        
        # Dragging
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.window.bind('<Button-1>', self.start_drag)
        self.window.bind('<B1-Motion>', self.on_drag)
        
        # Protocol for cleanup
        self.window.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Start tray icon at the end of __init__
        self.window.after(1000, self.tray_icon.start)
    
    def load_settings(self):
        """Load settings from file"""
        default_settings = {
            "theme": "dark",
            "font_size": 13,
            "opacity": 0.95,
            "mode": "detailed",
            "show_confidence": True,
            "always_on_top": True,
            "position": "top-right",
            "audio_device": None,
            "auto_save": True
        }
        
        try:
            if self.settings_file.exists():
                with open(self.settings_file, 'r') as f:
                    loaded = json.load(f)
                    default_settings.update(loaded)
        except Exception as e:
            logger.error(f"Failed to load settings: {e}")
        
        self.settings = default_settings
        
        
    def apply_stealth_mode(self):
        """Apply screen capture exclusion to window"""
        if not self.stealth_enabled:
            logger.info("Stealth mode disabled - window will be visible in screen shares")
            return
        
        # Check Windows version
        if not WindowStealth.is_supported():
            logger.warning("="*60)
            logger.warning("STEALTH MODE UNAVAILABLE")
            logger.warning("Requires: Windows 10 version 2004 (build 19041) or newer")
            logger.warning(f"Your build: {WindowStealth.get_windows_build()}")
            logger.warning("Overlay WILL BE VISIBLE in screen shares!")
            logger.warning("="*60)
            return
        
        try:
            # Schedule stealth application after window is fully loaded
            self.window.after(100, self._apply_stealth_attempt_1)
        except Exception as e:
            logger.error(f"Failed to schedule stealth mode: {e}")

    def _apply_stealth_attempt_1(self):
        """First attempt to apply stealth"""
        success = WindowStealth.apply_stealth_to_tk_window(self.window, enable=True, retry_count=3)
        
        if success:
            logger.info("="*60)
            logger.info("✓ STEALTH MODE ACTIVE")
            logger.info("✓ Window is EXCLUDED from screen capture")
            logger.info("✓ You can see it, interviewer CANNOT")
            logger.info("="*60)
        else:
            # Try again after longer delay
            logger.warning("First stealth attempt failed, retrying...")
            self.window.after(500, self._apply_stealth_attempt_2)

    def _apply_stealth_attempt_2(self):
        """Second attempt to apply stealth"""
        # Force window update
        self.window.update_idletasks()
        self.window.update()
        
        success = WindowStealth.apply_stealth_to_tk_window(self.window, enable=True, retry_count=5)
        
        if success:
            logger.info("✓ STEALTH MODE ACTIVE (retry successful)")
        else:
            logger.error("="*60)
            logger.error("✗ STEALTH MODE FAILED")
            logger.error("✗ Window MAY BE VISIBLE in screen shares")
            logger.error("")
            logger.error("Possible solutions:")
            logger.error("1. Update Windows to latest version")
            logger.error("2. Run as Administrator")
            logger.error("3. Restart the application")
            logger.error("4. Check Windows Settings > Privacy > Screen Capture")
            logger.error("="*60)
            
            # Offer to disable stealth
            self.stealth_enabled = False
            self.settings["stealth_mode"] = False
            self.save_settings()

    def _apply_stealth_delayed(self):
        """Apply stealth mode after delay"""
        try:
            hwnd = WindowStealth.get_window_handle_from_tk(self.window)
            
            if hwnd:
                success = WindowStealth.make_window_non_capturable(hwnd)
                
                if success:
                    logger.info("STEALTH MODE ACTIVE: Window excluded from screen capture")
                    logger.info("You can see it, but interviewer CANNOT when you share screen")
                else:
                    logger.warning("Stealth mode failed - window may be visible in screen shares")
                    logger.warning("This feature requires Windows 10 (build 2004) or newer")
            else:
                logger.error("Could not get window handle for stealth mode")
                
        except Exception as e:
            logger.error(f"Error applying stealth mode: {e}")
    
    def save_settings(self):
        """Save settings to file"""
        try:
            with open(self.settings_file, 'w') as f:
                json.dump(self.settings, f, indent=2)
            logger.info("Settings saved")
        except Exception as e:
            logger.error(f"Failed to save settings: {e}")
    
    def build_ui(self):
        """Build enhanced UI"""
        # Main frame
        main_frame = ctk.CTkFrame(self.window, corner_radius=15)
        main_frame.pack(fill="both", expand=True, padx=2, pady=2)
        
        # ===== HEADER =====
        header_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        header_frame.pack(fill="x", padx=15, pady=15)
        
        # Title
        title = ctk.CTkLabel(
            header_frame,
            text="S.A.G.E.",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#00D9FF"
        )
        title.pack(side="left")
        
        # Mode selector
        self.mode_var = ctk.StringVar(value=self.current_mode)
        mode_menu = ctk.CTkOptionMenu(
            header_frame,
            variable=self.mode_var,
            values=["quick", "detailed", "code"],
            width=100,
            height=25,
            font=ctk.CTkFont(size=10),
            command=self.on_mode_change
        )
        mode_menu.pack(side="left", padx=10)
        
        # Status indicator
        self.status_label = ctk.CTkLabel(
            header_frame,
            text="●",
            font=ctk.CTkFont(size=16),
            text_color="#555555"
        )
        self.status_label.pack(side="left", padx=5)
        
        # ===== BUTTON BAR (RIGHT SIDE) =====
        btn_frame = ctk.CTkFrame(header_frame, fg_color="transparent")
        btn_frame.pack(side="right")

        # History button
        ctk.CTkButton(
            btn_frame,
            text="📜",
            width=30,
            height=30,
            corner_radius=15,
            fg_color="#555555",
            hover_color="#777777",
            font=ctk.CTkFont(size=12),
            command=self.show_history
        ).pack(side="left", padx=2)

        # Pin button
        ctk.CTkButton(
            btn_frame,
            text="📌",
            width=30,
            height=30,
            corner_radius=15,
            fg_color="#555555",
            hover_color="#777777",
            font=ctk.CTkFont(size=12),
            command=self.pin_current_response
        ).pack(side="left", padx=2)

        # Export button
        ctk.CTkButton(
            btn_frame,
            text="💾",
            width=30,
            height=30,
            corner_radius=15,
            fg_color="#555555",
            hover_color="#777777",
            font=ctk.CTkFont(size=12),
            command=self.export_session
        ).pack(side="left", padx=2)

        # Settings button
        ctk.CTkButton(
            btn_frame,
            text="⚙",
            width=30,
            height=30,
            corner_radius=15,
            fg_color="#555555",
            hover_color="#777777",
            font=ctk.CTkFont(size=14),
            command=self.show_settings
        ).pack(side="left", padx=2)

        # Minimize button (hides to tray)
        ctk.CTkButton(
            btn_frame,
            text="−",
            width=30,
            height=30,
            corner_radius=15,
            fg_color="#555555",
            hover_color="#777777",
            font=ctk.CTkFont(size=16, weight="bold"),
            command=self.hide_to_tray
        ).pack(side="left", padx=2)

        # Close button (hide to tray with confirmation)
        ctk.CTkButton(
            btn_frame,
            text="×",
            width=30,
            height=30,
            corner_radius=15,
            fg_color="#FF5050",
            hover_color="#FF3030",
            font=ctk.CTkFont(size=18, weight="bold"),
            command=self.hide_to_tray  # Just hide, don't quit
        ).pack(side="left", padx=2)

        # Quit button (actual quit with confirmation)
        ctk.CTkButton(
            btn_frame,
            text="⏻",  # Power symbol
            width=30,
            height=30,
            corner_radius=15,
            fg_color="#AA0000",
            hover_color="#DD0000",
            font=ctk.CTkFont(size=14),
            command=self.confirm_quit
        ).pack(side="left", padx=2)
        
        # ===== CONTENT AREA =====
        content_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        content_frame.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        
        # Question section
        q_header = ctk.CTkFrame(content_frame, fg_color="transparent")
        q_header.pack(fill="x", pady=(0, 5))
        
        ctk.CTkLabel(
            q_header,
            text="Question:",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#888888"
        ).pack(side="left")
        
        # Question counter
        self.q_counter = ctk.CTkLabel(
            q_header,
            text="",
            font=ctk.CTkFont(size=9),
            text_color="#666666"
        )
        self.q_counter.pack(side="right")
        
        self.question_text = ctk.CTkTextbox(
            content_frame,
            height=90,
            font=ctk.CTkFont(size=self.font_size),
            fg_color="#1E1E2E",
            border_width=1,
            border_color="#444444",
            wrap="word"
        )
        self.question_text.pack(fill="x", pady=(0, 15))
        
        # Answer section with header
        answer_header = ctk.CTkFrame(content_frame, fg_color="transparent")
        answer_header.pack(fill="x", pady=(0, 5))
        
        ctk.CTkLabel(
            answer_header,
            text="Answer:",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#888888"
        ).pack(side="left")
        
        # Confidence bar
        if self.show_confidence:
            self.confidence_bar = ctk.CTkProgressBar(
                answer_header,
                width=100,
                height=8,
                progress_color="#00FF88"
            )
            self.confidence_bar.pack(side="right", padx=5)
            self.confidence_bar.set(0)
        
        # Token counter
        self.token_label = ctk.CTkLabel(
            answer_header,
            text="0 tokens",
            font=ctk.CTkFont(size=9),
            text_color="#666666"
        )
        self.token_label.pack(side="right", padx=5)
        
        self.answer_text = ctk.CTkTextbox(
            content_frame,
            font=ctk.CTkFont(size=self.font_size),
            fg_color="#1E1E2E",
            border_width=1,
            border_color="#00D9FF",
            wrap="word"
        )
        self.answer_text.pack(fill="both", expand=True, pady=(0, 10))
        
        # Footer with actions
        footer_frame = ctk.CTkFrame(content_frame, fg_color="transparent")
        footer_frame.pack(fill="x")
        
        self.info_label = ctk.CTkLabel(
            footer_frame,
            text="",
            font=ctk.CTkFont(size=10),
            text_color="#666666"
        )
        self.info_label.pack(side="left")
        
        # Action buttons
        action_frame = ctk.CTkFrame(footer_frame, fg_color="transparent")
        action_frame.pack(side="right")
        
        # Copy button
        ctk.CTkButton(
            action_frame,
            text="📋 Copy",
            width=60,
            height=25,
            corner_radius=5,
            fg_color="#444444",
            hover_color="#666666",
            font=ctk.CTkFont(size=10),
            command=self.copy_answer
        ).pack(side="left", padx=2)
        
        # Clear button
        ctk.CTkButton(
            action_frame,
            text="🗑 Clear",
            width=60,
            height=25,
            corner_radius=5,
            fg_color="#444444",
            hover_color="#666666",
            font=ctk.CTkFont(size=10),
            command=self.clear
        ).pack(side="left", padx=2)
    
    # ============================================================
    # WINDOW MANAGEMENT METHODS
    # ============================================================
    
    def restore_window(self):
        """Restore window from tray/hidden state"""
        try:
            self.window.deiconify()
            self.window.lift()
            self.window.focus_force()
            logger.info("Window restored")
        except Exception as e:
            logger.error(f"Error restoring window: {e}")
    
    def hide_to_tray(self):
        """Hide window to system tray"""
        try:
            self.window.withdraw()
            if hasattr(self, 'tray_icon') and self.tray_icon and self.tray_icon.is_running:
                self.tray_icon.update_tooltip("S.A.G.E. - Click to show")
            logger.info("Window hidden to tray")
        except Exception as e:
            logger.error(f"Error hiding window: {e}")
    
    def toggle_minimize(self):
        """Toggle window visibility"""
        try:
            if self.window.state() == 'withdrawn':
                self.restore_window()
            else:
                self.hide_to_tray()
        except Exception as e:
            logger.error(f"Error toggling minimize: {e}")
    
    def confirm_quit(self):
        """Confirm before quitting"""
        try:
            # Create a simple confirmation dialog
            confirm_window = ctk.CTkToplevel(self.window)
            confirm_window.title("Quit S.A.G.E.")
            confirm_window.geometry("400x180")
            confirm_window.attributes('-topmost', True)
            confirm_window.resizable(False, False)
            
            # Center the dialog
            confirm_window.update_idletasks()
            x = self.window.winfo_x() + (self.window.winfo_width() // 2) - 200
            y = self.window.winfo_y() + (self.window.winfo_height() // 2) - 90
            confirm_window.geometry(f"+{x}+{y}")
            
            # Message
            ctk.CTkLabel(
                confirm_window,
                text="Quit S.A.G.E.?",
                font=ctk.CTkFont(size=18, weight="bold")
            ).pack(pady=20)
            
            ctk.CTkLabel(
                confirm_window,
                text="Are you sure you want to quit?\n\n"
                     "Tip: Use minimize (−) to hide to tray instead.",
                font=ctk.CTkFont(size=12)
            ).pack(pady=10)
            
            # Buttons
            btn_frame = ctk.CTkFrame(confirm_window, fg_color="transparent")
            btn_frame.pack(pady=20)
            
            def do_quit():
                confirm_window.destroy()
                self.quit_app()
            
            def cancel():
                confirm_window.destroy()
            
            ctk.CTkButton(
                btn_frame,
                text="Yes, Quit",
                width=120,
                fg_color="#FF5050",
                hover_color="#FF3030",
                command=do_quit
            ).pack(side="left", padx=10)
            
            ctk.CTkButton(
                btn_frame,
                text="Cancel",
                width=120,
                fg_color="#555555",
                hover_color="#777777",
                command=cancel
            ).pack(side="left", padx=10)
            
        except Exception as e:
            logger.error(f"Error showing quit confirmation: {e}")
            # If dialog fails, just quit
            self.quit_app()
    
    def quit_app(self):
        """Quit application completely"""
        try:
            logger.info("Quitting S.A.G.E.")
            
            # Save settings
            self.save_settings()
            
            # Stop tray icon if exists
            if hasattr(self, 'tray_icon') and self.tray_icon:
                try:
                    self.tray_icon.stop()
                except:
                    pass
            
            # Destroy window
            try:
                self.window.quit()
                self.window.destroy()
            except:
                pass
            
            # Force exit if window.quit() doesn't work
            import sys
            sys.exit(0)
            
        except Exception as e:
            logger.error(f"Error during quit: {e}")
            import sys
            sys.exit(0)
    
    # ============================================================
    # END WINDOW MANAGEMENT METHODS
    # ============================================================
    
    
    def show_settings(self):
        """Show comprehensive settings panel"""
        settings_window = ctk.CTkToplevel(self.window)
        settings_window.title("Settings")
        settings_window.geometry("500x650")
        settings_window.attributes('-topmost', True)
        
        # Title
        ctk.CTkLabel(
            settings_window,
            text="⚙️ Settings",
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=20)
        
        # Scrollable frame
        scroll_frame = ctk.CTkScrollableFrame(settings_window, width=450, height=500)
        scroll_frame.pack(pady=10, padx=20, fill="both", expand=True)
        
        # === APPEARANCE ===
        ctk.CTkLabel(
            scroll_frame,
            text="Appearance",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", pady=(10, 5))
        
        # Opacity slider
        opacity_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        opacity_frame.pack(fill="x", pady=5)
        
        ctk.CTkLabel(
            opacity_frame,
            text="Transparency:",
            font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=5)
        
        self.opacity_value_label = ctk.CTkLabel(
            opacity_frame,
            text=f"{int(self.opacity_value * 100)}%",
            font=ctk.CTkFont(size=12),
            text_color="#00D9FF"
        )
        self.opacity_value_label.pack(side="right", padx=5)
        
        opacity_slider = ctk.CTkSlider(
            scroll_frame,
            from_=0.3,
            to=1.0,
            number_of_steps=14,
            command=self.on_opacity_change
        )
        opacity_slider.set(self.opacity_value)
        opacity_slider.pack(fill="x", pady=5, padx=10)
        
        # Font size slider
        font_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        font_frame.pack(fill="x", pady=5)
        
        ctk.CTkLabel(
            font_frame,
            text="Font Size:",
            font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=5)
        
        self.font_value_label = ctk.CTkLabel(
            font_frame,
            text=f"{self.font_size}px",
            font=ctk.CTkFont(size=12),
            text_color="#00D9FF"
        )
        self.font_value_label.pack(side="right", padx=5)
        
        font_slider = ctk.CTkSlider(
            scroll_frame,
            from_=10,
            to=18,
            number_of_steps=8,
            command=self.on_font_change
        )
        font_slider.set(self.font_size)
        font_slider.pack(fill="x", pady=5, padx=10)
        
        # Theme selector
        theme_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        theme_frame.pack(fill="x", pady=10)
        
        ctk.CTkLabel(
            theme_frame,
            text="Theme:",
            font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=5)
        
        theme_var = ctk.StringVar(value=self.settings.get("theme", "dark"))
        theme_menu = ctk.CTkOptionMenu(
            theme_frame,
            variable=theme_var,
            values=["dark", "light"],
            command=self.on_theme_change,
            width=120
        )
        theme_menu.pack(side="right", padx=5)
        
        # === BEHAVIOR ===
        ctk.CTkLabel(
            scroll_frame,
            text="Behavior",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", pady=(20, 5))
        
        # Always on top
        self.always_top_var = ctk.BooleanVar(value=self.settings.get("always_on_top", True))
        ctk.CTkSwitch(
            scroll_frame,
            text="Always on Top",
            variable=self.always_top_var,
            command=self.on_always_top_change
        ).pack(anchor="w", pady=5, padx=10)
        
        #Stealth Mode Toggle
        self.stealth_mode_var = ctk.BooleanVar(value=self.stealth_enabled)
        stealth_switch = ctk.CTkSwitch(
            scroll_frame,
            text="Stealth Mode (Hide from Screen Capture)",
            variable=self.stealth_mode_var,
            command=self.on_stealth_mode_toggle
        )
        stealth_switch.pack(anchor="w", pady=5, padx=10)
        
        # Add explanation label
        ctk.CTkLabel(
            scroll_frame,
            text="When enabled, this window is invisible to screen sharing",
            font=ctk.CTkFont(size=10),
            text_color="#888888"
        ).pack(anchor="w", pady=(0, 10), padx=20)
        
        # Show confidence
        self.show_conf_var = ctk.BooleanVar(value=self.show_confidence)
        ctk.CTkSwitch(
            scroll_frame,
            text="Show Confidence Score",
            variable=self.show_conf_var,
            command=self.on_confidence_toggle
        ).pack(anchor="w", pady=5, padx=10)
        
        # Auto-save
        self.auto_save_var = ctk.BooleanVar(value=self.settings.get("auto_save", True))
        ctk.CTkSwitch(
            scroll_frame,
            text="Auto-save Sessions",
            variable=self.auto_save_var,
            command=self.on_auto_save_toggle
        ).pack(anchor="w", pady=5, padx=10)
        
        # === AUDIO ===
        ctk.CTkLabel(
            scroll_frame,
            text="Audio",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", pady=(20, 5))
        
        # Audio device selector
        device_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        device_frame.pack(fill="x", pady=5)
        
        ctk.CTkLabel(
            device_frame,
            text="Input Device:",
            font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=5)
        
        self.device_var = ctk.StringVar(value="Auto-detect")
        device_menu = ctk.CTkOptionMenu(
            device_frame,
            variable=self.device_var,
            values=["Auto-detect", "Device 1", "Device 2"],  # Will be populated dynamically
            width=200
        )
        device_menu.pack(side="right", padx=5)
        
        # === PERFORMANCE ===
        ctk.CTkLabel(
            scroll_frame,
            text="Performance",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", pady=(20, 5))
        
        # Cache enabled
        self.cache_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(
            scroll_frame,
            text="Enable Response Caching",
            variable=self.cache_var
        ).pack(anchor="w", pady=5, padx=10)
        
        # Streaming
        self.stream_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(
            scroll_frame,
            text="Enable Streaming Responses",
            variable=self.stream_var
        ).pack(anchor="w", pady=5, padx=10)
        
        # === ACTIONS ===
        action_frame = ctk.CTkFrame(settings_window, fg_color="transparent")
        action_frame.pack(pady=20)
        
        # Save button
        ctk.CTkButton(
            action_frame,
            text="💾 Save Settings",
            width=150,
            height=35,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#00AA00",
            hover_color="#00CC00",
            command=lambda: [self.save_settings(), settings_window.destroy()]
        ).pack(side="left", padx=5)
        
        # Reset button
        ctk.CTkButton(
            action_frame,
            text="🔄 Reset Defaults",
            width=150,
            height=35,
            font=ctk.CTkFont(size=13),
            fg_color="#FF5050",
            hover_color="#FF3030",
            command=self.reset_settings
        ).pack(side="left", padx=5)
    
    def on_opacity_change(self, value):
        """Handle opacity slider change"""
        self.opacity_value = value
        self.window.attributes('-alpha', value)
        self.opacity_value_label.configure(text=f"{int(value * 100)}%")
        self.settings["opacity"] = value
    
    def on_font_change(self, value):
        """Handle font size change"""
        self.font_size = int(value)
        self.font_value_label.configure(text=f"{int(value)}px")
        
        # Update text widgets
        self.question_text.configure(font=ctk.CTkFont(size=int(value)))
        self.answer_text.configure(font=ctk.CTkFont(size=int(value)))
        self.settings["font_size"] = int(value)
    
    def on_theme_change(self, theme):
        """Handle theme change"""
        ctk.set_appearance_mode(theme)
        self.settings["theme"] = theme
    
    def on_always_top_change(self):
        """Handle always on top toggle"""
        value = self.always_top_var.get()
        self.window.attributes('-topmost', value)
        self.settings["always_on_top"] = value
    
    def on_confidence_toggle(self):
        """Handle confidence display toggle"""
        self.show_confidence = self.show_conf_var.get()
        self.settings["show_confidence"] = self.show_confidence
    
    def on_auto_save_toggle(self):
        """Handle auto-save toggle"""
        self.settings["auto_save"] = self.auto_save_var.get()
        
        
    def restore_window(self):
        """Restore window from tray/hidden state"""
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()
        logger.info("Window restored")

    def hide_to_tray(self):
        """Hide window to system tray"""
        self.window.withdraw()
        if self.tray_icon and self.tray_icon.is_running:
            self.tray_icon.update_tooltip("S.A.G.E. - Click to show")
        logger.info("Window hidden to tray")

    def quit_app(self):
        """Quit application completely"""
        logger.info("Quitting application")
        self.save_settings()
        
        if self.tray_icon:
            self.tray_icon.stop()
        
        self.window.quit()
        self.window.destroy()

    def toggle_minimize(self):
        """Toggle window visibility - FIXED VERSION"""
        if self.window.state() == 'withdrawn':
            # Window is hidden, show it
            self.restore_window()
        else:
            # Window is visible, hide to tray
            self.hide_to_tray()
    
    def reset_settings(self):
        """Reset to default settings"""
        if self.settings_file.exists():
            self.settings_file.unlink()
        self.load_settings()
        logger.info("Settings reset to defaults")
        
    def on_stealth_mode_toggle(self):
        """Handle stealth mode toggle"""
        new_state = self.stealth_mode_var.get()
        
        success = WindowStealth.apply_stealth_to_tk_window(self.window, enable=new_state)
        
        if success:
            self.stealth_enabled = new_state
            self.settings["stealth_mode"] = new_state
            
            if new_state:
                logger.info("✓ Stealth mode ENABLED - hidden from screen capture")
            else:
                logger.info("Stealth mode DISABLED - visible in screen capture")
        else:
            # Revert toggle if failed
            self.stealth_mode_var.set(self.stealth_enabled)
            logger.error("Failed to toggle stealth mode")
            
    def position_on_secondary_monitor(self):
        """Position window on secondary monitor if available (stealth fallback)"""
        try:
            import tkinter as tk
            
            # Get all monitors
            root = tk.Tk()
            root.withdraw()
            
            screens = []
            for i in range(10):  # Check up to 10 monitors
                try:
                    screen_width = root.winfo_screenwidth()
                    screen_height = root.winfo_screenheight()
                    screens.append((screen_width, screen_height))
                except:
                    break
            
            root.destroy()
            
            if len(screens) > 1:
                # Position on second monitor
                logger.info("Positioning on secondary monitor for stealth")
                # This is a simplified version - you'd need more complex logic
                return True
            else:
                logger.info("Only one monitor detected")
                return False
                
        except Exception as e:
            logger.error(f"Failed to detect secondary monitor: {e}")
            return False
    
    def show_history(self):
        """Show response history window"""
        history_window = ctk.CTkToplevel(self.window)
        history_window.title("Response History")
        history_window.geometry("700x600")
        history_window.attributes('-topmost', True)
        
        # Title
        ctk.CTkLabel(
            history_window,
            text="📜 Response History",
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(pady=15)
        
        # Search bar
        search_frame = ctk.CTkFrame(history_window, fg_color="transparent")
        search_frame.pack(fill="x", padx=20, pady=5)
        
        search_entry = ctk.CTkEntry(
            search_frame,
            placeholder_text="🔍 Search history...",
            width=500,
            height=35
        )
        search_entry.pack(side="left", padx=5)
        
        ctk.CTkButton(
            search_frame,
            text="Search",
            width=100,
            height=35,
            command=lambda: self.search_history(search_entry.get())
        ).pack(side="left")
        
        # History list
        history_scroll = ctk.CTkScrollableFrame(history_window, width=650, height=450)
        history_scroll.pack(pady=10, padx=20, fill="both", expand=True)
        
        # Display history
        for i, item in enumerate(reversed(self.response_history[-50:])):  # Last 50
            item_frame = ctk.CTkFrame(history_scroll, fg_color="#2B2B2B", corner_radius=10)
            item_frame.pack(fill="x", pady=5, padx=5)
            
            # Question
            ctk.CTkLabel(
                item_frame,
                text=f"Q: {item['question'][:100]}...",
                font=ctk.CTkFont(size=11),
                text_color="#AAAAAA",
                anchor="w"
            ).pack(fill="x", padx=10, pady=(10, 5))
            
            # Answer preview
            ctk.CTkLabel(
                item_frame,
                text=f"A: {item['answer'][:150]}...",
                font=ctk.CTkFont(size=11),
                anchor="w",
                wraplength=600
            ).pack(fill="x", padx=10, pady=(0, 5))
            
            # Actions
            action_frame = ctk.CTkFrame(item_frame, fg_color="transparent")
            action_frame.pack(fill="x", padx=10, pady=(0, 10))
            
            ctk.CTkButton(
                action_frame,
                text="Load",
                width=60,
                height=25,
                command=lambda idx=i: self.load_from_history(idx)
            ).pack(side="left", padx=2)
            
            ctk.CTkButton(
                action_frame,
                text="Copy",
                width=60,
                height=25,
                command=lambda ans=item['answer']: self.copy_to_clipboard(ans)
            ).pack(side="left", padx=2)
    
    def pin_current_response(self):
        """Pin current response"""
        question = self.question_text.get("1.0", "end").strip()
        answer = self.answer_text.get("1.0", "end").strip()
        
        if question and answer:
            self.pinned_responses.append({
                "question": question,
                "answer": answer,
                "timestamp": str(Path.ctime(Path.cwd()))
            })
            logger.info("Response pinned")
    
    def export_session(self):
        """Export current session"""
        from datetime import datetime
        import json
        
        export_data = {
            "exported_at": datetime.now().isoformat(),
            "history": self.response_history,
            "pinned": self.pinned_responses
        }
        
        export_path = Path(f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(export_path, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        logger.info(f"Session exported to {export_path}")
    
    def search_history(self, query):
        """Search in history"""
        # Implement search logic
        logger.info(f"Searching for: {query}")
    
    def load_from_history(self, index):
        """Load question/answer from history"""
        if 0 <= index < len(self.response_history):
            item = self.response_history[index]
            self.show_question(item['question'])
            self.show_answer(item['answer'], item.get('source', ''), item.get('tokens', 0), item.get('confidence', 0))
    
    def copy_to_clipboard(self, text):
        """Copy text to clipboard"""
        self.window.clipboard_clear()
        self.window.clipboard_append(text)
    
    def position_window(self, position):
        """Position window on screen"""
        self.window.update_idletasks()
        screen_width = self.window.winfo_screenwidth()
        screen_height = self.window.winfo_screenheight()
        margin = 20
        
        positions = {
            "top-right": (screen_width - self.width - margin, margin),
            "top-left": (margin, margin),
            "bottom-right": (screen_width - self.width - margin, screen_height - self.height - margin),
            "bottom-left": (margin, screen_height - self.height - margin),
            "center": ((screen_width - self.width) // 2, (screen_height - self.height) // 2)
        }
        
        x, y = positions.get(position, positions["top-right"])
        self.window.geometry(f"{self.width}x{self.height}+{x}+{y}")
    
    def set_status(self, status):
        """Update status indicator"""
        colors = {
            "idle": "#555555",
            "listening": "#00D9FF",
            "thinking": "#FFB800",
            "ready": "#00FF88",
            "error": "#FF5050"
        }
        self.status_label.configure(text_color=colors.get(status, "#555555"))
    
    def show_question(self, text):
        """Display question"""
        self.question_text.delete("1.0", "end")
        self.question_text.insert("1.0", text)
        self.set_status("thinking")
        
        # Update counter
        count = len(self.response_history) + 1
        self.q_counter.configure(text=f"#{count}")
    
    def show_answer(self, text, source="", tokens=0, confidence=0.0):
        """Display answer with metadata"""
        self.answer_text.delete("1.0", "end")
        self.answer_text.insert("1.0", text)
        
        # Update confidence bar
        if hasattr(self, 'confidence_bar'):
            self.confidence_bar.set(confidence)
        
        # Update token counter
        self.token_label.configure(text=f"{tokens} tokens")
        
        # Update info
        self.info_label.configure(text=f"Source: {source} | {confidence:.0%} confidence")
        
        self.set_status("ready")
        
        # Add to history
        self.response_history.append({
            "question": self.question_text.get("1.0", "end").strip(),
            "answer": text,
            "source": source,
            "tokens": tokens,
            "confidence": confidence
        })
    
    def update_streaming(self, text):
        """Update answer in real-time"""
        self.answer_text.delete("1.0", "end")
        self.answer_text.insert("1.0", text)
        self.answer_text.see("end")
    
    def copy_answer(self):
        """Copy answer to clipboard"""
        answer = self.answer_text.get("1.0", "end").strip()
        self.window.clipboard_clear()
        self.window.clipboard_append(answer)
        logger.info("Answer copied to clipboard")
        
        # Visual feedback
        original_text = self.copy_btn.cget("text") if hasattr(self, 'copy_btn') else None
        # Flash button or show notification
    
    def on_mode_change(self, mode):
        """Handle mode change"""
        self.current_mode = mode
        self.settings["mode"] = mode
        logger.info(f"Mode changed to: {mode}")
    
    def clear(self):
        """Clear display"""
        self.question_text.delete("1.0", "end")
        self.answer_text.delete("1.0", "end")
        self.info_label.configure(text="")
        if hasattr(self, 'confidence_bar'):
            self.confidence_bar.set(0)
        self.token_label.configure(text="0 tokens")
        self.set_status("idle")
    
    def toggle_minimize(self):
        """Toggle window visibility"""
        if self.window.state() == 'normal':
            self.window.withdraw()
        else:
            self.window.deiconify()
    
    def close(self):
        """Close window"""
        self.save_settings()
        self.window.quit()
        self.window.destroy()
    
    def start_drag(self, event):
        """Start dragging"""
        self.drag_start_x = event.x
        self.drag_start_y = event.y
    
    def on_drag(self, event):
        """Handle drag"""
        x = self.window.winfo_x() + (event.x - self.drag_start_x)
        y = self.window.winfo_y() + (event.y - self.drag_start_y)
        self.window.geometry(f"+{x}+{y}")
    
    def on_closing(self):
        """Handle window close"""
        self.save_settings()
        self.window.destroy()
    
    def show(self):
        self.window.deiconify()
    
    def hide(self):
        self.window.withdraw()
    
    def mainloop(self):
        self.window.mainloop()