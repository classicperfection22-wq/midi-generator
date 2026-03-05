"""
MIDI Playback Engine — plays through a user-selected MIDI port.
Only sends to ONE port at a time (the one selected in the UI).
"""
import time
import threading
from pathlib import Path
from typing import Optional, Callable

import mido


class MidiPlayer:
    """Real-time MIDI player that outputs to a single selected port."""

    def __init__(self, port_name: Optional[str] = None):
        self._port = None
        self._port_name: Optional[str] = None
        self._thread: Optional[threading.Thread] = None
        self._playing = False
        self._paused = False
        self._position = 0.0
        self._duration = 0.0
        self._on_progress: Optional[Callable] = None
        self._on_finish: Optional[Callable] = None
        self._current_file: Optional[str] = None
        if port_name:
            self.set_port(port_name)

    def set_port(self, port_name: str):
        """Switch output to a different MIDI port. Stops playback first."""
        if port_name == self._port_name and self._port is not None:
            return
        self.stop()
        if self._port:
            try:
                self._port.close()
            except Exception:
                pass
            self._port = None
        self._port_name = port_name
        try:
            self._port = mido.open_output(port_name)
        except Exception as e:
            print(f"[playback] Cannot open '{port_name}': {e}")
            self._port = None

    @property
    def is_playing(self) -> bool:
        return self._playing and not self._paused

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def port_name(self) -> Optional[str]:
        return self._port_name

    def play(self, filepath: str,
             on_progress: Optional[Callable] = None,
             on_finish: Optional[Callable] = None):
        """Play a MIDI file through the selected port only."""
        self.stop()
        if not self._port:
            print("[playback] No port open — call set_port() first")
            if on_finish:
                on_finish()
            return
        self._current_file = filepath
        self._on_progress = on_progress
        self._on_finish = on_finish
        try:
            mid = mido.MidiFile(filepath)
        except Exception as e:
            print(f"[playback] Cannot open MIDI file: {e}")
            if on_finish:
                on_finish()
            return
        self._playing = True
        self._paused = False
        self._position = 0.0
        self._duration = mid.length
        self._thread = threading.Thread(target=self._loop,
                                         args=(mid,), daemon=True)
        self._thread.start()

    def _loop(self, mid: mido.MidiFile):
        start = time.time()
        try:
            for msg in mid.play():
                if not self._playing:
                    break
                while self._paused:
                    time.sleep(0.05)
                    if not self._playing:
                        break
                if not self._playing:
                    break
                if not msg.is_meta and self._port:
                    self._port.send(msg)
                self._position = time.time() - start
                if self._on_progress:
                    self._on_progress(self._position, self._duration)
        except Exception as e:
            print(f"[playback] {e}")
        finally:
            self._all_off()
            self._playing = False
            self._paused = False
            if self._on_finish:
                self._on_finish()

    def pause(self):
        if self._playing:
            self._paused = True
            self._all_off()

    def resume(self):
        self._paused = False

    def stop(self):
        self._playing = False
        self._paused = False
        self._all_off()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _all_off(self):
        if self._port:
            for ch in range(16):
                try:
                    self._port.send(mido.Message("control_change",
                                                  channel=ch, control=123, value=0))
                except Exception:
                    pass

    def close(self):
        self.stop()
        if self._port:
            try:
                self._port.close()
            except Exception:
                pass
            self._port = None

    @staticmethod
    def get_available_ports() -> list[str]:
        return mido.get_output_names()
