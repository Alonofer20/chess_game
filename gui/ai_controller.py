"""AI Controller Window — configure and monitor the chess AI."""

import tkinter as tk
from tkinter import ttk
import threading
import queue

from ai.openings import get_opening_names


class AIController:
    """Tkinter window for AI configuration and monitoring."""

    def __init__(self, color="black"):
        """Initialize AI controller for a specific color.

        Args:
            color: 'white' or 'black' - which side this controller manages
        """
        self.color = color
        self.root = None
        self.running = False

        # Default configuration values (plain Python, not tk vars yet)
        self._depth = 4
        self._max_time = 5.0
        self._temperature = 0.0
        self._opening = "Random"

        # Tkinter variables (created when window starts)
        self.depth = None
        self.max_time = None
        self.temperature = None
        self.opening = None

        # Available openings
        self.opening_names = get_opening_names()

        # Search info queue (AI pushes updates, UI consumes)
        self.info_queue = queue.Queue()

        # Current search info
        self.current_depth = 0
        self.current_nodes = 0
        self.current_nps = 0
        self.best_line = ""
        self.score = 0

        # Persistent AI instance (created on first use, reused for opening book consistency)
        self._ai_instance = None

    def start(self):
        """Start the controller window in its own thread."""
        if self.running:
            return
        self.running = True
        threading.Thread(target=self._run_window, daemon=True).start()

    def stop(self):
        """Signal the window to close (thread-safe)."""
        self.running = False
        if self.root:
            try:
                # Schedule destroy on the tkinter thread
                self.root.after(0, self._safe_destroy)
            except Exception:
                pass

    def _safe_destroy(self):
        """Safely destroy the window from the tkinter thread."""
        try:
            # Store current values before clearing variables
            if self.depth is not None:
                self._depth = self.depth.get()
            if self.max_time is not None:
                self._max_time = self.max_time.get()
            if self.temperature is not None:
                self._temperature = self.temperature.get()
            if self.opening is not None:
                self._opening = self.opening.get()
            # Clear tkinter variables to prevent cleanup errors
            self.depth = None
            self.max_time = None
            self.temperature = None
            self.opening = None
            if self.root:
                self.root.quit()
                self.root.destroy()
                self.root = None
        except Exception:
            pass

    def _run_window(self):
        """Main tkinter loop (runs in separate thread)."""
        self.root = tk.Tk()
        title = f"AI Controller ({self.color.capitalize()})"
        self.root.title(title)
        self.root.geometry("320x480")
        self.root.resizable(False, False)

        # Create tkinter variables now that root exists
        self.depth = tk.IntVar(value=self._depth)
        self.max_time = tk.DoubleVar(value=self._max_time)
        self.temperature = tk.DoubleVar(value=self._temperature)
        self.opening = tk.StringVar(value=self._opening)

        self._build_ui()

        # Poll for updates
        self._poll_info()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()

    def _build_ui(self):
        """Build the UI components."""
        style = ttk.Style()
        style.configure('Header.TLabel', font=('Arial', 11, 'bold'))

        # === Configuration Frame ===
        config_frame = ttk.LabelFrame(self.root, text="Configuration", padding=10)
        config_frame.pack(fill='x', padx=10, pady=5)

        # Depth slider
        ttk.Label(config_frame, text="Search Depth:").grid(row=0, column=0, sticky='w')
        self.depth_label = ttk.Label(config_frame, text="4")
        self.depth_label.grid(row=0, column=2, sticky='e')
        depth_slider = ttk.Scale(
            config_frame, from_=1, to=8, variable=self.depth,
            orient='horizontal', command=self._on_depth_change
        )
        depth_slider.grid(row=1, column=0, columnspan=3, sticky='ew', pady=(0, 10))

        # Max time slider
        ttk.Label(config_frame, text="Max Time (sec):").grid(row=2, column=0, sticky='w')
        self.time_label = ttk.Label(config_frame, text="5.0")
        self.time_label.grid(row=2, column=2, sticky='e')
        time_slider = ttk.Scale(
            config_frame, from_=0.5, to=30.0, variable=self.max_time,
            orient='horizontal', command=self._on_time_change
        )
        time_slider.grid(row=3, column=0, columnspan=3, sticky='ew', pady=(0, 10))

        # Temperature slider
        ttk.Label(config_frame, text="Temperature:").grid(row=4, column=0, sticky='w')
        self.temp_label = ttk.Label(config_frame, text="0.0 (Best)")
        self.temp_label.grid(row=4, column=2, sticky='e')
        temp_slider = ttk.Scale(
            config_frame, from_=0.0, to=2.0, variable=self.temperature,
            orient='horizontal', command=self._on_temp_change
        )
        temp_slider.grid(row=5, column=0, columnspan=3, sticky='ew', pady=(0, 10))

        # Opening selector
        ttk.Label(config_frame, text="Opening:").grid(row=6, column=0, sticky='w')
        opening_combo = ttk.Combobox(
            config_frame, textvariable=self.opening,
            values=self.opening_names, state='readonly', width=20
        )
        opening_combo.grid(row=6, column=1, columnspan=2, sticky='ew', pady=(0, 5))
        opening_combo.bind('<<ComboboxSelected>>', self._on_opening_change)

        config_frame.columnconfigure(1, weight=1)

        # === Search Info Frame ===
        info_frame = ttk.LabelFrame(self.root, text="Search Info", padding=10)
        info_frame.pack(fill='both', expand=True, padx=10, pady=5)

        # Status labels
        self.status_label = ttk.Label(info_frame, text="Idle", style='Header.TLabel')
        self.status_label.pack(anchor='w')

        self.depth_info = ttk.Label(info_frame, text="Depth: -")
        self.depth_info.pack(anchor='w', pady=(5, 0))

        self.nodes_info = ttk.Label(info_frame, text="Nodes: -")
        self.nodes_info.pack(anchor='w')

        self.nps_info = ttk.Label(info_frame, text="NPS: -")
        self.nps_info.pack(anchor='w')

        self.score_info = ttk.Label(info_frame, text="Score: -")
        self.score_info.pack(anchor='w')

        self.tt_info = ttk.Label(info_frame, text="TT Hits: -")
        self.tt_info.pack(anchor='w')

        # Best line display
        ttk.Label(info_frame, text="Best Line:", style='Header.TLabel').pack(anchor='w', pady=(10, 0))
        self.line_text = tk.Text(info_frame, height=4, width=35, state='disabled',
                                  font=('Consolas', 9), bg='#f0f0f0')
        self.line_text.pack(fill='x', pady=5)

        # Move candidates
        ttk.Label(info_frame, text="Top Moves:", style='Header.TLabel').pack(anchor='w', pady=(5, 0))
        self.moves_text = tk.Text(info_frame, height=6, width=35, state='disabled',
                                   font=('Consolas', 9), bg='#f0f0f0')
        self.moves_text.pack(fill='both', expand=True, pady=5)

    def _on_depth_change(self, val):
        d = int(float(val))
        self.depth.set(d)
        self.depth_label.config(text=str(d))

    def _on_time_change(self, val):
        t = round(float(val), 1)
        self.max_time.set(t)
        self.time_label.config(text=f"{t}")

    def _on_temp_change(self, val):
        t = round(float(val), 2)
        self.temperature.set(t)
        if t == 0:
            label = "0.0 (Best)"
        elif t < 0.5:
            label = f"{t} (Strong)"
        elif t < 1.0:
            label = f"{t} (Medium)"
        else:
            label = f"{t} (Weak)"
        self.temp_label.config(text=label)

    def _on_opening_change(self, event):
        """Handle opening selection change."""
        pass  # Value is automatically stored in self.opening StringVar

    def _poll_info(self):
        """Poll the info queue for updates from the AI."""
        if not self.running or not self.root:
            return

        try:
            while not self.info_queue.empty():
                info = self.info_queue.get_nowait()
                self._update_display(info)
        except queue.Empty:
            pass
        except Exception:
            return

        if self.running and self.root:
            try:
                self.root.after(100, self._poll_info)
            except Exception:
                pass

    def _update_display(self, info):
        """Update the UI with search info."""
        status = info.get('status', 'Idle')
        self.status_label.config(text=status)

        if 'depth' in info:
            self.depth_info.config(text=f"Depth: {info['depth']}")
        if 'nodes' in info:
            self.nodes_info.config(text=f"Nodes: {info['nodes']:,}")
        if 'nps' in info:
            self.nps_info.config(text=f"NPS: {info['nps']:,.0f}")
        if 'score' in info:
            score = info['score']
            if abs(score) > 90000:
                # Mate score
                mate_in = (100000 - abs(score) + 1) // 2
                score_str = f"Mate in {mate_in}" if score > 0 else f"Mated in {mate_in}"
            else:
                score_str = f"{score / 100:+.2f}"
            self.score_info.config(text=f"Score: {score_str}")
        if 'tt_hits' in info:
            self.tt_info.config(text=f"TT Hits: {info['tt_hits']:,}")

        if 'best_line' in info:
            self.line_text.config(state='normal')
            self.line_text.delete('1.0', 'end')
            self.line_text.insert('1.0', info['best_line'])
            self.line_text.config(state='disabled')

        if 'top_moves' in info:
            self.moves_text.config(state='normal')
            self.moves_text.delete('1.0', 'end')
            for move_info in info['top_moves']:
                self.moves_text.insert('end', f"{move_info}\n")
            self.moves_text.config(state='disabled')

    def _on_close(self):
        """Handle window close."""
        self.running = False
        # Store current values before clearing variables
        if self.depth is not None:
            self._depth = self.depth.get()
        if self.max_time is not None:
            self._max_time = self.max_time.get()
        if self.temperature is not None:
            self._temperature = self.temperature.get()
        if self.opening is not None:
            self._opening = self.opening.get()
        # Clear tkinter variables
        self.depth = None
        self.max_time = None
        self.temperature = None
        self.opening = None
        self.root.destroy()
        self.root = None

    # === Public API for renderer ===

    def get_settings(self):
        """Get current AI settings."""
        # Use tkinter vars if available, otherwise use defaults
        if self.depth is not None:
            return {
                'depth': self.depth.get(),
                'max_time': self.max_time.get(),
                'temperature': self.temperature.get(),
                'opening': self.opening.get(),
            }
        else:
            return {
                'depth': self._depth,
                'max_time': self._max_time,
                'temperature': self._temperature,
                'opening': self._opening,
            }

    def push_info(self, info):
        """Push search info to be displayed (thread-safe)."""
        self.info_queue.put(info)

    def get_ai_instance(self):
        """Get or create AI instance with current settings.

        The AI instance is preserved between moves to maintain opening book state.
        Settings (depth, time, temp) are updated each call.
        """
        from ai.engine import ChessAI

        settings = self.get_settings()

        # Create new AI if none exists or if opening changed
        if self._ai_instance is None:
            self._ai_instance = ChessAI(
                depth=settings['depth'],
                max_time=settings['max_time'],
                temperature=settings['temperature'],
                info_callback=self.push_info,
                opening_name=settings['opening']
            )
            self._last_opening = settings['opening']
        else:
            # Update settings on existing instance
            self._ai_instance.depth = settings['depth']
            self._ai_instance.max_time = settings['max_time']
            self._ai_instance.temperature = settings['temperature']
            self._ai_instance.info_callback = self.push_info

            # If opening changed, update the opening book
            if settings['opening'] != getattr(self, '_last_opening', None):
                self._ai_instance.opening_book.set_opening(settings['opening'])
                self._last_opening = settings['opening']

        return self._ai_instance

    def reset_ai(self):
        """Reset AI instance (call when game restarts)."""
        self._ai_instance = None
