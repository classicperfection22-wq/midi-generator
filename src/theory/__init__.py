"""Music theory engine — scales, chords, progressions, voice leading."""
from dataclasses import dataclass
from typing import Optional
import random

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F",
              "F#", "G", "G#", "A", "A#", "B"]

ENHARMONIC = {
    "Db": "C#", "Eb": "D#", "Fb": "E", "Gb": "F#",
    "Ab": "G#", "Bb": "A#", "Cb": "B",
    "E#": "F", "B#": "C",
}


def note_to_pc(name: str) -> int:
    name = ENHARMONIC.get(name, name)
    return NOTE_NAMES.index(name)


def pc_to_note(pc: int) -> str:
    return NOTE_NAMES[pc % 12]


SCALES = {
    "major":            [0, 2, 4, 5, 7, 9, 11],
    "natural_minor":    [0, 2, 3, 5, 7, 8, 10],
    "harmonic_minor":   [0, 2, 3, 5, 7, 8, 11],
    "melodic_minor":    [0, 2, 3, 5, 7, 9, 11],
    "dorian":           [0, 2, 3, 5, 7, 9, 10],
    "phrygian":         [0, 1, 3, 5, 7, 8, 10],
    "lydian":           [0, 2, 4, 6, 7, 9, 11],
    "mixolydian":       [0, 2, 4, 5, 7, 9, 10],
    "locrian":          [0, 1, 3, 5, 6, 8, 10],
    "pentatonic_major": [0, 2, 4, 7, 9],
    "pentatonic_minor": [0, 3, 5, 7, 10],
    "blues":            [0, 3, 5, 6, 7, 10],
    "whole_tone":       [0, 2, 4, 6, 8, 10],
    "chromatic":        list(range(12)),
    "phrygian_dominant":[0, 1, 4, 5, 7, 8, 10],
    "hungarian_minor":  [0, 2, 3, 6, 7, 8, 11],
    "double_harmonic":  [0, 1, 4, 5, 7, 8, 11],
    "lydian_dominant":  [0, 2, 4, 6, 7, 9, 10],
    "altered":          [0, 1, 3, 4, 6, 8, 10],
    "bebop_major":      [0, 2, 4, 5, 7, 8, 9, 11],
    "bebop_dominant":   [0, 2, 4, 5, 7, 9, 10, 11],
}

# ── Expanded chord types ──────────────────────────────
CHORD_TYPES = {
    # Triads
    "":      [0, 4, 7],         # major
    "m":     [0, 3, 7],         # minor
    "dim":   [0, 3, 6],         # diminished
    "aug":   [0, 4, 8],         # augmented
    "sus2":  [0, 2, 7],
    "sus4":  [0, 5, 7],
    # Seventh chords
    "7":     [0, 4, 7, 10],     # dominant 7
    "maj7":  [0, 4, 7, 11],     # major 7
    "m7":    [0, 3, 7, 10],     # minor 7
    "dim7":  [0, 3, 6, 9],      # diminished 7
    "m7b5":  [0, 3, 6, 10],     # half-diminished
    "mmaj7": [0, 3, 7, 11],     # minor-major 7
    "7sus4": [0, 5, 7, 10],     # dominant 7 sus4
    "aug7":  [0, 4, 8, 10],     # augmented 7
    # Extended chords
    "9":     [0, 4, 7, 10, 14],
    "maj9":  [0, 4, 7, 11, 14],
    "m9":    [0, 3, 7, 10, 14],
    "add9":  [0, 4, 7, 14],
    "madd9": [0, 3, 7, 14],
    "11":    [0, 4, 7, 10, 14, 17],
    "m11":   [0, 3, 7, 10, 14, 17],
    "13":    [0, 4, 7, 10, 14, 21],
    "m13":   [0, 3, 7, 10, 14, 21],
    "maj13": [0, 4, 7, 11, 14, 21],
    # Sixth chords
    "6":     [0, 4, 7, 9],
    "m6":    [0, 3, 7, 9],
    "69":    [0, 4, 7, 9, 14],
    # Altered dominants
    "7b9":   [0, 4, 7, 10, 13],
    "7#9":   [0, 4, 7, 10, 15],
    "7b5":   [0, 4, 6, 10],
    "7#5":   [0, 4, 8, 10],
    "7#11":  [0, 4, 7, 10, 18],
    "7b13":  [0, 4, 7, 10, 20],
    # Power chord
    "5":     [0, 7],
}

# Diatonic chord qualities
MAJOR_DIATONIC = [
    ("I", ""),       ("ii", "m"),     ("iii", "m"),
    ("IV", ""),      ("V", ""),       ("vi", "m"),
    ("vii°", "dim"),
]
MINOR_DIATONIC = [
    ("i", "m"),      ("ii°", "dim"),  ("III", ""),
    ("iv", "m"),     ("v", "m"),      ("VI", ""),
    ("VII", ""),
]
# 7th chord diatonic
MAJOR_DIATONIC_7 = [
    ("Imaj7", "maj7"), ("ii7", "m7"),   ("iii7", "m7"),
    ("IVmaj7", "maj7"),("V7", "7"),     ("vi7", "m7"),
    ("viiø7", "m7b5"),
]
MINOR_DIATONIC_7 = [
    ("im7", "m7"),     ("iiø7", "m7b5"),("IIImaj7", "maj7"),
    ("iv7", "m7"),     ("v7", "m7"),    ("VImaj7", "maj7"),
    ("VII7", "7"),
]

# ── Massively expanded progressions ───────────────────
# Format: list of scale degrees (0-indexed: 0=I, 1=ii, etc.)
COMMON_PROGRESSIONS = {
    # Pop / Rock
    "pop_1":           [0, 4, 5, 3],      # I V vi IV
    "pop_2":           [0, 3, 4, 3],      # I IV V IV
    "pop_3":           [5, 3, 0, 4],      # vi IV I V
    "pop_4":           [0, 3, 5, 4],      # I IV vi V
    "pop_5":           [0, 5, 4, 3],      # I vi V IV
    "pop_6":           [0, 0, 3, 4],      # I I IV V
    "pop_rock":        [0, 4, 3, 3],      # I V IV IV
    "pop_ballad":      [0, 5, 3, 4],      # I vi IV V
    "power_pop":       [0, 3, 0, 4],      # I IV I V
    # Blues
    "blues_12":        [0, 0, 0, 0, 3, 3, 0, 0, 4, 3, 0, 4],
    "blues_quick":     [0, 3, 0, 0, 3, 3, 0, 0, 4, 3, 0, 4],
    "blues_minor":     [0, 0, 0, 0, 3, 3, 0, 0, 5, 4, 0, 0],
    "blues_jazz":      [0, 3, 0, 0, 3, 3, 0, 5, 1, 4, 0, 1],
    # Jazz
    "jazz_251":        [1, 4, 0],
    "jazz_turnaround": [0, 5, 1, 4],      # I vi ii V
    "jazz_backdoor":   [3, 6, 0],         # IV bVII I
    "jazz_rhythm":     [0, 5, 1, 4, 0, 5, 1, 4],
    "jazz_minor_251":  [1, 4, 0, 0],
    "jazz_coltrane":   [0, 4, 1, 5, 2, 6],# Giant Steps pattern
    "jazz_modal":      [0, 6, 3, 0],
    "jazz_bossa":      [0, 1, 1, 4, 0, 1, 4, 0],
    # Classical / Baroque
    "canon":           [0, 4, 5, 2, 3, 0, 3, 4],
    "pachelbel":       [0, 4, 5, 2, 3, 0, 3, 4],
    "classical_I":     [0, 3, 0, 4, 0],
    "classical_ii":    [0, 1, 4, 0],
    "circle_of_5ths":  [0, 3, 6, 2, 5, 1, 4, 0],
    "descending":      [0, 6, 5, 4, 3, 2, 1, 0],
    # Emotional / Cinematic
    "50s":             [0, 5, 3, 4],      # I vi IV V
    "sad":             [5, 3, 0, 4],      # vi IV I V
    "epic":            [0, 3, 5, 4],      # I IV vi V
    "triumphant":      [0, 4, 5, 0, 3, 4],
    "melancholy":      [5, 4, 3, 2],
    "hopeful":         [3, 0, 4, 5],
    "cinematic":       [0, 5, 3, 4, 0, 5, 4, 3],
    "dark":            [5, 6, 3, 4],
    "dreamy":          [0, 2, 5, 3],
    "bittersweet":     [0, 5, 1, 3],
    # Modal / World
    "andalusian":      [5, 4, 3, 2],      # Phrygian cadence
    "flamenco":        [5, 4, 3, 2, 5, 4, 2, 2],
    "modal_mix":       [0, 6, 3, 4],
    "dorian_vamp":     [0, 1, 0, 1],
    "mixolydian_vamp": [0, 6, 0, 6],
    "lydian_float":    [0, 1, 0, 1],
    "phrygian_dark":   [0, 1, 0, 5],
    # Contemporary / Neo-Soul
    "neosoul_1":       [1, 4, 0, 5],
    "neosoul_2":       [0, 2, 3, 5],
    "lofi_1":          [1, 4, 2, 5],
    "lofi_2":          [0, 3, 1, 4],
    "rnb_1":           [0, 5, 1, 4],
    "rnb_2":           [3, 1, 4, 0],
    "gospel":          [0, 0, 3, 3, 4, 4, 0, 0],
    # Experimental
    "chromatic_desc":  [0, 6, 5, 4],
    "quartal":         [0, 3, 6, 2],
    "pedal_tone":      [0, 3, 0, 4, 0, 5, 0, 6],
    "shuttle":         [0, 6, 0, 6, 0, 6, 0, 6],
    "ostinato":        [0, 0, 3, 3],
}


@dataclass
class Chord:
    root: str
    quality: str
    octave: int = 4

    @property
    def symbol(self) -> str:
        return f"{self.root}{self.quality}"

    @property
    def midi_notes(self) -> list[int]:
        root_pc = note_to_pc(self.root)
        intervals = CHORD_TYPES.get(self.quality, [0, 4, 7])
        base = root_pc + (self.octave * 12) + 12
        return [base + i for i in intervals]

    def voiced(self, voicing: str = "root") -> list[int]:
        notes = self.midi_notes
        if voicing == "first_inversion" and len(notes) >= 3:
            notes = notes[1:] + [notes[0] + 12]
        elif voicing == "second_inversion" and len(notes) >= 3:
            notes = notes[2:] + [notes[0] + 12, notes[1] + 12]
        elif voicing == "spread" and len(notes) >= 4:
            notes = [notes[0], notes[1] + 12, notes[2], notes[3] + 12]
        elif voicing == "drop2" and len(notes) >= 4:
            notes = [notes[0], notes[2], notes[3], notes[1] + 12]
        elif voicing == "drop3" and len(notes) >= 4:
            notes = [notes[1], notes[2], notes[3], notes[0] + 12]
        return notes


class MusicTheoryEngine:
    """Core music theory operations."""

    def get_scale(self, root: str, scale_type: str = "major") -> list[str]:
        root_pc = note_to_pc(root)
        intervals = SCALES.get(scale_type, SCALES["major"])
        return [pc_to_note((root_pc + i) % 12) for i in intervals]

    def get_diatonic_chords(self, root: str,
                            mode: str = "major") -> list[Chord]:
        scale = self.get_scale(root, mode)
        template = MAJOR_DIATONIC if mode == "major" else MINOR_DIATONIC
        chords = []
        for i, (numeral, quality) in enumerate(template):
            chords.append(Chord(root=scale[i], quality=quality))
        return chords

    def get_diatonic_7th_chords(self, root: str,
                                mode: str = "major") -> list[Chord]:
        """Diatonic 7th chords — richer harmony."""
        scale = self.get_scale(root, mode)
        template = MAJOR_DIATONIC_7 if mode == "major" else MINOR_DIATONIC_7
        return [Chord(root=scale[i], quality=q) for i, (_, q) in enumerate(template)]

    def get_secondary_dominant(self, target_degree: int, root: str,
                                mode: str = "major") -> Chord:
        """V7/x — the dominant 7 that resolves to a diatonic chord."""
        diatonic = self.get_diatonic_chords(root, mode)
        target = diatonic[target_degree % len(diatonic)]
        dom_root_pc = (note_to_pc(target.root) + 7) % 12  # 5th above
        return Chord(root=pc_to_note(dom_root_pc), quality="7")

    def get_modal_interchange(self, root: str,
                               mode: str = "major") -> list[Chord]:
        """Borrow chords from the parallel minor/major."""
        if mode == "major":
            borrowed = self.get_diatonic_chords(root, "natural_minor")
        else:
            borrowed = self.get_diatonic_chords(root, "major")
        return borrowed

    def get_progression(self, root: str, mode: str = "major",
                        progression_name: str = "pop_1") -> list[Chord]:
        diatonic = self.get_diatonic_chords(root, mode)
        degrees = COMMON_PROGRESSIONS.get(progression_name, [0, 4, 5, 3])
        return [diatonic[d % len(diatonic)] for d in degrees]

    def get_random_progression(self, root: str, mode: str = "major",
                               length: int = 4) -> list[Chord]:
        """Generate a varied random progression — never the same twice."""
        strategy = random.choice([
            "named", "named", "named",     # weighted toward named
            "diatonic_walk", "secondary_dom",
            "modal_interchange", "seventh_chords",
            "mixed_bag",
        ])
        if strategy == "named":
            name = random.choice(list(COMMON_PROGRESSIONS.keys()))
            prog = self.get_progression(root, mode, name)
        elif strategy == "diatonic_walk":
            diatonic = self.get_diatonic_chords(root, mode)
            start = random.randint(0, 6)
            prog = []
            idx = start
            for _ in range(length):
                prog.append(diatonic[idx % 7])
                idx += random.choice([-1, 1, 2, 3, 4])
        elif strategy == "secondary_dom":
            diatonic = self.get_diatonic_chords(root, mode)
            prog = []
            for _ in range(length):
                if random.random() < 0.3 and len(prog) > 0:
                    # Insert secondary dominant
                    target = random.randint(0, 6)
                    prog.append(self.get_secondary_dominant(target, root, mode))
                else:
                    prog.append(random.choice(diatonic))
        elif strategy == "modal_interchange":
            diatonic = self.get_diatonic_chords(root, mode)
            borrowed = self.get_modal_interchange(root, mode)
            prog = []
            for _ in range(length):
                if random.random() < 0.35:
                    prog.append(random.choice(borrowed))
                else:
                    prog.append(random.choice(diatonic))
        elif strategy == "seventh_chords":
            dia7 = self.get_diatonic_7th_chords(root, mode)
            name = random.choice(list(COMMON_PROGRESSIONS.keys()))
            degrees = COMMON_PROGRESSIONS[name]
            prog = [dia7[d % len(dia7)] for d in degrees]
        else:  # mixed_bag
            diatonic = self.get_diatonic_chords(root, mode)
            dia7 = self.get_diatonic_7th_chords(root, mode)
            borrowed = self.get_modal_interchange(root, mode)
            prog = []
            for _ in range(length):
                pool = random.choice([diatonic, dia7, borrowed])
                prog.append(random.choice(pool))
        # Trim or extend
        if len(prog) < length:
            prog = prog * ((length // len(prog)) + 1)
        return prog[:length]

    def suggest_next_chord(self, current: Chord, key_root: str,
                           mode: str = "major") -> list[Chord]:
        diatonic = self.get_diatonic_chords(key_root, mode)
        current_idx = None
        for i, ch in enumerate(diatonic):
            if ch.root == current.root and ch.quality == current.quality:
                current_idx = i; break
        if current_idx is None:
            return diatonic[:4]
        tendency = {
            0: [3, 4, 5, 1],  1: [4, 0, 5],  2: [5, 3, 0],
            3: [4, 0, 1, 5],  4: [0, 5, 3],  5: [3, 1, 4, 2],
            6: [0, 5, 3],
        }
        targets = tendency.get(current_idx, [0, 3, 4])
        return [diatonic[t % len(diatonic)] for t in targets]

    def apply_voice_leading(self, prev_notes: list[int],
                            next_chord: Chord) -> list[int]:
        target_pcs = set(n % 12 for n in next_chord.midi_notes)
        result = []
        for prev_note in prev_notes:
            best = min(
                range(prev_note - 6, prev_note + 7),
                key=lambda n: (0 if n % 12 in target_pcs else 100, abs(n - prev_note))
            )
            result.append(best)
        return sorted(result)

    def transpose(self, chord: Chord, semitones: int) -> Chord:
        new_pc = (note_to_pc(chord.root) + semitones) % 12
        return Chord(root=pc_to_note(new_pc), quality=chord.quality,
                     octave=chord.octave)

    def get_relative_key(self, root: str, mode: str = "major") -> tuple[str, str]:
        if mode == "major":
            return (pc_to_note((note_to_pc(root) + 9) % 12), "natural_minor")
        return (pc_to_note((note_to_pc(root) + 3) % 12), "major")

    def get_parallel_key(self, root: str, mode: str = "major") -> tuple[str, str]:
        if mode == "major":
            return (root, "natural_minor")
        return (root, "major")

    def analyze_chord_function(self, chord: Chord, key_root: str,
                               mode: str = "major") -> str:
        scale = self.get_scale(key_root, mode)
        template = MAJOR_DIATONIC if mode == "major" else MINOR_DIATONIC
        for i, note in enumerate(scale):
            if note == chord.root:
                return template[i][0]
        return "?"


# ═══════════════════════════════════════════════════════════════
#  CADENCE TYPES — from Harmony & Voice Leading (Aldwell/Schachter),
#  Structural Hearing (Salzer), The Complete Musician (Laitz)
# ═══════════════════════════════════════════════════════════════

CADENCES = {
    # Cadence name: (pre-cadence degrees, cadence degrees)
    # degrees are 0-indexed into diatonic chords
    "authentic_perfect":     ([3, 1], [4, 0]),    # IV ii -> V I
    "authentic_imperfect":   ([3], [4, 0]),        # IV -> V I (inv)
    "half":                  ([0, 3], [4]),         # I IV -> V
    "plagal":                ([0], [3, 0]),         # I -> IV I (amen)
    "deceptive":             ([3, 1], [4, 5]),     # IV ii -> V vi
    "phrygian_half":         ([3, 5], [4]),         # iv vi -> V (minor)
    "picardy":               ([3, 4], [0]),         # iv V -> I (major in minor)
    "evaded":                ([1, 4], [5, 3]),     # ii V -> vi IV
    "medial":                ([0, 5], [1, 4]),     # I vi -> ii V
}


# ═══════════════════════════════════════════════════════════════
#  CHORD-SCALE RELATIONSHIPS — from The Chord Scale Theory &
#  Jazz Harmony (Nettles/Graf), Modal Jazz Composition (Miller)
# ═══════════════════════════════════════════════════════════════

CHORD_SCALE_MAP = {
    # chord quality -> recommended scales for improvisation/melody
    "":      ["major", "mixolydian", "lydian"],
    "m":     ["dorian", "natural_minor", "phrygian"],
    "7":     ["mixolydian", "lydian_dominant", "blues", "bebop_dominant"],
    "maj7":  ["major", "lydian", "bebop_major"],
    "m7":    ["dorian", "natural_minor", "phrygian"],
    "dim":   ["locrian", "whole_tone"],
    "dim7":  ["whole_tone", "chromatic"],
    "m7b5":  ["locrian", "natural_minor"],
    "aug":   ["whole_tone", "lydian"],
    "sus4":  ["mixolydian", "dorian"],
    "sus2":  ["major", "mixolydian"],
    "9":     ["mixolydian", "bebop_dominant"],
    "m9":    ["dorian", "natural_minor"],
    "13":    ["mixolydian", "lydian_dominant"],
    "7b9":   ["phrygian_dominant", "altered", "harmonic_minor"],
    "7#9":   ["blues", "altered"],
    "mmaj7": ["melodic_minor", "harmonic_minor"],
    "7#11":  ["lydian_dominant"],
}


# ═══════════════════════════════════════════════════════════════
#  MUSICAL FORM TEMPLATES — from Musical Form (Leichtentritt),
#  Gradus (Kraft), The Elements of Music (Turek)
# ═══════════════════════════════════════════════════════════════

SONG_FORMS = {
    # form name: list of section labels
    "binary_AB":          ["A", "B"],
    "ternary_ABA":        ["A", "B", "A"],
    "rondo_ABACA":        ["A", "B", "A", "C", "A"],
    "rondo_ABACABA":      ["A", "B", "A", "C", "A", "B", "A"],
    "verse_chorus":       ["intro", "V", "C", "V", "C", "outro"],
    "verse_chorus_bridge":["intro", "V", "C", "V", "C", "Br", "C", "outro"],
    "AABA":               ["A", "A", "B", "A"],       # Tin Pan Alley
    "AABA_extended":      ["intro", "A", "A", "B", "A", "B", "A", "outro"],
    "blues_form":         ["blues", "blues", "blues"],
    "through_composed":   ["A", "B", "C", "D"],
    "strophic":           ["A", "A", "A", "A"],
    "sonata":             ["expo", "dev", "recap"],
    "theme_variations":   ["theme", "var1", "var2", "var3", "theme"],
    "pop_modern":         ["intro", "V", "preC", "C", "V", "preC", "C",
                           "Br", "C", "C", "outro"],
    "edm_buildup":        ["intro", "build", "drop", "break",
                           "build", "drop", "outro"],
    "ballad":             ["intro", "V", "V", "C", "V", "C", "Br", "C", "outro"],
}


# ═══════════════════════════════════════════════════════════════
#  COUNTERPOINT RULES — from Gradus (Kraft), Species Counterpoint,
#  and Fux's "Gradus ad Parnassum" tradition
# ═══════════════════════════════════════════════════════════════

# Intervals classified for two-voice counterpoint
PERFECT_CONSONANCES = [0, 7, 12]       # unison, P5, P8
IMPERFECT_CONSONANCES = [3, 4, 8, 9]   # m3, M3, m6, M6
DISSONANCES = [1, 2, 5, 6, 10, 11]     # m2, M2, P4, tritone, m7, M7

# Motion types
MOTION_TYPES = ["parallel", "similar", "contrary", "oblique"]

# Voice leading rules (species counterpoint principles)
COUNTERPOINT_RULES = {
    "avoid_parallel_5ths":    "No parallel perfect fifths between voices",
    "avoid_parallel_8ths":    "No parallel octaves/unisons between voices",
    "resolve_dissonance":     "Dissonances must resolve stepwise down",
    "prefer_contrary_motion": "Contrary motion preferred over parallel",
    "stepwise_melody":        "Melodies should move mostly by step (2nds/3rds)",
    "leap_resolution":        "Leaps >P4 should be followed by stepwise motion in opposite direction",
    "avoid_tritone_outline":  "Avoid outlining a tritone in melody across 3+ notes",
    "strong_beat_consonance": "Strong beats should have consonant intervals",
    "cadence_to_perfect":     "Cadences should resolve to perfect consonances",
    "independence":           "Voices should maintain melodic independence",
}


# ── Extended theory methods on MusicTheoryEngine ──────

def _extend_engine():
    """Add cadence, counterpoint, chord-scale, and form methods."""

    def get_cadence(self, root: str, mode: str, cadence_type: str) -> list[Chord]:
        """Generate a specific cadence in a key."""
        diatonic = self.get_diatonic_chords(root, mode)
        cad = CADENCES.get(cadence_type)
        if not cad:
            return [diatonic[4], diatonic[0]]  # default V-I
        pre, res = cad
        chords = [diatonic[d % 7] for d in pre] + [diatonic[d % 7] for d in res]
        return chords
    MusicTheoryEngine.get_cadence = get_cadence

    def get_all_cadences(self, root: str, mode: str) -> dict[str, list[Chord]]:
        """Get all cadence types in a key."""
        return {name: self.get_cadence(root, mode, name)
                for name in CADENCES}
    MusicTheoryEngine.get_all_cadences = get_all_cadences

    def get_chord_scales(self, chord: Chord) -> list[str]:
        """Get recommended scales for a chord (for melody/improv)."""
        return CHORD_SCALE_MAP.get(chord.quality, ["major"])
    MusicTheoryEngine.get_chord_scales = get_chord_scales

    def get_form_template(self, form_name: str) -> list[str]:
        """Get a song form template."""
        return SONG_FORMS.get(form_name, ["A", "B", "A"])
    MusicTheoryEngine.get_form_template = get_form_template

    def generate_from_form(self, root: str, mode: str,
                           form_name: str = None,
                           chords_per_section: int = 4) -> list[Chord]:
        """Generate a full progression using a musical form template."""
        if form_name is None:
            form_name = random.choice(list(SONG_FORMS.keys()))
        template = SONG_FORMS.get(form_name, ["A", "B", "A"])
        sections = {}
        all_chords = []
        for label in template:
            if label not in sections:
                sections[label] = self.get_random_progression(
                    root, mode, chords_per_section)
            all_chords.extend(sections[label])
        return all_chords
    MusicTheoryEngine.generate_from_form = generate_from_form

    def check_counterpoint(self, melody_notes: list[int],
                           bass_notes: list[int]) -> list[str]:
        """Check a two-voice passage against counterpoint rules."""
        issues = []
        for i in range(1, min(len(melody_notes), len(bass_notes))):
            interval = abs(melody_notes[i] - bass_notes[i]) % 12
            prev_interval = abs(melody_notes[i-1] - bass_notes[i-1]) % 12
            mel_motion = melody_notes[i] - melody_notes[i-1]
            bass_motion = bass_notes[i] - bass_notes[i-1]

            # Parallel 5ths/8ths
            if prev_interval in (7, 0, 12) and interval == prev_interval:
                if (mel_motion > 0 and bass_motion > 0) or \
                   (mel_motion < 0 and bass_motion < 0):
                    issues.append(f"Beat {i}: parallel {'5ths' if interval==7 else 'octaves'}")

            # Dissonance on strong beat
            if i % 2 == 0 and interval in DISSONANCES:
                issues.append(f"Beat {i}: dissonance ({interval} semitones) on strong beat")

            # Large leap without resolution
            if abs(mel_motion) > 7:
                if i+1 < len(melody_notes):
                    next_motion = melody_notes[i+1] - melody_notes[i]
                    if (mel_motion > 0 and next_motion > 0) or \
                       (mel_motion < 0 and next_motion < 0):
                        issues.append(f"Beat {i}: large leap ({mel_motion}) not resolved")
        return issues
    MusicTheoryEngine.check_counterpoint = check_counterpoint

    def add_cadence_to_progression(self, chords: list[Chord],
                                    root: str, mode: str,
                                    cadence_type: str = None) -> list[Chord]:
        """Append a proper cadence to the end of a progression."""
        if cadence_type is None:
            cadence_type = random.choice(list(CADENCES.keys()))
        cadence_chords = self.get_cadence(root, mode, cadence_type)
        return chords + cadence_chords
    MusicTheoryEngine.add_cadence_to_progression = add_cadence_to_progression

_extend_engine()
