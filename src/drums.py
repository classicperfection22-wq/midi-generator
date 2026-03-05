"""
Drum pattern generator — genre-aware drum tracks.
Uses General MIDI drum map (channel 9).
"""
import random
import pretty_midi

# GM Drum Map (key pitches)
KICK    = 36
SNARE   = 38
HIHAT_C = 42  # closed
HIHAT_O = 46  # open
CRASH   = 49
RIDE    = 51
TOM_H   = 50
TOM_M   = 47
TOM_L   = 45
CLAP    = 39
RIMSHOT = 37
COWBELL = 56
SHAKER  = 70

# Pattern format: dict of {drum_note: [hit_on_16th_note_positions]}
# 16 positions = one bar of 4/4 in 16th notes
PATTERNS = {
    "rock": {
        KICK:    [0, 8],
        SNARE:   [4, 12],
        HIHAT_C: [0, 2, 4, 6, 8, 10, 12, 14],
    },
    "pop": {
        KICK:    [0, 6, 8],
        SNARE:   [4, 12],
        HIHAT_C: [0, 2, 4, 6, 8, 10, 12, 14],
        CRASH:   [0],
    },
    "jazz": {
        KICK:    [0, 7, 10],
        SNARE:   [6, 14],  # ghost notes on upbeats
        RIDE:    [0, 3, 4, 6, 8, 10, 12, 14],
        HIHAT_C: [4, 12],
    },
    "edm": {
        KICK:    [0, 4, 8, 12],  # four on the floor
        CLAP:    [4, 12],
        HIHAT_C: [0, 2, 4, 6, 8, 10, 12, 14],
        HIHAT_O: [3, 7, 11, 15],
    },
    "trap": {
        KICK:    [0, 3, 7, 8, 11],
        SNARE:   [4, 12],
        HIHAT_C: list(range(16)),  # rapid hi-hats
    },
    "bossa": {
        KICK:    [0, 6, 10],
        RIMSHOT: [2, 4, 8, 12, 14],
        SHAKER:  list(range(16)),
    },
    "funk": {
        KICK:    [0, 3, 6, 10],
        SNARE:   [4, 12],
        HIHAT_C: [0, 2, 4, 6, 8, 10, 12, 14],
        HIHAT_O: [1, 5, 9, 13],
    },
    "waltz": {  # 3/4 time — 12 positions per bar
        KICK:    [0],
        HIHAT_C: [4, 8],
        CRASH:   [0],
    },
}

# Velocity templates for humanization
ACCENT_MAP = {
    KICK:    {"strong": 110, "normal": 90, "ghost": 60},
    SNARE:   {"strong": 110, "normal": 95, "ghost": 50},
    HIHAT_C: {"strong": 90,  "normal": 70, "ghost": 45},
    HIHAT_O: {"strong": 95,  "normal": 75, "ghost": 50},
    RIDE:    {"strong": 85,  "normal": 70, "ghost": 50},
}
STRONG_BEATS_16 = {0, 4, 8, 12}  # downbeats in 16th grid


class DrumGenerator:
    """Generate drum patterns for various genres."""

    def generate(self, genre: str, num_bars: int, tempo: int = 120,
                 humanize: bool = True) -> pretty_midi.Instrument:
        """Generate a drum track."""
        inst = pretty_midi.Instrument(program=0, is_drum=True, name="Drums")
        pattern = PATTERNS.get(genre, PATTERNS["rock"])

        sixteenth = 60.0 / tempo / 4  # duration of one 16th note
        steps_per_bar = 12 if genre == "waltz" else 16

        for bar in range(num_bars):
            bar_offset = bar * steps_per_bar * sixteenth

            for drum, positions in pattern.items():
                for pos in positions:
                    if pos >= steps_per_bar:
                        continue
                    t = bar_offset + pos * sixteenth

                    # Velocity
                    vmap = ACCENT_MAP.get(drum, {"strong": 100, "normal": 80, "ghost": 55})
                    if pos in STRONG_BEATS_16:
                        vel = vmap["strong"]
                    else:
                        vel = vmap["normal"]

                    if humanize:
                        vel += random.randint(-8, 8)
                        t += random.uniform(-0.008, 0.008)  # micro-timing
                    vel = max(30, min(127, vel))

                    # Occasional ghost notes (10%)
                    if humanize and random.random() < 0.10 and drum in (HIHAT_C, SNARE):
                        ghost_t = t + sixteenth * 0.5
                        inst.notes.append(pretty_midi.Note(
                            velocity=vmap["ghost"],
                            pitch=drum, start=ghost_t,
                            end=ghost_t + sixteenth * 0.4,
                        ))

                    inst.notes.append(pretty_midi.Note(
                        velocity=vel, pitch=drum,
                        start=max(0, t),
                        end=max(0, t) + sixteenth * 0.8,
                    ))

            # Occasional crash on bar 1 or every 4 bars
            if bar == 0 or (bar % 4 == 0 and genre != "jazz"):
                inst.notes.append(pretty_midi.Note(
                    velocity=90, pitch=CRASH,
                    start=bar_offset,
                    end=bar_offset + sixteenth * 4,
                ))

        return inst

    @staticmethod
    def available_genres() -> list[str]:
        return list(PATTERNS.keys())
