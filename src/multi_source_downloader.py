"""
Multi-source MIDI downloader supporting multiple websites.
Unified interface for downloading MIDI from various sources.
"""
import os
import time
import requests
from pathlib import Path
from typing import Optional, List, Tuple
from abc import ABC, abstractmethod
from dataclasses import dataclass
import json
from urllib.parse import urljoin, quote


@dataclass
class MidiSource:
    """Information about a MIDI file source."""
    filename: str
    url: str
    source_name: str
    title: str = ""
    artist: str = ""
    size_bytes: int = 0
    duration_sec: float = 0


class BaseMidiDownloader(ABC):
    """Abstract base class for MIDI downloaders."""

    def __init__(self, download_dir: Optional[Path] = None):
        """Initialize downloader."""
        self.download_dir = Path(download_dir) if download_dir else (
            Path(__file__).resolve().parent.parent / "data" / "midi_downloads"
        )
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "MidiGenerator/2.0 (Educational MIDI Downloader)"
        })

    @abstractmethod
    def search(self, query: str, max_results: int = 10) -> List[MidiSource]:
        """Search for MIDI files. Must be implemented by subclass."""
        pass

    def download_file(
        self,
        source: MidiSource,
        check_duplicates: bool = True,
    ) -> Tuple[Optional[Path], str]:
        """
        Download a single MIDI file.
        
        Args:
            source: MidiSource object with file info
            check_duplicates: Check for duplicates before downloading
            
        Returns:
            Tuple of (Path to downloaded file, status_message)
        """
        try:
            # Create source-specific subdirectory
            source_dir = self.download_dir / source.source_name.lower().replace(" ", "_")
            source_dir.mkdir(parents=True, exist_ok=True)
            
            dest_path = source_dir / source.filename
            
            # Check if file already exists
            if dest_path.exists():
                return dest_path, "already_exists"
            
            # Download the file
            response = self.session.get(source.url, timeout=60, stream=True)
            response.raise_for_status()
            
            # Download to temp file first
            temp_path = dest_path.with_suffix(dest_path.suffix + ".tmp")
            
            with open(temp_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            # Verify it's a valid MIDI file
            if not self._is_valid_midi(temp_path):
                temp_path.unlink()
                return None, "invalid_midi"
            
            # Rename to final destination
            temp_path.rename(dest_path)
            time.sleep(1)  # Rate limiting
            
            return dest_path, "downloaded"
            
        except requests.RequestException as e:
            return None, f"download_error: {str(e)}"
        except Exception as e:
            return None, f"error: {str(e)}"

    @staticmethod
    def _is_valid_midi(filepath: Path) -> bool:
        """Check if file is a valid MIDI file."""
        try:
            if filepath.stat().st_size < 100:  # MIDI files are at least 100 bytes
                return False
            with open(filepath, "rb") as f:
                header = f.read(4)
                return header == b"MThd"  # MIDI file header
        except Exception:
            return False


class MusOpenDownloader(BaseMidiDownloader):
    """Download MIDI files from MusOpen.org."""

    def search(self, query: str, max_results: int = 10) -> List[MidiSource]:
        """Search MusOpen for MIDI files."""
        try:
            api_url = "https://api.musopen.org/v1/files"
            params = {
                "formats": "midi",
                "limit": max_results,
                "access_token": "2d1eb0695e0e43d8d92592aac11b1d0b",  # Public demo token
            }
            
            response = self.session.get(api_url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            sources = []
            for file_data in data.get("data", [])[:max_results]:
                try:
                    source = MidiSource(
                        filename=f"{file_data.get('name', 'untitled')}.mid",
                        url=file_data.get("url", ""),
                        source_name="MusOpen",
                        title=file_data.get("name", ""),
                        artist=file_data.get("artist", ""),
                    )
                    if source.url:
                        sources.append(source)
                except Exception:
                    continue
            
            return sources
        except Exception as e:
            print(f"[MusOpen] Search error: {e}")
            return []


class FreeMidiDatabaseDownloader(BaseMidiDownloader):
    """Download MIDI files from free-midi-database.com."""

    def search(self, query: str, max_results: int = 10) -> List[MidiSource]:
        """Search Free MIDI Database."""
        try:
            # FreeMidi provides a search interface
            search_url = "https://www.freemidi.org/search.php"
            params = {
                "ksearch": query,
                "stype": "contains",
            }
            
            response = self.session.get(search_url, params=params, timeout=30)
            response.raise_for_status()
            
            # Parse HTML results (simplified)
            import re
            midi_links = re.findall(
                r'href="(/download\.php\?id=\d+)"[^>]*title="([^"]+)"',
                response.text
            )
            
            sources = []
            for link, title in midi_links[:max_results]:
                url = urljoin("https://www.freemidi.org", link)
                source = MidiSource(
                    filename=f"{title.replace(' ', '_')[:50]}.mid",
                    url=url,
                    source_name="FreeMidi",
                    title=title,
                )
                sources.append(source)
            
            return sources
        except Exception as e:
            print(f"[FreeMidi] Search error: {e}")
            return []


class BitMidiDownloader(BaseMidiDownloader):
    """Download MIDI files from BitMidi.com."""

    def search(self, query: str, max_results: int = 10) -> List[MidiSource]:
        """Search BitMidi."""
        try:
            # BitMidi API
            api_url = "https://api.bitmidi.com/v1/search"
            params = {
                "q": query,
                "limit": max_results,
            }
            
            response = self.session.get(api_url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            sources = []
            for track in data.get("tracks", [])[:max_results]:
                try:
                    # Get the download link
                    track_id = track.get("id", "")
                    if track_id:
                        source = MidiSource(
                            filename=f"{track.get('title', 'untitled')}.mid",
                            url=f"https://d1ngwfo6w4ydiu.cloudfront.net/{track_id}.mid",
                            source_name="BitMidi",
                            title=track.get("title", ""),
                            artist=track.get("artist", ""),
                        )
                        sources.append(source)
                except Exception:
                    continue
            
            return sources
        except Exception as e:
            print(f"[BitMidi] Search error: {e}")
            return []


class VGMusicDownloader(BaseMidiDownloader):
    """Download video game MIDI files from VGMusic.com."""

    def search(self, query: str, max_results: int = 10) -> List[MidiSource]:
        """Search VGMusic for game MIDIs."""
        try:
            # VGMusic uses a search form (simplified approach)
            search_url = "https://www.vgmusic.com/music/console/"
            
            # This would need parsing - returning empty for now (add proper parsing)
            # to use in production, you'd need to parse the HTML response
            print("[VGMusic] Note: VGMusic requires special parsing. Use other sources.")
            return []
        except Exception as e:
            print(f"[VGMusic] Search error: {e}")
            return []


class IncompetechDownloader(BaseMidiDownloader):
    """Download MIDI files from Incompetech.com."""

    def search(self, query: str, max_results: int = 10) -> List[MidiSource]:
        """Search Incompetech."""
        try:
            # Incompetech MIDI search
            search_url = "https://incompetech.com/music/royalty-free/"
            
            # Note: Incompetech doesn't have a simple API - would require HTML parsing
            print("[Incompetech] Note: Requires special HTML parsing. Limited support.")
            return []
        except Exception as e:
            print(f"[Incompetech] Search error: {e}")
            return []


class UnifiedMidiDownloader:
    """
    Unified downloader that can use multiple MIDI sources.
    Allows searching and downloading from any available source.
    """

    def __init__(self, download_dir: Optional[Path] = None):
        """Initialize with all available downloaders."""
        self.download_dir = Path(download_dir) if download_dir else (
            Path(__file__).resolve().parent.parent / "data" / "midi_downloads"
        )
        
        # Initialize all downloaders
        self.downloaders = {
            "musopen": MusOpenDownloader(self.download_dir),
            "freemidi": FreeMidiDatabaseDownloader(self.download_dir),
            "bitmidi": BitMidiDownloader(self.download_dir),
            "vgmusic": VGMusicDownloader(self.download_dir),
            "incompetech": IncompetechDownloader(self.download_dir),
        }

    def search_all(
        self,
        query: str,
        sources: Optional[List[str]] = None,
        max_results: int = 10,
    ) -> dict[str, List[MidiSource]]:
        """
        Search multiple sources simultaneously.
        
        Args:
            query: Search query
            sources: List of sources to search (None = all)
            max_results: Max results per source
            
        Returns:
            Dictionary mapping source names to lists of MidiSource
        """
        if sources is None:
            sources = list(self.downloaders.keys())
        
        results = {}
        
        for source_name in sources:
            if source_name not in self.downloaders:
                continue
            
            try:
                downloader = self.downloaders[source_name]
                search_results = downloader.search(query, max_results)
                if search_results:
                    results[source_name] = search_results
                    print(f"[{source_name}] Found {len(search_results)} results")
            except Exception as e:
                print(f"[{source_name}] Error: {e}")
        
        return results

    def download_from_source(
        self,
        query: str,
        source_name: str,
        max_downloads: int = 5,
    ) -> Tuple[List[Path], dict]:
        """
        Search a specific source and download files.
        
        Args:
            query: Search query
            source_name: Source to search
            max_downloads: Maximum files to download
            
        Returns:
            Tuple of (downloaded_files, statistics)
        """
        if source_name not in self.downloaders:
            return [], {"error": f"Unknown source: {source_name}"}
        
        downloader = self.downloaders[source_name]
        
        # Search
        sources = downloader.search(query, max_results=max_downloads * 2)
        
        # Download
        downloaded = []
        stats = {
            "attempted": len(sources),
            "successful": 0,
            "failed": 0,
            "duplicate": 0,
        }
        
        for source in sources[:max_downloads]:
            path, status = downloader.download_file(source)
            
            if status == "downloaded":
                downloaded.append(path)
                stats["successful"] += 1
            elif status == "already_exists":
                stats["duplicate"] += 1
            else:
                stats["failed"] += 1
        
        return downloaded, stats

    def download_from_all(
        self,
        query: str,
        max_per_source: int = 3,
    ) -> Tuple[List[Path], dict]:
        """
        Search all sources and download from each.
        
        Args:
            query: Search query
            max_per_source: Max files per source
            
        Returns:
            Tuple of (all_downloaded_files, statistics)
        """
        all_downloaded = []
        all_stats = {
            "total_attempted": 0,
            "total_successful": 0,
            "total_failed": 0,
            "total_duplicate": 0,
            "by_source": {},
        }
        
        for source_name in self.downloaders.keys():
            downloaded, stats = self.download_from_source(
                query,
                source_name,
                max_per_source
            )
            
            all_downloaded.extend(downloaded)
            all_stats["total_attempted"] += stats.get("attempted", 0)
            all_stats["total_successful"] += stats.get("successful", 0)
            all_stats["total_failed"] += stats.get("failed", 0)
            all_stats["total_duplicate"] += stats.get("duplicate", 0)
            all_stats["by_source"][source_name] = stats
        
        return all_downloaded, all_stats

    def get_available_sources(self) -> List[str]:
        """Get list of available sources."""
        return list(self.downloaders.keys())

    def save_source_list(self, filepath: Optional[Path] = None) -> None:
        """Save list of available sources to JSON."""
        if filepath is None:
            filepath = self.download_dir.parent / "available_sources.json"
        
        data = {
            "sources": list(self.downloaders.keys()),
            "description": "Available MIDI download sources",
        }
        
        filepath.write_text(json.dumps(data, indent=2))
        print(f"Source list saved to: {filepath}")
