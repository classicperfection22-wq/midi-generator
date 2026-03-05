"""CLI interface for MIDI Generator."""
import sys
import click
from pathlib import Path


def _parse_key(key: str, mode: str) -> tuple[str, str]:
    """Parse compound key names like 'Am' into (root, mode)."""
    if len(key) >= 2 and key[-1] == "m" and key[-2] != "#":
        return key[:-1], "natural_minor"
    if key.endswith("min"):
        return key[:-3], "natural_minor"
    return key, mode


@click.group()
@click.version_option("1.0.0")
def main():
    """MIDI Generator — Download, analyze, learn, and generate MIDI."""
    pass


@main.command()
@click.option("--query", "-q", default="midi files",
              help="Search query for archive.org")
@click.option("--max-items", "-n", default=5, help="Max items to download")
@click.option("--max-files", "-f", default=20,
              help="Max MIDI files per item")
@click.option("--output", "-o", default=None, help="Output directory")
def download(query, max_items, max_files, output):
    """Download MIDI files from archive.org."""
    from .downloader import ArchiveDownloader
    dl = ArchiveDownloader(download_dir=output)
    files = dl.download_collection(query, max_items=max_items,
                                   max_files_per_item=max_files)
    click.echo(f"\nDownloaded {len(files)} MIDI files")


@main.command()
@click.argument("filepath", type=click.Path(exists=True))
@click.option("--export-instruments", "-e", is_flag=True,
              help="Export each instrument to separate MIDI file")
def analyze(filepath, export_instruments):
    """Analyze a MIDI file — extract instruments, chords, key."""
    from .analyzer import MidiAnalyzer
    analyzer = MidiAnalyzer()
    analysis = analyzer.analyze(filepath)

    click.echo(f"\n{'='*60}")
    click.echo(f" File: {Path(filepath).name}")
    click.echo(f" Tempo: {analysis.tempo_bpm} BPM")
    click.echo(f" Time Sig: {analysis.time_signature[0]}/{analysis.time_signature[1]}")
    click.echo(f" Key: {analysis.estimated_key}")
    click.echo(f" Duration: {analysis.duration_seconds:.1f}s")
    click.echo(f" Note Density: {analysis.note_density:.1f} notes/sec")
    click.echo(f"{'='*60}")

    click.echo(f"\n Instruments ({len(analysis.instruments)}):")
    for i, inst in enumerate(analysis.instruments):
        drum = " [DRUMS]" if inst.is_drum else ""
        click.echo(f"   {i}: {inst.name} ({inst.family}){drum} "
                    f"— {inst.note_count} notes, range {inst.pitch_range}")

    click.echo(f"\n Chord Progression ({len(analysis.chord_progression)}):")
    symbols = [c.symbol for c in analysis.chord_progression[:32]]
    for i in range(0, len(symbols), 8):
        click.echo(f"   | {' | '.join(symbols[i:i+8])} |")

    if export_instruments:
        output_dir = Path(filepath).parent / f"{Path(filepath).stem}_instruments"
        for i, inst in enumerate(analysis.instruments):
            out = output_dir / f"{i:02d}_{inst.name.replace(' ', '_')}.mid"
            analyzer.export_instrument_track(filepath, i, out)
        click.echo(f"\n Instruments exported to: {output_dir}")


@main.command()
@click.option("--source", "-s", default=None,
              help="Directory of MIDI files to learn from")
def learn(source):
    """Train the generator on downloaded MIDI files."""
    from .downloader import ArchiveDownloader
    from .generator import MidiGenerator

    gen = MidiGenerator()
    if source:
        midi_dir = Path(source)
        files = list(midi_dir.rglob("*.mid")) + list(midi_dir.rglob("*.midi"))
    else:
        dl = ArchiveDownloader()
        files = dl.list_local_midi_files()

    if not files:
        click.echo("No MIDI files found. Run 'download' first.")
        return

    click.echo(f"Learning from {len(files)} MIDI files...")
    gen.learn_from_files(files)
    click.echo(f"Model trained on {gen.markov.total_songs} songs")


@main.command()
@click.option("--key", "-k", default="C", help="Musical key (e.g., C, G, Am)")
@click.option("--mode", "-m", default="major",
              type=click.Choice(["major", "natural_minor", "dorian",
                                 "mixolydian", "lydian"]))
@click.option("--style", "-s", default=None,
              type=click.Choice(["pop_1", "pop_2", "blues_12", "jazz_251",
                                 "andalusian", "canon", "50s", "sad", "epic",
                                 "jazz_turnaround", "modal_mix"]),
              help="Progression style")
@click.option("--length", "-l", default=8, help="Number of chords")
@click.option("--tempo", "-t", default=120, help="Tempo in BPM")
@click.option("--output", "-o", default="generated",
              help="Output filename (without extension)")
@click.option("--full-song", is_flag=True,
              help="Generate a full song structure")
def generate(key, mode, style, length, tempo, output, full_song):
    """Generate a MIDI chord progression."""
    from .generator import MidiGenerator

    key, mode = _parse_key(key, mode)
    gen = MidiGenerator()

    if full_song:
        path = gen.generate_full_song(key, mode, tempo, output_name=output)
    else:
        chords = gen.generate_progression(key, mode, length, style)
        click.echo(f"\nGenerated progression in {key} {mode}:")
        click.echo(f"  {' -> '.join(c.symbol for c in chords)}")
        path = gen.chords_to_midi(chords, tempo=tempo, output_name=output)

    click.echo(f"\nSaved: {path}")


@main.command()
@click.argument("url")
@click.option("--separate", "-s", is_flag=True, default=True,
              help="Separate instruments by pitch range")
@click.option("--analyze-result", "-a", is_flag=True, default=True,
              help="Analyze the converted MIDI")
def youtube(url, separate, analyze_result):
    """Convert a YouTube video to MIDI."""
    from .youtube import YouTubeMidiPipeline

    pipeline = YouTubeMidiPipeline()
    result = pipeline.process(url, separate=separate)

    click.echo(f"\nAudio: {result['audio_path']}")
    click.echo(f"MIDI files:")
    for label, path in result["midi_paths"].items():
        click.echo(f"  {label}: {path}")

    if analyze_result and result.get("analyses"):
        for label, analysis in result["analyses"].items():
            click.echo(f"\n--- {label} ---")
            click.echo(f"  Key: {analysis.estimated_key}")
            click.echo(f"  Tempo: {analysis.tempo_bpm} BPM")
            click.echo(f"  Instruments: {len(analysis.instruments)}")
            chords = [c.symbol for c in analysis.chord_progression[:16]]
            if chords:
                click.echo(f"  Chords: {' | '.join(chords)}")


@main.command()
@click.option("--key", "-k", default="C", help="Musical key")
@click.option("--mode", "-m", default="major", help="Scale mode")
def theory(key, mode):
    """Display music theory information for a key."""
    from .theory import MusicTheoryEngine, COMMON_PROGRESSIONS

    engine = MusicTheoryEngine()

    scale = engine.get_scale(key, mode)
    click.echo(f"\n{'='*50}")
    click.echo(f" Key: {key} {mode}")
    click.echo(f" Scale: {' '.join(scale)}")

    diatonic = engine.get_diatonic_chords(key, mode)
    click.echo(f"\n Diatonic Chords:")
    for i, chord in enumerate(diatonic):
        click.echo(f"   {i+1}. {chord.symbol:8s}  notes: "
                    f"{[n for n in chord.midi_notes]}")

    rel_key, rel_mode = engine.get_relative_key(key, mode)
    par_key, par_mode = engine.get_parallel_key(key, mode)
    click.echo(f"\n Relative key: {rel_key} {rel_mode}")
    click.echo(f" Parallel key: {par_key} {par_mode}")

    click.echo(f"\n Common Progressions:")
    for name in list(COMMON_PROGRESSIONS.keys())[:6]:
        prog = engine.get_progression(key, mode, name)
        symbols = " -> ".join(c.symbol for c in prog)
        click.echo(f"   {name:20s} {symbols}")
    click.echo(f"{'='*50}")


@main.command()
@click.option("--query", "-q", default="midi files",
              help="Search query for archive.org")
@click.option("--max-items", "-n", default=5, help="Max items to download")
@click.option("--key", "-k", default="C", help="Key to generate in")
@click.option("--mode", "-m", default="major", help="Mode to generate in")
@click.option("--tempo", "-t", default=120, help="Tempo")
@click.option("--output", "-o", default="autopilot_song",
              help="Output filename")
def autopilot(query, max_items, key, mode, tempo, output):
    """Full pipeline: download → learn → generate."""
    from .downloader import ArchiveDownloader
    from .generator import MidiGenerator

    click.echo("Step 1/3: Downloading MIDI files from archive.org...")
    dl = ArchiveDownloader()
    files = dl.download_collection(query, max_items=max_items)

    if not files:
        click.echo("No files downloaded. Try a different query.")
        return

    click.echo(f"\nStep 2/3: Learning from {len(files)} files...")
    gen = MidiGenerator()
    gen.learn_from_files(files)

    click.echo(f"\nStep 3/3: Generating song in {key} {mode}...")
    path = gen.generate_full_song(key, mode, tempo, output_name=output)
    click.echo(f"\n{'='*50}")
    click.echo(f" Done! Generated: {path}")
    click.echo(f" Trained on {gen.markov.total_songs} songs")
    click.echo(f"{'='*50}")


if __name__ == "__main__":
    main()
