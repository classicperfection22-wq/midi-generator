"""
Live MIDI output — send MIDI to a DAW in real-time.
Uses mido + rtmidi to output through a virtual MIDI port
(e.g., loopMIDI) or any available MIDI output.
"""
import time
import threading
from typing import Optional, Callable

import mido
import pretty_midi


class LiveMidiOutput:
    """Stream MIDI data to an external MIDI port for DAW integration."""

    def __init__(self, port_name: Optional[str] = None):
        self._port = None
        self._thread = None
        self._streaming = False
        if port_name:
            self.open(port_name)

    @staticmethod
    def list_ports() -> list[str]:
        return mido.get_output_names()

    def open(self, port_name: str):
        self.close()
        try:
            self._port = mido.open_output(port_name)
        except Exception as e:
            raise RuntimeError(f"Cannot open MIDI port '{port_name}': {e}")

    def close(self):
        self._streaming = False
        if self._port:
            # All notes off
            for ch in range(16):
                self._port.send(mido.Message("control_change",
                                              channel=ch, control=123, value=0))
            self._port.close()
            self._port = None

    def send_note(self, pitch: int, velocity: int = 80,
                  channel: int = 0, duration: float = 0.5):
        """Send a single note (blocking for duration)."""
        if not self._port:
            return
        self._port.send(mido.Message("note_on", note=pitch,
                                      velocity=velocity, channel=channel))
        time.sleep(duration)
        self._port.send(mido.Message("note_off", note=pitch,
                                      velocity=0, channel=channel))

    def stream_midi_file(self, filepath: str,
                         on_note: Optional[Callable] = None):
        """Stream a MIDI file through the port in real-time."""
        self._streaming = True
        mid = mido.MidiFile(filepath)

        def run():
            try:
                for msg in mid.play():
                    if not self._streaming:
                        break
                    if not msg.is_meta and self._port:
                        self._port.send(msg)
                        if on_note and msg.type == "note_on":
                            on_note(msg)
            finally:
                self._streaming = False
                if self._port:
                    for ch in range(16):
                        self._port.send(mido.Message("control_change",
                                                      channel=ch,
                                                      control=123, value=0))

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def stop_stream(self):
        self._streaming = False

    def send_chord(self, notes: list[int], velocity: int = 80,
                   channel: int = 0):
        """Send a chord (note_on for all pitches)."""
        if not self._port:
            return
        for n in notes:
            self._port.send(mido.Message("note_on", note=n,
                                          velocity=velocity, channel=channel))

    def release_chord(self, notes: list[int], channel: int = 0):
        """Release a chord."""
        if not self._port:
            return
        for n in notes:
            self._port.send(mido.Message("note_off", note=n,
                                          velocity=0, channel=channel))
