"""
File tracking and duplicate detection system for MIDI downloads.
Maintains a manifest of downloaded files with checksums.
"""
import json
import hashlib
from pathlib import Path
from typing import Optional, Any
from datetime import datetime
from dataclasses import dataclass, asdict


@dataclass
class FileManifestEntry:
    """Single file manifest entry with metadata."""
    filename: str
    filepath: str
    file_size: int
    md5_hash: str
    sha256_hash: str
    download_timestamp: str
    source_url: str = ""
    source_id: str = ""  # archive.org identifier
    tags: list[str] = None

    def __post_init__(self):
        if self.tags is None:
            self.tags = []

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


class FileManifest:
    """
    Manifest system for tracking downloaded MIDI files.
    Prevents duplicate downloads and enables fast searching.
    """

    def __init__(self, manifest_path: Optional[Path] = None):
        """
        Initialize manifest.
        
        Args:
            manifest_path: Path to manifest JSON file
        """
        if manifest_path is None:
            manifest_path = (
                Path(__file__).resolve().parent.parent
                / "data"
                / "file_manifest.json"
            )
        
        self.manifest_path = Path(manifest_path)
        self.entries: dict[str, FileManifestEntry] = {}
        self._load()

    def _load(self) -> None:
        """Load manifest from disk."""
        if self.manifest_path.exists():
            try:
                data = json.loads(self.manifest_path.read_text())
                self.entries = {
                    k: FileManifestEntry(**v)
                    for k, v in data.items()
                }
            except Exception as e:
                print(f"[manifest] Failed to load manifest: {e}")
                self.entries = {}

    def _save(self) -> None:
        """Save manifest to disk."""
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        data = {k: v.to_dict() for k, v in self.entries.items()}
        self.manifest_path.write_text(json.dumps(data, indent=2))

    @staticmethod
    def _compute_hashes(filepath: Path) -> tuple[str, str]:
        """Compute MD5 and SHA256 hashes of a file."""
        md5 = hashlib.md5()
        sha256 = hashlib.sha256()

        with open(filepath, "rb") as f:
            while chunk := f.read(8192):
                md5.update(chunk)
                sha256.update(chunk)

        return md5.hexdigest(), sha256.hexdigest()

    def add_file(
        self,
        filepath: Path,
        source_url: str = "",
        source_id: str = "",
        tags: list[str] = None,
    ) -> FileManifestEntry:
        """
        Add a file to the manifest.
        
        Args:
            filepath: Path to the MIDI file
            source_url: URL where file was downloaded from
            source_id: Archive.org identifier
            tags: Optional tags for organization
        
        Returns:
            FileManifestEntry for the added file
        """
        filepath = Path(filepath)
        
        if not filepath.exists():
            raise FileNotFoundError(f"File not found: {filepath}")

        # Compute hashes
        md5_hash, sha256_hash = self._compute_hashes(filepath)

        # Create entry
        entry = FileManifestEntry(
            filename=filepath.name,
            filepath=str(filepath),
            file_size=filepath.stat().st_size,
            md5_hash=md5_hash,
            sha256_hash=sha256_hash,
            download_timestamp=datetime.now().isoformat(),
            source_url=source_url,
            source_id=source_id,
            tags=tags or [],
        )

        # Use SHA256 as unique key
        self.entries[sha256_hash] = entry
        self._save()

        return entry

    def is_duplicate(self, filepath: Path) -> tuple[bool, Optional[FileManifestEntry]]:
        """
        Check if a file is already in the manifest.
        
        Args:
            filepath: Path to file to check
        
        Returns:
            Tuple of (is_duplicate, existing_entry)
        """
        filepath = Path(filepath)
        
        if not filepath.exists():
            return False, None

        # Compute hash
        _, sha256_hash = self._compute_hashes(filepath)

        # Check if hash exists
        if sha256_hash in self.entries:
            return True, self.entries[sha256_hash]

        return False, None

    def is_duplicate_by_name(
        self,
        filename: str,
    ) -> list[FileManifestEntry]:
        """
        Find all entries with the same filename.
        
        Args:
            filename: Filename to search for
        
        Returns:
            List of matching entries
        """
        return [
            entry for entry in self.entries.values()
            if entry.filename == filename
        ]

    def remove_file(self, sha256_hash: str) -> bool:
        """
        Remove a file from the manifest.
        
        Args:
            sha256_hash: Hash of the file to remove
        
        Returns:
            True if file was removed, False if not found
        """
        if sha256_hash in self.entries:
            del self.entries[sha256_hash]
            self._save()
            return True
        return False

    def get_file_by_hash(self, sha256_hash: str) -> Optional[FileManifestEntry]:
        """
        Get a file entry by its SHA256 hash.
        
        Args:
            sha256_hash: File hash
        
        Returns:
            FileManifestEntry or None
        """
        return self.entries.get(sha256_hash)

    def search(
        self,
        filename: Optional[str] = None,
        source_id: Optional[str] = None,
        tags: Optional[list[str]] = None,
        min_date: Optional[str] = None,
    ) -> list[FileManifestEntry]:
        """
        Search the manifest for files matching criteria.
        
        Args:
            filename: Filename pattern (substring match)
            source_id: Archive.org source ID
            tags: Tags that file should have
            min_date: ISO format date (files from this date or later)
        
        Returns:
            List of matching entries
        """
        results = list(self.entries.values())

        if filename:
            filename_lower = filename.lower()
            results = [
                e for e in results
                if filename_lower in e.filename.lower()
            ]

        if source_id:
            results = [e for e in results if e.source_id == source_id]

        if tags:
            results = [
                e for e in results
                if all(tag in e.tags for tag in tags)
            ]

        if min_date:
            results = [
                e for e in results
                if e.download_timestamp >= min_date
            ]

        return results

    def add_tags(self, sha256_hash: str, tags: list[str]) -> bool:
        """
        Add tags to an existing file entry.
        
        Args:
            sha256_hash: File hash
            tags: Tags to add
        
        Returns:
            True if successful
        """
        if sha256_hash not in self.entries:
            return False

        entry = self.entries[sha256_hash]
        for tag in tags:
            if tag not in entry.tags:
                entry.tags.append(tag)

        self._save()
        return True

    def get_statistics(self) -> dict[str, Any]:
        """Get manifest statistics."""
        total_size = sum(e.file_size for e in self.entries.values())
        
        return {
            "total_files": len(self.entries),
            "total_size_mb": total_size / (1024 * 1024),
            "unique_sources": len(set(e.source_id for e in self.entries.values())),
            "all_tags": list(set(
                tag
                for e in self.entries.values()
                for tag in e.tags
            )),
        }

    def get_all_entries(self) -> list[FileManifestEntry]:
        """Get all manifest entries."""
        return list(self.entries.values())

    def clear(self) -> None:
        """Clear the entire manifest."""
        self.entries.clear()
        self._save()
