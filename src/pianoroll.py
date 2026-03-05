"""
Piano Roll Visualizer — Tkinter Canvas widget that draws MIDI notes.
Styled to match the Bunifu dashboard aesthetic.
"""
import tkinter as tk
import pretty_midi
from pathlib import Path

# Note name helpers
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
BLACK_KEYS = {1, 3, 6, 8, 10}

# Colors per channel/instrument
CHANNEL_COLORS = [
    "#5A2ED4", "#1E90FF", "#2ECC71", "#F39C12",
    "#E74C3C", "#8E44AD", "#1ABC9C", "#E67E22",
    "#3498DB", "#9B59B6", "#27AE60", "#F1C40F",
    "#E91E63", "#00BCD4", "#FF9800", "#795548",
]


class PianoRoll(tk.Canvas):
    """Canvas-based piano roll that visualizes MIDI notes."""

    NOTE_HEIGHT = 5     # pixels per MIDI note
    PIXELS_PER_SEC = 80 # horizontal scale
    PIANO_WIDTH = 40    # keyboard strip on left
    BG_COLOR = "#1E1E2E"
    GRID_COLOR = "#2A2A3E"
    WHITE_KEY_COLOR = "#333348"
    BLACK_KEY_COLOR = "#252538"
    BAR_LINE_COLOR = "#444466"

    def __init__(self, master, **kw):
        kw.setdefault("bg", self.BG_COLOR)
        kw.setdefault("highlightthickness", 0)
        super().__init__(master, **kw)

        self._notes = []       # list of (start, end, pitch, velocity, color)
        self._duration = 0.0
        self._tempo = 120
        self._min_pitch = 36
        self._max_pitch = 96
        self._playhead_pos = 0.0
        self._playhead_id = None

        self.bind("<Configure>", lambda e: self._draw())

    def load_midi(self, filepath: str):
        """Load a MIDI file and display its notes."""
        try:
            pm = pretty_midi.PrettyMIDI(str(filepath))
        except Exception:
            return
        self._notes.clear()
        self._duration = pm.get_end_time()
        try:
            self._tempo = pm.estimate_tempo() or 120
        except ValueError:
            self._tempo = 120

        all_pitches = []
        for i, inst in enumerate(pm.instruments):
            color = CHANNEL_COLORS[i % len(CHANNEL_COLORS)]
            for note in inst.notes:
                self._notes.append((
                    note.start, note.end, note.pitch,
                    note.velocity, color,
                ))
                all_pitches.append(note.pitch)

        if all_pitches:
            self._min_pitch = max(0, min(all_pitches) - 4)
            self._max_pitch = min(127, max(all_pitches) + 4)
        self._draw()

    def _draw(self):
        """Render the piano roll."""
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 10 or h < 10:
            return

        pitch_range = self._max_pitch - self._min_pitch + 1
        note_h = max(2, h / pitch_range)
        total_w = max(w, self._duration * self.PIXELS_PER_SEC + self.PIANO_WIDTH)

        # Configure scroll region
        self.configure(scrollregion=(0, 0, total_w, h))

        # Draw horizontal grid (pitch lines)
        for i in range(pitch_range):
            pitch = self._max_pitch - i
            y = i * note_h
            pc = pitch % 12
            if pc in BLACK_KEYS:
                self.create_rectangle(0, y, total_w, y + note_h,
                                       fill=self.BLACK_KEY_COLOR, outline="")
            else:
                self.create_rectangle(0, y, total_w, y + note_h,
                                       fill=self.WHITE_KEY_COLOR, outline="")

            # Piano key labels on left edge
            if pc == 0:  # C notes
                octave = pitch // 12 - 1
                self.create_text(4, y + note_h/2, text=f"C{octave}",
                                  fill="#888888", font=("Consolas", 7),
                                  anchor="w")

        # Draw vertical grid (bar lines)
        beat_dur = 60.0 / self._tempo
        bar_dur = beat_dur * 4
        t = 0
        while t <= self._duration:
            x = self.PIANO_WIDTH + t * self.PIXELS_PER_SEC
            if t % bar_dur < 0.01:
                self.create_line(x, 0, x, h, fill=self.BAR_LINE_COLOR, width=1)
            else:
                self.create_line(x, 0, x, h, fill=self.GRID_COLOR, width=1,
                                  dash=(2, 4))
            t += beat_dur

        # Draw notes
        for start, end, pitch, velocity, color in self._notes:
            if pitch < self._min_pitch or pitch > self._max_pitch:
                continue
            y = (self._max_pitch - pitch) * note_h
            x1 = self.PIANO_WIDTH + start * self.PIXELS_PER_SEC
            x2 = self.PIANO_WIDTH + end * self.PIXELS_PER_SEC
            # Alpha based on velocity
            alpha = max(0.4, velocity / 127)
            self.create_rectangle(x1, y + 1, x2, y + note_h - 1,
                                   fill=color, outline="",
                                   stipple="" if alpha > 0.7 else "gray50")

    def set_playhead(self, time_sec: float):
        """Move the playhead indicator."""
        self._playhead_pos = time_sec
        if self._playhead_id:
            self.delete(self._playhead_id)
        h = self.winfo_height()
        x = self.PIANO_WIDTH + time_sec * self.PIXELS_PER_SEC
        self._playhead_id = self.create_line(
            x, 0, x, h, fill="#FF4444", width=2)
        # Auto-scroll to follow playhead
        total_w = self._duration * self.PIXELS_PER_SEC + self.PIANO_WIDTH
        if total_w > 0:
            self.xview_moveto(max(0, (x - 200) / total_w))

    def clear(self):
        self._notes.clear()
        self._duration = 0
        self.delete("all")
