"""
Smart Scale Page — color-coded piano keyboard showing note functions within
the active key/chord, plus a click-to-build melody recorder with MIDI export.

Color coding:
  Pink   = root
  Orange = chord tones (3rd, 5th, 7th)
  Green  = scale tones (non-chord)
  Blue   = possible extensions (9, 11, 13)
  Dark   = outside the scale
"""
import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox
from pathlib import Path
import threading
import time
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# ── Dark Palette ──
DEEP_BG      = "#121C25"
CARD_BG      = "#212B34"
CARD_INNER   = "#1A242D"
TEXT_HEADING = "#C0C0C0"
TEXT_MUTED   = "#6A7780"
TEXT_BRIGHT  = "#E0E0E0"
HOVER_BLUE   = "#255979"
ACTIVE_BG    = "#121C25"
ACCENT_PINK  = "#95305D"
ACCENT_ORANGE= "#E19B2D"
ACCENT_GREEN = "#4B926C"
ACCENT_BLUE  = "#2980B9"
ACCENT_RED   = "#C0392B"
FONT         = "Segoe UI"
FONT_HEADING = "Century Gothic"

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Reuse piano layout from chord_builder
WK_W = 32
WK_H = 100
BK_W = 20
BK_H = 64

WHITE_NOTES = [60, 62, 64, 65, 67, 69, 71, 72, 74, 76, 77, 79, 81, 83]
BLACK_KEYS  = [
    (61, 0), (63, 1),
    (66, 3), (68, 4), (70, 5),
    (73, 7), (75, 8),
    (78, 10), (80, 11), (82, 12),
]
NOTE_NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]


def midi_to_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{(midi // 12) - 1}"


class SmartPianoWidget(tk.Canvas):
    """Read-only piano keyboard that color-codes keys by function.
       Clicking a key records it into the melody."""

    # Role colors
    COLOR_ROOT        = "#B84080"   # vivid pink  – root
    COLOR_CHORD_TONE  = "#C87A20"   # warm orange – 3rd/5th/7th
    COLOR_SCALE_TONE  = "#2E7A50"   # forest green – in scale, not chord
    COLOR_EXTENSION   = "#1A6090"   # muted blue  – extensions
    COLOR_OUTSIDE_W   = "#3A3A4A"   # dark grey   – outside scale (white)
    COLOR_OUTSIDE_B   = "#1A1A2A"   # very dark   – outside scale (black)
    COLOR_ACTIVE      = ACCENT_PINK # clicked highlight

    def __init__(self, master, on_note_click=None, **kw):
        w = WK_W * len(WHITE_NOTES)
        h = WK_H + 2
        kw.setdefault("bg", DEEP_BG)
        kw.setdefault("highlightthickness", 0)
        super().__init__(master, width=w, height=h, **kw)
        self._on_click = on_note_click
        self._color_map: dict[int, str] = {}
        self._items: dict[int, int] = {}
        self._draw()
        self.bind("<ButtonPress-1>", self._click)

    def _draw(self):
        self.delete("all")
        self._items.clear()
        for i, note in enumerate(WHITE_NOTES):
            x0, x1 = i * WK_W, i * WK_W + WK_W
            color = self._color_map.get(note, "#FAFAFA")
            item = self.create_rectangle(x0, 0, x1, WK_H, fill=color, outline="#1A1A2E", width=1)
            self._items[note] = item
            if NOTE_NAMES[note % 12] == "C":
                self.create_text(x0 + WK_W // 2, WK_H - 10,
                                 text=midi_to_name(note), fill=TEXT_MUTED, font=(FONT, 7))
        for note, wi in BLACK_KEYS:
            x0 = wi * WK_W + WK_W - BK_W // 2
            x1 = x0 + BK_W
            color = self._color_map.get(note, "#1A1A2E")
            item = self.create_rectangle(x0, 0, x1, BK_H, fill=color, outline="#0A0A15", width=1)
            self._items[note] = item

    def _hit_test(self, x: int, y: int):
        if y < BK_H:
            for note, wi in BLACK_KEYS:
                bx = wi * WK_W + WK_W - BK_W // 2
                if bx <= x <= bx + BK_W:
                    return note
        for i, note in enumerate(WHITE_NOTES):
            kx = i * WK_W
            if kx <= x <= kx + WK_W and 0 <= y <= WK_H:
                return note
        return None

    def _click(self, evt):
        note = self._hit_test(evt.x, evt.y)
        if note is not None and self._on_click:
            self._on_click(note)
            # Flash the key
            item = self._items.get(note)
            if item:
                self.itemconfig(item, fill=self.COLOR_ACTIVE)
                self.after(200, lambda: self.itemconfig(item,
                           fill=self._color_map.get(note, "#FAFAFA" if note in WHITE_NOTES else "#1A1A2E")))

    def update_colors(self, color_map: dict[int, str]):
        self._color_map = color_map
        self._draw()


class SmartScalePage(ctk.CTkScrollableFrame):
    """Color-coded smart keyboard + melody recorder + MIDI export."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._melody_notes: list[int] = []
        self._current_color_map: dict[int, str] = {}

        self._build_controls()
        self._build_legend()
        self._build_keyboard()
        self._build_melody_builder()
        self._build_scale_info()
        self._refresh_keyboard()

    # ── UI sections ─────────────────────────────────────────

    def _build_controls(self):
        f = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        f.pack(fill="x", pady=(0, 4))
        fi = ctk.CTkFrame(f, fg_color="transparent")
        fi.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(fi, text="Key:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.key_cb = ctk.CTkComboBox(fi, values="C C# D D# E F F# G G# A A# B".split(),
                                       width=70, height=28, corner_radius=4,
                                       fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                       command=self._refresh_keyboard)
        self.key_cb.set("C")
        self.key_cb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(fi, text="Mode:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.mode_cb = ctk.CTkComboBox(fi,
                                        values=["major", "natural_minor", "harmonic_minor",
                                                "dorian", "phrygian", "lydian", "mixolydian",
                                                "pentatonic_major", "pentatonic_minor", "blues"],
                                        width=150, height=28, corner_radius=4,
                                        fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                        command=self._refresh_keyboard)
        self.mode_cb.set("major")
        self.mode_cb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(fi, text="Active Chord:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.chord_cb = ctk.CTkComboBox(fi, values=["I", "ii", "iii", "IV", "V", "vi", "vii°"],
                                         width=80, height=28, corner_radius=4,
                                         fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                         command=self._refresh_keyboard)
        self.chord_cb.set("I")
        self.chord_cb.pack(side="left", padx=(0, 8))

        self.chord_name_lbl = ctk.CTkLabel(fi, text="Cmaj", font=(FONT_HEADING, 14, "bold"),
                                            text_color=ACCENT_PINK)
        self.chord_name_lbl.pack(side="left", padx=(0, 8))

        ctk.CTkButton(fi, text="Refresh", fg_color=HOVER_BLUE, height=28, width=70,
                      font=(FONT, 10, "bold"), corner_radius=4,
                      command=self._refresh_keyboard).pack(side="right")

    def _build_legend(self):
        f = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        f.pack(fill="x", pady=(0, 4))
        fi = ctk.CTkFrame(f, fg_color="transparent")
        fi.pack(fill="x", padx=12, pady=6)
        ctk.CTkLabel(fi, text="Legend:", font=(FONT, 9), text_color=TEXT_MUTED).pack(side="left", padx=(0, 8))
        for color, label in [
            ("#B84080", "Root"),
            ("#C87A20", "Chord Tone"),
            ("#2E7A50", "Scale Tone"),
            ("#1A6090", "Extension"),
            ("#3A3A4A", "Outside"),
        ]:
            chip = ctk.CTkFrame(fi, fg_color=color, corner_radius=3, width=12, height=12)
            chip.pack(side="left", padx=(0, 2))
            chip.pack_propagate(False)
            ctk.CTkLabel(fi, text=label, font=(FONT, 9), text_color=TEXT_MUTED).pack(side="left", padx=(0, 10))

    def _build_keyboard(self):
        f = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        f.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(f, text="SMART KEYBOARD  — click any key to record it into your melody",
                     font=(FONT_HEADING, 10, "bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=12, pady=(8, 4))
        kb_row = ctk.CTkFrame(f, fg_color="transparent")
        kb_row.pack(padx=12, pady=(0, 10), anchor="w")
        self.keyboard = SmartPianoWidget(kb_row, on_note_click=self._record_note)
        self.keyboard.pack()

    def _build_melody_builder(self):
        f = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        f.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(f, text="MELODY BUILDER",
                     font=(FONT_HEADING, 10, "bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=12, pady=(8, 4))

        self._melody_display = ctk.CTkTextbox(f, height=60, font=("Consolas", 11),
                                               fg_color=DEEP_BG, text_color=ACCENT_GREEN,
                                               corner_radius=6)
        self._melody_display.pack(fill="x", padx=12, pady=(0, 4))
        self._melody_display.configure(state="disabled")

        brow = ctk.CTkFrame(f, fg_color="transparent")
        brow.pack(fill="x", padx=12, pady=(0, 8))

        ctk.CTkLabel(brow, text="Tempo:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.tempo_sl = ctk.CTkSlider(brow, from_=40, to=220, width=100, number_of_steps=180)
        self.tempo_sl.set(120)
        self.tempo_sl.pack(side="left", padx=(0, 2))
        self.tempo_lbl = ctk.CTkLabel(brow, text="120", font=(FONT, 10, "bold"),
                                       text_color=ACCENT_ORANGE, width=32)
        self.tempo_lbl.pack(side="left", padx=(0, 8))
        self.tempo_sl.configure(command=lambda v: self.tempo_lbl.configure(text=str(int(v))))

        ctk.CTkLabel(brow, text="Note Duration:", font=(FONT, 9), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.dur_cb = ctk.CTkComboBox(brow, values=["1/4", "1/8", "1/16"],
                                       width=65, height=26, corner_radius=4,
                                       fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT)
        self.dur_cb.set("1/8")
        self.dur_cb.pack(side="left", padx=(0, 8))

        ctk.CTkButton(brow, text="Export Melody MIDI",
                      fg_color=ACCENT_GREEN, height=28, font=(FONT, 10, "bold"),
                      corner_radius=4, command=self._export_melody
                      ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(brow, text="Play Melody",
                      fg_color=ACCENT_BLUE, height=28, font=(FONT, 10, "bold"),
                      corner_radius=4, command=self._play_melody
                      ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(brow, text="Undo Last", fg_color=ACCENT_ORANGE, height=28,
                      font=(FONT, 10, "bold"), corner_radius=4,
                      command=self._undo_note).pack(side="left", padx=(0, 6))
        ctk.CTkButton(brow, text="Clear", fg_color=ACCENT_RED, height=28,
                      font=(FONT, 10, "bold"), corner_radius=4,
                      command=self._clear_melody).pack(side="left")

    def _build_scale_info(self):
        f = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        f.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(f, text="RECOMMENDED SCALES FOR IMPROVISATION",
                     font=(FONT_HEADING, 10, "bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=12, pady=(8, 4))
        self._scale_info_lbl = ctk.CTkLabel(f, text="—", font=("Consolas", 11),
                                             text_color=TEXT_BRIGHT, anchor="w",
                                             justify="left")
        self._scale_info_lbl.pack(anchor="w", padx=12, pady=(0, 8))

    # ── Logic ────────────────────────────────────────────────

    def _refresh_keyboard(self, _=None):
        key = self.key_cb.get()
        mode = self.mode_cb.get()
        degree_label = self.chord_cb.get()
        degree_map = {"I": 0, "ii": 1, "iii": 2, "IV": 3, "V": 4, "vi": 5, "vii°": 6}
        chord_idx = degree_map.get(degree_label, 0)

        try:
            from src.theory import MusicTheoryEngine, NOTE_NAMES as TH_NAMES
            eng = MusicTheoryEngine()

            # Get scale pitch classes
            scale_note_names = eng.get_scale(key, mode)
            scale_pcs = set()
            for name in scale_note_names:
                if name in TH_NAMES:
                    scale_pcs.add(TH_NAMES.index(name))

            # Get chord pitch classes
            chords = eng.get_diatonic_chords(key, mode)
            chord = chords[chord_idx] if chord_idx < len(chords) else chords[0]
            chord_pcs = set(n % 12 for n in chord.midi_notes)
            root_pc = chord.midi_notes[0] % 12 if chord.midi_notes else 0

            self.chord_name_lbl.configure(text=chord.symbol)

            # Get extension pitch classes (9th, 11th, 13th)
            try:
                from src.theory import CHORD_TYPES
                ext_qualities = ["9", "11", "13", "maj9", "m9"]
                ext_pcs = set()
                for q in ext_qualities:
                    if q in CHORD_TYPES:
                        for interval in CHORD_TYPES[q]:
                            ext_pcs.add((root_pc + interval) % 12)
                ext_pcs -= chord_pcs  # extensions only, not chord tones
            except Exception:
                ext_pcs = set()

            # Build color map for all notes in range
            color_map: dict[int, str] = {}
            all_piano_notes = list(WHITE_NOTES) + [n for n, _ in BLACK_KEYS]
            for note in all_piano_notes:
                pc = note % 12
                is_white = note in WHITE_NOTES
                if pc == root_pc:
                    color_map[note] = SmartPianoWidget.COLOR_ROOT
                elif pc in chord_pcs:
                    color_map[note] = SmartPianoWidget.COLOR_CHORD_TONE
                elif pc in scale_pcs:
                    color_map[note] = SmartPianoWidget.COLOR_SCALE_TONE
                elif pc in ext_pcs:
                    color_map[note] = SmartPianoWidget.COLOR_EXTENSION
                else:
                    color_map[note] = (SmartPianoWidget.COLOR_OUTSIDE_W if is_white
                                       else SmartPianoWidget.COLOR_OUTSIDE_B)

            self._current_color_map = color_map
            self.keyboard.update_colors(color_map)

            # Update scale info
            try:
                scales = eng.get_chord_scales(chord)
                info = f"{chord.symbol}  →  " + "  ·  ".join(scales[:5])
            except Exception:
                info = ""
            self._scale_info_lbl.configure(text=info)

        except Exception as e:
            self._scale_info_lbl.configure(text=f"Error: {e}")

    def _record_note(self, midi_note: int):
        self._melody_notes.append(midi_note)
        self._update_melody_display()
        # Play the note through Windows MIDI
        try:
            from src.midi_live import get_midi
            m = get_midi()
            if m:
                m.play_note(midi_note, velocity=80, duration=0.4)
        except Exception:
            pass

    def _undo_note(self):
        if self._melody_notes:
            self._melody_notes.pop()
            self._update_melody_display()

    def _clear_melody(self):
        self._melody_notes.clear()
        self._update_melody_display()

    def _update_melody_display(self):
        self._melody_display.configure(state="normal")
        self._melody_display.delete("1.0", "end")
        if self._melody_notes:
            names = "  →  ".join(midi_to_name(n) for n in self._melody_notes)
            self._melody_display.insert("end", names)
        else:
            self._melody_display.insert("end", "(click keys to build a melody...)")
        self._melody_display.configure(state="disabled")

    def _play_melody(self):
        if not self._melody_notes:
            return
        dur_map = {"1/4": 1.0, "1/8": 0.5, "1/16": 0.25}
        note_beats = dur_map.get(self.dur_cb.get(), 0.5)
        tempo = int(self.tempo_sl.get())
        beat = 60.0 / tempo
        step_dur = note_beats * beat
        notes = list(self._melody_notes)

        def run():
            try:
                from src.midi_live import get_midi
                m = get_midi()
                if not m:
                    return
                for pitch in notes:
                    m.note_on(pitch, 80)
                    time.sleep(step_dur * 0.85)
                    m.note_off(pitch)
                    time.sleep(step_dur * 0.15)
            except Exception:
                pass

        threading.Thread(target=run, daemon=True).start()

    # ── MIDI Export ──────────────────────────────────────────

    def _export_melody(self):
        if not self._melody_notes:
            messagebox.showwarning("Empty", "Click some piano keys to record a melody first.")
            return

        tempo = int(self.tempo_sl.get())
        dur_map = {"1/4": 1.0, "1/8": 0.5, "1/16": 0.25}
        note_beats = dur_map.get(self.dur_cb.get(), 0.5)
        notes = list(self._melody_notes)

        def run():
            try:
                import pretty_midi
                pm = pretty_midi.PrettyMIDI(initial_tempo=float(tempo))
                inst = pretty_midi.Instrument(program=0, name="Smart Scale Melody")
                beat = 60.0 / tempo
                for i, pitch in enumerate(notes):
                    start = i * note_beats * beat
                    end = start + note_beats * beat * 0.85
                    inst.notes.append(pretty_midi.Note(
                        velocity=80, pitch=int(pitch),
                        start=start, end=max(start + 0.02, end)
                    ))
                pm.instruments.append(inst)

                out_dir = DATA_DIR / "generated"
                out_dir.mkdir(parents=True, exist_ok=True)
                key = self.key_cb.get().replace("#", "s")
                mode = self.mode_cb.get()
                out_path = out_dir / f"smartscale_melody_{key}_{mode}_{tempo}bpm.mid"
                pm.write(str(out_path))
                saved = str(out_path)
                self.after(0, lambda p=saved: self._on_export_done(p))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: messagebox.showerror("Export Error", msg))

        threading.Thread(target=run, daemon=True).start()

    def _on_export_done(self, path: str):
        messagebox.showinfo("Exported", f"Saved:\n{path}")
        if hasattr(self.app, "load_in_player"):
            self.app.load_in_player(path)
        self._show_drag_btn(path)

    def _show_drag_btn(self, path: str):
        if hasattr(self, "_drag_btn") and self._drag_btn.winfo_exists():
            self._drag_btn.configure(command=lambda p=path: self._drag_to_daw(p))
            if hasattr(self, "_drag_lbl") and self._drag_lbl.winfo_exists():
                self._drag_lbl.configure(text=Path(path).name)
        else:
            bf = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
            bf.pack(fill="x", pady=(0, 4))
            self._drag_btn = ctk.CTkButton(
                bf, text="Drag to DAW",
                fg_color=ACCENT_ORANGE, height=32,
                font=(FONT, 11, "bold"), corner_radius=6,
                command=lambda p=path: self._drag_to_daw(p))
            self._drag_btn.pack(side="left", padx=12, pady=8)
            self._drag_lbl = ctk.CTkLabel(bf, text=Path(path).name,
                                          font=(FONT, 9), text_color=TEXT_MUTED)
            self._drag_lbl.pack(side="left", padx=(0, 8))

    def _drag_to_daw(self, path: str):
        try:
            from src.dragdrop import start_file_drag
            threading.Thread(target=start_file_drag, args=([path],), daemon=True).start()
        except Exception as e:
            messagebox.showerror("Drag Error", str(e))
