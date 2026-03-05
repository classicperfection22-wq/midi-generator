"""
Singleton live MIDI output using the Windows MIDI API (winmm.dll).
No extra packages needed — pure ctypes.  Auto-opens the MIDI Mapper
which routes to the Windows GS Wavetable Synth by default.

Usage:
    from src.midi_live import get_midi, list_output_devices, open_device
    m = get_midi()
    if m:
        m.play_note(60)              # single note
        m.play_chord([60,64,67])     # chord
        m.program_change(25, ch=0)   # switch instrument on channel 0

    devices = list_output_devices()  # [(0, "Microsoft GS Wavetable Synth"), ...]
    open_device(1)                   # switch live output to device index 1
"""
import ctypes
import threading
import time as _time

try:
    _winmm = ctypes.windll.winmm
except Exception:
    _winmm = None


# ── Device enumeration helper struct (midiOutGetDevCapsA) ────────────────────

class _MIDIOUTCAPSA(ctypes.Structure):
    _fields_ = [
        ("wMid",           ctypes.c_ushort),
        ("wPid",           ctypes.c_ushort),
        ("vDriverVersion", ctypes.c_uint),
        ("szPname",        ctypes.c_char * 32),
        ("wTechnology",    ctypes.c_ushort),
        ("wVoices",        ctypes.c_ushort),
        ("wNotes",         ctypes.c_ushort),
        ("wChannelMask",   ctypes.c_ushort),
        ("dwSupport",      ctypes.c_ulong),
    ]


def list_output_devices() -> list[tuple[int, str]]:
    """Return list of (device_index, device_name) for all MIDI output ports."""
    if _winmm is None:
        return []
    try:
        num = _winmm.midiOutGetNumDevs()
        devices: list[tuple[int, str]] = []
        for i in range(num):
            caps = _MIDIOUTCAPSA()
            ret = _winmm.midiOutGetDevCapsA(
                ctypes.c_uint(i), ctypes.byref(caps), ctypes.sizeof(caps))
            if ret == 0:
                name = caps.szPname.decode("mbcs", errors="replace").rstrip("\x00").strip()
                devices.append((i, name))
        return devices
    except Exception:
        return []


class _WinMidi:
    """Thin wrapper around midiOut* Windows API functions."""

    def __init__(self, device_idx: int = 0xFFFFFFFF):
        self._hmo = ctypes.c_ulong(0)
        self._ready = False
        self._device_idx = device_idx
        if _winmm is None:
            return
        self._open(device_idx)

    def _open(self, device_idx: int) -> bool:
        """Open a MIDI output device. Falls back to device 0 if MIDI_MAPPER fails."""
        candidates = [ctypes.c_uint(device_idx)]
        if device_idx == 0xFFFFFFFF:
            candidates.append(ctypes.c_uint(0))  # fallback to first real device
        for dev in candidates:
            ret = _winmm.midiOutOpen(ctypes.byref(self._hmo), dev, 0, 0, 0)
            if ret == 0:
                self._ready = True
                return True
        return False

    # ── Low-level helpers ────────────────────────────────────

    def _send(self, status: int, d1: int, d2: int):
        if not self._ready:
            return
        msg = ctypes.c_ulong((d2 << 16) | (d1 << 8) | status)
        _winmm.midiOutShortMsg(self._hmo, msg)

    # ── Public API ───────────────────────────────────────────

    def note_on(self, pitch: int, velocity: int = 80, channel: int = 0):
        self._send(0x90 | (channel & 0xF), pitch & 0x7F, velocity & 0x7F)

    def note_off(self, pitch: int, channel: int = 0):
        self._send(0x80 | (channel & 0xF), pitch & 0x7F, 0)

    def program_change(self, program: int, channel: int = 0):
        """Send a GM program change (instrument select). program=0–127."""
        self._send(0xC0 | (channel & 0xF), program & 0x7F, 0)

    def play_note(self, pitch: int, velocity: int = 80,
                  duration: float = 0.4, channel: int = 0):
        """Play a single note for `duration` seconds (non-blocking)."""
        def _go():
            self.note_on(pitch, velocity, channel)
            _time.sleep(duration)
            self.note_off(pitch, channel)
        threading.Thread(target=_go, daemon=True).start()

    def play_chord(self, notes: list, velocity: int = 80,
                   duration: float = 0.7, channel: int = 0):
        """Play a chord (all notes at once) for `duration` seconds (non-blocking)."""
        def _go():
            for n in notes:
                self.note_on(n, velocity, channel)
            _time.sleep(duration)
            for n in notes:
                self.note_off(n, channel)
        threading.Thread(target=_go, daemon=True).start()

    def all_notes_off(self):
        if not self._ready:
            return
        for ch in range(16):
            self._send(0xB0 | ch, 123, 0)  # CC 123 = All Notes Off

    def switch_device(self, device_idx: int) -> bool:
        """Close current port and re-open on a different device. Returns True on success."""
        if _winmm is None:
            return False
        if self._ready:
            self.all_notes_off()
            _winmm.midiOutClose(self._hmo)
            self._ready = False
        self._hmo = ctypes.c_ulong(0)
        ok = self._open(device_idx)
        self._device_idx = device_idx
        return ok

    def close(self):
        if self._ready:
            self.all_notes_off()
            _winmm.midiOutClose(self._hmo)
            self._ready = False


# ── Singleton ────────────────────────────────────────────────────────────────

_instance: "_WinMidi | None" = None
_init_lock = threading.Lock()


def get_midi() -> "_WinMidi | None":
    """Return the singleton _WinMidi, initializing on first call.
    Returns None if the Windows MIDI API is unavailable."""
    global _instance
    if _instance is None:
        with _init_lock:
            if _instance is None:
                try:
                    obj = _WinMidi()  # opens MIDI_MAPPER by default
                    _instance = obj if obj._ready else None
                except Exception:
                    _instance = None
    return _instance


def open_device(device_idx: int) -> bool:
    """Switch the singleton to a different MIDI output device.
    Returns True on success. Creates the singleton if it doesn't exist yet."""
    global _instance
    with _init_lock:
        try:
            if _instance is None:
                obj = _WinMidi(device_idx)
                _instance = obj if obj._ready else None
                return _instance is not None
            else:
                return _instance.switch_device(device_idx)
        except Exception:
            return False
