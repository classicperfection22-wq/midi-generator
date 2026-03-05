"""
Song database — searchable index of all analyzed MIDI files.
Stores key, tempo, chords, instruments, duration, etc. in a JSON DB.
"""
import json
from pathlib import Path
from typing import Optional


DB_PATH = Path(__file__).resolve().parent.parent / "data" / "song_database.json"


class SongDatabase:
    """Filterable database of analyzed songs."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = Path(db_path) if db_path else DB_PATH
        self.songs: list[dict] = []
        self._load()

    def _load(self):
        if self.db_path.exists():
            try:
                self.songs = json.loads(self.db_path.read_text())
            except Exception:
                self.songs = []

    def _save(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path.write_text(json.dumps(self.songs, indent=2))

    def add_analysis(self, analysis_dict: dict):
        """Add an analysis result to the database."""
        filepath = analysis_dict.get("filepath", "")
        # Remove duplicates
        self.songs = [s for s in self.songs if s.get("filepath") != filepath]
        entry = {
            "filepath": filepath,
            "filename": Path(filepath).name if filepath else "",
            "key": analysis_dict.get("estimated_key", ""),
            "tempo": float(analysis_dict.get("tempo_bpm", 0)),
            "time_sig": analysis_dict.get("time_signature", [4, 4]),
            "duration": float(analysis_dict.get("duration_seconds", 0)),
            "density": float(analysis_dict.get("note_density", 0)),
            "num_instruments": len(analysis_dict.get("instruments", [])),
            "instruments": [i.get("name", "") for i in
                           analysis_dict.get("instruments", [])],
            "has_drums": any(i.get("is_drum", False) for i in
                           analysis_dict.get("instruments", [])),
            "num_chords": len(analysis_dict.get("chord_progression", [])),
            "unique_chords": len(set(
                c.get("symbol", "") for c in
                analysis_dict.get("chord_progression", [])
            )),
            "first_chords": [c.get("symbol", "") for c in
                            analysis_dict.get("chord_progression", [])[:8]],
        }
        self.songs.append(entry)
        self._save()

    def search(self, key: Optional[str] = None,
               min_tempo: Optional[float] = None,
               max_tempo: Optional[float] = None,
               has_drums: Optional[bool] = None,
               min_instruments: Optional[int] = None,
               text: Optional[str] = None) -> list[dict]:
        """Filter songs by criteria."""
        results = self.songs
        if key:
            results = [s for s in results
                       if key.lower() in s.get("key", "").lower()]
        if min_tempo is not None:
            results = [s for s in results if s.get("tempo", 0) >= min_tempo]
        if max_tempo is not None:
            results = [s for s in results if s.get("tempo", 999) <= max_tempo]
        if has_drums is not None:
            results = [s for s in results if s.get("has_drums") == has_drums]
        if min_instruments is not None:
            results = [s for s in results
                       if s.get("num_instruments", 0) >= min_instruments]
        if text:
            text_l = text.lower()
            results = [s for s in results
                       if text_l in s.get("filename", "").lower()
                       or text_l in s.get("key", "").lower()
                       or any(text_l in i.lower()
                              for i in s.get("instruments", []))]
        return results

    def import_from_cache(self, cache_dir: Optional[str] = None):
        """Import all analyses from the cache directory."""
        if cache_dir is None:
            cache_dir = str(Path(__file__).resolve().parent.parent
                           / "data" / "analysis_cache")
        cache_path = Path(cache_dir)
        count = 0
        for f in cache_path.glob("*.json"):
            if f.name == "markov_model.json":
                continue
            try:
                data = json.loads(f.read_text())
                self.add_analysis(data)
                count += 1
            except Exception:
                continue
        return count

    @property
    def count(self) -> int:
        return len(self.songs)
