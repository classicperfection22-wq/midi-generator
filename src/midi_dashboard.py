"""
Enhanced dashboard system for MIDI file browsing, organizing, and previewing.
Consolidates generated and downloaded files with smart organization.
"""
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from datetime import datetime
import mido


@dataclass
class MidiFileInfo:
    """Metadata for a MIDI file."""
    filepath: Path
    filename: str
    size_kb: float
    created_date: str
    source: str  # "generated", "downloaded", "analyzed"
    key: Optional[str] = None
    tempo: Optional[int] = None
    duration_sec: Optional[float] = None
    instruments: List[str] = None
    tags: List[str] = None

    def __post_init__(self):
        if self.instruments is None:
            self.instruments = []
        if self.tags is None:
            self.tags = []

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "filepath": str(self.filepath),
            "filename": self.filename,
            "size_kb": self.size_kb,
            "created_date": self.created_date,
            "source": self.source,
            "key": self.key,
            "tempo": self.tempo,
            "duration_sec": self.duration_sec,
            "instruments": self.instruments,
            "tags": self.tags,
        }


class MidiDashboard:
    """
    Unified dashboard for browsing all MIDI files (generated and downloaded).
    Provides organization, search, previewing, and management capabilities.
    """

    def __init__(self, data_dir: Optional[Path] = None):
        """
        Initialize dashboard.
        
        Args:
            data_dir: Root data directory (default: data/)
        """
        if data_dir is None:
            data_dir = Path(__file__).resolve().parent.parent / "data"
        
        self.data_dir = Path(data_dir)
        self.generated_dir = self.data_dir / "generated"
        self.downloaded_dir = self.data_dir / "midi_downloads"
        self.exports_dir = self.data_dir / "exports"
        self.cache_dir = self.data_dir / "analysis_cache"
        
        self.files: List[MidiFileInfo] = []
        self.db_path = self.data_dir / "midi_dashboard.json"
        self._load()

    def _load(self) -> None:
        """Load dashboard data from cache."""
        if self.db_path.exists():
            try:
                data = json.loads(self.db_path.read_text())
                # Validate files still exist
                self.files = [
                    MidiFileInfo(**f)
                    for f in data.get("files", [])
                    if Path(f["filepath"]).exists()
                ]
            except Exception as e:
                print(f"[dashboard] Failed to load cache: {e}")
                self.files = []

    def _save(self) -> None:
        """Save dashboard data to cache."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "files": [f.to_dict() for f in self.files],
            "last_updated": datetime.now().isoformat(),
        }
        self.db_path.write_text(json.dumps(data, indent=2))

    def scan_all_files(self) -> List[MidiFileInfo]:
        """
        Scan all MIDI directories and update file list.
        
        Returns:
            List of MidiFileInfo objects
        """
        self.files = []

        # Scan generated files
        if self.generated_dir.exists():
            for midi_file in self.generated_dir.glob("*.mid*"):
                info = self._extract_file_info(midi_file, "generated")
                if info:
                    self.files.append(info)

        # Scan downloaded files
        if self.downloaded_dir.exists():
            for midi_file in self.downloaded_dir.rglob("*.mid*"):
                info = self._extract_file_info(midi_file, "downloaded")
                if info:
                    self.files.append(info)

        # Scan exported files
        if self.exports_dir.exists():
            for midi_file in self.exports_dir.glob("*.mid*"):
                info = self._extract_file_info(midi_file, "exported")
                if info:
                    self.files.append(info)

        # Sort by date (newest first)
        self.files.sort(key=lambda x: x.created_date, reverse=True)
        self._save()

        return self.files

    def _extract_file_info(self, filepath: Path, source: str) -> Optional[MidiFileInfo]:
        """Extract metadata from a MIDI file."""
        try:
            stat = filepath.stat()
            created = datetime.fromtimestamp(stat.st_ctime).isoformat()

            # Load MIDI file for basic info
            try:
                mid = mido.MidiFile(str(filepath))
                duration = mid.length
                tempo = self._extract_tempo(mid)
                instruments = self._extract_instruments(mid)
            except Exception:
                duration = None
                tempo = None
                instruments = []

            # Try to find analysis data
            key = None
            if self.cache_dir.exists():
                key = self._find_file_key(filepath)

            info = MidiFileInfo(
                filepath=filepath,
                filename=filepath.name,
                size_kb=stat.st_size / 1024,
                created_date=created,
                source=source,
                key=key,
                tempo=tempo,
                duration_sec=duration,
                instruments=instruments,
                tags=self._guess_tags(filepath),
            )
            return info
        except Exception as e:
            print(f"[dashboard] Error processing {filepath}: {e}")
            return None

    @staticmethod
    def _extract_tempo(mid: mido.MidiFile) -> Optional[int]:
        """Extract tempo from MIDI file."""
        for track in mid.tracks:
            for msg in track:
                if msg.type == "set_tempo":
                    return int(mido.tempo2bpm(msg.tempo))
        return None

    @staticmethod
    def _extract_instruments(mid: mido.MidiFile) -> List[str]:
        """Extract instrument names from MIDI file."""
        instruments = []
        for track in mid.tracks:
            for msg in track:
                if msg.type == "program_change":
                    instr = mido.INSTRUMENTS[msg.program]
                    if instr and instr not in instruments:
                        instruments.append(instr)
                elif msg.type == "track_name" and msg.name:
                    if msg.name not in instruments:
                        instruments.append(msg.name[:50])
        return instruments[:5]  # Limit to first 5

    def _find_file_key(self, filepath: Path) -> Optional[str]:
        """Find analysis data for a file and extract key."""
        # Try to find corresponding analysis cache file
        # This is a simplified version - you might want more sophisticated matching
        for cache_file in self.cache_dir.glob("*.json"):
            try:
                data = json.loads(cache_file.read_text())
                if data.get("filepath", "").endswith(filepath.name):
                    return data.get("estimated_key")
            except Exception:
                continue
        return None

    @staticmethod
    def _guess_tags(filepath: Path) -> List[str]:
        """Guess tags from filename and location."""
        tags = []
        name_lower = filepath.name.lower()

        # Extract from filename patterns
        if "draft" in name_lower:
            tags.append("draft")
        if "final" in name_lower:
            tags.append("final")
        if "demo" in name_lower:
            tags.append("demo")

        # Extract from directory path
        parent_names = [p.name.lower() for p in filepath.parents]
        if any("jazz" in p for p in parent_names):
            tags.append("jazz")
        if any("classical" in p for p in parent_names):
            tags.append("classical")
        if any("pop" in p for p in parent_names):
            tags.append("pop")

        return tags

    def search(
        self,
        filename: Optional[str] = None,
        source: Optional[str] = None,
        key: Optional[str] = None,
        min_tempo: Optional[int] = None,
        max_tempo: Optional[int] = None,
        tags: Optional[List[str]] = None,
    ) -> List[MidiFileInfo]:
        """
        Search files with multiple criteria.
        
        Args:
            filename: Substring match in filename
            source: "generated", "downloaded", "exported"
            key: Musical key
            min_tempo: Minimum tempo
            max_tempo: Maximum tempo
            tags: Any of these tags
        
        Returns:
            Filtered list of files
        """
        results = self.files

        if filename:
            filename_lower = filename.lower()
            results = [f for f in results if filename_lower in f.filename.lower()]

        if source:
            results = [f for f in results if f.source == source]

        if key:
            key_lower = key.lower()
            results = [f for f in results if f.key and key_lower in f.key.lower()]

        if min_tempo is not None:
            results = [f for f in results if f.tempo and f.tempo >= min_tempo]

        if max_tempo is not None:
            results = [f for f in results if f.tempo and f.tempo <= max_tempo]

        if tags:
            results = [
                f for f in results
                if any(tag in f.tags for tag in tags)
            ]

        return results

    def get_by_source(self, source: str) -> List[MidiFileInfo]:
        """Get all files from a specific source."""
        return self.search(source=source)

    def get_statistics(self) -> Dict[str, Any]:
        """Get dashboard statistics."""
        stats = {
            "total_files": len(self.files),
            "total_size_mb": sum(f.size_kb for f in self.files) / 1024,
            "by_source": {},
            "by_key": {},
            "avg_tempo": 0,
        }

        # Count by source
        for source in ["generated", "downloaded", "exported"]:
            files = self.get_by_source(source)
            stats["by_source"][source] = len(files)

        # Count by key
        keys = {}
        for f in self.files:
            if f.key:
                keys[f.key] = keys.get(f.key, 0) + 1
        stats["by_key"] = keys

        # Average tempo
        tempos = [f.tempo for f in self.files if f.tempo]
        stats["avg_tempo"] = sum(tempos) / len(tempos) if tempos else 0

        return stats

    def organize_by_key(self) -> Dict[str, List[MidiFileInfo]]:
        """Organize files by musical key."""
        organized = {}
        for f in self.files:
            key = f.key or "Unknown"
            if key not in organized:
                organized[key] = []
            organized[key].append(f)
        return organized

    def organize_by_source(self) -> Dict[str, List[MidiFileInfo]]:
        """Organize files by source."""
        organized = {}
        for f in self.files:
            if f.source not in organized:
                organized[f.source] = []
            organized[f.source].append(f)
        return organized

    def organize_by_tempo_range(self) -> Dict[str, List[MidiFileInfo]]:
        """Organize files by tempo range."""
        organized = {}
        ranges = [
            ("Slow (<90 BPM)", 0, 90),
            ("Medium (90-120 BPM)", 90, 120),
            ("Fast (120-150 BPM)", 120, 150),
            ("Very Fast (>150 BPM)", 150, 999),
        ]

        for label, min_t, max_t in ranges:
            organized[label] = [
                f for f in self.files
                if f.tempo and min_t <= f.tempo <= max_t
            ]

        return organized

    def add_tag(self, filepath: Path, tag: str) -> bool:
        """Add a tag to a file."""
        for f in self.files:
            if f.filepath == filepath:
                if tag not in f.tags:
                    f.tags.append(tag)
                self._save()
                return True
        return False

    def remove_tag(self, filepath: Path, tag: str) -> bool:
        """Remove a tag from a file."""
        for f in self.files:
            if f.filepath == filepath:
                if tag in f.tags:
                    f.tags.remove(tag)
                self._save()
                return True
        return False

    def get_file_by_path(self, filepath: Path) -> Optional[MidiFileInfo]:
        """Get file info by path."""
        for f in self.files:
            if f.filepath == filepath:
                return f
        return None

    def recent_files(self, limit: int = 10) -> List[MidiFileInfo]:
        """Get recently created files."""
        return sorted(self.files, key=lambda x: x.created_date, reverse=True)[:limit]
