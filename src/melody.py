"""
Melody generator — creates melodies over chord progressions
using music theory rules + Markov chains on intervals.
"""
import random
from collections import defaultdict
from typing import Optional

import pretty_midi

from .theory import (
    MusicTheoryEngine, Chord, SCALES, NOTE_NAMES,
    note_to_pc, pc_to_note, CHORD_TYPES,
)

# Melodic interval weights (semitones -> probability weight)
# Favors stepwise motion and small leaps
INTERVAL_WEIGHTS = {
    0: 5,   # repeat
    1: 12,  # half step
    2: 15,  # whole step
    3: 8,   # minor 3rd
    4: 7,   # major 3rd
    5: 6,   # perfect 4th
    7: 8,   # perfect 5th
    -1: 10, -2: 14, -3: 7, -4: 6, -5: 5, -7: 6,
}

# Rhythmic patterns (in beats) for 4/4 time
RHYTHM_PATTERNS = [
    [1, 1, 1, 1],                    # quarter notes
    [0.5, 0.5, 1, 0.5, 0.5, 1],     # eighth-quarter mix
    [1, 0.5, 0.5, 1, 1],            # syncopated
    [2, 1, 1],                       # half + quarters
    [0.5, 0.5, 0.5, 0.5, 1, 1],     # running eighths
    [1, 1, 0.5, 0.5, 0.5, 0.5],     # quarters into eighths
    [1.5, 0.5, 1, 1],               # dotted quarter
    [0.5, 1, 0.5, 0.5, 0.5, 1],     # varied
]


class MelodyGenerator:
    """Generate melodies that fit over chord progressions."""

    def __init__(self):
        self.theory = MusicTheoryEngine()
        self.interval_chain = defaultdict(lambda: defaultdict(int))
        self.total_intervals_learned = 0

    def learn_from_midi(self, filepath: str):
        """Learn melodic interval patterns from a MIDI file."""
        try:
            pm = pretty_midi.PrettyMIDI(str(filepath))
        except Exception:
            return

        for inst in pm.instruments:
            if inst.is_drum or len(inst.notes) < 4:
                continue
            notes = sorted(inst.notes, key=lambda n: n.start)
            # Focus on higher-pitched instruments (likely melody)
            avg_pitch = sum(n.pitch for n in notes) / len(notes)
            if avg_pitch < 55:  # below G3, probably bass
                continue

            prev_interval = 0
            for i in range(1, len(notes)):
                interval = notes[i].pitch - notes[i-1].pitch
                interval = max(-12, min(12, interval))
                self.interval_chain[prev_interval][interval] += 1
                prev_interval = interval
                self.total_intervals_learned += 1

    def _pick_interval(self, prev_interval: int, chord_tones: list[int],
                       current_pitch: int) -> int:
        """Pick next melodic interval, preferring chord tones."""
        if self.total_intervals_learned > 100:
            # Use learned Markov chain
            chain = self.interval_chain.get(prev_interval, {})
            if chain:
                intervals = list(chain.keys())
                weights = list(chain.values())
                # Boost weight for intervals that land on chord tones
                for i, iv in enumerate(intervals):
                    target = (current_pitch + iv) % 12
                    if target in [ct % 12 for ct in chord_tones]:
                        weights[i] *= 3
                return random.choices(intervals, weights=weights)[0]

        # Fallback: weighted random with chord-tone preference
        candidates = list(INTERVAL_WEIGHTS.keys())
        weights = list(INTERVAL_WEIGHTS.values())
        for i, iv in enumerate(candidates):
            target = (current_pitch + iv) % 12
            if target in [ct % 12 for ct in chord_tones]:
                weights[i] *= 3
        return random.choices(candidates, weights=weights)[0]

    def generate_melody(self, chords: list[Chord], key: str, mode: str,
                        beats_per_chord: int = 4, tempo: int = 120,
                        octave: int = 5) -> pretty_midi.Instrument:
        """Generate a melody instrument track over a chord progression."""
        # Vary the melody instrument
        mel_programs = [73, 74, 75, 68, 69, 71, 72, 80, 81, 56, 57, 40, 65]
        inst = pretty_midi.Instrument(
            program=random.choice(mel_programs), name="Melody")
        scale = self.theory.get_scale(key, mode)
        scale_pcs = [note_to_pc(n) for n in scale]

        beat_dur = 60.0 / tempo
        current_pitch = note_to_pc(key) + octave * 12
        prev_interval = 0
        t = 0.0

        for chord_idx, chord in enumerate(chords):
            chord_tones = chord.midi_notes
            # Use chord-scale theory to pick the right scale per chord
            from .theory import CHORD_SCALE_MAP, SCALES
            chord_scales = CHORD_SCALE_MAP.get(chord.quality, [mode])
            chosen_scale = random.choice(chord_scales)
            chord_scale_pcs = [
                (note_to_pc(chord.root) + iv) % 12
                for iv in SCALES.get(chosen_scale, SCALES.get(mode, [0,2,4,5,7,9,11]))
            ]
            pattern = random.choice(RHYTHM_PATTERNS)

            beat_pos = 0.0
            for note_beats in pattern:
                if beat_pos >= beats_per_chord:
                    break
                dur = note_beats * beat_dur
                remaining = (beats_per_chord - beat_pos) * beat_dur
                dur = min(dur, remaining)

                # Occasional rest (15% chance)
                if random.random() < 0.15:
                    t += dur
                    beat_pos += note_beats
                    continue

                # Pick next note
                interval = self._pick_interval(prev_interval, chord_tones,
                                                current_pitch)
                current_pitch += interval
                prev_interval = interval

                # Keep in range (C4-C6)
                while current_pitch < 60:
                    current_pitch += 12
                while current_pitch > 84:
                    current_pitch -= 12

                # Snap to chord scale (not just key scale)
                pc = current_pitch % 12
                if pc not in chord_scale_pcs:
                    for delta in [1, -1, 2, -2]:
                        if (pc + delta) % 12 in chord_scale_pcs:
                            current_pitch += delta
                            break

                velocity = random.randint(70, 100)
                inst.notes.append(pretty_midi.Note(
                    velocity=velocity,
                    pitch=max(0, min(127, current_pitch)),
                    start=t,
                    end=t + dur * 0.9,
                ))

                t += dur
                beat_pos += note_beats

            # Ensure we advance to next chord's start time
            expected_t = (chord_idx + 1) * beats_per_chord * beat_dur
            if t < expected_t:
                t = expected_t

        return inst
