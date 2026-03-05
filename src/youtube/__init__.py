"""YouTube audio downloader and audio-to-MIDI converter using librosa."""
import subprocess
import shutil
import os
from pathlib import Path
from typing import Optional

import numpy as np

AUDIO_DIR = Path(__file__).resolve().parents[2] / "data" / "youtube_audio"
GENERATED_DIR = Path(__file__).resolve().parents[2] / "data" / "generated"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
GENERATED_DIR.mkdir(parents=True, exist_ok=True)


def _find_ffmpeg() -> Optional[str]:
    """Find ffmpeg: system PATH first, then imageio-ffmpeg bundled binary."""
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


class YouTubeDownloader:
    """Download audio from YouTube using yt-dlp as a Python library."""

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = Path(output_dir) if output_dir else AUDIO_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)
        try:
            import yt_dlp  # noqa: F401
        except ImportError:
            raise RuntimeError(
                "yt-dlp not installed. Install with: pip install yt-dlp"
            )

    def download(self, url: str, filename: Optional[str] = None) -> Path:
        """Download audio from a YouTube URL as WAV."""
        import yt_dlp

        if filename is None:
            output_template = str(self.output_dir / "%(title)s.%(ext)s")
        else:
            output_template = str(self.output_dir / f"{filename}.%(ext)s")

        ffmpeg_path = _find_ffmpeg()

        # Always download raw first — no yt-dlp postprocessor (needs ffprobe)
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": output_template,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
        }

        print(f"[youtube] Downloading: {url}")
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
        except Exception as e:
            raise RuntimeError(f"yt-dlp download failed: {e}")

        # Find the most recent audio file
        audio_exts = ("*.wav", "*.webm", "*.m4a", "*.mp3",
                      "*.ogg", "*.opus", "*.mp4")
        candidates = []
        for ext in audio_exts:
            candidates.extend(self.output_dir.glob(ext))
        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)

        if not candidates:
            raise FileNotFoundError("No audio file found after download")

        src = candidates[0]

        # Convert to WAV if needed
        if src.suffix != ".wav":
            wav_path = src.with_suffix(".wav")
            if ffmpeg_path:
                print(f"[youtube] Converting {src.suffix} -> .wav via ffmpeg")
                result = subprocess.run(
                    [ffmpeg_path, "-y", "-i", str(src), str(wav_path)],
                    capture_output=True, timeout=120)
                if wav_path.exists() and wav_path.stat().st_size > 0:
                    src = wav_path
                else:
                    print(f"[youtube] ffmpeg conversion failed: {result.stderr[:200]}")
            else:
                print(f"[youtube] No ffmpeg — passing raw {src.suffix} to librosa")

        print(f"[youtube] Ready: {src.name}")
        return src


class AudioToMidi:
    """Convert audio files to MIDI using librosa pitch/onset detection."""

    def convert(self, audio_path: str | Path,
                output_path: Optional[str | Path] = None,
                hop_length: int = 512,
                min_note_length: float = 0.05) -> Path:
        """Convert audio to MIDI via onset detection + pitch tracking."""
        import librosa
        import pretty_midi

        audio_path = Path(audio_path)
        if output_path is None:
            output_path = GENERATED_DIR / f"{audio_path.stem}_converted.mid"
        else:
            output_path = Path(output_path)

        print(f"[audio2midi] Loading: {audio_path.name}")
        y, sr = librosa.load(str(audio_path), sr=22050, mono=True)
        duration = librosa.get_duration(y=y, sr=sr)
        print(f"[audio2midi] Duration: {duration:.1f}s, SR: {sr}")

        # Detect onsets
        print("[audio2midi] Detecting onsets...")
        onset_frames = librosa.onset.onset_detect(
            y=y, sr=sr, hop_length=hop_length,
            backtrack=True, units="frames"
        )
        onset_times = librosa.frames_to_time(onset_frames, sr=sr,
                                              hop_length=hop_length)

        # Track pitch using pYIN (probabilistic YIN)
        print("[audio2midi] Tracking pitch with pYIN...")
        f0, voiced_flag, voiced_prob = librosa.pyin(
            y, fmin=librosa.note_to_hz("C2"),
            fmax=librosa.note_to_hz("C7"),
            sr=sr, hop_length=hop_length,
        )
        times = librosa.times_like(f0, sr=sr, hop_length=hop_length)

        # Also do harmonic/percussive separation for better results
        print("[audio2midi] Separating harmonic/percussive...")
        y_harmonic, y_percussive = librosa.effects.hpss(y)

        # Chromagram for chord-level information
        chroma = librosa.feature.chroma_cqt(
            y=y_harmonic, sr=sr, hop_length=hop_length
        )

        # Build MIDI from detected notes
        print("[audio2midi] Building MIDI...")
        pm = pretty_midi.PrettyMIDI()
        melody_inst = pretty_midi.Instrument(program=0, name="Melody")
        chord_inst = pretty_midi.Instrument(program=0, name="Chords")

        # Melody track from pitch tracking
        current_note = None
        note_start = 0.0
        for i, (t, freq, voiced) in enumerate(zip(times, f0, voiced_flag)):
            if voiced and not np.isnan(freq) and freq > 0:
                midi_note = int(round(librosa.hz_to_midi(freq)))
                midi_note = max(0, min(127, midi_note))

                if current_note is None:
                    current_note = midi_note
                    note_start = t
                elif abs(midi_note - current_note) > 1:
                    # Pitch changed — end current note, start new
                    if t - note_start >= min_note_length:
                        melody_inst.notes.append(pretty_midi.Note(
                            velocity=80, pitch=current_note,
                            start=note_start, end=t,
                        ))
                    current_note = midi_note
                    note_start = t
            else:
                if current_note is not None:
                    end_t = t
                    if end_t - note_start >= min_note_length:
                        melody_inst.notes.append(pretty_midi.Note(
                            velocity=80, pitch=current_note,
                            start=note_start, end=end_t,
                        ))
                    current_note = None

        # Flush last note
        if current_note is not None and len(times) > 0 and times[-1] - note_start >= min_note_length:
            melody_inst.notes.append(pretty_midi.Note(
                velocity=80, pitch=current_note,
                start=note_start, end=float(times[-1]),
            ))

        # Chord track from chromagram — sample every beat
        tempo_est = librosa.feature.tempo(y=y, sr=sr)[0]
        beat_dur = 60.0 / max(tempo_est, 60)
        chroma_times = librosa.times_like(chroma, sr=sr, hop_length=hop_length)

        t = 0.0
        while t < duration - beat_dur:
            # Find the chroma frame closest to this time
            idx = np.argmin(np.abs(chroma_times - t))
            frame = chroma[:, idx]

            # Pick top 3 pitch classes as a chord
            top_pcs = np.argsort(frame)[-3:]
            for pc in top_pcs:
                midi_note = int(pc) + 48  # octave 3
                chord_inst.notes.append(pretty_midi.Note(
                    velocity=60, pitch=midi_note,
                    start=t, end=t + beat_dur * 2 - 0.02,
                ))
            t += beat_dur * 2

        pm.instruments.append(melody_inst)
        pm.instruments.append(chord_inst)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        pm.write(str(output_path))
        total_notes = len(melody_inst.notes) + len(chord_inst.notes)
        print(f"[audio2midi] Saved MIDI: {output_path}")
        print(f"[audio2midi] Melody notes: {len(melody_inst.notes)}, "
              f"Chord notes: {len(chord_inst.notes)}")
        return output_path

    def convert_with_instrument_separation(
        self, audio_path: str | Path,
        output_dir: Optional[str | Path] = None
    ) -> dict[str, Path]:
        """Convert audio to MIDI, then separate by pitch range."""
        import pretty_midi

        midi_path = self.convert(audio_path)
        pm = pretty_midi.PrettyMIDI(str(midi_path))

        if output_dir is None:
            output_dir = GENERATED_DIR
        output_dir = Path(output_dir)

        results = {}
        all_notes = []
        for inst in pm.instruments:
            all_notes.extend(inst.notes)

        if not all_notes:
            return {"full": midi_path}

        bass_notes = [n for n in all_notes if n.pitch < 48]
        mid_notes = [n for n in all_notes if 48 <= n.pitch < 72]
        high_notes = [n for n in all_notes if n.pitch >= 72]

        stem = Path(audio_path).stem
        for label, notes, program in [
            ("bass", bass_notes, 32),
            ("harmony", mid_notes, 0),
            ("melody", high_notes, 0),
        ]:
            if notes:
                try:
                    est_tempo = pm.estimate_tempo()
                except ValueError:
                    est_tempo = 120
                new_pm = pretty_midi.PrettyMIDI(initial_tempo=est_tempo)
                inst = pretty_midi.Instrument(program=program, name=label)
                inst.notes = notes
                new_pm.instruments.append(inst)
                path = output_dir / f"{stem}_{label}.mid"
                new_pm.write(str(path))
                results[label] = path
                print(f"[audio2midi] Separated {label}: {len(notes)} notes -> {path}")

        results["full"] = midi_path
        return results


class YouTubeMidiPipeline:
    """End-to-end: YouTube URL -> Audio -> MIDI -> Analysis."""

    def __init__(self):
        self.downloader = YouTubeDownloader()
        self.converter = AudioToMidi()

    def process(self, url: str, separate: bool = True) -> dict:
        """Download YouTube video and convert to MIDI."""
        audio_path = self.downloader.download(url)

        if separate:
            midi_paths = self.converter.convert_with_instrument_separation(audio_path)
        else:
            midi_path = self.converter.convert(audio_path)
            midi_paths = {"full": midi_path}

        from ..analyzer import MidiAnalyzer
        analyzer = MidiAnalyzer()
        analyses = {}
        for label, path in midi_paths.items():
            try:
                analyses[label] = analyzer.analyze(path)
            except Exception as e:
                print(f"[pipeline] Analysis failed for {label}: {e}")

        return {
            "audio_path": str(audio_path),
            "midi_paths": {k: str(v) for k, v in midi_paths.items()},
            "analyses": analyses,
        }
