# 🎵 MIDI Generator

AI-powered MIDI generator that downloads MIDI files from archive.org, studies them, separates instruments, learns music theory, generates chord progressions, and converts YouTube audio to MIDI.

## Features

- **Archive.org Downloader** — Search & download MIDI files from the Internet Archive
- **MIDI Analyzer** — Parse MIDI files, separate instruments, detect key/tempo/chords
- **Music Theory Engine** — Scales, diatonic chords, voice leading, common progressions
- **Markov Chain Generator** — Learn chord transitions from analyzed files, generate new progressions
- **YouTube → MIDI** — Download YouTube audio and convert to MIDI using Spotify's Basic Pitch neural network
- **Instrument Separation** — Split MIDI into bass/harmony/melody tracks by pitch range

## Installation

```bash
cd midi-generator
pip install -r requirements.txt
```

For YouTube support, also ensure `ffmpeg` is installed:
```bash
# Windows (chocolatey)
choco install ffmpeg

# Or download from https://ffmpeg.org/download.html
```

## Quick Start

### Launch the GUI (Bunifu-style dashboard)
```bash
python -m src.gui
```

### Full Autopilot (download -> learn -> generate)
```bash
python -m src.cli autopilot --query "classical midi" --key G --mode major --tempo 100
```

### 1. Download MIDI files from archive.org
```bash
python -m src.cli download --query "midi files" --max-items 5
python -m src.cli download --query "classical piano midi" --max-items 10
python -m src.cli download --query "jazz midi" --max-files 30
```

### 2. Analyze a MIDI file
```bash
python -m src.cli analyze path/to/file.mid
python -m src.cli analyze path/to/file.mid --export-instruments
```

### 3. Train the generator
```bash
python -m src.cli learn
python -m src.cli learn --source ./my_midi_collection/
```

### 4. Generate chord progressions
```bash
python -m src.cli generate --key C --mode major --style pop_1
python -m src.cli generate --key Am --mode natural_minor --length 16 --tempo 90
python -m src.cli generate --key G --full-song --output my_song
```

### 5. Convert YouTube to MIDI
```bash
python -m src.cli youtube "https://www.youtube.com/watch?v=VIDEO_ID"
python -m src.cli youtube "https://www.youtube.com/watch?v=VIDEO_ID" --separate
```

### 6. Explore music theory
```bash
python -m src.cli theory --key C --mode major
python -m src.cli theory --key A --mode natural_minor
python -m src.cli theory --key D --mode dorian
```

## Available Progression Styles

| Style | Progression | Example (C major) |
|---|---|---|
| `pop_1` | I – V – vi – IV | C → G → Am → F |
| `pop_2` | I – IV – V – IV | C → F → G → F |
| `blues_12` | 12-bar blues | C C C C F F C C G F C G |
| `jazz_251` | ii – V – I | Dm → G → C |
| `andalusian` | vi – V – IV – III | Am → G → F → Em |
| `canon` | Pachelbel's Canon | C → G → Am → Em → F → C → F → G |
| `50s` | I – vi – IV – V | C → Am → F → G |
| `sad` | vi – IV – I – V | Am → F → C → G |
| `epic` | I – IV – vi – V | C → F → Am → G |

## Project Structure

```
midi-generator/
├── src/
│   ├── cli.py              # Command-line interface
│   ├── downloader/         # Archive.org MIDI downloader
│   ├── analyzer/           # MIDI parsing, instrument separation, chord detection
│   ├── theory/             # Music theory engine (scales, chords, progressions)
│   ├── generator/          # Markov chain chord generator + MIDI writer
│   └── youtube/            # YouTube downloader + Basic Pitch audio-to-MIDI
├── data/
│   ├── midi_downloads/     # Downloaded MIDI files
│   ├── youtube_audio/      # Downloaded YouTube audio
│   ├── generated/          # Generated MIDI output
│   └── analysis_cache/     # Cached analyses + trained model
├── requirements.txt
└── README.md
```

## How It Works

1. **Download**: Queries archive.org search API, finds MIDI files in collections, downloads them
2. **Analyze**: Uses `pretty_midi` to extract instruments, tempo, time signature; Krumhansl-Schmuckler algorithm for key detection; sliding window chord identification
3. **Learn**: Builds a first-order Markov chain of chord-to-chord transitions from all analyzed files
4. **Generate**: Samples the Markov chain (or uses built-in theory templates) to create progressions, renders with piano + walking bass using voice leading
5. **YouTube**: Downloads audio via `yt-dlp`, runs Spotify's Basic Pitch neural network for polyphonic audio-to-MIDI, separates by pitch range
