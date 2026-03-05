"""Archive.org MIDI file downloader with duplicate detection."""
import json
import time
import requests
from pathlib import Path
from typing import Optional
from dataclasses import dataclass
from urllib.parse import quote


ARCHIVE_API = "https://archive.org"
SEARCH_URL = f"{ARCHIVE_API}/advancedsearch.php"
METADATA_URL = f"{ARCHIVE_API}/metadata"
DOWNLOAD_URL = f"{ARCHIVE_API}/download"

DEFAULT_DOWNLOAD_DIR = Path(__file__).resolve().parents[2] / "data" / "midi_downloads"


@dataclass
class DownloadStats:
    """Statistics for a download session."""
    total_attempted: int = 0
    successfully_downloaded: int = 0
    skipped_duplicates: int = 0
    skipped_errors: int = 0
    files: list[Path] = None

    def __post_init__(self):
        if self.files is None:
            self.files = []


class ArchiveDownloader:
    """
    Search and download MIDI files from archive.org with duplicate detection.
    Uses file manifest to prevent re-downloading identical files.
    """

    def __init__(self, download_dir: Optional[str] = None, rate_limit: float = 1.0):
        self.download_dir = Path(download_dir) if download_dir else DEFAULT_DOWNLOAD_DIR
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.rate_limit = rate_limit
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "MidiGenerator/1.0 (educational research project)"
        })
        
        # Initialize file manifest for duplicate detection
        try:
            from src.file_manifest import FileManifest
            self.manifest = FileManifest()
        except Exception as e:
            print(f"[downloader] Warning: Could not initialize manifest: {e}")
            self.manifest = None
    def search(self, query: str = "midi files", media_type: str = "audio",
               max_results: int = 50) -> list[dict]:
        """Search archive.org for MIDI collections."""
        params = {
            "q": f"{query} AND mediatype:{media_type}",
            "fl[]": ["identifier", "title", "description", "creator", "date"],
            "sort[]": "downloads desc",
            "rows": max_results,
            "page": 1,
            "output": "json",
        }
        print(f"[downloader] Searching archive.org for: {query}")
        resp = self.session.get(SEARCH_URL, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        docs = data.get("response", {}).get("docs", [])
        print(f"[downloader] Found {len(docs)} collections")
        return docs

    def get_midi_files_in_item(self, identifier: str) -> list[dict]:
        """Get all MIDI files within an archive.org item."""
        url = f"{METADATA_URL}/{identifier}/files"
        resp = self.session.get(url, timeout=30)
        resp.raise_for_status()
        files = resp.json().get("result", [])
        midi_files = [
            f for f in files
            if f.get("name", "").lower().endswith((".mid", ".midi"))
        ]
        return midi_files

    def download_file(
        self,
        identifier: str,
        filename: str,
        check_duplicates: bool = True,
    ) -> tuple[Optional[Path], str]:
        """
        Download a single MIDI file from archive.org.
        
        Args:
            identifier: Archive.org item identifier
            filename: File name to download
            check_duplicates: Check manifest before downloading
        
        Returns:
            Tuple of (Path to file, status_message)
        """
        item_dir = self.download_dir / identifier
        dest = item_dir / filename
        item_dir.mkdir(parents=True, exist_ok=True)

        # Check if file already exists locally
        if dest.exists() and check_duplicates and self.manifest:
            is_dup, entry = self.manifest.is_duplicate(dest)
            if is_dup:
                return dest, "duplicate_local"

        # Download if not exists
        if not dest.exists():
            url = f"{DOWNLOAD_URL}/{identifier}/{quote(filename)}"
            try:
                resp = self.session.get(url, timeout=60, stream=True)
                resp.raise_for_status()
                
                # Download to temporary file first
                temp_path = dest.with_suffix(dest.suffix + ".tmp")
                with open(temp_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                
                # Check for duplicates in manifest before finalizing
                if check_duplicates and self.manifest:
                    is_dup, entry = self.manifest.is_duplicate(temp_path)
                    if is_dup:
                        temp_path.unlink()
                        return entry.filepath, "duplicate_manifest"
                
                # Rename temp file to final destination
                temp_path.rename(dest)
                
                # Add to manifest
                if self.manifest:
                    try:
                        self.manifest.add_file(
                            dest,
                            source_url=url,
                            source_id=identifier,
                            tags=["archive.org", identifier.split("_")[0]],
                        )
                    except Exception as e:
                        print(f"[downloader] Failed to log to manifest: {e}")
                
                time.sleep(self.rate_limit)
                return dest, "downloaded"
                
            except requests.RequestException as e:
                return None, f"download_error: {str(e)}"
        
        return dest, "already_exists"

    def download_collection(
        self,
        query: str = "midi files",
        max_items: int = 10,
        max_files_per_item: int = 50,
        check_duplicates: bool = True,
        verbose: bool = True,
    ) -> DownloadStats:
        """
        Search and download MIDI files from archive.org collections.
        
        Args:
            query: Search query for archive.org
            max_items: Maximum number of items to process
            max_files_per_item: Maximum files per item
            check_duplicates: Check manifest before downloading
            verbose: Print progress information
        
        Returns:
            DownloadStats with download results
        """
        stats = DownloadStats()
        items = self.search(query, max_results=max_items)

        for item_num, item in enumerate(items, 1):
            if verbose:
                print(f"[downloader] Processing item {item_num}/{len(items)}")
            identifier = item["identifier"]
            midi_files = self.get_midi_files_in_item(identifier)
            
            if verbose:
                print(f"[downloader] {identifier}: {len(midi_files)} MIDI files found")

            for mf in midi_files[:max_files_per_item]:
                stats.total_attempted += 1
                path, status = self.download_file(
                    identifier,
                    mf["name"],
                    check_duplicates=check_duplicates,
                )
                
                if status == "downloaded":
                    stats.successfully_downloaded += 1
                    stats.files.append(path)
                    if verbose:
                        print(f"  ✓ Downloaded: {mf['name']}")
                elif "duplicate" in status:
                    stats.skipped_duplicates += 1
                    if verbose:
                        print(f"  ⊘ Duplicate (skipped): {mf['name']}")
                else:
                    stats.skipped_errors += 1
                    if verbose:
                        print(f"  ✗ Error ({status}): {mf['name']}")

        if verbose:
            print(f"[downloader] Summary:")
            print(f"  Total Attempted: {stats.total_attempted}")
            print(f"  Successfully Downloaded: {stats.successfully_downloaded}")
            print(f"  Skipped (Duplicates): {stats.skipped_duplicates}")
            print(f"  Skipped (Errors): {stats.skipped_errors}")

        return stats

    def list_local_midi_files(self, use_manifest: bool = True) -> list[Path]:
        """
        List all locally downloaded MIDI files.
        
        Args:
            use_manifest: Use manifest if available for better performance
        
        Returns:
            List of MIDI file paths
        """
        if use_manifest and self.manifest:
            return [
                Path(entry.filepath)
                for entry in self.manifest.get_all_entries()
                if Path(entry.filepath).exists()
            ]
        
        return sorted(self.download_dir.rglob("*.mid")) + \
               sorted(self.download_dir.rglob("*.midi"))

    def get_manifest_stats(self) -> dict:
        """Get statistics from the file manifest."""
        if not self.manifest:
            return {}
        return self.manifest.get_statistics()


# ── Multi-source downloader convenience functions ──

def download_from_multiple_sources(
    query: str,
    max_per_source: int = 3,
    download_dir: Optional[Path] = None,
) -> tuple[list[Path], dict]:
    """
    Download MIDI files from multiple sources (all available).
    
    Args:
        query: Search query (e.g., "jazz", "piano", "classical")
        max_per_source: Maximum files to download per source
        download_dir: Directory to save files
        
    Returns:
        Tuple of (downloaded_file_paths, statistics_dict)
        
    Example:
        >>> files, stats = download_from_multiple_sources("classical piano", max_per_source=2)
        >>> print(f"Downloaded {stats['total_successful']} files")
    """
    try:
        from src.multi_source_downloader import UnifiedMidiDownloader
        
        downloader = UnifiedMidiDownloader(download_dir)
        files, stats = downloader.download_from_all(query, max_per_source)
        
        return files, stats
    except ImportError:
        print("[downloader] Multi-source downloader not available")
        return [], {"error": "Multi-source module not available"}


def download_from_source(
    query: str,
    source: str,
    max_downloads: int = 5,
    download_dir: Optional[Path] = None,
) -> tuple[list[Path], dict]:
    """
    Download MIDI files from a specific source.
    
    Args:
        query: Search query
        source: Source name ("musopen", "freemidi", "bitmidi", etc.)
        max_downloads: Maximum files to download
        download_dir: Directory to save files
        
    Returns:
        Tuple of (downloaded_file_paths, statistics_dict)
        
    Example:
        >>> files, stats = download_from_source("jazz", "bitmidi", max_downloads=5)
    """
    try:
        from src.multi_source_downloader import UnifiedMidiDownloader
        
        downloader = UnifiedMidiDownloader(download_dir)
        files, stats = downloader.download_from_source(query, source, max_downloads)
        
        return files, stats
    except ImportError:
        print("[downloader] Multi-source downloader not available")
        return [], {"error": "Multi-source module not available"}


def list_available_sources() -> list[str]:
    """
    Get list of available MIDI download sources.
    
    Returns:
        List of source names
        
    Example:
        >>> sources = list_available_sources()
        >>> print(sources)
        ['musopen', 'freemidi', 'bitmidi', 'vgmusic', 'incompetech']
    """
    try:
        from src.multi_source_downloader import UnifiedMidiDownloader
        
        downloader = UnifiedMidiDownloader()
        return downloader.get_available_sources()
    except ImportError:
        return ["archive.org"]  # Fallback to original source

