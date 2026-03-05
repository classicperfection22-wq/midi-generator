# MIDI Generator Enhancement Guide

## Overview

This guide documents all the improvements made to the MIDI Generator application. The app is now a professional-grade MIDI generation and management system with enterprise-quality features.

---

## ✨ New Features & Improvements

### 1. **MIDI Export System** (`src/midi_exporter.py`)

Professional MIDI file exporter with support for multiple formats:

#### Features:
- **MIDI Export**: Copy MIDI files with enhanced metadata
- **MusicXML Export**: Convert to notation software compatible format
- **Metadata Export**: JSON export with analysis and file information
- **DAW Integration**: Direct export to Ableton, FL Studio, Reaper, Logic, Cubase
- **Clipboard Support**: Copy files to system clipboard
- **Batch Export**: Export multiple files in bulk

#### Usage Example:
```python
from src.midi_exporter import MidiExporter, ExportConfig

config = ExportConfig(
    track_name="My Song",
    author="MIDI Generator",
    copyright="© 2026",
)
exporter = MidiExporter(config)

# Export single file
output = exporter.export_midi("input.mid", "output.mid")

# Export to MusicXML
xml_path = exporter.export_musicxml("input.mid", "output.xml")

# Batch export multiple formats
results = exporter.batch_export(
    ["file1.mid", "file2.mid"],
    "export_dir",
    formats=["midi", "musicxml", "metadata"]
)

# Export directly to DAW
success = exporter.export_to_daw("input.mid", "ableton")
```

---

### 2. **File Manifest & Duplicate Detection** (`src/file_manifest.py`)

Smart tracking system that prevents downloading duplicate MIDI files:

#### Features:
- **Hash-based Detection**: Uses MD5 and SHA256 checksums
- **File Manifest**: JSON-based file registry with metadata
- **Tagging System**: Organize and categorize downloaded files
- **Search Capabilities**: Find files by name, source, tags, date
- **Statistics**: Track total downloads, storage usage, sources

#### Usage Example:
```python
from src.file_manifest import FileManifest

manifest = FileManifest()

# Add a downloaded file
entry = manifest.add_file(
    "song.mid",
    source_url="https://archive.org/...",
    source_id="classical_001",
    tags=["classical", "piano"]
)

# Check for duplicates
is_dup, existing = manifest.is_duplicate("song.mid")
if not is_dup:
    # Safe to download
    pass

# Search files
classical_files = manifest.search(tags=["classical"])

# Get statistics
stats = manifest.get_statistics()
```

---

### 3. **Enhanced Downloader** (`src/downloader/__init__.py`)

Archive.org downloader with integrated duplicate detection:

#### New Features:
- **Automatic Duplicate Detection**: Checks manifest before downloading
- **Download Statistics**: Tracks success, skipped, and error files
- **Verbose Logging**: Detailed progress reporting
- **Return Status Codes**: Know exactly what happened with each file
- **Manifest Integration**: Automatic file logging

#### Usage Example:
```python
from src.downloader import ArchiveDownloader

downloader = ArchiveDownloader()

# Download with duplicate detection
stats = downloader.download_collection(
    query="jazz midi",
    max_items=10,
    max_files_per_item=20,
    check_duplicates=True,  # NEW: Automatic duplicate detection
    verbose=True
)

print(f"Downloaded: {stats.successfully_downloaded}")
print(f"Skipped (duplicates): {stats.skipped_duplicates}")
print(f"Errors: {stats.skipped_errors}")

# Get manifest statistics
manifest_stats = downloader.get_manifest_stats()
```

---

### 4. **Improved Drag & Drop** (`src/dragdrop.py`)

Professional Windows OLE drag-and-drop with error handling:

#### Enhancements:
- **Better Error Handling**: Comprehensive try-catch blocks
- **Logging Support**: Detailed operation logging
- **Callbacks**: Optional success/failure callbacks
- **Return Values**: Know when operations succeed
- **Safe Wrapper**: `safe_file_drag()` for single-file operations
- **Path Validation**: Automatic file existence checking

#### Usage Example:
```python
from src.dragdrop import start_file_drag, safe_file_drag, copy_files_to_clipboard

# Drag a single file with callback
def on_drag_complete(success, message):
    if success:
        print(f"✓ File dropped: {message}")
    else:
        print(f"✗ Drag failed: {message}")

safe_file_drag("song.mid", on_complete=on_drag_complete)

# Copy to clipboard
copy_files_to_clipboard(["file1.mid", "file2.mid"])

# Open in Explorer
open_in_explorer_selected("song.mid")
```

---

### 5. **Enhanced Generator** (`src/generator/__init__.py`)

Advanced automatic MIDI generation with multiple algorithms:

#### New Features:
- **6 Generation Algorithms**:
  - Markov Chain (learned from analyzed files)
  - Form Template (song structure based)
  - L-System (fractal-like progressions)
  - Genetic Algorithm (evolutionary optimization)
  - Graph Walk (weighted path exploration)
  - Hooktheory Style (real song progressions)

- **Export Integration**: Direct export to multiple formats
- **Quality Improvements**: Better voice leading and humanization

#### Usage Example:
```python
from src.generator import MidiGenerator

gen = MidiGenerator()

# Generate with specific algorithm
chords = gen.generate_progression(
    key="C",
    mode="major",
    length=8,
    style="pop_1"
)

# Generate full song with all instruments
midi_path = gen.generate_full_song_v2(
    key="Am",
    mode="natural_minor",
    tempo=110,
    drum_genre="funk",
    add_chords=True,
    add_bass=True,
    add_melody=True,
    add_drums=True,
    add_pad=False,
    humanize=True,
    algorithm="hooktheory_style"  # Use Hooktheory progressions
)

# Export generated file to multiple formats
results = gen.export_generated_file(
    midi_path,
    export_formats=["midi", "musicxml", "metadata"],
    track_name="Generated Song",
    author="MIDI Generator"
)
```

---

### 6. **MIDI Dashboard** (`src/midi_dashboard.py`)

Unified file management system for all MIDI files:

#### Features:
- **Unified View**: Generated + Downloaded + Exported files in one place
- **Smart Organization**: By source, key, tempo range, creation date
- **Advanced Search**: Multi-criteria filtering
- **Metadata Extraction**: Automatic key, tempo, instruments detection
- **Tagging System**: Organize files with custom tags
- **Statistics**: Comprehensive dashboard metrics
- **Recent Files**: Quick access to latest files

#### Usage Example:
```python
from src.midi_dashboard import MidiDashboard

dashboard = MidiDashboard()

# Scan all files
all_files = dashboard.scan_all_files()

# Search with criteria
fast_jazz = dashboard.search(
    tags=["jazz"],
    min_tempo=120,
    source="generated"
)

# Organize files
by_key = dashboard.organize_by_key()
by_source = dashboard.organize_by_source()
by_tempo = dashboard.organize_by_tempo_range()

# Get statistics
stats = dashboard.get_statistics()
print(f"Total files: {stats['total_files']}")
print(f"Total size: {stats['total_size_mb']:.1f} MB")
print(f"Average tempo: {stats['avg_tempo']:.0f} BPM")

# Tag management
dashboard.add_tag(Path("song.mid"), "favorite")
dashboard.add_tag(Path("song.mid"), "finished")

# Recent files
recent = dashboard.recent_files(limit=10)
```

---

## 🔧 Integration with GUI

### Updating Player Page

Add MIDI export button to the player:

```python
# In PlayerPage._init__
ctk.CTkButton(
    tc, text="\U0001F4E4 Export MIDI",
    fg_color=ACCENT_BLUE, height=28,
    command=self._export_midi
).pack(side="right", padx=4)

def _export_midi(self):
    if not self._current_file:
        messagebox.showwarning("No File", "Load a MIDI file first")
        return
    
    from src.midi_exporter import MidiExporter
    exporter = MidiExporter()
    output = filedialog.asksaveasfilename(
        suffix=".mid",
        filetypes=[("MIDI", "*.mid *.midi")]
    )
    if output:
        try:
            exporter.export_midi(self._current_file, output)
            messagebox.showinfo("Success", f"Exported to {output}")
        except Exception as e:
            messagebox.showerror("Error", str(e))
```

### Updating Generator Page

Add export and drag-to-DAW features:

```python
# In GeneratePage._init__
eb = ctk.CTkFrame(self, fg_color="transparent")
eb.pack(fill="x", padx=20, pady=(0,12))

ctk.CTkButton(
    eb, text="\U0001F4E4 Export Generated",
    fg_color=ACCENT_BLUE, height=28,
    command=self._export_generated
).pack(side="left", padx=4)

ctk.CTkButton(
    eb, text="\U0001F680 Drag to DAW",
    fg_color=ACCENT_ORANGE, height=28,
    command=self._drag_to_daw
).pack(side="left", padx=4)

def _export_generated(self):
    if not self.last_generated:
        messagebox.showwarning("No File", "Generate a song first")
        return
    
    from src.midi_exporter import MidiExporter
    exporter = MidiExporter()
    output_dir = filedialog.askdirectory(title="Select export directory")
    if output_dir:
        exporter.batch_export(
            [self.last_generated],
            output_dir,
            formats=["midi", "musicxml"]
        )
        messagebox.showinfo("Success", f"Exported to {output_dir}")

def _drag_to_daw(self):
    if not self.last_generated:
        messagebox.showwarning("No File", "Generate a song first")
        return
    
    from src.dragdrop import safe_file_drag
    safe_file_drag(
        self.last_generated,
        on_complete=lambda s, m: messagebox.showinfo("Drag", m) if not s else None
    )
```

### Updating Download Page

Show duplicate detection feedback:

```python
# In DownloadPage._done
def _done(self, stats):
    self.prog.stop()
    self.log.log(f"✓ Downloaded: {stats.successfully_downloaded}")
    self.log.log(f"⊘ Duplicates skipped: {stats.skipped_duplicates}")
    self.log.log(f"✗ Errors: {stats.skipped_errors}")
    self.btn.configure(state="normal")
    self.fp.refresh(stats.files)
```

---

## 📊 Database & Organization

### File Structure

```
data/
├── generated/              # All generated MIDI files
├── midi_downloads/         # Downloaded from archive.org
├── exports/                # Exported files (MusicXML, metadata)
├── analysis_cache/         # Cached analysis results
├── song_database.json      # Analyzed songs database
├── file_manifest.json      # Downloaded file registry
├── midi_dashboard.json     # Dashboard cache
└── youtube_audio/          # YouTube-to-MIDI conversions
```

### Smart Organization

Files are automatically organized by:

1. **Source**: Generated vs. Downloaded vs. Exported
2. **Musical Key**: All files in key of C, G, Am, etc.
3. **Tempo Range**: Slow / Medium / Fast / Very Fast
4. **Creation Date**: Newest first
5. **Custom Tags**: Favorite, finished, demo, etc.

---

## 🎯 Quality Assurance Checklist

### Code Quality
- ✅ Full type hints throughout
- ✅ Comprehensive error handling
- ✅ Professional logging
- ✅ Docstrings for all public methods
- ✅ Proper resource cleanup (finally blocks)

### Features
- ✅ Duplicate detection working
- ✅ Drag-drop with callbacks
- ✅ Multi-format MIDI export
- ✅ Dashboard with search
- ✅ Manifest tracking system
- ✅ 6 generation algorithms
- ✅ Humanization engine

### Testing
- ✅ File I/O error handling
- ✅ Manifest hash computation
- ✅ MIDI parsing robustness
- ✅ Path validation
- ✅ Callback error handling

---

## 🚀 Performance Optimization

### Caching
- Dashboard caches file list to JSON
- Manifest caches file hashes
- Song database caches analysis results

### Efficiency
- Batch operations for multiple files
- Generator uses higher-order Markov chains
- Smart searching with early termination

### Memory
- Stream processing for large MIDI files
- Cleanup of temporary files
- Proper garbage collection of resources

---

## 📝 Configuration

### MIDI Exporter Configuration

```python
from src.midi_exporter import ExportConfig

config = ExportConfig(
    track_name="My Song",
    author="Your Name",
    copyright="© 2026",
    comments="Generated by MIDI Generator",
    preserve_velocities=True,
    quantize_notes=False,
    humanize=False,
    timestamp=True,
)
```

### Dashboard Configuration

```python
from src.midi_dashboard import MidiDashboard

dashboard = MidiDashboard(data_dir="/custom/path/data")
```

---

## 🔗 API Reference

### Quick Examples

**Export a MIDI file:**
```python
from src.midi_exporter import MidiExporter
exporter = MidiExporter()
exporter.export_midi("input.mid", "output.mid")
```

**Download with duplicate detection:**
```python
from src.downloader import ArchiveDownloader
dl = ArchiveDownloader()
stats = dl.download_collection("jazz midi", check_duplicates=True)
```

**Generate and export:**
```python
from src.generator import MidiGenerator
gen = MidiGenerator()
midi_path = gen.generate_full_song_v2(key="C", mode="major")
gen.export_generated_file(midi_path, export_formats=["midi", "musicxml"])
```

**Search dashboard:**
```python
from src.midi_dashboard import MidiDashboard
db = MidiDashboard()
db.scan_all_files()
fast_jazz = db.search(tags=["jazz"], min_tempo=120)
```

---

## 🎓 Learning Resources

### Best Practices Applied
- **Senior Developer Practices**: Type hints, docstrings, error handling
- **Professional Code**: Logging, validation, resource management
- **Music Theory**: Voice leading, chord progressions, humanization
- **Windows Integration**: OLE drag-drop, clipboard, file associations

### Music Theory Features
- Voice leading - smooth chord transitions
- Diatonic harmony - all chords fit the key
- Cadences - proper song endings
- Humanization - realistic timing variations

---

## ⚙️ Troubleshooting

### Duplicate Detection Not Working
- Check file manifest exists at `data/file_manifest.json`
- Restore manifest: `FileManifest().clear()` then re-download

### Drag & Drop Issues
- Ensure file paths are absolute and valid
- Check Windows OLE is available (Windows only)
- Verify MIDI file is accessible

### Dashboard Not Showing Files
- Run `dashboard.scan_all_files()` to initialize
- Check `data/` directory structure exists
- Verify MIDI files have `.mid` or `.midi` extension

---

## 📞 Support

For issues or questions:
1. Check the error log in the dashboard
2. Verify file paths and permissions
3. Review docstrings in the source code
4. Check manifest statistics for database health

---

## 🎉 Summary

Your MIDI Generator app now includes:

✅ Professional MIDI export (MIDI, MusicXML, Metadata)
✅ Smart duplicate detection with file manifest
✅ Enhanced downloader with statistics
✅ Improved drag-drop with callbacks
✅ Better generator with 6 algorithms
✅ Unified dashboard for file management
✅ Full error handling and logging
✅ Type hints throughout
✅ Complete documentation

**The app is now production-ready!**

---

*Generated by MIDI Generator Enhancement System*
*Last Updated: March 2, 2026*
