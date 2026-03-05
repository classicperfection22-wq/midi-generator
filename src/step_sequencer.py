"""
Step Sequencer Page — 16-step grid for 4 instrument tracks.
Each track (Chords, Melody, Bass, Drums) can be exported independently
or all together as a single MIDI file.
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

STEPS = 16

# GM Drum Map pitches
KICK    = 36
SNARE   = 38
HIHAT_C = 42
CLAP    = 39

# Genre patterns: list of (pitch, [active_step_indices])
DRUM_PATTERNS = {
    "rock":  [(KICK,[0,8]), (SNARE,[4,12]), (HIHAT_C,[0,2,4,6,8,10,12,14])],
    "pop":   [(KICK,[0,6,8]), (SNARE,[4,12]), (HIHAT_C,[0,2,4,6,8,10,12,14])],
    "jazz":  [(KICK,[0,7,10]), (SNARE,[6,14]), (HIHAT_C,[4,12])],
    "edm":   [(KICK,[0,4,8,12]), (CLAP,[4,12]), (HIHAT_C,[0,2,4,6,8,10,12,14])],
    "trap":  [(KICK,[0,3,7,8,11]), (SNARE,[4,12]), (HIHAT_C,list(range(16)))],
    "funk":  [(KICK,[0,3,6,10]), (SNARE,[4,12]), (HIHAT_C,[0,2,4,6,8,10,12,14])],
    "bossa": [(KICK,[0,6,10]), (SNARE,[2,4,8,12,14]), (HIHAT_C,list(range(16)))],
}

NOTE_NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]

# GM instrument presets per track type  (display name → program number)
# "Raw" = no program_change embedded (bare MIDI notes only)
_INSTRUMENTS = {
    "Chords": {
        "Raw": None, "Piano": 0, "E.Piano": 4, "Harpsichord": 6, "Organ": 16,
        "Guitar": 25, "Strings": 48, "Choir": 52, "Pad": 88,
    },
    "Melody": {
        "Raw": None, "Piano": 0, "E.Piano": 4, "Vibraphone": 11, "Guitar": 25,
        "Violin": 40, "Cello": 42, "Flute": 73, "Clarinet": 71,
        "Alto Sax": 65, "Trumpet": 56, "Lead Synth": 80,
    },
    "Bass": {
        "Raw": None, "Acoustic Bass": 32, "E.Bass": 33, "Pick Bass": 34,
        "Fretless": 35, "Slap Bass": 36, "Synth Bass": 38,
    },
}


class TrackRow:
    """One sequencer track row: label + 16 toggle buttons + instrument picker + export."""

    TRACK_COLORS = {
        "Chords":  ACCENT_BLUE,
        "Melody":  ACCENT_GREEN,
        "Bass":    ACCENT_ORANGE,
        "Kick":    "#7B2FBE",
        "Snare":   ACCENT_PINK,
        "Hi-Hat":  HOVER_BLUE,
    }

    def __init__(self, parent, name: str, on_export, color: str = None):
        self.name = name
        self.steps = [False] * STEPS
        self.on_export = on_export
        self._prog_cb = None

        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", padx=0, pady=1)

        color = color or self.TRACK_COLORS.get(name, ACCENT_BLUE)

        # Label
        ctk.CTkLabel(frame, text=name, font=(FONT, 9, "bold"),
                     text_color=color, width=60, anchor="e"
                     ).pack(side="left", padx=(0, 4))

        # Right-side: export then instrument picker (pack right → left)
        ctk.CTkButton(frame, text="▼ MIDI", width=58, height=24,
                      fg_color=color, hover_color=HOVER_BLUE,
                      font=(FONT, 8, "bold"), corner_radius=4,
                      command=self.on_export
                      ).pack(side="right", padx=(2, 0))

        if name in _INSTRUMENTS:
            presets = _INSTRUMENTS[name]
            self._prog_cb = ctk.CTkComboBox(
                frame, values=list(presets.keys()),
                width=96, height=24, corner_radius=4,
                fg_color=DEEP_BG, border_color=TEXT_MUTED,
                text_color=TEXT_BRIGHT, font=(FONT, 8))
            self._prog_cb.set(list(presets.keys())[0])
            self._prog_cb.pack(side="right", padx=(2, 2))

        # Step buttons (expands to fill remaining space)
        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(side="left", fill="x", expand=True)
        self._btns = []
        for i in range(STEPS):
            bg = ACTIVE_BG if i % 4 == 0 else DEEP_BG
            b = ctk.CTkButton(btn_frame, text="", width=26, height=24,
                              corner_radius=4, fg_color=bg,
                              hover_color=HOVER_BLUE,
                              command=lambda idx=i: self._toggle(idx))
            b.grid(row=0, column=i, padx=1)
            self._btns.append(b)

    def get_program(self):
        """Return the selected GM program number (0-127), or None for Raw."""
        if self._prog_cb is None:
            return None
        presets = _INSTRUMENTS.get(self.name, {})
        return presets.get(self._prog_cb.get(), 0)

    def _toggle(self, idx: int):
        self.steps[idx] = not self.steps[idx]
        color = self.TRACK_COLORS.get(self.name, ACCENT_BLUE)
        self._btns[idx].configure(
            fg_color=color if self.steps[idx] else (ACTIVE_BG if idx % 4 == 0 else DEEP_BG)
        )

    def get_active(self) -> list[int]:
        return [i for i, on in enumerate(self.steps) if on]

    def clear(self):
        for i in range(STEPS):
            self.steps[i] = False
            self._btns[i].configure(
                fg_color=ACTIVE_BG if i % 4 == 0 else DEEP_BG
            )

    def set_pattern(self, active_steps: list[int]):
        self.clear()
        color = self.TRACK_COLORS.get(self.name, ACCENT_BLUE)
        for i in active_steps:
            if 0 <= i < STEPS:
                self.steps[i] = True
                self._btns[i].configure(fg_color=color)


class StepSequencerPage(ctk.CTkScrollableFrame):
    """16-step sequencer with Chords, Melody, Bass, and Drum tracks."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._tracks: dict[str, TrackRow] = {}
        self._playing = False

        self._build_controls()
        self._build_grid()
        self._build_bottom()

    # ── UI sections ─────────────────────────────────────────

    def _build_controls(self):
        r = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        r.pack(fill="x", pady=(0, 4))
        ri = ctk.CTkFrame(r, fg_color="transparent")
        ri.pack(fill="x", padx=12, pady=8)

        for lbl, vals, default, attr in [
            ("Key:", "C C# D D# E F F# G G# A A# B".split(), "C", "key_cb"),
            ("Mode:", ["major", "natural_minor", "harmonic_minor", "dorian",
                       "phrygian", "lydian", "mixolydian", "blues",
                       "pentatonic_major", "pentatonic_minor"], "major", "mode_cb"),
        ]:
            ctk.CTkLabel(ri, text=lbl, font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
            cb = ctk.CTkComboBox(ri, values=vals, width=120, height=28, corner_radius=4,
                                  fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT)
            cb.pack(side="left", padx=(0, 8))
            cb.set(default)
            setattr(self, attr, cb)

        ctk.CTkLabel(ri, text="Tempo:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.tempo_sl = ctk.CTkSlider(ri, from_=40, to=220, width=100, number_of_steps=180)
        self.tempo_sl.set(120)
        self.tempo_sl.pack(side="left", padx=(0, 2))
        self.tempo_lbl = ctk.CTkLabel(ri, text="120", font=(FONT, 10, "bold"),
                                       text_color=ACCENT_ORANGE, width=32)
        self.tempo_lbl.pack(side="left", padx=(0, 8))
        self.tempo_sl.configure(command=lambda v: self.tempo_lbl.configure(text=str(int(v))))

        ctk.CTkLabel(ri, text="Bars:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.bars_cb = ctk.CTkComboBox(ri, values=["1", "2", "4", "8"],
                                        width=55, height=28, corner_radius=4,
                                        fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT)
        self.bars_cb.set("2")
        self.bars_cb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(ri, text="Genre:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.genre_cb = ctk.CTkComboBox(ri, values=list(DRUM_PATTERNS.keys()),
                                         width=90, height=28, corner_radius=4,
                                         fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                                         command=self._load_genre)
        self.genre_cb.set("pop")
        self.genre_cb.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(ri, text="Swing:", font=(FONT, 10), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.swing_sl = ctk.CTkSlider(ri, from_=0, to=0.5, width=80)
        self.swing_sl.set(0.0)
        self.swing_sl.pack(side="left", padx=(0, 8))

        self.hum_chk = ctk.CTkCheckBox(ri, text="Humanize", font=(FONT, 9), text_color=TEXT_MUTED)
        self.hum_chk.pack(side="left")

    def _build_grid(self):
        gf = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        gf.pack(fill="x", pady=(0, 4))

        # Step number header
        hf = ctk.CTkFrame(gf, fg_color="transparent")
        hf.pack(fill="x", padx=12, pady=(8, 2))
        ctk.CTkLabel(hf, text="", width=60).pack(side="left", padx=(0, 4))
        hbf = ctk.CTkFrame(hf, fg_color="transparent")
        hbf.pack(side="left", fill="x", expand=True)
        for i in range(STEPS):
            col = ACCENT_ORANGE if i % 4 == 0 else TEXT_MUTED
            ctk.CTkLabel(hbf, text=str(i + 1), font=(FONT, 8), text_color=col,
                         width=28).grid(row=0, column=i, padx=1)

        # Track rows
        grid_frame = ctk.CTkFrame(gf, fg_color="transparent")
        grid_frame.pack(fill="x", padx=12, pady=(0, 8))

        for name in ["Chords", "Melody", "Bass"]:
            row = TrackRow(grid_frame, name,
                           on_export=lambda n=name: self._export_track(n))
            self._tracks[name] = row

        ctk.CTkFrame(grid_frame, height=1, fg_color=HOVER_BLUE).pack(fill="x", pady=4)
        ctk.CTkLabel(grid_frame, text="  ─── DRUMS ───",
                     font=(FONT_HEADING, 9), text_color=TEXT_MUTED,
                     anchor="w").pack(fill="x")

        for name in ["Kick", "Snare", "Hi-Hat"]:
            row = TrackRow(grid_frame, name,
                           on_export=lambda n=name: self._export_track(n))
            self._tracks[name] = row

    def _build_bottom(self):
        bf = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        bf.pack(fill="x", pady=(0, 4))
        bi = ctk.CTkFrame(bf, fg_color="transparent")
        bi.pack(fill="x", padx=12, pady=8)

        self._play_btn = ctk.CTkButton(bi, text="Play Pattern",
                      fg_color=ACCENT_BLUE, height=28, font=(FONT, 10, "bold"),
                      corner_radius=4, command=self._toggle_play)
        self._play_btn.pack(side="left", padx=(0, 6))
        ctk.CTkButton(bi, text="Clear All", fg_color=ACCENT_RED,
                      height=28, font=(FONT, 10, "bold"), corner_radius=4,
                      command=self._clear_all).pack(side="left", padx=(0, 6))
        ctk.CTkButton(bi, text="Fill Genre Drums", fg_color=HOVER_BLUE,
                      height=28, font=(FONT, 10, "bold"), corner_radius=4,
                      command=lambda: self._load_genre(self.genre_cb.get())
                      ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(bi, text="Auto-Fill Chords", fg_color=ACCENT_BLUE,
                      height=28, font=(FONT, 10, "bold"), corner_radius=4,
                      command=self._autofill_chords).pack(side="left", padx=(0, 6))
        ctk.CTkButton(bi, text="Auto-Fill Melody", fg_color=ACCENT_GREEN,
                      height=28, font=(FONT, 10, "bold"), corner_radius=4,
                      command=self._autofill_melody).pack(side="left", padx=(0, 6))
        ctk.CTkButton(bi, text="Export All Tracks MIDI",
                      fg_color=ACCENT_PINK, height=28, font=(FONT, 10, "bold"),
                      corner_radius=4, command=self._export_all).pack(side="right")

    # ── Logic ────────────────────────────────────────────────

    def _load_genre(self, genre: str):
        pattern = DRUM_PATTERNS.get(genre, DRUM_PATTERNS["pop"])
        pitch_to_track = {KICK: "Kick", SNARE: "Snare", HIHAT_C: "Hi-Hat", CLAP: "Snare"}
        # Clear drum rows
        for name in ("Kick", "Snare", "Hi-Hat"):
            self._tracks[name].clear()
        # Apply pattern
        step_map: dict[str, list[int]] = {}
        for pitch, steps in pattern:
            tname = pitch_to_track.get(pitch)
            if tname:
                step_map.setdefault(tname, [])
                step_map[tname].extend(steps)
        for tname, steps in step_map.items():
            if tname in self._tracks:
                self._tracks[tname].set_pattern(list(set(steps)))

    def _autofill_chords(self):
        # Put chords on beats 1 and 9 (measures 1 and 2)
        self._tracks["Chords"].set_pattern([0, 8])

    def _autofill_melody(self):
        # Simple 8th-note melody pattern
        self._tracks["Melody"].set_pattern([0, 2, 4, 6, 8, 10, 12, 14])

    def _clear_all(self):
        for row in self._tracks.values():
            row.clear()

    def _get_scale_notes(self) -> list[int]:
        """Get MIDI notes for current key/mode in octave 5."""
        try:
            from src.theory import MusicTheoryEngine
            eng = MusicTheoryEngine()
            scale = eng.get_scale(self.key_cb.get(), self.mode_cb.get())
            from src.chord_builder import NOTE_NAMES as NM
            root_pc = NM.index(self.key_cb.get()) if self.key_cb.get() in NM else 0
            notes = []
            for name in scale:
                pc = NM.index(name) if name in NM else 0
                midi = pc + 60  # octave 4 base
                while midi < 60:
                    midi += 12
                notes.append(midi)
            return sorted(set(notes))
        except Exception:
            return [60, 62, 64, 65, 67, 69, 71]  # C major fallback

    def _get_chord_notes(self) -> list[int]:
        """Get current tonic chord notes."""
        try:
            from src.theory import MusicTheoryEngine
            eng = MusicTheoryEngine()
            chords = eng.get_diatonic_chords(self.key_cb.get(), self.mode_cb.get())
            if chords:
                raw = chords[0].midi_notes
                voiced = []
                for n in raw:
                    c = n  # midi_notes already returns MIDI pitches
                    while c < 60:
                        c += 12
                    while c > 83:
                        c -= 12
                    voiced.append(c)
                return voiced
        except Exception:
            pass
        return [60, 64, 67]

    def _toggle_play(self):
        if self._playing:
            self._playing = False
            self._play_btn.configure(text="Play Pattern", fg_color=ACCENT_BLUE)
            try:
                from src.midi_live import get_midi
                m = get_midi()
                if m:
                    m.all_notes_off()
            except Exception:
                pass
        else:
            self._play_pattern()

    def _play_pattern(self):
        tempo = int(self.tempo_sl.get())
        sixteenth = 60.0 / tempo / 4
        scale_notes = self._get_scale_notes()
        chord_notes = self._get_chord_notes()
        drum_map = {"Kick": KICK, "Snare": SNARE, "Hi-Hat": HIHAT_C}
        # Capture instrument programs at play-start
        progs = {n: self._tracks[n].get_program()
                 for n in ("Chords", "Melody", "Bass")}

        self._playing = True
        self._play_btn.configure(text="Stop", fg_color=ACCENT_RED)

        def run():
            try:
                from src.midi_live import get_midi
                m = get_midi()
                if not m:
                    return
                # Send program changes on channels 0/1/2 (skip if Raw)
                ch_map = {"Chords": 0, "Melody": 1, "Bass": 2}
                for tname, ch in ch_map.items():
                    if progs[tname] is not None:
                        m.program_change(progs[tname], ch)
                melody_idx = 0
                while self._playing:
                    for step in range(STEPS):
                        if not self._playing:
                            break
                        step_notes: list[tuple[int, int]] = []  # (pitch, channel)
                        for drum_name, pitch in drum_map.items():
                            if self._tracks[drum_name].steps[step]:
                                step_notes.append((pitch, 9))
                        if self._tracks["Chords"].steps[step]:
                            for cn in chord_notes:
                                step_notes.append((cn, 0))
                        if self._tracks["Melody"].steps[step]:
                            sn = scale_notes[melody_idx % len(scale_notes)]
                            melody_idx += 1
                            step_notes.append((sn, 1))
                        if self._tracks["Bass"].steps[step]:
                            bass = chord_notes[0] - 12 if chord_notes else 48
                            step_notes.append((bass, 2))

                        for pitch, ch in step_notes:
                            m.note_on(pitch, 88, ch)

                        time.sleep(sixteenth * 0.75)

                        for pitch, ch in step_notes:
                            m.note_off(pitch, ch)

                        time.sleep(sixteenth * 0.25)
            finally:
                self._playing = False
                self.after(0, lambda: self._play_btn.configure(
                    text="Play Pattern", fg_color=ACCENT_BLUE))
                try:
                    from src.midi_live import get_midi
                    m = get_midi()
                    if m:
                        m.all_notes_off()
                except Exception:
                    pass

        threading.Thread(target=run, daemon=True).start()

    def _export_track(self, track_name: str):
        track = self._tracks.get(track_name)
        if not track:
            return
        active = track.get_active()
        if not active:
            messagebox.showwarning("Empty Track", f"{track_name} has no active steps.")
            return
        self._run_export({track_name: track}, f"seq_{track_name.lower()}")

    def _export_all(self):
        active_tracks = {n: t for n, t in self._tracks.items() if t.get_active()}
        if not active_tracks:
            messagebox.showwarning("Empty", "No active steps in any track.")
            return
        self._run_export(active_tracks, "seq_all_tracks")

    def _run_export(self, tracks: dict, prefix: str):
        tempo = int(self.tempo_sl.get())
        bars = int(self.bars_cb.get())
        swing = float(self.swing_sl.get())
        humanize = bool(self.hum_chk.get())
        scale_notes = self._get_scale_notes()
        chord_notes = self._get_chord_notes()
        # Capture selected GM programs before threading
        track_programs = {n: t.get_program() for n, t in tracks.items()}

        def run():
            try:
                import pretty_midi, random
                pm = pretty_midi.PrettyMIDI(initial_tempo=float(tempo))
                sixteenth = 60.0 / tempo / 4

                drum_map = {"Kick": KICK, "Snare": SNARE, "Hi-Hat": HIHAT_C}

                for name, track in tracks.items():
                    active = track.get_active()
                    if not active:
                        continue

                    if name in drum_map:
                        inst = pretty_midi.Instrument(program=0, is_drum=True, name=name)
                        pitch = drum_map[name]
                        for bar in range(bars):
                            for step in active:
                                t = (bar * STEPS + step) * sixteenth
                                # Swing on even-numbered offbeat steps
                                if swing > 0 and step % 2 == 1:
                                    t += swing * sixteenth
                                if humanize:
                                    t += random.uniform(-0.006, 0.006)
                                vel = 90 + (random.randint(-10, 10) if humanize else 0)
                                vel = max(40, min(127, vel))
                                inst.notes.append(pretty_midi.Note(
                                    velocity=vel, pitch=pitch,
                                    start=max(0.0, t), end=max(0.0, t) + sixteenth * 0.7
                                ))
                    else:
                        if name == "Chords":
                            notes_to_use = chord_notes
                        elif name == "Melody":
                            notes_to_use = scale_notes
                        else:  # Bass
                            bass_root = chord_notes[0] - 12 if chord_notes else 48
                            notes_to_use = [bass_root]

                        program = track_programs.get(name)
                        inst = pretty_midi.Instrument(
                            program=program if program is not None else 0,
                            name=name)
                        note_idx = 0
                        for bar in range(bars):
                            for step in active:
                                t = (bar * STEPS + step) * sixteenth
                                if swing > 0 and step % 2 == 1:
                                    t += swing * sixteenth
                                if humanize:
                                    t += random.uniform(-0.006, 0.006)
                                pitch = notes_to_use[note_idx % len(notes_to_use)]
                                if name == "Melody":
                                    note_idx += 1
                                vel = 80 + (random.randint(-8, 8) if humanize else 0)
                                vel = max(40, min(127, vel))
                                dur = sixteenth * (2 if name in ("Chords", "Bass") else 0.85)
                                if name == "Chords":
                                    for cn in notes_to_use:
                                        inst.notes.append(pretty_midi.Note(
                                            velocity=vel, pitch=cn,
                                            start=max(0.0, t), end=max(0.0, t) + dur
                                        ))
                                else:
                                    inst.notes.append(pretty_midi.Note(
                                        velocity=vel, pitch=pitch,
                                        start=max(0.0, t), end=max(0.0, t) + dur
                                    ))

                    pm.instruments.append(inst)

                out_dir = DATA_DIR / "generated"
                out_dir.mkdir(parents=True, exist_ok=True)
                out_path = out_dir / f"{prefix}_{tempo}bpm.mid"
                pm.write(str(out_path))
                saved = str(out_path)
                self.after(0, lambda p=saved: self._on_export_done(p))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: messagebox.showerror("Export Error", msg))

        threading.Thread(target=run, daemon=True).start()

    def _on_export_done(self, path: str):
        """Called on the main thread after a successful export."""
        messagebox.showinfo("Exported", f"Saved:\n{path}")
        if hasattr(self.app, "load_in_player"):
            self.app.load_in_player(path)
        self._show_drag_btn(path)

    def _show_drag_btn(self, path: str):
        """Create or update a Drag-to-DAW button below the grid."""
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
