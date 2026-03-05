"""
Arpeggiator Page — generates arpeggio patterns from chords with MIDI export.
Supports multiple arpeggio modes, rates, octave ranges, swing, and a 16-step
rhythm grid for syncopation.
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

NOTE_NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
RATE_OPTIONS = {"1/4": 1, "1/8": 2, "1/16": 4, "1/32": 8}  # subdivisions per beat

# Common GM instruments for the arpeggiator (display name → program number)
# "Raw" = no program_change embedded in the exported MIDI
ARP_INSTRUMENTS = {
    "Raw": None, "Piano": 0, "E.Piano": 4, "Harpsichord": 6, "Vibraphone": 11,
    "Guitar": 25, "E.Guitar": 27, "Violin": 40, "Plucked Str.": 45,
    "Harp": 46, "Flute": 73, "Clarinet": 71, "Alto Sax": 65,
    "Trumpet": 56, "Lead Synth": 80, "Arp Synth": 82, "Pad": 88,
}


def midi_to_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{(midi // 12) - 1}"


def build_arp_sequence(chord_notes: list[int], mode: str, octaves: int) -> list[int]:
    """Expand chord notes across N octaves and order by arpeggio mode."""
    if not chord_notes:
        return []

    base = sorted(chord_notes)
    # Expand across octaves
    expanded = []
    for oct_n in range(octaves):
        for n in base:
            expanded.append(n + oct_n * 12)

    if mode == "Up":
        return expanded
    elif mode == "Down":
        return list(reversed(expanded))
    elif mode == "Up-Down":
        return expanded + list(reversed(expanded[1:-1]))
    elif mode == "Down-Up":
        rev = list(reversed(expanded))
        return rev + list(reversed(rev[1:-1]))
    elif mode == "Random":
        import random
        seq = list(expanded)
        random.shuffle(seq)
        return seq
    elif mode == "Chord Tones First":
        root_pc = base[0] % 12
        chord_tone_pcs = {n % 12 for n in base}
        return sorted(expanded, key=lambda n: (0 if n % 12 in chord_tone_pcs else 1, n))
    elif mode == "Inside-Out":
        mid = len(expanded) // 2
        result = []
        lo, hi = mid - 1, mid
        result.append(expanded[mid]) if len(expanded) % 2 else None
        while lo >= 0 or hi < len(expanded):
            if lo >= 0:
                result.append(expanded[lo]); lo -= 1
            if hi < len(expanded):
                result.append(expanded[hi]); hi += 1
        return result
    return expanded


class ArpeggiatorPage(ctk.CTkScrollableFrame):
    """Arpeggio pattern generator with rhythm grid and MIDI export."""

    MODES = ["Up", "Down", "Up-Down", "Down-Up", "Random", "Chord Tones First", "Inside-Out"]

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._chord_notes: list[int] = []
        self._rhythm_steps = [True, False] * 8  # default: every other step
        self._rhythm_btns: list[ctk.CTkButton] = []
        self._playing = False

        self._build_chord_selector()
        self._build_arp_controls()
        self._build_rhythm_grid()
        self._build_preview()
        self._build_export_row()
        self._refresh_preview()

    # ── UI sections ─────────────────────────────────────────

    def _build_chord_selector(self):
        f = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        f.pack(fill="x", pady=(0, 4))
        fi = ctk.CTkFrame(f, fg_color="transparent")
        fi.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(fi, text="Key:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.key_cb = ctk.CTkComboBox(fi, values="C C# D D# E F F# G G# A A# B".split(),
                                       width=70, height=28, corner_radius=4,
                                       fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                       command=self._on_key_change)
        self.key_cb.set("C")
        self.key_cb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(fi, text="Mode:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.mode_cb = ctk.CTkComboBox(fi,
                                        values=["major", "natural_minor", "harmonic_minor",
                                                "dorian", "phrygian", "lydian", "mixolydian",
                                                "pentatonic_major", "pentatonic_minor", "blues"],
                                        width=150, height=28, corner_radius=4,
                                        fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                        command=self._on_key_change)
        self.mode_cb.set("major")
        self.mode_cb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(fi, text="Chord:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.chord_cb = ctk.CTkComboBox(fi, values=["I", "ii", "iii", "IV", "V", "vi", "vii°"],
                                         width=80, height=28, corner_radius=4,
                                         fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                         command=self._on_chord_change)
        self.chord_cb.set("I")
        self.chord_cb.pack(side="left", padx=(0, 8))

        self.chord_label = ctk.CTkLabel(fi, text="Cmaj", font=(FONT_HEADING, 14, "bold"),
                                         text_color=ACCENT_PINK)
        self.chord_label.pack(side="left", padx=(0, 8))
        self.chord_notes_lbl = ctk.CTkLabel(fi, text="", font=(FONT, 9), text_color=TEXT_MUTED)
        self.chord_notes_lbl.pack(side="left")

        ctk.CTkButton(fi, text="Load", fg_color=ACCENT_BLUE, height=28, width=55,
                      font=(FONT, 10, "bold"), corner_radius=4,
                      command=self._load_chord).pack(side="left", padx=(8, 0))

        self._load_chord()

    def _build_arp_controls(self):
        f = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        f.pack(fill="x", pady=(0, 4))
        fi = ctk.CTkFrame(f, fg_color="transparent")
        fi.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(fi, text="Mode:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.arp_mode_cb = ctk.CTkComboBox(fi, values=self.MODES,
                                            width=160, height=28, corner_radius=4,
                                            fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                            command=lambda _: self._refresh_preview())
        self.arp_mode_cb.set("Up")
        self.arp_mode_cb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(fi, text="Rate:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.rate_cb = ctk.CTkComboBox(fi, values=list(RATE_OPTIONS.keys()),
                                        width=70, height=28, corner_radius=4,
                                        fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT)
        self.rate_cb.set("1/8")
        self.rate_cb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(fi, text="Octaves:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.oct_cb = ctk.CTkComboBox(fi, values=["1", "2", "3", "4"],
                                       width=55, height=28, corner_radius=4,
                                       fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                       command=lambda _: self._refresh_preview())
        self.oct_cb.set("2")
        self.oct_cb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(fi, text="Gate %:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.gate_sl = ctk.CTkSlider(fi, from_=0.1, to=1.0, width=80)
        self.gate_sl.set(0.8)
        self.gate_sl.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(fi, text="Bars:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.bars_cb = ctk.CTkComboBox(fi, values=["1", "2", "4", "8"],
                                        width=55, height=28, corner_radius=4,
                                        fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT)
        self.bars_cb.set("4")
        self.bars_cb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(fi, text="Tempo:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.tempo_sl = ctk.CTkSlider(fi, from_=40, to=220, width=100, number_of_steps=180)
        self.tempo_sl.set(120)
        self.tempo_sl.pack(side="left", padx=(0, 2))
        self.tempo_lbl = ctk.CTkLabel(fi, text="120", font=(FONT, 10, "bold"),
                                       text_color=ACCENT_ORANGE, width=32)
        self.tempo_lbl.pack(side="left", padx=(0, 8))
        self.tempo_sl.configure(command=lambda v: self.tempo_lbl.configure(text=str(int(v))))

        ctk.CTkLabel(fi, text="Instrument:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.inst_cb = ctk.CTkComboBox(fi, values=list(ARP_INSTRUMENTS.keys()),
                                        width=110, height=28, corner_radius=4,
                                        fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT)
        self.inst_cb.set("Raw")
        self.inst_cb.pack(side="left", padx=(0, 8))

        self.hum_chk = ctk.CTkCheckBox(fi, text="Humanize", font=(FONT, 9), text_color=TEXT_MUTED)
        self.hum_chk.pack(side="left")

    def _build_rhythm_grid(self):
        f = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        f.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(f, text="RHYTHM GRID  — toggle steps on/off for syncopation",
                     font=(FONT_HEADING, 10, "bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=12, pady=(8, 4))
        gf = ctk.CTkFrame(f, fg_color="transparent")
        gf.pack(padx=12, pady=(0, 8), anchor="w")

        self._rhythm_btns = []
        for i in range(16):
            on = self._rhythm_steps[i]
            col = ACCENT_ORANGE if on else (ACTIVE_BG if i % 4 == 0 else DEEP_BG)
            b = ctk.CTkButton(gf, text="", width=26, height=24,
                              corner_radius=4, fg_color=col,
                              hover_color=HOVER_BLUE,
                              command=lambda idx=i: self._toggle_rhythm(idx))
            b.grid(row=0, column=i, padx=1)
            self._rhythm_btns.append(b)

        rf = ctk.CTkFrame(f, fg_color="transparent")
        rf.pack(padx=12, pady=(0, 8), anchor="w")
        for label, pattern in [
            ("All", list(range(16))),
            ("Every 8th", [0,2,4,6,8,10,12,14]),
            ("Every 16th", list(range(16))),
            ("Offbeat", [1,3,5,7,9,11,13,15]),
            ("Syncopated", [0,1,3,5,7,8,10,12,14]),
        ]:
            ctk.CTkButton(rf, text=label, fg_color=DEEP_BG, hover_color=HOVER_BLUE,
                          text_color=TEXT_MUTED, height=22, corner_radius=4,
                          font=(FONT, 8), width=len(label)*7+16,
                          command=lambda p=pattern: self._set_rhythm(p)
                          ).pack(side="left", padx=(0, 4))

    def _build_preview(self):
        f = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        f.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(f, text="PATTERN PREVIEW",
                     font=(FONT_HEADING, 10, "bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=12, pady=(8, 4))
        self.preview_lbl = ctk.CTkLabel(f, text="—", font=("Consolas", 11),
                                         text_color=ACCENT_GREEN, anchor="w",
                                         wraplength=900)
        self.preview_lbl.pack(anchor="w", padx=12, pady=(0, 8))

    def _build_export_row(self):
        f = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        f.pack(fill="x", pady=(0, 4))
        fi = ctk.CTkFrame(f, fg_color="transparent")
        fi.pack(fill="x", padx=12, pady=8)
        ctk.CTkButton(fi, text="Export Arpeggio MIDI",
                      fg_color=ACCENT_GREEN, height=32, font=(FONT, 11, "bold"),
                      corner_radius=6, command=self._export
                      ).pack(side="left", padx=(0, 8))
        self._play_btn = ctk.CTkButton(fi, text="Play Preview",
                      fg_color=ACCENT_BLUE, height=32, font=(FONT, 10, "bold"),
                      corner_radius=6, command=self._toggle_play
                      )
        self._play_btn.pack(side="left", padx=(0, 8))
        ctk.CTkButton(fi, text="Refresh Preview",
                      fg_color=HOVER_BLUE, height=32, font=(FONT, 10, "bold"),
                      corner_radius=6, command=self._refresh_preview
                      ).pack(side="left")

    # ── Logic ────────────────────────────────────────────────

    def _load_chord(self, _=None):
        self._on_chord_change(self.chord_cb.get())

    def _on_key_change(self, _=None):
        # Refresh chord dropdown labels
        self._load_chord()

    def _on_chord_change(self, degree_label: str):
        degree_map = {"I": 0, "ii": 1, "iii": 2, "IV": 3, "V": 4, "vi": 5, "vii°": 6}
        idx = degree_map.get(degree_label, 0)
        try:
            from src.theory import MusicTheoryEngine
            eng = MusicTheoryEngine()
            chords = eng.get_diatonic_chords(self.key_cb.get(), self.mode_cb.get())
            if idx < len(chords):
                chord = chords[idx]
                # Place notes in C4–B5 range (midi_notes already returns MIDI pitches)
                notes = []
                for n in chord.midi_notes:
                    c = n
                    while c < 60:
                        c += 12
                    while c > 83:
                        c -= 12
                    notes.append(c)
                self._chord_notes = sorted(notes)
                self.chord_label.configure(text=chord.symbol)
                self.chord_notes_lbl.configure(
                    text="  ".join(f"{NOTE_NAMES[n%12]}{(n//12)-1}" for n in self._chord_notes))
                self._refresh_preview()
        except Exception:
            pass

    def _toggle_rhythm(self, idx: int):
        self._rhythm_steps[idx] = not self._rhythm_steps[idx]
        on = self._rhythm_steps[idx]
        self._rhythm_btns[idx].configure(
            fg_color=ACCENT_ORANGE if on else (ACTIVE_BG if idx % 4 == 0 else DEEP_BG)
        )
        self._refresh_preview()

    def _set_rhythm(self, active_steps: list[int]):
        active_set = set(active_steps)
        for i in range(16):
            self._rhythm_steps[i] = i in active_set
            self._rhythm_btns[i].configure(
                fg_color=ACCENT_ORANGE if self._rhythm_steps[i] else (ACTIVE_BG if i % 4 == 0 else DEEP_BG)
            )
        self._refresh_preview()

    def _refresh_preview(self, _=None):
        if not self._chord_notes:
            self.preview_lbl.configure(text="—")
            return
        mode = self.arp_mode_cb.get()
        octaves = int(self.oct_cb.get())
        seq = build_arp_sequence(self._chord_notes, mode, octaves)
        active_rhythm = [i for i, on in enumerate(self._rhythm_steps) if on]
        preview_notes = []
        for i, step in enumerate(active_rhythm[:32]):
            preview_notes.append(midi_to_name(seq[i % len(seq)]))
        self.preview_lbl.configure(text="  →  ".join(preview_notes[:16]) +
                                   ("  …" if len(preview_notes) > 16 else ""))

    # ── Live Preview ─────────────────────────────────────────

    def _toggle_play(self):
        if self._playing:
            self._playing = False
            self._play_btn.configure(text="Play Preview", fg_color=ACCENT_BLUE)
            try:
                from src.midi_live import get_midi
                m = get_midi()
                if m:
                    m.all_notes_off()
            except Exception:
                pass
        else:
            self._play_preview()

    def _play_preview(self):
        if not self._chord_notes:
            return
        mode = self.arp_mode_cb.get()
        octaves = int(self.oct_cb.get())
        seq = build_arp_sequence(self._chord_notes, mode, octaves)
        if not seq:
            return
        active_rhythm = [i for i, on in enumerate(self._rhythm_steps) if on]
        if not active_rhythm:
            return
        rate_key = self.rate_cb.get()
        subdivisions = RATE_OPTIONS.get(rate_key, 2)
        tempo = int(self.tempo_sl.get())
        gate = float(self.gate_sl.get())
        beat = 60.0 / tempo
        step_dur = beat / subdivisions

        self._playing = True
        self._play_btn.configure(text="Stop", fg_color=ACCENT_RED)

        program = ARP_INSTRUMENTS.get(self.inst_cb.get())

        def run():
            try:
                from src.midi_live import get_midi
                m = get_midi()
                if not m:
                    return
                if program is not None:
                    m.program_change(program, channel=0)
                step_count = 0
                while self._playing:
                    note = seq[step_count % len(seq)]
                    on_dur = step_dur * gate
                    off_dur = step_dur - on_dur
                    m.note_on(note, 78)
                    time.sleep(max(0.01, on_dur))
                    m.note_off(note)
                    time.sleep(max(0.005, off_dur))
                    step_count += 1
                    # Loop through one bar (16 steps), then check if still playing
                    if step_count % 16 == 0 and not self._playing:
                        break
            finally:
                self._playing = False
                self.after(0, lambda: self._play_btn.configure(
                    text="Play Preview", fg_color=ACCENT_BLUE))
                try:
                    from src.midi_live import get_midi
                    m = get_midi()
                    if m:
                        m.all_notes_off()
                except Exception:
                    pass

        threading.Thread(target=run, daemon=True).start()

    # ── MIDI Export ──────────────────────────────────────────

    def _export(self):
        if not self._chord_notes:
            messagebox.showwarning("No Chord", "Select a chord first.")
            return
        active_steps = [i for i, on in enumerate(self._rhythm_steps) if on]
        if not active_steps:
            messagebox.showwarning("Empty Rhythm", "Enable at least one rhythm step.")
            return

        mode = self.arp_mode_cb.get()
        program = ARP_INSTRUMENTS.get(self.inst_cb.get())  # None = Raw
        rate_key = self.rate_cb.get()
        subdivisions = RATE_OPTIONS.get(rate_key, 2)
        octaves = int(self.oct_cb.get())
        gate = float(self.gate_sl.get())
        bars = int(self.bars_cb.get())
        tempo = int(self.tempo_sl.get())
        humanize = bool(self.hum_chk.get())
        seq = build_arp_sequence(self._chord_notes, mode, octaves)

        def run():
            try:
                import pretty_midi, random
                pm = pretty_midi.PrettyMIDI(initial_tempo=float(tempo))
                inst = pretty_midi.Instrument(
                    program=program if program is not None else 0,
                    name="Arpeggio")

                beat = 60.0 / tempo
                step_dur = beat / subdivisions
                total_steps = bars * 4 * subdivisions

                seq_idx = 0
                for step in range(total_steps):
                    # Check rhythm gate (map step to 16-step grid)
                    rhythm_idx = step % 16
                    if not self._rhythm_steps[rhythm_idx]:
                        continue

                    t = step * step_dur
                    if humanize:
                        t += random.uniform(-0.006, 0.006)
                    pitch = seq[seq_idx % len(seq)]
                    seq_idx += 1
                    vel = 78 + (random.randint(-10, 10) if humanize else 0)
                    vel = max(40, min(127, vel))
                    note_end = t + step_dur * gate
                    inst.notes.append(pretty_midi.Note(
                        velocity=vel, pitch=int(pitch),
                        start=max(0.0, t),
                        end=max(max(0.0, t) + 0.02, note_end)
                    ))

                pm.instruments.append(inst)

                out_dir = DATA_DIR / "generated"
                out_dir.mkdir(parents=True, exist_ok=True)
                chord_name = self.chord_label.cget("text").replace("#", "s")
                out_path = out_dir / f"arpeggio_{chord_name}_{mode.replace(' ','')}_{tempo}bpm.mid"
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
