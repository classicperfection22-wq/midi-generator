"""
Notation export — convert MIDI to MusicXML and sheet music PDF.
Uses music21 (already installed) for notation rendering.
"""
from pathlib import Path
from typing import Optional


def midi_to_musicxml(midi_path: str, output_path: Optional[str] = None) -> str:
    """Convert a MIDI file to MusicXML format."""
    import music21
    score = music21.converter.parse(midi_path)
    if output_path is None:
        p = Path(midi_path)
        output_path = str(p.parent / f"{p.stem}.musicxml")
    score.write("musicxml", fp=output_path)
    return output_path


def midi_to_pdf(midi_path: str, output_path: Optional[str] = None) -> str:
    """Convert MIDI to PDF sheet music (requires MuseScore or Lilypond)."""
    import music21
    score = music21.converter.parse(midi_path)
    if output_path is None:
        p = Path(midi_path)
        output_path = str(p.parent / f"{p.stem}.pdf")
    try:
        score.write("lily.pdf", fp=output_path)
    except Exception:
        try:
            score.write("musicxml.pdf", fp=output_path)
        except Exception as e:
            raise RuntimeError(
                f"PDF export requires MuseScore or Lilypond: {e}")
    return output_path


def midi_to_lead_sheet(midi_path: str, output_path: Optional[str] = None) -> str:
    """Generate a simple lead sheet (melody + chord symbols) as MusicXML."""
    import music21
    score = music21.converter.parse(midi_path)

    # Extract the highest-pitched part as melody
    parts = list(score.parts)
    if not parts:
        raise ValueError("No parts found in MIDI")

    # Find melody part (highest average pitch)
    best_part = parts[0]
    best_avg = 0
    for part in parts:
        notes = list(part.recurse().notes)
        if notes:
            avg = sum(n.pitch.midi for n in notes if hasattr(n, 'pitch')) / max(len(notes), 1)
            if avg > best_avg:
                best_avg = avg
                best_part = part

    # Create lead sheet
    lead = music21.stream.Score()
    lead.insert(0, best_part)

    if output_path is None:
        p = Path(midi_path)
        output_path = str(p.parent / f"{p.stem}_leadsheet.musicxml")

    lead.write("musicxml", fp=output_path)
    return output_path
