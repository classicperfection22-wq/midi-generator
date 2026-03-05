"""
Humanization engine — makes MIDI sound less robotic.
Adds micro-timing, velocity curves, and subtle variations.
"""
import random
import math
import pretty_midi


class HumanizeEngine:
    """Apply humanization to MIDI instruments."""

    def __init__(self, timing_ms: float = 12.0, velocity_range: int = 15,
                 swing: float = 0.0):
        """
        timing_ms:      Max random timing offset in milliseconds.
        velocity_range: Max random velocity deviation.
        swing:          Swing amount (0.0 = straight, 0.5 = full triplet swing).
        """
        self.timing_ms = timing_ms
        self.velocity_range = velocity_range
        self.swing = swing

    def humanize(self, pm: pretty_midi.PrettyMIDI,
                 skip_drums: bool = False) -> pretty_midi.PrettyMIDI:
        """Apply humanization to all instruments in a PrettyMIDI object."""
        try:
            tempo = pm.estimate_tempo() or 120
        except ValueError:
            tempo = 120
        beat_dur = 60.0 / tempo
        eighth = beat_dur / 2

        for inst in pm.instruments:
            if skip_drums and inst.is_drum:
                continue

            for note in inst.notes:
                # Micro-timing offset
                offset = random.gauss(0, self.timing_ms / 3000)
                note.start = max(0, note.start + offset)
                note.end = max(note.start + 0.01, note.end + offset)

                # Velocity variation with natural curve
                # Downbeats louder, upbeats softer
                beat_pos = (note.start / beat_dur) % 1.0
                accent = 1.0 + 0.08 * math.cos(beat_pos * 2 * math.pi)
                vel_offset = random.randint(-self.velocity_range,
                                             self.velocity_range)
                new_vel = int(note.velocity * accent + vel_offset)
                note.velocity = max(25, min(127, new_vel))

                # Swing: delay every other eighth note
                if self.swing > 0:
                    pos_in_beat = note.start % beat_dur
                    if abs(pos_in_beat - eighth) < eighth * 0.3:
                        swing_delay = eighth * self.swing * 0.33
                        note.start += swing_delay
                        note.end += swing_delay

        return pm

    def humanize_file(self, input_path: str, output_path: str = None,
                      **kwargs) -> str:
        """Humanize a MIDI file and save the result."""
        pm = pretty_midi.PrettyMIDI(str(input_path))
        pm = self.humanize(pm, **kwargs)
        if output_path is None:
            from pathlib import Path
            p = Path(input_path)
            output_path = str(p.parent / f"{p.stem}_humanized.mid")
        pm.write(str(output_path))
        return output_path
