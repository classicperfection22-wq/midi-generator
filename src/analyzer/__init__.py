"""MIDI file analyzer — instrument separation, chord extraction, key detection."""
import json
import hashlib
from pathlib import Path
from dataclasses import dataclass, field, asdict
from collections import defaultdict
from typing import Optional

import mido
import pretty_midi
import numpy as np

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "analysis_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

GM_INSTRUMENT_FAMILIES = {
    range(0, 8): "Piano", range(8, 16): "Chromatic Percussion",
    range(16, 24): "Organ", range(24, 32): "Guitar",
    range(32, 40): "Bass", range(40, 48): "Strings",
    range(48, 56): "Ensemble", range(56, 64): "Brass",
    range(64, 72): "Reed", range(72, 80): "Pipe",
    range(80, 88): "Synth Lead", range(88, 96): "Synth Pad",
    range(96, 104): "Synth Effects", range(104, 112): "Ethnic",
    range(112, 120): "Percussive", range(120, 128): "Sound Effects",
}

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F",
              "F#", "G", "G#", "A", "A#", "B"]


def midi_note_to_name(note: int) -> str:
    return f"{NOTE_NAMES[note % 12]}{note // 12 - 1}"


def get_instrument_family(program: int) -> str:
    for r, name in GM_INSTRUMENT_FAMILIES.items():
        if program in r:
            return name
    return "Unknown"


@dataclass
class NoteEvent:
    pitch: int
    start: float
    end: float
    velocity: int
    name: str = ""

    def __post_init__(self):
        if not self.name:
            self.name = midi_note_to_name(self.pitch)


@dataclass
class InstrumentTrack:
    name: str
    program: int
    family: str
    channel: int
    is_drum: bool
    notes: list[NoteEvent] = field(default_factory=list)

    @property
    def pitch_range(self) -> tuple[int, int]:
        if not self.notes:
            return (0, 0)
        pitches = [n.pitch for n in self.notes]
        return (min(pitches), max(pitches))

    @property
    def note_count(self) -> int:
        return len(self.notes)


@dataclass
class ChordEvent:
    root: str
    quality: str
    notes: list[int]
    start: float
    end: float

    @property
    def symbol(self) -> str:
        return f"{self.root}{self.quality}"


@dataclass
class MidiAnalysis:
    filepath: str
    tempo_bpm: float
    time_signature: tuple[int, int]
    estimated_key: str
    duration_seconds: float
    instruments: list[InstrumentTrack]
    chord_progression: list[ChordEvent]
    note_density: float  # notes per second

    def to_dict(self) -> dict:
        return {
            "filepath": self.filepath,
            "tempo_bpm": float(self.tempo_bpm),
            "time_signature": list(self.time_signature),
            "estimated_key": self.estimated_key,
            "duration_seconds": float(self.duration_seconds),
            "note_density": float(self.note_density),
            "instruments": [
                {
                    "name": inst.name,
                    "program": int(inst.program),
                    "family": inst.family,
                    "channel": int(inst.channel),
                    "is_drum": bool(inst.is_drum),
                    "note_count": int(inst.note_count),
                    "pitch_range": [int(x) for x in inst.pitch_range],
                }
                for inst in self.instruments
            ],
            "chord_progression": [
                {"symbol": c.symbol, "start": c.start, "end": c.end}
                for c in self.chord_progression
            ],
        }


class MidiAnalyzer:
    """Analyze MIDI files: extract instruments, chords, key, tempo."""

    CHORD_TEMPLATES = {
        "": [0, 4, 7],           # major
        "m": [0, 3, 7],          # minor
        "dim": [0, 3, 6],        # diminished
        "aug": [0, 4, 8],        # augmented
        "7": [0, 4, 7, 10],      # dominant 7
        "maj7": [0, 4, 7, 11],   # major 7
        "m7": [0, 3, 7, 10],     # minor 7
        "dim7": [0, 3, 6, 9],    # diminished 7
        "sus2": [0, 2, 7],       # suspended 2
        "sus4": [0, 5, 7],       # suspended 4
        "add9": [0, 4, 7, 14],   # add 9
        "m7b5": [0, 3, 6, 10],   # half-diminished
    }

    KEY_PROFILES = {
        "major": [6.35, 2.23, 3.48, 2.33, 4.38, 4.09,
                  2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
        "minor": [6.33, 2.68, 3.52, 5.38, 2.60, 3.53,
                  2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
    }

    def __init__(self):
        self._cache = {}

    def analyze(self, filepath: str | Path) -> MidiAnalysis:
        """Full analysis of a MIDI file."""
        filepath = Path(filepath)
        cache_key = self._get_cache_key(filepath)
        cache_file = CACHE_DIR / f"{cache_key}.json"

        if cache_file.exists():
            return self._load_cached(cache_file, filepath)

        print(f"[analyzer] Analyzing: {filepath.name}")
        try:
            pm = pretty_midi.PrettyMIDI(str(filepath))
        except Exception as e:
            raise ValueError(f"Cannot parse MIDI file {filepath}: {e}")

        instruments = self._extract_instruments(pm)
        all_notes = [n for inst in instruments for n in inst.notes]
        try:
            tempo = pm.estimate_tempo()
        except ValueError:
            tempo = 120.0
        ts = self._get_time_signature(pm)
        key = self._estimate_key(all_notes)
        duration = pm.get_end_time()
        chords = self._extract_chords(all_notes, duration)
        density = len(all_notes) / max(duration, 0.1)

        analysis = MidiAnalysis(
            filepath=str(filepath),
            tempo_bpm=round(tempo, 1),
            time_signature=ts,
            estimated_key=key,
            duration_seconds=round(duration, 2),
            instruments=instruments,
            chord_progression=chords,
            note_density=round(density, 2),
        )

        self._save_cache(cache_file, analysis)
        return analysis

    def _extract_instruments(self, pm: pretty_midi.PrettyMIDI) -> list[InstrumentTrack]:
        """Separate and extract all instrument tracks."""
        tracks = []
        for i, inst in enumerate(pm.instruments):
            notes = [
                NoteEvent(
                    pitch=n.pitch,
                    start=round(n.start, 4),
                    end=round(n.end, 4),
                    velocity=n.velocity,
                )
                for n in inst.notes
            ]
            notes.sort(key=lambda n: n.start)
            family = "Drums" if inst.is_drum else get_instrument_family(inst.program)
            track = InstrumentTrack(
                name=inst.name or f"{family} {i+1}",
                program=inst.program,
                family=family,
                channel=10 if inst.is_drum else i,
                is_drum=inst.is_drum,
                notes=notes,
            )
            tracks.append(track)
        return tracks

    def separate_instruments(self, filepath: str | Path) -> dict[str, list[NoteEvent]]:
        """Return notes grouped by instrument name."""
        analysis = self.analyze(filepath)
        return {inst.name: inst.notes for inst in analysis.instruments}

    def export_instrument_track(self, filepath: str | Path,
                                instrument_index: int,
                                output_path: str | Path) -> Path:
        """Export a single instrument track to a new MIDI file."""
        pm = pretty_midi.PrettyMIDI(str(filepath))
        if instrument_index >= len(pm.instruments):
            raise IndexError(f"Instrument index {instrument_index} out of range")

        source_inst = pm.instruments[instrument_index]
        try:
            est_tempo = pm.estimate_tempo()
        except ValueError:
            est_tempo = 120.0
        new_pm = pretty_midi.PrettyMIDI(initial_tempo=est_tempo)
        new_inst = pretty_midi.Instrument(
            program=source_inst.program,
            is_drum=source_inst.is_drum,
            name=source_inst.name,
        )
        new_inst.notes = source_inst.notes
        new_inst.control_changes = source_inst.control_changes
        new_pm.instruments.append(new_inst)
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        new_pm.write(str(output_path))
        print(f"[analyzer] Exported instrument {instrument_index} to {output_path}")
        return output_path

    def _get_time_signature(self, pm: pretty_midi.PrettyMIDI) -> tuple[int, int]:
        if pm.time_signature_changes:
            ts = pm.time_signature_changes[0]
            return (ts.numerator, ts.denominator)
        return (4, 4)

    def _estimate_key(self, notes: list[NoteEvent]) -> str:
        """Estimate key using Krumhansl-Schmuckler algorithm."""
        if not notes:
            return "C major"
        pitch_class_dist = np.zeros(12)
        for note in notes:
            duration = note.end - note.start
            pitch_class_dist[note.pitch % 12] += duration

        total = pitch_class_dist.sum()
        if total == 0:
            return "C major"
        pitch_class_dist /= total

        best_corr = -2
        best_key = "C major"

        for mode_name, profile in self.KEY_PROFILES.items():
            profile = np.array(profile)
            for shift in range(12):
                rotated = np.roll(pitch_class_dist, -shift)
                corr = np.corrcoef(rotated, profile)[0, 1]
                if corr > best_corr:
                    best_corr = corr
                    best_key = f"{NOTE_NAMES[shift]} {mode_name}"

        return best_key

    def _extract_chords(self, notes: list[NoteEvent],
                        duration: float,
                        window_size: float = 0.5) -> list[ChordEvent]:
        """Extract chord progression by analyzing notes in time windows."""
        if not notes or duration <= 0:
            return []

        chords = []
        t = 0.0
        while t < duration:
            window_end = t + window_size
            window_notes = [
                n for n in notes
                if n.start < window_end and n.end > t and not (48 > n.pitch or n.pitch > 84)
            ]

            if len(window_notes) >= 3:
                pitch_classes = list(set(n.pitch % 12 for n in window_notes))
                chord = self._identify_chord(pitch_classes)
                if chord:
                    if not chords or chords[-1].symbol != chord.symbol:
                        chord.start = t
                        chord.end = window_end
                        chords.append(chord)
                    else:
                        chords[-1].end = window_end
            t += window_size

        return chords

    def _identify_chord(self, pitch_classes: list[int]) -> Optional[ChordEvent]:
        """Match pitch classes to the best chord template."""
        best_match = None
        best_score = 0

        pc_set = set(pitch_classes)

        for root in range(12):
            for quality, intervals in self.CHORD_TEMPLATES.items():
                template = set((root + i) % 12 for i in intervals)
                overlap = len(pc_set & template)
                score = overlap / max(len(template), len(pc_set))
                if score > best_score and overlap >= 3:
                    best_score = score
                    best_match = ChordEvent(
                        root=NOTE_NAMES[root],
                        quality=quality,
                        notes=sorted(pc_set),
                        start=0, end=0,
                    )

        return best_match

    def _get_cache_key(self, filepath: Path) -> str:
        stat = filepath.stat()
        raw = f"{filepath}:{stat.st_size}:{stat.st_mtime}"
        return hashlib.md5(raw.encode()).hexdigest()

    def _save_cache(self, cache_file: Path, analysis: MidiAnalysis):
        with open(cache_file, "w") as f:
            json.dump(analysis.to_dict(), f, indent=2)

    def _load_cached(self, cache_file: Path, filepath: Path) -> MidiAnalysis:
        with open(cache_file) as f:
            data = json.load(f)
        instruments = []
        for inst_data in data.get("instruments", []):
            instruments.append(InstrumentTrack(
                name=inst_data["name"],
                program=inst_data["program"],
                family=inst_data["family"],
                channel=inst_data["channel"],
                is_drum=inst_data["is_drum"],
                notes=[],
            ))
        chords = [
            ChordEvent(
                root=c["symbol"][0] + ("#" if "#" in c["symbol"][:2] else ""),
                quality=c["symbol"].lstrip("CDEFGAB#"),
                notes=[], start=c["start"], end=c["end"],
            )
            for c in data.get("chord_progression", [])
        ]
        return MidiAnalysis(
            filepath=str(filepath),
            tempo_bpm=data["tempo_bpm"],
            time_signature=tuple(data["time_signature"]),
            estimated_key=data["estimated_key"],
            duration_seconds=data["duration_seconds"],
            instruments=instruments,
            chord_progression=chords,
            note_density=data["note_density"],
        )
