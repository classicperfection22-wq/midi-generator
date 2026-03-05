"""MIDI generator — learns from analyzed files and generates chord progressions."""
import ast
import random
import json
import string
from pathlib import Path
from collections import defaultdict
from typing import Optional

import pretty_midi
import numpy as np

from ..theory import (
    MusicTheoryEngine, Chord, CHORD_TYPES, NOTE_NAMES,
    note_to_pc, pc_to_note, COMMON_PROGRESSIONS,
    CADENCES, SONG_FORMS, CHORD_SCALE_MAP,
)
from ..analyzer import MidiAnalyzer, MidiAnalysis

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
GENERATED_DIR = DATA_DIR / "generated"
GENERATED_DIR.mkdir(parents=True, exist_ok=True)

# Random name generator for unique filenames
_ADJECTIVES = [
    "amber", "azure", "bright", "calm", "coral", "crimson", "dawn",
    "deep", "dusk", "ember", "faded", "gentle", "golden", "hazy",
    "ivory", "jade", "lunar", "misty", "neon", "pale", "quiet",
    "royal", "silver", "soft", "tidal", "vast", "velvet", "warm",
]
_NOUNS = [
    "aria", "bloom", "chord", "drift", "echo", "flame", "gleam",
    "haze", "isle", "jazz", "lark", "mist", "nova", "orbit",
    "pulse", "rain", "spark", "tide", "vibe", "wave", "zeal",
    "breeze", "crest", "dune", "frost", "grove", "peak", "shore",
]


def _make_filename(key: str, mode: str, tempo: int, prefix: str = "") -> str:
    """Generate a descriptive, unique filename like 'Cmaj_120bpm_amber_echo'."""
    mode_short = {
        "major": "maj", "natural_minor": "min", "dorian": "dor",
        "mixolydian": "mix", "lydian": "lyd", "phrygian": "phr",
        "harmonic_minor": "hmin", "pentatonic_major": "pmaj",
        "pentatonic_minor": "pmin", "blues": "blu",
    }.get(mode, mode[:3])
    adj = random.choice(_ADJECTIVES)
    noun = random.choice(_NOUNS)
    tag = ''.join(random.choices(string.ascii_lowercase, k=3))
    parts = [prefix] if prefix else []
    parts += [f"{key}{mode_short}", f"{tempo}bpm", adj, noun, tag]
    return "_".join(parts)


class MarkovChordModel:
    """Higher-order Markov chain trained on analyzed chord progressions.
    Supports 1st, 2nd, and 3rd order transitions for better generation.
    """

    def __init__(self, order: int = 2):
        self.order = order
        # order-1 key = tuple of last N chord symbols
        self.transitions: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self.transitions_2: dict[tuple, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self.transitions_3: dict[tuple, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self.start_chords: dict[str, int] = defaultdict(int)
        self.start_pairs: dict[tuple, int] = defaultdict(int)
        self.total_songs = 0

    def learn(self, analysis: MidiAnalysis):
        """Learn chord transitions from an analyzed MIDI file."""
        chords = analysis.chord_progression
        if len(chords) < 2:
            return
        self.total_songs += 1
        symbols = [c.symbol for c in chords]

        self.start_chords[symbols[0]] += 1
        if len(symbols) >= 2:
            self.start_pairs[(symbols[0], symbols[1])] += 1

        # 1st order
        for i in range(len(symbols) - 1):
            self.transitions[symbols[i]][symbols[i + 1]] += 1

        # 2nd order
        for i in range(len(symbols) - 2):
            key = (symbols[i], symbols[i + 1])
            self.transitions_2[key][symbols[i + 2]] += 1

        # 3rd order
        for i in range(len(symbols) - 3):
            key = (symbols[i], symbols[i + 1], symbols[i + 2])
            self.transitions_3[key][symbols[i + 3]] += 1

    def generate(self, length: int = 8,
                 start: Optional[str] = None) -> list[str]:
        """Generate a chord progression using higher-order Markov chain."""
        if not self.transitions:
            return ["C", "G", "Am", "F"] * (length // 4 + 1)

        if start and start in self.transitions:
            current = start
        else:
            candidates = list(self.start_chords.keys())
            weights = list(self.start_chords.values())
            current = random.choices(candidates, weights=weights, k=1)[0]

        result = [current]
        for _ in range(length - 1):
            next_chord = None

            # Try 3rd order
            if len(result) >= 3:
                key3 = (result[-3], result[-2], result[-1])
                if key3 in self.transitions_3:
                    nexts = self.transitions_3[key3]
                    next_chord = random.choices(
                        list(nexts.keys()), list(nexts.values()))[0]

            # Fallback to 2nd order
            if next_chord is None and len(result) >= 2:
                key2 = (result[-2], result[-1])
                if key2 in self.transitions_2:
                    nexts = self.transitions_2[key2]
                    next_chord = random.choices(
                        list(nexts.keys()), list(nexts.values()))[0]

            # Fallback to 1st order
            if next_chord is None:
                current = result[-1]
                if current in self.transitions:
                    nexts = self.transitions[current]
                    next_chord = random.choices(
                        list(nexts.keys()), list(nexts.values()))[0]
                else:
                    next_chord = random.choice(list(self.transitions.keys()))

            result.append(next_chord)

        return result[:length]

    def save(self, path: str | Path):
        data = {
            "transitions": {k: dict(v) for k, v in self.transitions.items()},
            "transitions_2": {str(k): dict(v) for k, v in self.transitions_2.items()},
            "transitions_3": {str(k): dict(v) for k, v in self.transitions_3.items()},
            "start_chords": dict(self.start_chords),
            "start_pairs": {str(k): v for k, v in self.start_pairs.items()},
            "total_songs": self.total_songs,
        }
        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    def load(self, path: str | Path):
        with open(path) as f:
            data = json.load(f)
        self.transitions = defaultdict(
            lambda: defaultdict(int),
            {k: defaultdict(int, v) for k, v in data["transitions"].items()}
        )
        # Load 2nd order
        for k, v in data.get("transitions_2", {}).items():
            key = tuple(ast.literal_eval(k)) if isinstance(k, str) else k
            self.transitions_2[key] = defaultdict(int, v)
        # Load 3rd order
        for k, v in data.get("transitions_3", {}).items():
            key = tuple(ast.literal_eval(k)) if isinstance(k, str) else k
            self.transitions_3[key] = defaultdict(int, v)
        self.start_chords = defaultdict(int, data["start_chords"])
        for k, v in data.get("start_pairs", {}).items():
            key = tuple(ast.literal_eval(k)) if isinstance(k, str) else k
            self.start_pairs[key] = v
        self.total_songs = data["total_songs"]


def parse_chord_symbol(symbol: str) -> Chord:
    """Parse a chord symbol like 'Am7' into a Chord object."""
    if len(symbol) >= 2 and symbol[1] == "#":
        root = symbol[:2]
        quality = symbol[2:]
    else:
        root = symbol[0]
        quality = symbol[1:]
    if quality not in CHORD_TYPES:
        quality = quality if quality in CHORD_TYPES else ""
    return Chord(root=root, quality=quality)


class MidiGenerator:
    """Generate MIDI files from chord progressions."""

    def __init__(self):
        self.theory = MusicTheoryEngine()
        self.analyzer = MidiAnalyzer()
        self.markov = MarkovChordModel()
        self.model_path = DATA_DIR / "analysis_cache" / "markov_model.json"

        if self.model_path.exists():
            self.markov.load(self.model_path)
            print(f"[generator] Loaded model trained on {self.markov.total_songs} songs")

    def learn_from_files(self, midi_files: list[Path]):
        """Train the Markov model on a list of MIDI files."""
        for filepath in midi_files:
            try:
                analysis = self.analyzer.analyze(filepath)
                self.markov.learn(analysis)
                print(f"[generator] Learned from: {filepath.name} "
                      f"(key={analysis.estimated_key}, "
                      f"chords={len(analysis.chord_progression)})")
            except Exception as e:
                print(f"[generator] Skipping {filepath.name}: {e}")

        self.markov.save(self.model_path)
        print(f"[generator] Model saved — trained on {self.markov.total_songs} songs")

    def generate_progression(self, key: str = "C", mode: str = "major",
                             length: int = 8,
                             style: Optional[str] = None) -> list[Chord]:
        """Generate a chord progression."""
        if style and style in COMMON_PROGRESSIONS:
            return self.theory.get_progression(key, mode, style)

        if self.markov.total_songs > 0:
            symbols = self.markov.generate(length)
            return [parse_chord_symbol(s) for s in symbols]
        else:
            return self.theory.get_random_progression(key, mode, length)

    def chords_to_midi(self, chords: list[Chord], tempo: int = 120,
                       beats_per_chord: float = 4.0,
                       velocity: int = 80,
                       output_name: str = "generated") -> Path:
        """Convert a chord progression to a MIDI file."""
        pm = pretty_midi.PrettyMIDI(initial_tempo=tempo)

        piano = pretty_midi.Instrument(program=0, name="Piano Chords")
        bass = pretty_midi.Instrument(program=32, name="Bass")

        beat_duration = 60.0 / tempo
        prev_notes = None

        for i, chord in enumerate(chords):
            start = i * beats_per_chord * beat_duration
            end = (i + 1) * beats_per_chord * beat_duration

            # Voice leading
            if prev_notes is not None:
                voiced = self.theory.apply_voice_leading(prev_notes, chord)
            else:
                voiced = chord.voiced("root")

            # Piano chord voicing
            for note_pitch in voiced:
                note = pretty_midi.Note(
                    velocity=velocity,
                    pitch=max(0, min(127, note_pitch)),
                    start=start, end=end - 0.05,
                )
                piano.notes.append(note)

            # Bass note (root, one octave down)
            bass_pitch = note_to_pc(chord.root) + 36  # octave 2
            # Walking bass pattern
            for beat in range(int(beats_per_chord)):
                b_start = start + beat * beat_duration
                b_end = b_start + beat_duration - 0.05
                pitch = bass_pitch if beat == 0 else bass_pitch + random.choice([0, 7, 12, 5])
                bass_note = pretty_midi.Note(
                    velocity=velocity - 10,
                    pitch=max(0, min(127, pitch)),
                    start=b_start, end=b_end,
                )
                bass.notes.append(bass_note)

            prev_notes = voiced

        pm.instruments.append(piano)
        pm.instruments.append(bass)

        output_path = GENERATED_DIR / f"{output_name}.mid"
        pm.write(str(output_path))
        print(f"[generator] Saved: {output_path}")
        return output_path

    def generate_full_song(self, key: str = "C", mode: str = "major",
                           tempo: int = 120, sections: int = 4,
                           output_name: str = None) -> Path:
        """Generate a full song structure with intro, verse, chorus, outro."""
        if output_name is None:
            output_name = _make_filename(key, mode, tempo, "song")
        all_chords = []

        # Intro (4 chords)
        intro = self.generate_progression(key, mode, 4, style="pop_1")
        all_chords.extend(intro)

        # Verses and Choruses
        verse = self.generate_progression(key, mode, 4)
        chorus = self.generate_progression(key, mode, 4, style="epic")

        for _ in range(sections):
            all_chords.extend(verse)
            all_chords.extend(chorus)

        # Outro (slow down the intro)
        all_chords.extend(intro)

        return self.chords_to_midi(all_chords, tempo=tempo,
                                   output_name=output_name)

    def generate_full_song_v2(self, key: str = "C", mode: str = "major",
                              tempo: int = 120, drum_genre: str = "pop",
                              add_chords: bool = True, add_bass: bool = True,
                              add_melody: bool = True, add_drums: bool = True,
                              add_pad: bool = False, humanize: bool = True,
                              algorithm: str = "form_template",
                              output_name: str = None) -> Path:
        """Generate with individual instrument layer control."""
        if output_name is None:
            output_name = _make_filename(key, mode, tempo, "full")
        from ..melody import MelodyGenerator
        from ..drums import DrumGenerator
        from ..humanize import HumanizeEngine

        # ── Build chord progression using selected algorithm ──
        all_chords = self._build_chords(key, mode, algorithm)

        # Add cadence
        cadence_type = random.choice(list(CADENCES.keys()))
        all_chords = self.theory.add_cadence_to_progression(
            all_chords, key, mode, cadence_type)

        voicings = ["root", "first_inversion", "second_inversion", "drop2", "spread"]
        pm = pretty_midi.PrettyMIDI(initial_tempo=tempo)
        beat_duration = 60.0 / tempo
        beats_per_chord = 4
        prev_notes = None

        # ── CHORDS layer ──
        if add_chords:
            piano_progs = [0, 1, 2, 4, 5, 6, 7, 80, 88]
            piano = pretty_midi.Instrument(
                program=random.choice(piano_progs), name="Chords")
            for i, chord in enumerate(all_chords):
                start = i * beats_per_chord * beat_duration
                end = (i + 1) * beats_per_chord * beat_duration
                voiced = (self.theory.apply_voice_leading(prev_notes, chord)
                          if prev_notes else chord.voiced(random.choice(voicings)))
                for np_ in voiced:
                    piano.notes.append(pretty_midi.Note(
                        velocity=random.randint(65, 85),
                        pitch=max(0, min(127, np_)),
                        start=start, end=end - 0.05))
                prev_notes = voiced
            pm.instruments.append(piano)

        # ── BASS layer ──
        if add_bass:
            bass_progs = [32, 33, 34, 35, 36, 38, 39]
            bass = pretty_midi.Instrument(
                program=random.choice(bass_progs), name="Bass")
            patterns = [
                [0,7,0,7], [0,0,7,12], [0,5,7,12],
                [0,7,12,7], [0,12,7,5], [0,0,0,7],
            ]
            bass_pat = random.choice(patterns)
            for i, chord in enumerate(all_chords):
                bp = note_to_pc(chord.root) + 36
                for beat in range(int(beats_per_chord)):
                    bs = i * beats_per_chord * beat_duration + beat * beat_duration
                    pitch = bp + bass_pat[beat % len(bass_pat)]
                    bass.notes.append(pretty_midi.Note(
                        velocity=random.randint(60, 75),
                        pitch=max(0, min(127, pitch)),
                        start=bs, end=bs + beat_duration - 0.05))
            pm.instruments.append(bass)

        # ── PAD / STRINGS layer ──
        if add_pad:
            pad_progs = [48, 49, 50, 51, 89, 90, 91, 92, 94, 95]
            pad = pretty_midi.Instrument(
                program=random.choice(pad_progs), name="Pad")
            prev_pad = None
            for i, chord in enumerate(all_chords):
                start = i * beats_per_chord * beat_duration
                end = (i + 1) * beats_per_chord * beat_duration
                voiced = (self.theory.apply_voice_leading(prev_pad, chord)
                          if prev_pad else chord.voiced("spread"))
                for np_ in voiced:
                    pad.notes.append(pretty_midi.Note(
                        velocity=random.randint(40, 60),
                        pitch=max(0, min(127, np_ + 12)),
                        start=start, end=end))
                prev_pad = voiced
            pm.instruments.append(pad)

        # ── MELODY layer ──
        if add_melody:
            mel_gen = MelodyGenerator()
            melody_inst = mel_gen.generate_melody(
                all_chords, key, mode, beats_per_chord, tempo)
            pm.instruments.append(melody_inst)

        # ── DRUMS layer ──
        if add_drums:
            drum_gen = DrumGenerator()
            drum_inst = drum_gen.generate(drum_genre, len(all_chords), tempo,
                                          humanize=humanize)
            pm.instruments.append(drum_inst)

        # ── Humanize ──
        if humanize:
            engine = HumanizeEngine(timing_ms=10, velocity_range=12, swing=0.05)
            pm = engine.humanize(pm, skip_drums=True)

        output_path = GENERATED_DIR / f"{output_name}.mid"
        pm.write(str(output_path))
        print(f"[generator] Saved: {output_path}")
        return output_path

    # ── Algorithm-based chord builders ───────────────────────
    def _build_chords(self, key, mode, algorithm):
        """Build chords using the selected algorithm."""
        if algorithm == "form_template":
            return self._algo_form_template(key, mode)
        elif algorithm == "l_system":
            return self._algo_lsystem(key, mode)
        elif algorithm == "genetic":
            return self._algo_genetic(key, mode)
        elif algorithm == "graph_walk":
            return self._algo_graph_walk(key, mode)
        elif algorithm == "hooktheory_style":
            return self._algo_hooktheory(key, mode)
        else:  # markov_chain (default)
            return self._algo_markov(key, mode)

    def _algo_form_template(self, key, mode):
        form_name = random.choice(list(SONG_FORMS.keys()))
        return self.theory.generate_from_form(key, mode, form_name,
                                               random.choice([4, 4, 6, 8]))

    def _algo_markov(self, key, mode):
        """Markov chain walk through learned transitions."""
        prog = self.generate_progression(key, mode, 4)
        all_c = list(prog)
        for _ in range(random.randint(4, 8)):
            last = all_c[-1]
            nexts = self.theory.suggest_next_chord(last, key, mode)
            all_c.append(random.choice(nexts))
        return all_c

    def _algo_lsystem(self, key, mode):
        """L-system fractal generation (from awesome-algorithms)."""
        diatonic = self.theory.get_diatonic_chords(key, mode)
        # Axiom and rules
        axiom = [0, 3, 4, 0]
        rules = {
            0: [0, 4, 5],   # I -> I V vi
            1: [1, 4],      # ii -> ii V
            2: [2, 5],      # iii -> iii vi
            3: [3, 0, 4],   # IV -> IV I V
            4: [4, 0],      # V -> V I
            5: [5, 3, 1],   # vi -> vi IV ii
            6: [6, 0],      # vii -> vii I
        }
        sequence = list(axiom)
        for _ in range(random.randint(1, 2)):
            new_seq = []
            for d in sequence:
                new_seq.extend(rules.get(d, [d]))
            sequence = new_seq
        # Limit length
        sequence = sequence[:random.randint(16, 32)]
        return [diatonic[d % 7] for d in sequence]

    def _algo_genetic(self, key, mode):
        """Genetic/evolutionary chord optimization (from awesome-algorithms)."""
        diatonic = self.theory.get_diatonic_chords(key, mode)
        pop_size, generations = 12, 20
        length = random.randint(8, 16)

        def random_individual():
            return [random.randint(0, 6) for _ in range(length)]

        def fitness(ind):
            score = 0
            for i in range(1, len(ind)):
                diff = abs(ind[i] - ind[i-1])
                if diff in (1, 2, 3, 4): score += 3  # stepwise good
                if diff == 0: score -= 1               # repetition bad
                if diff >= 5: score -= 2               # big jumps bad
            # Prefer ending on I or V
            if ind[-1] in (0, 4): score += 5
            if ind[0] == 0: score += 3  # Start on tonic
            return score

        population = [random_individual() for _ in range(pop_size)]
        for _ in range(generations):
            population.sort(key=fitness, reverse=True)
            survivors = population[:pop_size // 2]
            children = []
            for _ in range(pop_size // 2):
                p1, p2 = random.sample(survivors, 2)
                cut = random.randint(1, length - 1)
                child = p1[:cut] + p2[cut:]
                if random.random() < 0.2:  # mutation
                    child[random.randint(0, length-1)] = random.randint(0, 6)
                children.append(child)
            population = survivors + children
        best = max(population, key=fitness)
        return [diatonic[d % 7] for d in best]

    def _algo_graph_walk(self, key, mode):
        """Weighted graph walk (from awesome-algorithms)."""
        diatonic = self.theory.get_diatonic_chords(key, mode)
        # Weighted adjacency: degree -> [(target, weight)]
        graph = {
            0: [(3,5),(4,5),(5,4),(1,2),(2,1)],
            1: [(4,6),(0,3),(5,2)],
            2: [(5,5),(3,3),(0,1)],
            3: [(4,6),(0,5),(1,3),(5,2)],
            4: [(0,7),(5,4),(3,2)],
            5: [(3,5),(1,4),(4,3),(2,2),(0,1)],
            6: [(0,6),(5,3),(3,2)],
        }
        current = 0
        path = [current]
        for _ in range(random.randint(12, 24)):
            edges = graph.get(current, [(0, 1)])
            targets, weights = zip(*edges)
            current = random.choices(targets, weights=weights, k=1)[0]
            path.append(current)
        return [diatonic[d % 7] for d in path]

    def _algo_hooktheory(self, key, mode):
        """Hooktheory-style generation using their most common progressions."""
        # From hooktheory.com/theorytab — the most common real-song progs
        hooktheory_progs = [
            [0,4,5,3],  [0,3,4,3],  [5,3,0,4],  [0,3,0,4],
            [0,5,3,4],  [0,4,3,4],  [0,3,5,4],  [0,5,1,4],
            [1,4,0,5],  [0,4,1,3],  [5,3,4,0],  [3,0,4,5],
            [0,1,5,3],  [0,2,5,3],  [5,4,0,3],  [0,4,5,5],
            [3,4,0,0],  [5,3,1,4],  [0,5,4,3],  [3,5,0,4],
        ]
        diatonic = self.theory.get_diatonic_chords(key, mode)
        all_c = []
        for _ in range(random.randint(2, 5)):
            prog = random.choice(hooktheory_progs)
            all_c.extend([diatonic[d % 7] for d in prog])
        return all_c
    def export_generated_file(
        self,
        midi_path: Path,
        export_formats: Optional[list[str]] = None,
        output_dir: Optional[Path] = None,
        **metadata
    ) -> dict:
        """
        Export a generated MIDI file in multiple formats.
        
        Args:
            midi_path: Path to generated MIDI file
            export_formats: Formats to export (midi, musicxml, metadata)
            output_dir: Output directory (default: data/exports)
            **metadata: Additional metadata to store
        
        Returns:
            Dictionary with export results and paths
        """
        export_formats = export_formats or ["midi"]
        output_dir = output_dir or DATA_DIR / "exports"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        try:
            from ..midi_exporter import MidiExporter, ExportConfig
            
            config = ExportConfig(**metadata) if metadata else ExportConfig()
            exporter = MidiExporter(config)
            
            results = exporter.batch_export(
                [midi_path],
                output_dir,
                formats=export_formats,
            )
            
            print(f"[generator] Exported to: {output_dir}")
            return results
        except Exception as e:
            print(f"[generator] Export failed: {e}")
            return {}