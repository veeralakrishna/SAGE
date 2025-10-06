import customtkinter as ctk
from typing import Callable
import logging

logger = logging.getLogger(__name__)

class CodeAssistant:
    """Code solution panel"""
    
    def __init__(self):
        self.solve_callback: Callable = None
        
        self.window = ctk.CTkToplevel()
        self.window.title("Code Assistant")
        self.window.geometry("700x600")
        self.window.attributes('-topmost', True)
        
        self.build_ui()
        self.window.withdraw()  # Hidden by default
        
    def build_ui(self):
        """Build UI"""
        # Title
        title = ctk.CTkLabel(
            self.window,
            text="💻 Code Solution Generator",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#4EC9B0"
        )
        title.pack(pady=15)
        
        # Problem input
        prob_label = ctk.CTkLabel(
            self.window,
            text="Problem Description:",
            font=ctk.CTkFont(size=12)
        )
        prob_label.pack(anchor="w", padx=20)
        
        self.problem_input = ctk.CTkTextbox(
            self.window,
            height=100,
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color="#252526",
            border_width=1
        )
        self.problem_input.pack(fill="x", padx=20, pady=5)
        
        # Solve button
        solve_btn = ctk.CTkButton(
            self.window,
            text="🚀 Generate Solution",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#0E639C",
            hover_color="#1177BB",
            height=35,
            command=self.on_solve
        )
        solve_btn.pack(pady=10)
        
        # Solution output
        sol_label = ctk.CTkLabel(
            self.window,
            text="Solution:",
            font=ctk.CTkFont(size=12)
        )
        sol_label.pack(anchor="w", padx=20)
        
        self.solution_output = ctk.CTkTextbox(
            self.window,
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color="#252526",
            border_width=1
        )
        self.solution_output.pack(fill="both", expand=True, padx=20, pady=5)
        
        # Copy button
        copy_btn = ctk.CTkButton(
            self.window,
            text="📋 Copy to Clipboard",
            fg_color="#555555",
            hover_color="#777777",
            command=self.copy_solution
        )
        copy_btn.pack(pady=15)
    
    def on_solve(self):
        """Handle solve button"""
        problem = self.problem_input.get("1.0", "end").strip()
        if problem and self.solve_callback:
            self.solution_output.delete("1.0", "end")
            self.solution_output.insert("1.0", "🤔 Generating solution...")
            self.solve_callback(problem)
    
    def show_solution(self, solution):
        """Display solution"""
        self.solution_output.delete("1.0", "end")
        self.solution_output.insert("1.0", solution)
    
    def copy_solution(self):
        """Copy to clipboard"""
        solution = self.solution_output.get("1.0", "end").strip()
        self.window.clipboard_clear()
        self.window.clipboard_append(solution)
        logger.info("Solution copied to clipboard")
    
    def show(self):
        """Show window"""
        self.window.deiconify()
    
    def hide(self):
        """Hide window"""
        self.window.withdraw()