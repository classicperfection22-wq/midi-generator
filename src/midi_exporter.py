"""
Professional MIDI export utilities for all formats and destinations.
Handles MIDI file export, clipboard, and DAW integration.
"""
import os
import json
import shutil
from pathlib import Path
from typing import Optional, Union, Literal, Any
from dataclasses import dataclass
from datetime import datetime
import mido
import pretty_midi
import xml.etree.ElementTree as ET
from xml.dom import minidom


@dataclass
class ExportConfig:
    """Configuration for MIDI export operations."""
    track_name: str = "Generated Song"
    author: str = "MIDI Generator"
    copyright: str = ""
    comments: str = ""
    preserve_velocities: bool = True
    quantize_notes: bool = False
    humanize: bool = False
    timestamp: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "track_name": self.track_name,
            "author": self.author,
            "copyright": self.copyright,
            "comments": self.comments,
            "preserve_velocities": self.preserve_velocities,
            "quantize_notes": self.quantize_notes,
            "humanize": self.humanize,
            "timestamp": self.timestamp,
        }


class MidiExporter:
    """
    Professional MIDI file exporter with support for multiple formats.
    Handles MIDI, MusicXML, and structured metadata export.
    """

    def __init__(self, config: Optional[ExportConfig] = None):
        """Initialize exporter with optional configuration."""
        self.config = config or ExportConfig()
        self.export_history: list[dict[str, Any]] = []

    def export_midi(
        self,
        midi_file_path: Union[str, Path],
        output_path: Union[str, Path],
        metadata: Optional[dict[str, Any]] = None,
    ) -> Path:
        """
        Export a MIDI file to the specified location with metadata.
        
        Args:
            midi_file_path: Source MIDI file
            output_path: Destination path
            metadata: Optional metadata dictionary
        
        Returns:
            Path to the exported file
        
        Raises:
            FileNotFoundError: If source file doesn't exist
            IOError: If export fails
        """
        midi_file_path = Path(midi_file_path)
        output_path = Path(output_path)

        if not midi_file_path.exists():
            raise FileNotFoundError(f"Source MIDI file not found: {midi_file_path}")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            # Load and enhance MIDI with metadata
            mid = mido.MidiFile(str(midi_file_path))
            
            # Add metadata track if provided
            if metadata:
                meta_track = self._create_metadata_track(metadata)
                mid.tracks.append(meta_track)

            # Ensure output has .mid extension
            if not output_path.suffix.lower() in ['.mid', '.midi']:
                output_path = output_path.with_suffix('.mid')

            # Save the MIDI file
            mid.save(str(output_path))

            # Log the export
            self._log_export("MIDI", str(midi_file_path), str(output_path))

            return output_path

        except Exception as e:
            raise IOError(f"Failed to export MIDI: {e}") from e

    def export_musicxml(
        self,
        midi_file_path: Union[str, Path],
        output_path: Union[str, Path],
    ) -> Path:
        """
        Export MIDI file to MusicXML format (for music notation software).
        
        Args:
            midi_file_path: Source MIDI file
            output_path: Destination MusicXML file
        
        Returns:
            Path to the exported file
        """
        midi_file_path = Path(midi_file_path)
        output_path = Path(output_path)

        if not midi_file_path.exists():
            raise FileNotFoundError(f"Source MIDI file not found: {midi_file_path}")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            # Load MIDI using pretty_midi for better note analysis
            pm = pretty_midi.PrettyMIDI(str(midi_file_path))

            # Create a basic MusicXML structure
            score = self._create_musicxml_score(pm, self.config.track_name)

            # Ensure output has .xml extension
            if not output_path.suffix.lower() == '.xml':
                output_path = output_path.with_suffix('.xml')

            # Pretty print and save
            xml_str = minidom.parseString(ET.tostring(score)).toprettyxml(indent="  ")
            output_path.write_text(xml_str)

            self._log_export("MusicXML", str(midi_file_path), str(output_path))

            return output_path

        except Exception as e:
            raise IOError(f"Failed to export MusicXML: {e}") from e

    def export_metadata(
        self,
        midi_file_path: Union[str, Path],
        output_path: Union[str, Path],
        analysis_data: Optional[dict[str, Any]] = None,
    ) -> Path:
        """
        Export MIDI metadata and analysis as JSON.
        
        Args:
            midi_file_path: Source MIDI file
            output_path: Destination JSON file
            analysis_data: Optional analysis results to include
        
        Returns:
            Path to the exported file
        """
        midi_file_path = Path(midi_file_path)
        output_path = Path(output_path)

        if not midi_file_path.exists():
            raise FileNotFoundError(f"Source MIDI file not found: {midi_file_path}")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            # Create metadata structure
            metadata = {
                "source": str(midi_file_path),
                "exported_at": datetime.now().isoformat(),
                "config": self.config.to_dict(),
                "file_info": {
                    "size_kb": midi_file_path.stat().st_size / 1024,
                    "created": datetime.fromtimestamp(
                        midi_file_path.stat().st_ctime
                    ).isoformat(),
                },
            }

            # Load MIDI for basic info
            mid = mido.MidiFile(str(midi_file_path))
            metadata["midi_info"] = {
                "tracks": len(mid.tracks),
                "duration_seconds": mid.length,
                "ticks_per_beat": mid.ticks_per_beat,
            }

            # Add analysis data if provided
            if analysis_data:
                metadata["analysis"] = analysis_data

            # Ensure output has .json extension
            if not output_path.suffix.lower() == '.json':
                output_path = output_path.with_suffix('.json')

            # Save metadata
            output_path.write_text(json.dumps(metadata, indent=2))

            self._log_export("Metadata", str(midi_file_path), str(output_path))

            return output_path

        except Exception as e:
            raise IOError(f"Failed to export metadata: {e}") from e

    def export_to_daw(
        self,
        midi_file_path: Union[str, Path],
        daw_name: Literal["ableton", "fl_studio", "reaper", "logic", "cubase"],
    ) -> bool:
        """
        Export MIDI to DAW-specific folder if available.
        
        Args:
            midi_file_path: Source MIDI file
            daw_name: Target DAW (ableton, fl_studio, reaper, logic, cubase)
        
        Returns:
            True if successful, False otherwise
        """
        midi_file_path = Path(midi_file_path)

        if not midi_file_path.exists():
            raise FileNotFoundError(f"Source MIDI file not found: {midi_file_path}")

        daw_paths = {
            "ableton": [
                Path.home() / "Music" / "Ableton MIDI",
                Path.home() / "Documents" / "Ableton Clips",
            ],
            "fl_studio": [
                Path.home() / "Music" / "FL Studio" / "Projects",
                Path.home() / "Documents" / "FL Studio" / "Projects",
            ],
            "reaper": [
                Path.home() / "Documents" / "REAPER Media",
                Path.home() / "Music" / "REAPER Media",
            ],
            "logic": [
                Path.home() / "Music" / "Logic Pro User Loops",
                Path.home() / "Music" / "Logic",
            ],
            "cubase": [
                Path.home() / "Music" / "Cubase\" / "MidiLoops",
                Path.home() / "Documents" / "Cubase MidiLoops",
            ],
        }

        if daw_name not in daw_paths:
            return False

        # Try each possible path
        for daw_path in daw_paths[daw_name]:
            if daw_path.exists():
                try:
                    dest = daw_path / midi_file_path.name
                    shutil.copy2(midi_file_path, dest)
                    self._log_export("DAW", str(midi_file_path), str(dest))
                    return True
                except Exception:
                    continue

        return False

    def export_to_clipboard(self, midi_file_path: Union[str, Path]) -> bool:
        """
        Copy MIDI file to clipboard (Windows only).
        
        Args:
            midi_file_path: Source MIDI file
        
        Returns:
            True if successful
        """
        midi_file_path = Path(midi_file_path)

        if not midi_file_path.exists():
            raise FileNotFoundError(f"Source MIDI file not found: {midi_file_path}")

        try:
            from src.dragdrop import copy_files_to_clipboard
            copy_files_to_clipboard([str(midi_file_path)])
            self._log_export("Clipboard", str(midi_file_path), "System Clipboard")
            return True
        except Exception:
            return False

    def batch_export(
        self,
        midi_files: list[Union[str, Path]],
        output_dir: Union[str, Path],
        formats: list[Literal["midi", "musicxml", "metadata"]] = None,
    ) -> dict[str, list[Path]]:
        """
        Batch export multiple MIDI files in specified formats.
        
        Args:
            midi_files: List of MIDI file paths
            output_dir: Directory to save exported files
            formats: Formats to export (default: ["midi"])
        
        Returns:
            Dictionary mapping format names to lists of exported paths
        """
        formats = formats or ["midi"]
        output_dir = Path(output_dir)
        results = {fmt: [] for fmt in formats}

        for midi_file in midi_files:
            midi_path = Path(midi_file)
            base_name = midi_path.stem

            try:
                if "midi" in formats:
                    out = self.export_midi(
                        midi_path,
                        output_dir / f"{base_name}.mid",
                    )
                    results["midi"].append(out)

                if "musicxml" in formats:
                    out = self.export_musicxml(
                        midi_path,
                        output_dir / f"{base_name}.xml",
                    )
                    results["musicxml"].append(out)

                if "metadata" in formats:
                    out = self.export_metadata(
                        midi_path,
                        output_dir / f"{base_name}_metadata.json",
                    )
                    results["metadata"].append(out)

            except Exception as e:
                print(f"Failed to export {midi_path}: {e}")

        return results

    def _create_metadata_track(self, metadata: dict[str, Any]) -> mido.MidiTrack:
        """Create a metadata track for MIDI file."""
        track = mido.MidiTrack()
        
        # Add metadata messages
        if "track_name" in metadata:
            msg = mido.MetaMessage(
                "track_name",
                name=str(metadata["track_name"])[:100],
            )
            track.append(msg)

        if "author" in metadata:
            msg = mido.MetaMessage(
                "text",
                text=f"Author: {metadata['author']}"[:100],
            )
            track.append(msg)

        # Add end-of-track marker
        track.append(mido.MetaMessage("end_of_track", time=0))

        return track

    def _create_musicxml_score(
        self,
        pm: pretty_midi.PrettyMIDI,
        title: str,
    ) -> ET.Element:
        """Create a basic MusicXML score from PrettyMIDI."""
        score = ET.Element("score-partwise")
        score.set("version", "3.1")

        # Add identification
        ident = ET.SubElement(score, "identification")
        encoding = ET.SubElement(ident, "encoding")
        ET.SubElement(encoding, "software").text = "MIDI Generator"
        ET.SubElement(ident, "rights").text = self.config.copyright or "Generated"

        # Add work
        work = ET.SubElement(score, "work")
        ET.SubElement(work, "work-title").text = title

        # Add part list
        part_list = ET.SubElement(score, "part-list")
        for i, instr in enumerate(pm.instruments):
            score_part = ET.SubElement(part_list, "score-part")
            score_part.set("id", f"P{i}")
            ET.SubElement(score_part, "part-name").text = instr.name or f"Part {i}"

        # Add parts (simplified)
        for i, instr in enumerate(pm.instruments):
            part = ET.SubElement(score, "part")
            part.set("id", f"P{i}")

            # Create a single measure with notes
            measure = ET.SubElement(part, "measure")
            measure.set("number", "1")

            # Time signature
            attrs = ET.SubElement(measure, "attributes")
            ET.SubElement(attrs, "divisions").text = "4"
            time_elem = ET.SubElement(attrs, "time")
            ET.SubElement(time_elem, "beats").text = "4"
            ET.SubElement(time_elem, "beat-type").text = "4"

            # Add notes from instrument
            for note in instr.notes[:16]:  # Limit to first 16 notes
                note_elem = ET.SubElement(measure, "note")
                pitch = ET.SubElement(note_elem, "pitch")
                ET.SubElement(pitch, "step").text = ["C", "D", "E", "F", "G", "A", "B"][
                    int(note.pitch) % 12 // 2
                ]
                ET.SubElement(pitch, "octave").text = str(int(note.pitch) // 12)
                ET.SubElement(note_elem, "duration").text = "1"
                ET.SubElement(note_elem, "voice").text = "1"
                ET.SubElement(note_elem, "type").text = "quarter"

        return score

    def _log_export(self, format_type: str, source: str, destination: str) -> None:
        """Log an export operation."""
        self.export_history.append({
            "timestamp": datetime.now().isoformat(),
            "format": format_type,
            "source": source,
            "destination": destination,
        })

    def get_export_history(self) -> list[dict[str, Any]]:
        """Get the export history."""
        return self.export_history.copy()

    def clear_export_history(self) -> None:
        """Clear the export history."""
        self.export_history.clear()
