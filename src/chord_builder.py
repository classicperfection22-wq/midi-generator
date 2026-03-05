"""
Chord Builder Page — interactive piano keyboard + chord editor + progression builder.
Lets users click piano keys, detect chords, choose voicings, build progressions,
and export directly to MIDI.
"""
import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox
from pathlib import Path
import threading
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# ── Dark Palette (matches gui.py) ──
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

# ── Piano layout constants ──
WK_W = 32     # white key width
WK_H = 100    # white key height
BK_W = 20     # black key width
BK_H = 64     # black key height

# White key MIDI notes: C4(60) to B5(83)
WHITE_NOTES = [60, 62, 64, 65, 67, 69, 71, 72, 74, 76, 77, 79, 81, 83]

# Black key data: (midi_note, white_key_index_to_left)
BLACK_KEYS = [
    (61, 0), (63, 1),          # C#4, D#4
    (66, 3), (68, 4), (70, 5), # F#4, G#4, A#4
    (73, 7), (75, 8),          # C#5, D#5
    (78, 10), (80, 11), (82, 12) # F#5, G#5, A#5
]

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
ALL_PIANO_NOTES = set(WHITE_NOTES) | {n for n, _ in BLACK_KEYS}


def midi_to_name(midi: int) -> str:
    octave = (midi // 12) - 1
    return f"{NOTE_NAMES[midi % 12]}{octave}"


def detect_chord(notes: list[int]) -> str:
    """Detect chord name from a list of MIDI notes."""
    if len(notes) < 2:
        return "—"
    try:
        from src.theory import CHORD_TYPES
        pcs = sorted(set(n % 12 for n in notes))
        best, best_score = "?", 0.0
        for root_pc in pcs:
            intervals = sorted((pc - root_pc) % 12 for pc in pcs)
            for quality, chord_ints in CHORD_TYPES.items():
                chord_set = sorted(i % 12 for i in chord_ints)
                matched = len(set(intervals) & set(chord_set))
                total = max(len(intervals), len(chord_set))
                score = matched / total if total > 0 else 0.0
                if score > best_score:
                    best_score = score
                    best = f"{NOTE_NAMES[root_pc]}{quality}"
        return best if best_score >= 0.55 else "?"
    except Exception:
        return "?"


class PianoKeyboardWidget(tk.Canvas):
    """Clickable 2-octave piano keyboard (C4–B5), reusable across pages."""

    def __init__(self, master, on_note_toggle=None, color_map: dict = None, **kw):
        w = WK_W * len(WHITE_NOTES)
        h = WK_H + 2
        kw.setdefault("bg", DEEP_BG)
        kw.setdefault("highlightthickness", 0)
        super().__init__(master, width=w, height=h, **kw)
        self._on_toggle = on_note_toggle
        self._active: set[int] = set()
        self._color_map: dict[int, str] = color_map or {}
        self._items: dict[int, int] = {}
        self._draw()
        self.bind("<ButtonPress-1>", self._click)

    # ── Drawing ──────────────────────────────────────────────
    def _draw(self):
        self.delete("all")
        self._items.clear()
        # White keys first
        for i, note in enumerate(WHITE_NOTES):
            x0, x1 = i * WK_W, i * WK_W + WK_W
            color = self._key_color(note, white=True)
            item = self.create_rectangle(x0, 0, x1, WK_H,
                                         fill=color, outline="#1A1A2E", width=1)
            self._items[note] = item
            if NOTE_NAMES[note % 12] == "C":
                self.create_text(x0 + WK_W // 2, WK_H - 10,
                                 text=midi_to_name(note), fill=TEXT_MUTED,
                                 font=(FONT, 7))
        # Black keys on top
        for note, wi in BLACK_KEYS:
            x0 = wi * WK_W + WK_W - BK_W // 2
            x1 = x0 + BK_W
            color = self._key_color(note, white=False)
            item = self.create_rectangle(x0, 0, x1, BK_H,
                                         fill=color, outline="#0A0A15", width=1)
            self._items[note] = item

    def _key_color(self, note: int, white: bool) -> str:
        if note in self._color_map:
            return self._color_map[note]
        if note in self._active:
            return ACCENT_PINK
        return "#FAFAFA" if white else "#1A1A2E"

    def _redraw_key(self, note: int):
        item = self._items.get(note)
        if item is None:
            return
        color = self._key_color(note, note in WHITE_NOTES)
        self.itemconfig(item, fill=color)
        if note not in WHITE_NOTES:
            self.tag_raise(item)

    # ── Event ────────────────────────────────────────────────
    def _click(self, evt):
        note = self._hit_test(evt.x, evt.y)
        if note is None:
            return
        if note in self._active:
            self._active.discard(note)
        else:
            self._active.add(note)
            # Play the note through Windows MIDI
            try:
                from src.midi_live import get_midi
                m = get_midi()
                if m:
                    m.play_note(note, velocity=82, duration=0.45)
            except Exception:
                pass
        self._redraw_key(note)
        if self._on_toggle:
            self._on_toggle(sorted(self._active))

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

    # ── Public API ───────────────────────────────────────────
    def set_active(self, notes: list[int]):
        self._active = set(notes)
        self._draw()

    def set_color_map(self, color_map: dict[int, str]):
        self._color_map = color_map
        self._draw()

    def get_active(self) -> list[int]:
        return sorted(self._active)

    def clear(self):
        self._active.clear()
        self._color_map.clear()
        self._draw()


# ═══════════════════════════════════════════════════════
#  Chord Builder Page
# ═══════════════════════════════════════════════════════

class ChordBuilderPage(ctk.CTkScrollableFrame):
    """Interactive chord designer: click piano keys → detect chord → build progression → export MIDI."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._active_notes: list[int] = []
        self._progression: list[dict] = []  # list of {"notes": [...], "label": "Cmaj7"}

        self._build_controls()
        self._build_keyboard()
        self._build_chord_info()
        self._build_voicing_strum()
        self._build_progression_builder()
        self._build_export_row()

    # ── UI sections ─────────────────────────────────────────

    def _build_controls(self):
        r = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        r.pack(fill="x", pady=(0, 4))
        ri = ctk.CTkFrame(r, fg_color="transparent")
        ri.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(ri, text="Key:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.key_cb = ctk.CTkComboBox(ri, values="C C# D D# E F F# G G# A A# B".split(),
                                       width=70, height=28, corner_radius=4,
                                       fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                       command=self._on_key_mode_change)
        self.key_cb.pack(side="left", padx=(0, 10))
        self.key_cb.set("C")

        ctk.CTkLabel(ri, text="Scale:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.mode_cb = ctk.CTkComboBox(ri,
                                        values=["major", "natural_minor", "harmonic_minor",
                                                "dorian", "phrygian", "lydian", "mixolydian",
                                                "pentatonic_major", "pentatonic_minor", "blues"],
                                        width=150, height=28, corner_radius=4,
                                        fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                        command=self._on_key_mode_change)
        self.mode_cb.pack(side="left", padx=(0, 10))
        self.mode_cb.set("major")

        ctk.CTkButton(ri, text="Clear", fg_color=ACCENT_RED, height=28, width=60,
                      font=(FONT, 10, "bold"), corner_radius=4,
                      command=self._clear_keys).pack(side="right")

        # Diatonic chord quick-pick
        ctk.CTkLabel(ri, text="|", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=4)
        ctk.CTkLabel(ri, text="Quick:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 4))
        self._degree_btns = []
        degrees = ["I", "ii", "iii", "IV", "V", "vi", "vii°"]
        for deg in degrees:
            b = ctk.CTkButton(ri, text=deg, fg_color=DEEP_BG, hover_color=HOVER_BLUE,
                              text_color=TEXT_MUTED, height=24, corner_radius=4,
                              font=(FONT, 9), width=36,
                              command=lambda d=deg: self._load_degree(d))
            b.pack(side="left", padx=1)
            self._degree_btns.append(b)

    def _build_keyboard(self):
        kf = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        kf.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(kf, text="PIANO KEYBOARD  — click keys to build a chord",
                     font=(FONT_HEADING, 10, "bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=12, pady=(8, 4))
        kb_row = ctk.CTkFrame(kf, fg_color="transparent")
        kb_row.pack(padx=12, pady=(0, 10), anchor="w")
        self.keyboard = PianoKeyboardWidget(kb_row, on_note_toggle=self._on_notes_changed)
        self.keyboard.pack()

    def _build_chord_info(self):
        cf = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        cf.pack(fill="x", pady=(0, 4))
        ci = ctk.CTkFrame(cf, fg_color="transparent")
        ci.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(ci, text="Chord Detected:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left")
        self.chord_lbl = ctk.CTkLabel(ci, text="—", font=(FONT_HEADING, 16, "bold"),
                                       text_color=ACCENT_PINK)
        self.chord_lbl.pack(side="left", padx=8)
        self.notes_lbl = ctk.CTkLabel(ci, text="", font=(FONT, 9), text_color=TEXT_MUTED)
        self.notes_lbl.pack(side="left", padx=4)
        ctk.CTkButton(ci, text="Play Chord", fg_color=ACCENT_BLUE, height=26, width=82,
                      font=(FONT, 9, "bold"), corner_radius=4,
                      command=self._play_chord).pack(side="left", padx=(12, 0))

    def _build_voicing_strum(self):
        vf = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        vf.pack(fill="x", pady=(0, 4))
        vi = ctk.CTkFrame(vf, fg_color="transparent")
        vi.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(vi, text="Voicing:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 4))
        self.voicing_var = tk.StringVar(value="root")
        for v in ["root", "first_inv", "second_inv", "drop2", "spread"]:
            label = v.replace("_inv", " inv").replace("drop2", "drop 2").title()
            rb = ctk.CTkRadioButton(vi, text=label, variable=self.voicing_var, value=v,
                                     font=(FONT, 9), text_color=TEXT_MUTED,
                                     fg_color=ACCENT_BLUE, hover_color=HOVER_BLUE)
            rb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(vi, text="|", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=6)
        ctk.CTkLabel(vi, text="Strum:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 4))
        self.strum_var = tk.StringVar(value="none")
        for sv, sl in [("none", "None"), ("up", "Up ↑"), ("down", "Down ↓")]:
            rb = ctk.CTkRadioButton(vi, text=sl, variable=self.strum_var, value=sv,
                                     font=(FONT, 9), text_color=TEXT_MUTED,
                                     fg_color=ACCENT_ORANGE, hover_color=HOVER_BLUE)
            rb.pack(side="left", padx=(0, 6))

        ctk.CTkLabel(vi, text="Speed:", font=(FONT, 9), text_color=TEXT_MUTED).pack(side="left", padx=(6, 2))
        self.strum_spd = ctk.CTkSlider(vi, from_=0.01, to=0.12, width=80, number_of_steps=22)
        self.strum_spd.set(0.04)
        self.strum_spd.pack(side="left")

    def _build_progression_builder(self):
        pf = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        pf.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(pf, text="PROGRESSION BUILDER  — add chords, then export",
                     font=(FONT_HEADING, 10, "bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=12, pady=(8, 4))
        self._prog_row = ctk.CTkScrollableFrame(pf, fg_color="transparent",
                                                  height=54, orientation="horizontal")
        self._prog_row.pack(fill="x", padx=12, pady=(0, 8))
        ctk.CTkButton(pf, text="+ Add Current Chord to Progression",
                      fg_color=ACCENT_GREEN, height=28, font=(FONT, 10, "bold"),
                      corner_radius=4, command=self._add_to_progression
                      ).pack(anchor="w", padx=12, pady=(0, 8))

    def _build_export_row(self):
        er = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        er.pack(fill="x", pady=(0, 4))
        ei = ctk.CTkFrame(er, fg_color="transparent")
        ei.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(ei, text="Tempo:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.tempo_sl = ctk.CTkSlider(ei, from_=40, to=220, width=120, number_of_steps=180)
        self.tempo_sl.set(120)
        self.tempo_sl.pack(side="left", padx=(0, 2))
        self.tempo_lbl = ctk.CTkLabel(ei, text="120", font=(FONT, 10, "bold"),
                                       text_color=ACCENT_ORANGE, width=32)
        self.tempo_lbl.pack(side="left", padx=(0, 10))
        self.tempo_sl.configure(command=lambda v: self.tempo_lbl.configure(text=str(int(v))))

        self.hum_chk = ctk.CTkCheckBox(ei, text="Humanize", font=(FONT, 9), text_color=TEXT_MUTED)
        self.hum_chk.pack(side="left", padx=(0, 10))

        ctk.CTkButton(ei, text="Export Single Chord MIDI",
                      fg_color=HOVER_BLUE, height=28, font=(FONT, 10, "bold"),
                      corner_radius=4, command=self._export_single
                      ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(ei, text="Export Progression MIDI",
                      fg_color=ACCENT_GREEN, height=28, font=(FONT, 10, "bold"),
                      corner_radius=4, command=self._export_progression
                      ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(ei, text="Clear Progression",
                      fg_color=ACCENT_RED, height=28, font=(FONT, 10, "bold"),
                      corner_radius=4, command=self._clear_progression
                      ).pack(side="right")

    # ── Callbacks ────────────────────────────────────────────

    def _play_chord(self):
        if not self._active_notes:
            return
        try:
            from src.midi_live import get_midi
            m = get_midi()
            if m:
                m.play_chord(self._active_notes, velocity=82, duration=1.0)
        except Exception:
            pass

    def _on_notes_changed(self, active_notes: list[int]):
        self._active_notes = active_notes
        chord_name = detect_chord(active_notes)
        self.chord_lbl.configure(text=chord_name)
        names = "  ".join(midi_to_name(n) for n in active_notes)
        self.notes_lbl.configure(text=f"[ {names} ]" if active_notes else "")

    def _on_key_mode_change(self, _=None):
        pass  # future: highlight scale notes on keyboard

    def _clear_keys(self):
        self.keyboard.clear()
        self._active_notes = []
        self.chord_lbl.configure(text="—")
        self.notes_lbl.configure(text="")

    def _load_degree(self, degree_label: str):
        """Load a diatonic chord degree onto the keyboard."""
        degree_map = {"I": 0, "ii": 1, "iii": 2, "IV": 3, "V": 4, "vi": 5, "vii°": 6}
        idx = degree_map.get(degree_label, 0)
        try:
            from src.theory import MusicTheoryEngine
            eng = MusicTheoryEngine()
            chords = eng.get_diatonic_chords(self.key_cb.get(), self.mode_cb.get())
            if idx < len(chords):
                chord = chords[idx]
                notes = chord.midi_notes  # already real MIDI pitches (e.g. 60, 64, 67)
                # Keep notes in C4–B5 range (60–83)
                voiced = []
                for n in notes:
                    candidate = n
                    while candidate < 60:
                        candidate += 12
                    while candidate > 83:
                        candidate -= 12
                    voiced.append(candidate)
                self.keyboard.set_active(voiced)
                self._on_notes_changed(voiced)
                # Play the chord
                try:
                    from src.midi_live import get_midi
                    m = get_midi()
                    if m and voiced:
                        m.play_chord(voiced, velocity=80, duration=0.9)
                except Exception:
                    pass
        except Exception:
            pass

    def _add_to_progression(self):
        if not self._active_notes:
            messagebox.showwarning("No Chord", "Click some piano keys first.")
            return
        chord_name = detect_chord(self._active_notes)
        self._progression.append({
            "notes": list(self._active_notes),
            "label": chord_name
        })
        self._rebuild_progression_row()

    def _rebuild_progression_row(self):
        for w in self._prog_row.winfo_children():
            w.destroy()
        for i, chord in enumerate(self._progression):
            chip = ctk.CTkFrame(self._prog_row, fg_color=DEEP_BG, corner_radius=6)
            chip.pack(side="left", padx=(0, 4))
            ctk.CTkLabel(chip, text=chord["label"],
                         font=(FONT_HEADING, 13, "bold"), text_color=ACCENT_PINK
                         ).pack(side="left", padx=(8, 2), pady=4)
            ctk.CTkButton(chip, text="×", width=20, height=20,
                          fg_color="transparent", text_color=TEXT_MUTED,
                          hover_color=ACCENT_RED, font=(FONT, 10),
                          command=lambda idx=i: self._remove_chord(idx)
                          ).pack(side="right", padx=(0, 4))

    def _remove_chord(self, idx: int):
        if 0 <= idx < len(self._progression):
            self._progression.pop(idx)
            self._rebuild_progression_row()

    def _clear_progression(self):
        self._progression.clear()
        self._rebuild_progression_row()

    # ── MIDI Export ──────────────────────────────────────────

    def _export_single(self):
        if not self._active_notes:
            messagebox.showwarning("No Chord", "Click some keys to build a chord first.")
            return
        chord_name = self.chord_lbl.cget("text")
        self._do_export([{"notes": list(self._active_notes), "label": chord_name}],
                        prefix="chord_single")

    def _export_progression(self):
        if not self._progression:
            messagebox.showwarning("Empty", "Add some chords to the progression first.")
            return
        self._do_export(self._progression, prefix="chord_progression")

    def _do_export(self, progression: list[dict], prefix: str):
        tempo = int(self.tempo_sl.get())
        strum = self.strum_var.get()
        strum_spd = float(self.strum_spd.get())
        humanize = bool(self.hum_chk.get())

        def run():
            try:
                import pretty_midi, random
                pm = pretty_midi.PrettyMIDI(initial_tempo=float(tempo))
                piano = pretty_midi.Instrument(program=0, name="Chord Builder")
                beat = 60.0 / tempo
                beats_per_chord = 2.0

                for i, chord_info in enumerate(progression):
                    start = i * beats_per_chord * beat
                    end = start + beats_per_chord * beat - 0.04
                    notes = chord_info["notes"]
                    ordered = list(notes)
                    if strum == "down":
                        ordered = list(reversed(ordered))

                    for j, note in enumerate(ordered):
                        offset = j * strum_spd if strum != "none" else 0.0
                        if humanize:
                            offset += random.uniform(-0.008, 0.008)
                        vel = 80 + (random.randint(-8, 8) if humanize else 0)
                        vel = max(40, min(127, vel))
                        n = pretty_midi.Note(velocity=vel, pitch=int(note),
                                             start=max(0.0, start + offset),
                                             end=max(start + offset + 0.05, end))
                        piano.notes.append(n)

                pm.instruments.append(piano)

                if humanize:
                    from src.humanize import HumanizeEngine
                    HumanizeEngine(timing_ms=8, velocity_range=10).humanize(pm, skip_drums=True)

                out_dir = DATA_DIR / "generated"
                out_dir.mkdir(parents=True, exist_ok=True)
                safe_label = (progression[0]["label"].replace("#","s").replace("/","_")
                              if progression else "chords")
                out_path = out_dir / f"{prefix}_{safe_label}_{tempo}bpm.mid"
                pm.write(str(out_path))
                saved = str(out_path)
                self.after(0, lambda p=saved: self._on_export_done(p))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: messagebox.showerror("Export Error", msg))

        threading.Thread(target=run, daemon=True).start()

    def _on_export_done(self, path: str):
        messagebox.showinfo("Exported", f"Saved to:\n{path}")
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
