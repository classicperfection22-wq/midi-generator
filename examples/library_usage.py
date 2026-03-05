"""Example: Using the MIDI Generator as a Python library."""
from pathlib import Path

# ── 1. Music Theory ──────────────────────────────────
from src.theory import MusicTheoryEngine, Chord

theory = MusicTheoryEngine()

# Get the C major scale
scale = theory.get_scale("C", "major")
print(f"C major scale: {scale}")

# Get diatonic chords
chords = theory.get_diatonic_chords("C", "major")
for c in chords:
    print(f"  {c.symbol:8s} -> MIDI notes: {c.midi_notes}")

# Get a pop progression
prog = theory.get_progression("G", "major", "pop_1")
print(f"\nPop progression in G: {[c.symbol for c in prog]}")

# Suggest next chord
suggestions = theory.suggest_next_chord(
    Chord(root="G", quality=""), key_root="C", mode="major"
)
print(f"After G major, try: {[c.symbol for c in suggestions]}")


# ── 2. Generate MIDI ─────────────────────────────────
from src.generator import MidiGenerator

gen = MidiGenerator()

# Generate a chord progression and save as MIDI
chords = gen.generate_progression("A", "natural_minor", length=8, style="sad")
print(f"\nGenerated: {[c.symbol for c in chords]}")
midi_path = gen.chords_to_midi(chords, tempo=90, output_name="example_sad")
print(f"Saved to: {midi_path}")

# Generate a full song
song_path = gen.generate_full_song("D", "major", tempo=110, output_name="example_song")
print(f"Full song: {song_path}")

# ── 3. Download + Learn + Generate ───────────────────
from src.downloader import ArchiveDownloader

dl = ArchiveDownloader()
# files = dl.download_collection("classical midi", max_items=3)
# gen.learn_from_files(files)
# learned_chords = gen.generate_progression("C", "major", length=16)

# ── 4. YouTube to MIDI ───────────────────────────────
# from src.youtube import YouTubeMidiPipeline
# pipeline = YouTubeMidiPipeline()
# result = pipeline.process("https://www.youtube.com/watch?v=VIDEO_ID")
# print(result["midi_paths"])
