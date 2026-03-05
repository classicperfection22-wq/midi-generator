"""
MIDI Generator — Dark Dashboard UI
Based on Bunifu Sales Dashboard Dark UI:
  - Full dark charcoal/navy theme
  - Accent colors: pink, orange, green
  - Circle progress indicators, spline charts aesthetic
  - All 13 feature modules integrated
"""
import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
import threading
import sys
import os

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from src.dragdrop import start_file_drag, copy_files_to_clipboard
except Exception:
    def start_file_drag(paths): pass
    def copy_files_to_clipboard(paths): pass

try:
    from src.chord_builder import ChordBuilderPage
    from src.step_sequencer import StepSequencerPage
    from src.arpeggiator import ArpeggiatorPage
    from src.smart_scale import SmartScalePage
    _NEW_PAGES_OK = True
except Exception:
    _NEW_PAGES_OK = False

# ── Dark Palette (from Bunifu Sales Dashboard Dark UI) ──
SIDEBAR_BG   = "#212B34"   # rgb(33,43,52)
DEEP_BG      = "#121C25"   # rgb(18,28,37)
CONTENT_BG   = "#1A242D"   # slightly lighter content area
CARD_BG      = "#212B34"   # cards match sidebar
CARD_INNER   = "#1A242D"   # inner panels
DIVIDER      = "#121C25"
TEXT_HEADING  = "#C0C0C0"  # Silver
TEXT_MUTED    = "#6A7780"  # rgb(106,119,128)
TEXT_BRIGHT   = "#E0E0E0"
HOVER_BLUE   = "#255979"   # rgb(37,89,121)
ACTIVE_BG    = "#121C25"
ACCENT_PINK   = "#95305D"  # rgb(149,48,93)
ACCENT_ORANGE = "#E19B2D"  # rgb(225,155,45)
ACCENT_GREEN  = "#4B926C"  # rgb(75,146,108)
ACCENT_BLUE   = "#2980B9"
ACCENT_RED    = "#C0392B"

FONT          = "Segoe UI"
FONT_HEADING  = "Century Gothic"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


# ═══════════════════════════════════════════════════════
#  Reusable Widgets
# ═══════════════════════════════════════════════════════

class SidebarButton(ctk.CTkButton):
    """Dark nav button — muted text, hover blue tint."""
    def __init__(self, master, text, icon="", command=None, **kw):
        super().__init__(
            master, text=f"  {icon}   {text}",
            font=(FONT, 12), fg_color="transparent",
            hover_color=ACTIVE_BG, text_color=TEXT_MUTED,
            text_color_disabled=TEXT_MUTED,
            anchor="w", height=38, corner_radius=6,
            command=command, **kw)


class StatCard(ctk.CTkFrame):
    """Dark stat card with accent color icon."""
    def __init__(self, master, title, value, icon, color, **kw):
        super().__init__(master, fg_color=CARD_BG, corner_radius=10, **kw)
        icon_lbl = ctk.CTkLabel(self, text=icon, font=(FONT, 26),
                                 text_color=color, width=44)
        icon_lbl.pack(side="left", padx=(14, 6), pady=12)
        info = ctk.CTkFrame(self, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True, pady=8)
        self.val_lbl = ctk.CTkLabel(info, text=str(value),
                                     font=(FONT_HEADING, 20, "bold"),
                                     text_color=TEXT_HEADING, anchor="w")
        self.val_lbl.pack(anchor="w")
        ctk.CTkLabel(info, text=title, font=(FONT, 10),
                     text_color=TEXT_MUTED, anchor="w").pack(anchor="w")

    def set_value(self, v):
        self.val_lbl.configure(text=str(v))


class LogConsole(ctk.CTkTextbox):
    """Dark terminal-style log."""
    def __init__(self, master, **kw):
        kw.setdefault("font", ("Consolas", 11))
        kw.setdefault("fg_color", DEEP_BG)
        kw.setdefault("text_color", ACCENT_GREEN)
        kw.setdefault("corner_radius", 8)
        super().__init__(master, **kw)
        self.configure(state="disabled")

    def log(self, text):
        self.configure(state="normal")
        self.insert("end", text + "\n")
        self.see("end")
        self.configure(state="disabled")
        self.update_idletasks()


class DraggableMidiItem(ctk.CTkFrame):
    """Draggable MIDI file row — drag to a DAW or use the copy button."""
    DRAG_THRESHOLD = 8

    def __init__(self, master, filepath, on_play=None, **kw):
        super().__init__(master, fg_color=CARD_BG, corner_radius=6, height=40, **kw)
        self.filepath = str(filepath)
        self._on_play = on_play
        self.pack_propagate(False)
        p = Path(filepath)
        try:
            sz = f"{p.stat().st_size/1024:.1f} KB"
        except OSError:
            sz = ""
        # Drag handle
        self._handle = ctk.CTkLabel(self, text="\u2630", font=(FONT, 14),
                                     text_color=TEXT_MUTED, width=24, cursor="hand2")
        self._handle.pack(side="left", padx=(8, 2))
        ctk.CTkLabel(self, text="\U0001F3B5", font=(FONT, 12), width=22
                     ).pack(side="left", padx=(0, 4))
        self._name_lbl = ctk.CTkLabel(self, text=p.name, font=(FONT, 11),
                                       text_color=TEXT_BRIGHT, anchor="w")
        self._name_lbl.pack(side="left", fill="x", expand=True)
        # Status indicator (shows "Copied!" on drag)
        self._status = ctk.CTkLabel(self, text="", font=(FONT, 9, "bold"),
                                     text_color=ACCENT_GREEN, width=50)
        self._status.pack(side="right", padx=2)
        ctk.CTkLabel(self, text=sz, font=(FONT, 9),
                     text_color=TEXT_MUTED, width=55
                     ).pack(side="right", padx=2)
        # Open folder button
        ctk.CTkButton(self, text="\U0001F4C2", width=28, height=24,
                      fg_color="transparent", hover_color=ACTIVE_BG,
                      text_color=TEXT_MUTED, corner_radius=4,
                      font=(FONT, 12),
                      command=lambda: os.startfile(str(p.parent))
                      ).pack(side="right", padx=2)
        # Copy button
        ctk.CTkButton(self, text="\U0001F4CB", width=28, height=24,
                      fg_color="transparent", hover_color=ACTIVE_BG,
                      text_color=TEXT_MUTED, corner_radius=4,
                      font=(FONT, 12),
                      command=self._copy_to_clipboard
                      ).pack(side="right", padx=2)

        # Bind drag events on the frame AND handle
        self._sx = self._sy = 0
        self._dragging = False
        for w in (self, self._handle, self._name_lbl):
            w.bind("<ButtonPress-1>", self._press)
            w.bind("<B1-Motion>", self._motion)
            w.bind("<ButtonRelease-1>", self._release)

    def _copy_to_clipboard(self):
        try:
            copy_files_to_clipboard([self.filepath])
            self._flash_status("Copied!")
        except Exception:
            pass

    def _flash_status(self, text, color=None):
        self._status.configure(text=text,
                               text_color=color or ACCENT_GREEN)
        self.after(2000, lambda: self._status.configure(text=""))

    def _press(self, e):
        self._sx, self._sy = e.x_root, e.y_root
        self._dragging = False
        self.configure(fg_color=ACTIVE_BG)

    def _motion(self, e):
        if self._dragging:
            return
        if abs(e.x_root - self._sx) > self.DRAG_THRESHOLD or \
           abs(e.y_root - self._sy) > self.DRAG_THRESHOLD:
            self._dragging = True
            self._status.configure(text="⠿", text_color=ACCENT_ORANGE)
            self.update_idletasks()          # flush the indicator before blocking
            try:
                start_file_drag([self.filepath])  # blocks until drop/cancel
            except Exception:
                pass
            self._status.configure(text="")
            self.configure(fg_color=CARD_BG)

    def _release(self, e):
        self._dragging = False
        self.configure(fg_color=CARD_BG)


class MidiFilePanel(ctk.CTkFrame):
    """Scrollable dark file list with drag support."""
    def __init__(self, master, **kw):
        super().__init__(master, fg_color="transparent", **kw)
        hdr = ctk.CTkFrame(self, fg_color="transparent", height=28)
        hdr.pack(fill="x"); hdr.pack_propagate(False)
        ctk.CTkLabel(hdr, text="\U0001F4C1  MIDI Files  (drag to export)",
                     font=(FONT, 11, "bold"), text_color=TEXT_HEADING
                     ).pack(side="left")
        self.cnt = ctk.CTkLabel(hdr, text="0 files", font=(FONT, 9),
                                 text_color=TEXT_MUTED)
        self.cnt.pack(side="right", padx=8)
        ctk.CTkButton(hdr, text="\u21BB", width=50, height=22,
                      fg_color=HOVER_BLUE, font=(FONT, 9, "bold"),
                      corner_radius=4, command=lambda: self.refresh()
                      ).pack(side="right")
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=CARD_INNER,
                                              corner_radius=6)
        self.scroll.pack(fill="both", expand=True, pady=(4, 0))
        self._items, self._paths, self._scan = [], [], None

    def set_directory(self, d):
        self._scan = d; self.refresh()

    def set_files(self, paths):
        self._paths = [str(p) for p in paths]; self._rebuild()

    def add_file(self, p):
        p = str(p)
        if p not in self._paths:
            self._paths.append(p); self._add(p)
            self.cnt.configure(text=f"{len(self._paths)} files")

    def refresh(self):
        if self._scan:
            d = Path(self._scan)
            self._paths = sorted(str(f) for f in d.rglob("*.mid"))
            self._paths += sorted(str(f) for f in d.rglob("*.midi"))
        self._rebuild()

    def _rebuild(self):
        for i in self._items: i.destroy()
        self._items.clear()
        for p in self._paths: self._add(p)
        self.cnt.configure(text=f"{len(self._paths)} files")

    def _add(self, p):
        it = DraggableMidiItem(self.scroll, filepath=p)
        it.pack(fill="x", pady=2, padx=2); self._items.append(it)


# ═══════════════════════════════════════════════════════
#  Pages
# ═══════════════════════════════════════════════════════

class DashboardPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", pady=(0,12))
        row.columnconfigure((0,1,2,3), weight=1)
        self.c_dl = StatCard(row,"Downloaded","0","\U0001F4E5",ACCENT_BLUE)
        self.c_dl.grid(row=0,column=0,padx=(0,6),sticky="ew")
        self.c_an = StatCard(row,"Analyzed","0","\U0001F50D",ACCENT_GREEN)
        self.c_an.grid(row=0,column=1,padx=6,sticky="ew")
        self.c_lr = StatCard(row,"Learned","0","\U0001F4DA",ACCENT_ORANGE)
        self.c_lr.grid(row=0,column=2,padx=6,sticky="ew")
        self.c_gen = StatCard(row,"Generated","0","\U0001F3B5",ACCENT_PINK)
        self.c_gen.grid(row=0,column=3,padx=(6,0),sticky="ew")
        # Quick actions
        qa = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=10)
        qa.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(qa, text="QUICK ACTIONS", font=(FONT_HEADING, 11, "bold"),
                     text_color=TEXT_HEADING).pack(anchor="w", padx=16, pady=(12,8))
        br = ctk.CTkFrame(qa, fg_color="transparent")
        br.pack(fill="x", padx=16, pady=(0,12))
        for txt, col, pg in [
            ("\U0001F4E5 Download", ACCENT_BLUE, "download"),
            ("\U0001F3B9 Generate", ACCENT_GREEN, "generate"),
            ("\U0001F3A5 YouTube", ACCENT_ORANGE, "youtube"),
            ("\U0001F3BC Theory", ACCENT_PINK, "theory"),
            ("\U0001F3B6 Player", HOVER_BLUE, "player"),
            ("\U0001F4CA Database", TEXT_MUTED, "database"),
        ]:
            ctk.CTkButton(br, text=txt, fg_color=col, font=(FONT,11,"bold"),
                          height=34, corner_radius=6, width=110,
                          command=lambda p=pg: app.show_page(p)
                          ).pack(side="left", padx=(0,6))
        # Log
        lc = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=10)
        lc.pack(fill="both", expand=True)
        ctk.CTkLabel(lc, text="ACTIVITY LOG", font=(FONT_HEADING,11,"bold"),
                     text_color=TEXT_HEADING).pack(anchor="w",padx=16,pady=(12,6))
        self.log = LogConsole(lc, height=180)
        self.log.pack(fill="both", expand=True, padx=16, pady=(0,12))
        self.log.log("Welcome to MIDI Generator — Dark Mode")
        self.log.log("Navigate with the sidebar or quick actions above.")


class DownloadPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent"); self.app = app
        card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=10)
        card.pack(fill="both", expand=True)
        
        # Title with tabs for different sources
        title_row = ctk.CTkFrame(card, fg_color="transparent")
        title_row.pack(fill="x", padx=20, pady=(16,0))
        ctk.CTkLabel(title_row, text="\U0001F4E5  DOWNLOAD MIDI FILES",
                     font=(FONT_HEADING,12,"bold"), text_color=TEXT_HEADING
                     ).pack(side="left", anchor="w")
        
        # Source selector
        source_row = ctk.CTkFrame(card, fg_color="transparent")
        source_row.pack(fill="x", padx=20, pady=(8,8))
        ctk.CTkLabel(source_row, text="Source:", font=(FONT,10), text_color=TEXT_MUTED
                     ).pack(side="left", padx=(0,6))
        self.source_cb = ctk.CTkComboBox(
            source_row,
            values=["Archive.org", "All Sources", "MusOpen", "BitMidi", "FreeMidi"],
            width=140, height=28, corner_radius=4,
            fg_color=DEEP_BG, border_color=TEXT_MUTED,
            text_color=TEXT_BRIGHT
        )
        self.source_cb.pack(side="left", padx=(0,12))
        self.source_cb.set("Archive.org")
        
        # Search controls
        fm = ctk.CTkFrame(card, fg_color="transparent")
        fm.pack(fill="x", padx=20, pady=(0,6))
        ctk.CTkLabel(fm, text="Query:", font=(FONT,11), text_color=TEXT_MUTED
                     ).pack(side="left", padx=(0,4))
        self.q = ctk.CTkEntry(fm, width=260, placeholder_text="e.g., classical, jazz, piano",
                               corner_radius=6, height=32, fg_color=DEEP_BG,
                               text_color=TEXT_BRIGHT, border_color=TEXT_MUTED)
        self.q.pack(side="left", padx=(0,12)); self.q.insert(0,"midi files")
        ctk.CTkLabel(fm, text="Max:", font=(FONT,11), text_color=TEXT_MUTED
                     ).pack(side="left", padx=(0,4))
        self.mx = ctk.CTkEntry(fm, width=50, corner_radius=6, height=32,
                                fg_color=DEEP_BG, text_color=TEXT_BRIGHT,
                                border_color=TEXT_MUTED)
        self.mx.pack(side="left", padx=(0,12)); self.mx.insert(0,"5")
        
        # Download buttons
        btn_frame = ctk.CTkFrame(fm, fg_color="transparent")
        btn_frame.pack(side="left")
        self.btn = ctk.CTkButton(btn_frame, text="Download", fg_color=ACCENT_BLUE,
                                  hover_color=HOVER_BLUE, font=(FONT,11,"bold"),
                                  height=32, corner_radius=6,
                                  command=self._dl)
        self.btn.pack(side="left", padx=(0,4))
        
        self.btn_multi = ctk.CTkButton(btn_frame, text="All Sources", fg_color=ACCENT_GREEN,
                                        hover_color=ACCENT_GREEN, font=(FONT,11,"bold"),
                                        height=32, corner_radius=6,
                                        command=self._dl_all)
        self.btn_multi.pack(side="left")
        
        # Progress
        self.prog = ctk.CTkProgressBar(card, mode="indeterminate", height=4,
                                        corner_radius=2)
        self.prog.pack(fill="x", padx=20, pady=6); self.prog.set(0)
        
        # Results
        sp = ctk.CTkFrame(card, fg_color="transparent")
        sp.pack(fill="both", expand=True, padx=20, pady=(0,16))
        sp.columnconfigure(0, weight=1); sp.columnconfigure(1, weight=1)
        sp.rowconfigure(0, weight=1)
        self.log = LogConsole(sp)
        self.log.grid(row=0, column=0, sticky="nsew", padx=(0,6))
        self.fp = MidiFilePanel(sp)
        self.fp.grid(row=0, column=1, sticky="nsew", padx=(6,0))

    def _dl(self):
        """Download from selected source."""
        source = self.source_cb.get()
        q = self.q.get() or "midi files"
        mx = int(self.mx.get() or "5")
        
        self.btn.configure(state="disabled")
        self.btn_multi.configure(state="disabled")
        self.prog.start()
        
        if source == "Archive.org":
            self.log.log(f"Downloading from Archive.org: '{q}' (max {mx})...")
            self.log.log("Checking for duplicates in manifest...")
            def run():
                try:
                    from src.downloader import ArchiveDownloader
                    stats = ArchiveDownloader().download_collection(q, max_items=mx)
                    self.after(0, lambda: self._done_archive(stats))
                except Exception as e:
                    msg = str(e)
                    self.after(0, lambda: self._err(msg))
        else:
            # Map friendly names to source codes
            source_map = {"MusOpen": "musopen", "BitMidi": "bitmidi", "FreeMidi": "freemidi"}
            source_code = source_map.get(source, "bitmidi")
            self.log.log(f"Downloading from {source}: '{q}'...")
            def run():
                try:
                    from src.downloader import download_from_source
                    files, stats = download_from_source(q, source_code, mx)
                    self.after(0, lambda: self._done_multi(files, stats))
                except Exception as e:
                    msg = str(e)
                    self.after(0, lambda: self._err(msg))
        
        threading.Thread(target=run, daemon=True).start()

    def _dl_all(self):
        """Download from all sources simultaneously."""
        q = self.q.get() or "midi files"
        mx = int(self.mx.get() or "5")
        
        self.btn.configure(state="disabled")
        self.btn_multi.configure(state="disabled")
        self.prog.start()
        
        self.log.log(f"Searching all sources for: '{q}'...")
        self.log.log("This may take a moment...")
        
        def run():
            try:
                from src.downloader import download_from_multiple_sources
                files, stats = download_from_multiple_sources(q, mx)
                self.after(0, lambda: self._done_multi(files, stats))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: self._err(msg))
        
        threading.Thread(target=run, daemon=True).start()

    def _done_archive(self, stats):
        """Handle successful archive.org download."""
        self.prog.stop()
        self.btn.configure(state="normal")
        self.btn_multi.configure(state="normal")
        
        self.log.log(f"\n✓ Downloaded: {stats.successfully_downloaded}")
        self.log.log(f"⊘ Duplicates skipped: {stats.skipped_duplicates}")
        self.log.log(f"✗ Errors: {stats.skipped_errors}")
        
        self.fp.set_files([str(f) for f in stats.files])
        self.app.dash.c_dl.set_value(len(stats.files))

    def _done_multi(self, files, stats):
        """Handle successful multi-source download."""
        self.prog.stop()
        self.btn.configure(state="normal")
        self.btn_multi.configure(state="normal")
        
        self.log.log(f"\n{'='*50}")
        self.log.log(f"✓ Total Downloaded: {stats.get('total_successful', 0)}")
        self.log.log(f"✗ Total Failed: {stats.get('total_failed', 0)}")
        self.log.log(f"⊘ Total Duplicate: {stats.get('total_duplicate', 0)}")
        
        # Per-source stats
        if "by_source" in stats:
            self.log.log(f"\nBy Source:")
            for source, source_stats in stats["by_source"].items():
                self.log.log(f"  {source}: {source_stats.get('successful', 0)} downloaded")
        
        self.log.log(f"{'='*50}\n")
        
        self.fp.set_files([str(f) for f in files])
        self.app.dash.c_dl.set_value(len(files))

    def _err(self, e):
        self.prog.stop()
        self.btn.configure(state="normal")
        self.btn_multi.configure(state="normal")
        self.log.log(f"ERROR: {e}")


class AnalyzePage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent"); self.app = app
        card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=10)
        card.pack(fill="both", expand=True)
        ctk.CTkLabel(card, text="\U0001F50D  ANALYZE MIDI FILES",
                     font=(FONT_HEADING,12,"bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=20, pady=(16,10))
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=20)
        self.fl = ctk.CTkLabel(top, text="No file selected", font=(FONT,10),
                                text_color=TEXT_MUTED)
        self.fl.pack(side="left", fill="x", expand=True, anchor="w")
        ctk.CTkButton(top, text="Browse...", fg_color=HOVER_BLUE, height=30,
                      font=(FONT,11,"bold"), corner_radius=6,
                      command=self._browse).pack(side="right", padx=(6,0))
        ctk.CTkButton(top, text="Analyze All Downloaded", fg_color=ACCENT_GREEN,
                      height=30, font=(FONT,11,"bold"), corner_radius=6,
                      command=self._all).pack(side="right")
        self.log = LogConsole(card)
        self.log.pack(fill="both", expand=True, padx=20, pady=(8,16))

    def _browse(self):
        p = filedialog.askopenfilename(filetypes=[("MIDI","*.mid *.midi")])
        if p:
            self.fl.configure(text=p); self._analyze(p)

    def _analyze(self, path):
        self.log.log(f"\nAnalyzing: {Path(path).name}")
        def run():
            try:
                from src.analyzer import MidiAnalyzer
                from src.database import SongDatabase
                a = MidiAnalyzer().analyze(path)
                SongDatabase().add_analysis(a.to_dict())
                self.after(0, lambda: self._show(a))
            except Exception as e:
                msg = f"ERROR: {e}"
                self.after(0, lambda: self.log.log(msg))
        threading.Thread(target=run, daemon=True).start()

    def _show(self, a):
        self.log.log(f"  Key: {a.estimated_key}  Tempo: {a.tempo_bpm} BPM")
        self.log.log(f"  Duration: {a.duration_seconds:.1f}s  Instruments: {len(a.instruments)}")
        for i in a.instruments:
            self.log.log(f"    - {i.name} ({i.family}): {i.note_count} notes")
        if a.chord_progression:
            self.log.log(f"  Chords: {' | '.join(c.symbol for c in a.chord_progression[:12])}")

    def _all(self):
        self.log.log("\nScanning downloaded files...")
        def run():
            try:
                from src.downloader import ArchiveDownloader
                from src.analyzer import MidiAnalyzer
                from src.database import SongDatabase
                files = ArchiveDownloader().list_local_midi_files()
                self.after(0, lambda: self.log.log(f"Found {len(files)} files"))
                an, db, count = MidiAnalyzer(), SongDatabase(), 0
                for f in files:
                    try:
                        a = an.analyze(f)
                        db.add_analysis(a.to_dict())
                        self.after(0, lambda n=f.name, k=a.estimated_key:
                                   self.log.log(f"  {n}: {k}"))
                        count += 1
                    except Exception:
                        pass
                self.after(0, lambda: self.log.log(f"Done: {count} analyzed"))
                self.after(0, lambda: self.app.dash.c_an.set_value(count))
            except Exception as e:
                msg = f"ERROR: {e}"
                self.after(0, lambda: self.log.log(msg))
        threading.Thread(target=run, daemon=True).start()


class GeneratePage(ctk.CTkScrollableFrame):
    """Generator with individual instrument layer toggles."""
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent"); self.app = app
        # ── Row 1: Key / Mode / Style ──
        r1 = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        r1.pack(fill="x", pady=(0,4))
        r1i = ctk.CTkFrame(r1, fg_color="transparent")
        r1i.pack(fill="x", padx=12, pady=8)
        for lbl, vals, default, attr in [
            ("Key:", "C C# D D# E F F# G G# A A# B".split(), "C", "key_cb"),
            ("Mode:", ["major","natural_minor","harmonic_minor","dorian",
                       "phrygian","lydian","mixolydian","blues",
                       "pentatonic_major","pentatonic_minor"], "major", "mode_cb"),
            ("Style:", [
                "(random)",
                "pop_1","pop_2","pop_3","pop_4","pop_5","pop_rock","pop_ballad",
                "blues_12","blues_quick","blues_minor","blues_jazz",
                "jazz_251","jazz_turnaround","jazz_backdoor","jazz_bossa",
                "jazz_coltrane","jazz_modal",
                "canon","circle_of_5ths","50s","sad","epic","triumphant",
                "melancholy","hopeful","cinematic","dark","dreamy","bittersweet",
                "andalusian","flamenco","dorian_vamp","mixolydian_vamp",
                "neosoul_1","neosoul_2","lofi_1","lofi_2",
                "rnb_1","rnb_2","gospel","quartal","pedal_tone","shuttle",
            ], "(random)", "style_cb"),
        ]:
            ctk.CTkLabel(r1i,text=lbl,font=(FONT,10),text_color=TEXT_MUTED
                         ).pack(side="left",padx=(0,2))
            cb = ctk.CTkComboBox(r1i, values=vals, width=110, height=28,
                                  corner_radius=5, fg_color=DEEP_BG,
                                  border_color=TEXT_MUTED, text_color=TEXT_BRIGHT)
            cb.pack(side="left", padx=(0,8)); cb.set(default)
            setattr(self, attr, cb)
        # Tempo
        ctk.CTkLabel(r1i,text="Tempo:",font=(FONT,10),text_color=TEXT_MUTED
                     ).pack(side="left",padx=(0,2))
        self.tempo = ctk.CTkSlider(r1i, from_=40, to=220, number_of_steps=180, width=120)
        self.tempo.pack(side="left",padx=(0,2)); self.tempo.set(120)
        self.tempo_lbl = ctk.CTkLabel(r1i,text="120",font=(FONT,10,"bold"),
                                       text_color=ACCENT_ORANGE, width=32)
        self.tempo_lbl.pack(side="left")
        self.tempo.configure(command=lambda v: self.tempo_lbl.configure(text=str(int(v))))

        # ── Row 2: INSTRUMENT LAYERS — the main new feature ──
        layers = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        layers.pack(fill="x", pady=(0,4))
        ctk.CTkLabel(layers, text="INSTRUMENT LAYERS", font=(FONT_HEADING,10,"bold"),
                     text_color=TEXT_HEADING).pack(anchor="w",padx=12,pady=(8,4))
        lg = ctk.CTkFrame(layers, fg_color="transparent")
        lg.pack(fill="x", padx=12, pady=(0,8))
        self.layer_chords = ctk.CTkCheckBox(lg, text="\U0001F3B9 Chords", font=(FONT,10),
                                             text_color=TEXT_BRIGHT)
        self.layer_chords.pack(side="left",padx=(0,10)); self.layer_chords.select()
        self.layer_bass = ctk.CTkCheckBox(lg, text="\U0001F3B8 Bass", font=(FONT,10),
                                           text_color=TEXT_BRIGHT)
        self.layer_bass.pack(side="left",padx=(0,10)); self.layer_bass.select()
        self.layer_melody = ctk.CTkCheckBox(lg, text="\U0001F3B5 Melody", font=(FONT,10),
                                             text_color=TEXT_BRIGHT)
        self.layer_melody.pack(side="left",padx=(0,10)); self.layer_melody.select()
        self.layer_drums = ctk.CTkCheckBox(lg, text="\U0001F941 Drums", font=(FONT,10),
                                            text_color=TEXT_BRIGHT)
        self.layer_drums.pack(side="left",padx=(0,10)); self.layer_drums.select()
        self.layer_pad = ctk.CTkCheckBox(lg, text="\U0001F30A Pad/Strings", font=(FONT,10),
                                          text_color=TEXT_BRIGHT)
        self.layer_pad.pack(side="left",padx=(0,10))
        self.hum_chk = ctk.CTkCheckBox(lg, text="\U0001F9EC Humanize", font=(FONT,10),
                                        text_color=TEXT_BRIGHT)
        self.hum_chk.pack(side="left",padx=(0,10)); self.hum_chk.select()
        # Drum genre (only visible when drums toggled)
        ctk.CTkLabel(lg,text="Drum Style:",font=(FONT,9),text_color=TEXT_MUTED
                     ).pack(side="left",padx=(6,2))
        self.drum_cb = ctk.CTkComboBox(lg, values=["rock","pop","jazz","edm",
                                        "trap","bossa","funk"],
                                        width=80, height=26, corner_radius=4,
                                        fg_color=DEEP_BG, border_color=TEXT_MUTED,
                                        text_color=TEXT_BRIGHT)
        self.drum_cb.pack(side="left"); self.drum_cb.set("pop")
        # Quick presets
        pr = ctk.CTkFrame(layers, fg_color="transparent")
        pr.pack(fill="x", padx=12, pady=(0,8))
        ctk.CTkLabel(pr,text="Presets:",font=(FONT,9),text_color=TEXT_MUTED
                     ).pack(side="left",padx=(0,6))
        presets = [
            ("Full Song", [1,1,1,1,0,1]),
            ("Chords Only", [1,0,0,0,0,0]),
            ("Drums Only", [0,0,0,1,0,0]),
            ("Bass + Drums", [0,1,0,1,0,0]),
            ("Melody + Chords", [1,0,1,0,0,0]),
            ("Ambient Pad", [1,0,0,0,1,1]),
            ("Beat + Bass + Melody", [0,1,1,1,0,1]),
        ]
        for name, flags in presets:
            ctk.CTkButton(pr, text=name, fg_color=DEEP_BG, hover_color=HOVER_BLUE,
                          text_color=TEXT_MUTED, height=22, corner_radius=4,
                          font=(FONT,9), width=len(name)*7+16,
                          command=lambda f=flags: self._apply_preset(f)
                          ).pack(side="left", padx=(0,4))

        # ── Row 3: Algorithm selector (from awesome-algorithms concepts) ──
        algr = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        algr.pack(fill="x", pady=(0,4))
        ai = ctk.CTkFrame(algr, fg_color="transparent")
        ai.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(ai,text="Algorithm:",font=(FONT,10),text_color=TEXT_MUTED
                     ).pack(side="left",padx=(0,4))
        self.algo_cb = ctk.CTkComboBox(ai, values=[
            "markov_chain", "form_template", "l_system",
            "genetic", "graph_walk", "hooktheory_style",
        ], width=150, height=28, corner_radius=5, fg_color=DEEP_BG,
            border_color=TEXT_MUTED, text_color=TEXT_BRIGHT)
        self.algo_cb.pack(side="left",padx=(0,12)); self.algo_cb.set("form_template")

        # ── Buttons ──
        ctk.CTkButton(ai, text="\U0001F4DA Learn", fg_color=ACCENT_ORANGE,
                      height=30, font=(FONT,10,"bold"), corner_radius=5,
                      command=self._learn).pack(side="left", padx=(0,4))
        ctk.CTkButton(ai, text="\U0001F3B5 Generate", fg_color=ACCENT_GREEN,
                      height=30, font=(FONT,10,"bold"), corner_radius=5,
                      command=self._gen).pack(side="left", padx=(0,4))
        ctk.CTkButton(ai, text="\U0001F680 Autopilot", fg_color=ACCENT_PINK,
                      height=30, font=(FONT,10,"bold"), corner_radius=5,
                      command=self._auto).pack(side="left")

        # ── Row 4: Individual Layer Exports ──
        ex_row = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=8)
        ex_row.pack(fill="x", pady=(0, 4))
        exi = ctk.CTkFrame(ex_row, fg_color="transparent")
        exi.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(exi, text="Export Single Layer:", font=(FONT, 10),
                     text_color=TEXT_MUTED).pack(side="left", padx=(0, 8))
        for label, layer_flag in [
            ("\U0001F3B9 Chords", "chords"),
            ("\U0001F3B8 Bass",   "bass"),
            ("\U0001F3B5 Melody", "melody"),
            ("\U0001F941 Drums",  "drums"),
        ]:
            ctk.CTkButton(exi, text=label, fg_color=DEEP_BG, hover_color=HOVER_BLUE,
                          text_color=TEXT_MUTED, height=26, corner_radius=4,
                          font=(FONT, 9, "bold"),
                          command=lambda lf=layer_flag: self._gen_single_layer(lf)
                          ).pack(side="left", padx=(0, 4))

        # ── Log + Files ──
        sp = ctk.CTkFrame(self, fg_color="transparent")
        sp.pack(fill="both", expand=True, pady=(0,4))
        sp.columnconfigure(0, weight=1); sp.columnconfigure(1, weight=1)
        sp.rowconfigure(0, weight=1)
        self.log = LogConsole(sp, height=200)
        self.log.grid(row=0, column=0, sticky="nsew", padx=(0,4))
        self.fp = MidiFilePanel(sp, height=200)
        self.fp.grid(row=0, column=1, sticky="nsew", padx=(4,0))
        gdir = DATA_DIR / "generated"
        if gdir.exists(): self.fp.set_directory(str(gdir))

    def _apply_preset(self, flags):
        widgets = [self.layer_chords, self.layer_bass, self.layer_melody,
                   self.layer_drums, self.layer_pad, self.hum_chk]
        for w, f in zip(widgets, flags):
            if f: w.select()
            else: w.deselect()

    def _get_layers(self):
        return {
            "chords": bool(self.layer_chords.get()),
            "bass": bool(self.layer_bass.get()),
            "melody": bool(self.layer_melody.get()),
            "drums": bool(self.layer_drums.get()),
            "pad": bool(self.layer_pad.get()),
            "humanize": bool(self.hum_chk.get()),
        }

    def _learn(self):
        self.log.log("Learning from downloaded files...")
        def run():
            try:
                from src.downloader import ArchiveDownloader
                from src.generator import MidiGenerator
                files = ArchiveDownloader().list_local_midi_files()
                gen = MidiGenerator(); gen.learn_from_files(files)
                self.after(0, lambda: self.log.log(
                    f"Trained on {gen.markov.total_songs} songs"))
                self.after(0, lambda: self.app.dash.c_lr.set_value(
                    gen.markov.total_songs))
            except Exception as e:
                msg = f"ERROR: {e}"
                self.after(0, lambda: self.log.log(msg))
        threading.Thread(target=run, daemon=True).start()

    def _gen(self):
        key, mode = self.key_cb.get(), self.mode_cb.get()
        style = self.style_cb.get()
        if style == "(random)": style = None
        tempo = int(self.tempo.get())
        drum_genre = self.drum_cb.get()
        algo = self.algo_cb.get()
        layers = self._get_layers()
        active = [k for k, v in layers.items() if v and k != "humanize"]
        self.log.log(f"Generating: {key} {mode} {tempo}bpm | layers: {', '.join(active)} | algo: {algo}")
        def run():
            try:
                from src.generator import MidiGenerator
                gen = MidiGenerator()
                path = gen.generate_full_song_v2(
                    key, mode, tempo, drum_genre,
                    add_chords=layers["chords"], add_bass=layers["bass"],
                    add_melody=layers["melody"], add_drums=layers["drums"],
                    add_pad=layers["pad"], humanize=layers["humanize"],
                    algorithm=algo)
                self.after(0, lambda: self.log.log(f"Saved: {path}"))
                self.after(0, lambda: self.fp.refresh())
                self.after(0, lambda: self.app.dash.c_gen.set_value(
                    int(self.app.dash.c_gen.val_lbl.cget("text"))+1))
                self.after(0, lambda: self.app.load_in_player(str(path)))
            except Exception as e:
                msg = f"ERROR: {e}"
                self.after(0, lambda: self.log.log(msg))
        threading.Thread(target=run, daemon=True).start()

    def _gen_single_layer(self, layer: str):
        """Generate and export a single instrument layer."""
        key, mode = self.key_cb.get(), self.mode_cb.get()
        tempo = int(self.tempo.get())
        drum_genre = self.drum_cb.get()
        self.log.log(f"Exporting {layer} layer: {key} {mode} {tempo}bpm")
        def run():
            try:
                from src.generator import MidiGenerator
                gen = MidiGenerator()
                path = gen.generate_full_song_v2(
                    key, mode, tempo, drum_genre,
                    add_chords=(layer == "chords"),
                    add_bass=(layer == "bass"),
                    add_melody=(layer == "melody"),
                    add_drums=(layer == "drums"),
                    add_pad=False, humanize=True)
                self.after(0, lambda: self.log.log(f"Saved: {path}"))
                self.after(0, lambda: self.fp.refresh())
                self.after(0, lambda: self.app.load_in_player(str(path)))
            except Exception as e:
                msg = f"ERROR: {e}"
                self.after(0, lambda: self.log.log(msg))
        threading.Thread(target=run, daemon=True).start()

    def _auto(self):
        key, mode = self.key_cb.get(), self.mode_cb.get()
        tempo = int(self.tempo.get())
        drum_genre = self.drum_cb.get()
        layers = self._get_layers()
        self.log.log("AUTOPILOT: Download -> Learn -> Generate")
        def run():
            try:
                from src.downloader import ArchiveDownloader
                from src.generator import MidiGenerator
                self.after(0, lambda: self.log.log("Step 1/3: Downloading..."))
                files = ArchiveDownloader().download_collection("midi files", max_items=3)
                self.after(0, lambda: self.log.log(f"  {len(files)} files"))
                self.after(0, lambda: self.app.dash.c_dl.set_value(len(files)))
                self.after(0, lambda: self.log.log("Step 2/3: Learning..."))
                gen = MidiGenerator(); gen.learn_from_files(files)
                self.after(0, lambda: self.app.dash.c_lr.set_value(gen.markov.total_songs))
                self.after(0, lambda: self.log.log("Step 3/3: Generating..."))
                path = gen.generate_full_song_v2(key, mode, tempo, drum_genre,
                    add_chords=layers["chords"], add_bass=layers["bass"],
                    add_melody=layers["melody"], add_drums=layers["drums"],
                    add_pad=layers["pad"], humanize=layers["humanize"])
                self.after(0, lambda: self.log.log("Done!"))
                self.after(0, lambda: self.fp.refresh())
                self.after(0, lambda: self.app.dash.c_gen.set_value(
                    int(self.app.dash.c_gen.val_lbl.cget("text"))+1))
                self.after(0, lambda: self.app.load_in_player(str(path)))
            except Exception as e:
                msg = f"ERROR: {e}"
                self.after(0, lambda: self.log.log(msg))
        threading.Thread(target=run, daemon=True).start()


class YouTubePage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent"); self.app = app
        card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=10)
        card.pack(fill="both", expand=True)
        ctk.CTkLabel(card, text="\U0001F3A5  YOUTUBE TO MIDI",
                     font=(FONT_HEADING,12,"bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=20, pady=(14,10))
        r = ctk.CTkFrame(card, fg_color="transparent")
        r.pack(fill="x", padx=20, pady=(0,6))
        ctk.CTkLabel(r,text="URL:",font=(FONT,10),text_color=TEXT_MUTED
                     ).pack(side="left",padx=(0,4))
        self.url = ctk.CTkEntry(r, width=420, height=30, corner_radius=6,
                                 fg_color=DEEP_BG, text_color=TEXT_BRIGHT,
                                 border_color=TEXT_MUTED,
                                 placeholder_text="https://youtube.com/watch?v=...")
        self.url.pack(side="left", padx=(0,10))
        self.sep = ctk.CTkCheckBox(r, text="Separate Instruments",
                                    font=(FONT,10), text_color=TEXT_MUTED)
        self.sep.pack(side="left", padx=(0,10)); self.sep.select()
        ctk.CTkButton(r, text="Convert", fg_color=ACCENT_ORANGE, height=30,
                      font=(FONT,11,"bold"), corner_radius=6,
                      command=self._go).pack(side="left")
        self.prog = ctk.CTkProgressBar(card, mode="indeterminate", height=4)
        self.prog.pack(fill="x", padx=20, pady=6); self.prog.set(0)
        sp = ctk.CTkFrame(card, fg_color="transparent")
        sp.pack(fill="both", expand=True, padx=20, pady=(0,14))
        sp.columnconfigure(0, weight=1); sp.columnconfigure(1, weight=1)
        sp.rowconfigure(0, weight=1)
        self.log = LogConsole(sp)
        self.log.grid(row=0,column=0,sticky="nsew",padx=(0,6))
        self.fp = MidiFilePanel(sp)
        self.fp.grid(row=0,column=1,sticky="nsew",padx=(6,0))

    def _go(self):
        url = self.url.get().strip()
        if not url: self.log.log("Enter a URL."); return
        self.prog.start()
        self.log.log(f"Processing: {url}")
        def run():
            try:
                from src.youtube import YouTubeMidiPipeline
                res = YouTubeMidiPipeline().process(url, separate=bool(self.sep.get()))
                self.after(0, lambda: self._done(res))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: self._err(msg))
        threading.Thread(target=run, daemon=True).start()

    def _done(self, res):
        self.prog.stop(); self.prog.set(1)
        for k, p in res.get("midi_paths", {}).items():
            self.log.log(f"  {k}: {p}")
            self.fp.add_file(str(p))

    def _err(self, e):
        self.prog.stop(); self.log.log(f"ERROR: {e}")


class TheoryPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent"); self.app = app
        card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=10)
        card.pack(fill="both", expand=True)
        ctk.CTkLabel(card, text="\U0001F3BC  MUSIC THEORY EXPLORER",
                     font=(FONT_HEADING,12,"bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=20, pady=(14,10))
        r = ctk.CTkFrame(card, fg_color="transparent")
        r.pack(fill="x", padx=20, pady=(0,8))
        ctk.CTkLabel(r,text="Key:",font=(FONT,10),text_color=TEXT_MUTED
                     ).pack(side="left",padx=(0,2))
        self.key_cb = ctk.CTkComboBox(r, values="C C# D D# E F F# G G# A A# B".split(),
                                       width=70, height=30, corner_radius=6,
                                       fg_color=DEEP_BG, border_color=TEXT_MUTED,
                                       text_color=TEXT_BRIGHT)
        self.key_cb.pack(side="left",padx=(0,10)); self.key_cb.set("C")
        ctk.CTkLabel(r,text="Mode:",font=(FONT,10),text_color=TEXT_MUTED
                     ).pack(side="left",padx=(0,2))
        self.mode_cb = ctk.CTkComboBox(r, values=[
            "major","natural_minor","harmonic_minor","dorian","phrygian",
            "lydian","mixolydian","pentatonic_major","pentatonic_minor","blues"],
            width=160, height=30, corner_radius=6, fg_color=DEEP_BG,
            border_color=TEXT_MUTED, text_color=TEXT_BRIGHT)
        self.mode_cb.pack(side="left",padx=(0,10)); self.mode_cb.set("major")
        ctk.CTkButton(r, text="Explore", fg_color=ACCENT_PINK, height=30,
                      font=(FONT,11,"bold"), corner_radius=6,
                      command=self._explore).pack(side="left", padx=(0,6))
        ctk.CTkButton(r, text="\U0001F4DA Open Library", fg_color=ACCENT_ORANGE,
                      height=30, font=(FONT,11,"bold"), corner_radius=6,
                      command=self._search_ol).pack(side="left", padx=(0,6))
        ctk.CTkButton(r, text="\U0001F4BE Export Progression MIDI", fg_color=ACCENT_GREEN,
                      height=30, font=(FONT,11,"bold"), corner_radius=6,
                      command=self._export_midi).pack(side="left")
        self.disp = ctk.CTkTextbox(card, font=("Consolas",11),
                                    fg_color=DEEP_BG, text_color=TEXT_BRIGHT,
                                    corner_radius=8)
        self.disp.pack(fill="both", expand=True, padx=20, pady=(0,14))
        self._explore()

    def _explore(self):
        from src.theory import (MusicTheoryEngine, COMMON_PROGRESSIONS,
                                CADENCES, SONG_FORMS, CHORD_SCALE_MAP,
                                MAJOR_DIATONIC_7, MINOR_DIATONIC_7)
        eng = MusicTheoryEngine()
        k, m = self.key_cb.get(), self.mode_cb.get()
        self.disp.configure(state="normal"); self.disp.delete("1.0","end")
        sc = eng.get_scale(k, m)
        self.disp.insert("end", f"  KEY: {k} {m}\n\n")
        self.disp.insert("end", f"  SCALE: {' - '.join(sc)}\n\n")
        # Diatonic triads
        dia = eng.get_diatonic_chords(k, m)
        self.disp.insert("end", "  DIATONIC TRIADS:\n")
        for i, c in enumerate(dia):
            ns = ", ".join(str(n) for n in c.midi_notes)
            self.disp.insert("end", f"    {i+1}.  {c.symbol:8s}  [{ns}]\n")
        # Diatonic 7ths
        dia7 = eng.get_diatonic_7th_chords(k, m)
        self.disp.insert("end", "\n  DIATONIC 7TH CHORDS:\n")
        for i, c in enumerate(dia7):
            ns = ", ".join(str(n) for n in c.midi_notes)
            self.disp.insert("end", f"    {i+1}.  {c.symbol:8s}  [{ns}]\n")
        # Keys
        rk, rm = eng.get_relative_key(k, m)
        pk, pm_ = eng.get_parallel_key(k, m)
        self.disp.insert("end", f"\n  RELATIVE KEY: {rk} {rm}\n")
        self.disp.insert("end", f"  PARALLEL KEY: {pk} {pm_}\n")
        # Modal interchange
        borrowed = eng.get_modal_interchange(k, m)
        self.disp.insert("end", f"\n  BORROWED CHORDS (modal interchange):\n")
        self.disp.insert("end", f"    {' | '.join(c.symbol for c in borrowed)}\n")
        # Cadences
        self.disp.insert("end", f"\n  CADENCES ({len(CADENCES)} types):\n")
        for cname in list(CADENCES.keys())[:6]:
            cad = eng.get_cadence(k, m, cname)
            self.disp.insert("end", f"    {cname:24s}  {' -> '.join(c.symbol for c in cad)}\n")
        # Chord-scale relationships
        self.disp.insert("end", f"\n  CHORD-SCALE MAP (for melody):\n")
        for c in dia[:4]:
            scales = eng.get_chord_scales(c)
            self.disp.insert("end", f"    {c.symbol:8s}  scales: {', '.join(scales)}\n")
        # Progressions (sample 15)
        import random
        self.disp.insert("end", f"\n  PROGRESSIONS ({len(COMMON_PROGRESSIONS)} total, showing 15):\n")
        sample = random.sample(list(COMMON_PROGRESSIONS.keys()),
                               min(15, len(COMMON_PROGRESSIONS)))
        for name in sorted(sample):
            pr = eng.get_progression(k, m, name)
            self.disp.insert("end", f"    {name:24s}  {' -> '.join(c.symbol for c in pr)}\n")
        # Song forms
        self.disp.insert("end", f"\n  SONG FORMS ({len(SONG_FORMS)} templates):\n")
        for fn, sections in list(SONG_FORMS.items())[:8]:
            self.disp.insert("end", f"    {fn:24s}  {' | '.join(sections)}\n")
        self.disp.configure(state="disabled")

    def _export_midi(self):
        """Export the current progression in this key/mode to a MIDI file."""
        k, m = self.key_cb.get(), self.mode_cb.get()
        def run():
            try:
                from src.generator import MidiGenerator
                gen = MidiGenerator()
                path = gen.generate_full_song_v2(k, m, 120, "pop",
                    add_chords=True, add_bass=True, add_melody=False,
                    add_drums=False, add_pad=False, humanize=True)
                self.after(0, lambda: self.disp.configure(state="normal") or
                           self.disp.insert("end", f"\n\n  Exported: {path}\n") or
                           self.disp.configure(state="disabled"))
                if hasattr(self.app, "load_in_player"):
                    self.after(0, lambda: self.app.load_in_player(str(path)))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: self.disp.configure(state="normal") or
                           self.disp.insert("end", f"\n  Export error: {msg}\n") or
                           self.disp.configure(state="disabled"))
        self.disp.configure(state="normal")
        self.disp.insert("end", f"\n\n  Generating {k} {m} progression...")
        self.disp.configure(state="disabled")
        threading.Thread(target=run, daemon=True).start()

    def _search_ol(self):
        """Search Open Library for music theory books."""
        k, m = self.key_cb.get(), self.mode_cb.get()
        self.disp.configure(state="normal")
        self.disp.insert("end", "\n\n  Searching Open Library...\n")
        self.disp.configure(state="disabled")
        def run():
            try:
                from src.openlibrary import OpenLibraryClient
                books = OpenLibraryClient.search_books(
                    f"music theory {m} harmony chords", limit=15)
                self.after(0, lambda: self._show_ol(books))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: self._ol_err(msg))
        threading.Thread(target=run, daemon=True).start()

    def _show_ol(self, books):
        self.disp.configure(state="normal")
        self.disp.insert("end", f"\n  OPEN LIBRARY — {len(books)} books found:\n\n")
        for b in books:
            authors = ", ".join(b["authors"][:2]) if b["authors"] else "Unknown"
            year = f" ({b['year']})" if b.get("year") else ""
            self.disp.insert("end", f"    {b['title']}{year}\n")
            self.disp.insert("end", f"      by {authors}\n")
            if b["subjects"]:
                self.disp.insert("end", f"      subjects: {', '.join(b['subjects'][:5])}\n")
            self.disp.insert("end", f"      {b['url']}\n\n")
        self.disp.configure(state="disabled")

    def _ol_err(self, e):
        self.disp.configure(state="normal")
        self.disp.insert("end", f"\n  Open Library error: {e}\n")
        self.disp.configure(state="disabled")


class PlayerPage(ctk.CTkFrame):
    """Playback + Piano Roll — sends to ONE selected MIDI port only."""
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent"); self.app = app
        self._player = None; self._current_file = None
        card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=10)
        card.pack(fill="both", expand=True)
        ctk.CTkLabel(card, text="\U0001F3B6  PLAYER & PIANO ROLL",
                     font=(FONT_HEADING,12,"bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=20, pady=(14,8))
        # MIDI port selector — this controls where ALL playback goes
        pr = ctk.CTkFrame(card, fg_color="transparent")
        pr.pack(fill="x", padx=20, pady=(0,6))
        ctk.CTkLabel(pr, text="MIDI Output:", font=(FONT,10,"bold"),
                     text_color=TEXT_HEADING).pack(side="left", padx=(0,6))
        try:
            import mido; ports = mido.get_output_names()
        except Exception:
            ports = []
        self.port_cb = ctk.CTkComboBox(pr, values=ports or ["(no ports found)"],
                                        width=280, height=28, corner_radius=4,
                                        fg_color=DEEP_BG, border_color=TEXT_MUTED,
                                        text_color=TEXT_BRIGHT,
                                        command=self._on_port_change)
        self.port_cb.pack(side="left", padx=(0,8))
        if ports: self.port_cb.set(ports[0])
        ctk.CTkButton(pr, text="\u21BB Refresh", fg_color=TEXT_MUTED, height=24,
                      width=70, font=(FONT,9), corner_radius=4,
                      command=self._refresh_ports).pack(side="left")
        # Transport
        tc = ctk.CTkFrame(card, fg_color="transparent")
        tc.pack(fill="x", padx=20, pady=(0,6))
        self.file_lbl = ctk.CTkLabel(tc, text="No file loaded", font=(FONT,10),
                                      text_color=TEXT_MUTED)
        self.file_lbl.pack(side="left", fill="x", expand=True, anchor="w")
        ctk.CTkButton(tc, text="\U0001F4C2 Open", fg_color=HOVER_BLUE, height=28,
                      width=70, font=(FONT,10,"bold"), corner_radius=4,
                      command=self._open).pack(side="right", padx=(4,0))
        ctk.CTkButton(tc, text="\u23F9 Stop", fg_color=ACCENT_RED, height=28,
                      width=60, font=(FONT,10,"bold"), corner_radius=4,
                      command=self._stop).pack(side="right", padx=(4,0))
        self._pause_btn = ctk.CTkButton(tc, text="\u23F8 Pause",
                      fg_color=ACCENT_ORANGE, height=28,
                      width=70, font=(FONT,10,"bold"), corner_radius=4,
                      command=self._pause)
        self._pause_btn.pack(side="right", padx=(4,0))
        ctk.CTkButton(tc, text="\u25B6 Play", fg_color=ACCENT_GREEN, height=28,
                      width=60, font=(FONT,10,"bold"), corner_radius=4,
                      command=self._play).pack(side="right", padx=(4,0))
        # Position
        self.pos_lbl = ctk.CTkLabel(card, text="0:00 / 0:00", font=(FONT,9),
                                     text_color=TEXT_MUTED)
        self.pos_lbl.pack(anchor="w", padx=20)
        self.prog = ctk.CTkProgressBar(card, height=6, corner_radius=3)
        self.prog.pack(fill="x", padx=20, pady=(2,8)); self.prog.set(0)
        # Piano roll
        from src.pianoroll import PianoRoll
        self.roll = PianoRoll(card, height=300)
        self.roll.pack(fill="both", expand=True, padx=20, pady=(0,10))
        # Export row
        eb = ctk.CTkFrame(card, fg_color="transparent")
        eb.pack(fill="x", padx=20, pady=(0,12))
        ctk.CTkButton(eb, text="\U0001F4C4 Export MusicXML", fg_color=HOVER_BLUE,
                      height=28, font=(FONT,10,"bold"), corner_radius=4,
                      command=self._export_xml).pack(side="left", padx=(0,6))
        ctk.CTkButton(eb, text="\U0001F4D1 Export Lead Sheet", fg_color=ACCENT_PINK,
                      height=28, font=(FONT,10,"bold"), corner_radius=4,
                      command=self._export_lead).pack(side="left", padx=(0,6))
        ctk.CTkButton(eb, text="\U0001F4BE Export MIDI Copy", fg_color=ACCENT_GREEN,
                      height=28, font=(FONT,10,"bold"), corner_radius=4,
                      command=self._export_midi_copy).pack(side="left")

    def _refresh_ports(self):
        try:
            import mido; ports = mido.get_output_names()
        except Exception:
            ports = []
        self.port_cb.configure(values=ports or ["(no ports found)"])
        if ports: self.port_cb.set(ports[0])

    def _on_port_change(self, new_port):
        if self._player:
            self._player.set_port(new_port)

    def _get_player(self):
        if self._player is None:
            from src.playback import MidiPlayer
            port = self.port_cb.get()
            self._player = MidiPlayer(port_name=port if port != "(no ports found)" else None)
        return self._player

    def _open(self):
        p = filedialog.askopenfilename(filetypes=[("MIDI","*.mid *.midi")])
        if p:
            self._current_file = p
            self.file_lbl.configure(text=Path(p).name)
            self.roll.load_midi(p)
            self.prog.set(0)
            self._pause_btn.configure(text="\u23F8 Pause")

    def _play(self):
        if not self._current_file: return
        player = self._get_player()
        # Ensure we're on the right port
        port = self.port_cb.get()
        if port != "(no ports found)" and port != player.port_name:
            player.set_port(port)
        if not player._port:
            messagebox.showwarning(
                "No MIDI Output",
                "No MIDI output port is open.\n\n"
                "Install a virtual MIDI driver (e.g. loopMIDI on Windows),\n"
                "then click \u21BB Refresh and select a port.")
            return
        self._pause_btn.configure(text="\u23F8 Pause")
        def on_prog(pos, dur):
            self.after(0, lambda: self.prog.set(pos/max(dur,0.1)))
            self.after(0, lambda: self.pos_lbl.configure(
                text=f"{int(pos//60)}:{int(pos%60):02d} / "
                     f"{int(dur//60)}:{int(dur%60):02d}"))
            self.after(0, lambda: self.roll.set_playhead(pos))
        player.play(self._current_file, on_progress=on_prog,
                    on_finish=lambda: self.after(0, lambda: (
                        self.prog.set(1),
                        self._pause_btn.configure(text="\u23F8 Pause"))))

    def _pause(self):
        p = self._get_player()
        if p.is_playing:
            p.pause()
            self._pause_btn.configure(text="\u25B6 Resume")
        else:
            p.resume()
            self._pause_btn.configure(text="\u23F8 Pause")

    def _stop(self):
        self._get_player().stop()
        self.prog.set(0)
        self._pause_btn.configure(text="\u23F8 Pause")

    def _export_xml(self):
        if not self._current_file: return
        def run():
            try:
                from src.notation import midi_to_musicxml
                out = midi_to_musicxml(self._current_file)
                self.after(0, lambda: messagebox.showinfo("Export", f"Saved: {out}"))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: messagebox.showerror("Error", msg))
        threading.Thread(target=run, daemon=True).start()

    def _export_lead(self):
        if not self._current_file: return
        def run():
            try:
                from src.notation import midi_to_lead_sheet
                out = midi_to_lead_sheet(self._current_file)
                self.after(0, lambda: messagebox.showinfo("Export", f"Saved: {out}"))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: messagebox.showerror("Error", msg))
        threading.Thread(target=run, daemon=True).start()

    def _export_midi_copy(self):
        if not self._current_file: return
        import shutil
        dest = filedialog.asksaveasfilename(
            defaultextension=".mid",
            filetypes=[("MIDI", "*.mid *.midi")],
            initialfile=Path(self._current_file).name)
        if dest:
            shutil.copy2(self._current_file, dest)
            messagebox.showinfo("Exported", f"Saved: {dest}")


class DatabasePage(ctk.CTkFrame):
    """Searchable song database with filters."""
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent"); self.app = app
        card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=10)
        card.pack(fill="both", expand=True)
        ctk.CTkLabel(card, text="\U0001F4CA  SONG DATABASE",
                     font=(FONT_HEADING,12,"bold"), text_color=TEXT_HEADING
                     ).pack(anchor="w", padx=20, pady=(14,8))
        # Filters
        fr = ctk.CTkFrame(card, fg_color="transparent")
        fr.pack(fill="x", padx=20, pady=(0,6))
        ctk.CTkLabel(fr,text="Search:",font=(FONT,10),text_color=TEXT_MUTED
                     ).pack(side="left",padx=(0,4))
        self.search_e = ctk.CTkEntry(fr, width=200, height=28, corner_radius=4,
                                      fg_color=DEEP_BG, text_color=TEXT_BRIGHT,
                                      border_color=TEXT_MUTED)
        self.search_e.pack(side="left", padx=(0,8))
        ctk.CTkLabel(fr,text="Key:",font=(FONT,10),text_color=TEXT_MUTED
                     ).pack(side="left",padx=(0,2))
        self.key_e = ctk.CTkEntry(fr, width=50, height=28, corner_radius=4,
                                   fg_color=DEEP_BG, text_color=TEXT_BRIGHT,
                                   border_color=TEXT_MUTED)
        self.key_e.pack(side="left", padx=(0,8))
        ctk.CTkButton(fr, text="Search", fg_color=ACCENT_BLUE, height=28,
                      font=(FONT,10,"bold"), corner_radius=4,
                      command=self._search).pack(side="left", padx=(0,6))
        ctk.CTkButton(fr, text="Import All Cached", fg_color=ACCENT_ORANGE,
                      height=28, font=(FONT,10,"bold"), corner_radius=4,
                      command=self._import).pack(side="left", padx=(0,6))
        ctk.CTkButton(fr, text="\U0001F9E0 Cluster Styles", fg_color=ACCENT_PINK,
                      height=28, font=(FONT,10,"bold"), corner_radius=4,
                      command=self._cluster).pack(side="left")
        # Results
        self.results = ctk.CTkTextbox(card, font=("Consolas",11),
                                       fg_color=DEEP_BG, text_color=TEXT_BRIGHT,
                                       corner_radius=6)
        self.results.pack(fill="both", expand=True, padx=20, pady=(0,14))

    def _search(self):
        from src.database import SongDatabase
        db = SongDatabase()
        txt = self.search_e.get().strip() or None
        key = self.key_e.get().strip() or None
        songs = db.search(key=key, text=txt)
        self.results.configure(state="normal"); self.results.delete("1.0","end")
        self.results.insert("end", f"  Found {len(songs)} songs\n\n")
        for s in songs[:50]:
            self.results.insert("end",
                f"  {s['filename']:40s}  {s['key']:14s}  {s['tempo']:6.0f} BPM  "
                f"{s['num_instruments']} inst  {s['duration']:.0f}s\n")
            if s.get("first_chords"):
                self.results.insert("end",
                    f"    Chords: {' | '.join(s['first_chords'])}\n")
        self.results.configure(state="disabled")

    def _import(self):
        from src.database import SongDatabase
        db = SongDatabase()
        n = db.import_from_cache()
        self.results.configure(state="normal")
        self.results.insert("end", f"\n  Imported {n} songs into database. Total: {db.count}\n")
        self.results.configure(state="disabled")

    def _cluster(self):
        from src.styles import StyleAnalyzer
        sa = StyleAnalyzer()
        sa.load_analyses()
        if not sa.features:
            self.results.configure(state="normal")
            self.results.insert("end", "\n  No data to cluster. Import analyses first.\n")
            self.results.configure(state="disabled")
            return
        sa.cluster()
        self.results.configure(state="normal")
        self.results.insert("end", "\n  ── STYLE CLUSTERS ──\n\n")
        for s in sa.get_style_summary():
            self.results.insert("end",
                f"  [{s['label']}] ({s['count']} songs)\n"
                f"    Avg Tempo: {s['avg_tempo']} BPM | "
                f"Minor: {s['pct_minor']}% | "
                f"Unique Chords: {s['avg_unique_chords']}\n"
                f"    Examples: {', '.join(Path(f).name for f in s['files'])}\n\n")
        self.results.configure(state="disabled")


# ═══════════════════════════════════════════════════════
#  Main Application — Dark Dashboard
# ═══════════════════════════════════════════════════════

class MidiGeneratorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MIDI Generator")
        self.geometry("1340x760")
        self.minsize(1150, 680)
        self.configure(fg_color=CONTENT_BG)

        # ── Sidebar ──
        sb = ctk.CTkFrame(self, width=230, fg_color=SIDEBAR_BG, corner_radius=0)
        sb.pack(side="left", fill="y"); sb.pack_propagate(False)
        # Logo
        lf = ctk.CTkFrame(sb, fg_color="transparent", height=80)
        lf.pack(fill="x", pady=(16,0)); lf.pack_propagate(False)
        ctk.CTkLabel(lf, text="\U0001F3B5", font=(FONT,30)).pack()
        ctk.CTkLabel(lf, text="MIDI GENERATOR",
                     font=(FONT_HEADING,11,"bold"),
                     text_color=TEXT_HEADING).pack()
        # Divider
        ctk.CTkFrame(sb, height=2, fg_color=DIVIDER).pack(fill="x",padx=14,pady=(10,10))
        ctk.CTkLabel(sb, text="  NAVIGATION", font=(FONT_HEADING,9,"bold"),
                     text_color=TEXT_MUTED, anchor="w").pack(fill="x",padx=14,pady=(0,4))
        # Nav buttons
        self.nav = {}
        _core_pages = [
            ("dashboard",  "\U0001F3E0", "Dashboard"),
            ("download",   "\U0001F4E5", "Download"),
            ("analyze",    "\U0001F50D", "Analyze"),
            ("generate",   "\U0001F3B9", "Generate"),
            ("youtube",    "\U0001F3A5", "YouTube"),
            ("theory",     "\U0001F3BC", "Theory"),
            ("player",     "\U0001F3B6", "Player"),
            ("database",   "\U0001F4CA", "Database"),
        ]
        _tool_pages = [
            ("chord_builder", "\U0001F3B9", "Chord Builder"),
            ("step_seq",      "\U0001F39B", "Step Sequencer"),
            ("arpeggiator",   "\U0001F501", "Arpeggiator"),
            ("smart_scale",   "\U0001F3BC", "Smart Scale"),
        ]
        for pid, ico, lbl in _core_pages:
            b = SidebarButton(sb, text=lbl, icon=ico,
                              command=lambda p=pid: self.show_page(p))
            b.pack(fill="x", padx=8, pady=1)
            self.nav[pid] = b
        if _NEW_PAGES_OK:
            ctk.CTkFrame(sb, height=2, fg_color=DIVIDER).pack(fill="x", padx=14, pady=(10, 6))
            ctk.CTkLabel(sb, text="  CHORD TOOLS", font=(FONT_HEADING, 9, "bold"),
                         text_color=ACCENT_BLUE, anchor="w").pack(fill="x", padx=14, pady=(0, 4))
            for pid, ico, lbl in _tool_pages:
                b = SidebarButton(sb, text=lbl, icon=ico,
                                  command=lambda p=pid: self.show_page(p))
                b.pack(fill="x", padx=8, pady=1)
                self.nav[pid] = b
            # ── MIDI output port picker ──
            ctk.CTkFrame(sb, height=1, fg_color=DIVIDER).pack(fill="x", padx=14, pady=(8, 4))
            ctk.CTkLabel(sb, text="  MIDI OUTPUT", font=(FONT_HEADING, 8, "bold"),
                         text_color=TEXT_MUTED, anchor="w").pack(fill="x", padx=14, pady=(0, 2))
            self._midi_port_cb = ctk.CTkComboBox(
                sb, values=["Loading…"], width=170, height=24, corner_radius=4,
                fg_color=DEEP_BG, border_color=TEXT_MUTED, text_color=TEXT_BRIGHT,
                font=(FONT, 9), command=self._on_midi_port_change)
            self._midi_port_cb.pack(padx=12, pady=(0, 4), anchor="w")
            ctk.CTkButton(sb, text="Refresh Ports", height=22, width=120,
                          fg_color=DEEP_BG, hover_color=HOVER_BLUE,
                          text_color=TEXT_MUTED, font=(FONT, 9), corner_radius=4,
                          command=self._refresh_midi_ports).pack(padx=12, anchor="w")
            self.after(500, self._refresh_midi_ports)
        # Sidebar summary section
        ctk.CTkFrame(sb, height=2, fg_color=DIVIDER).pack(fill="x",padx=14,pady=(14,10))
        ctk.CTkLabel(sb, text="  STATUS", font=(FONT_HEADING,9,"bold"),
                     text_color=TEXT_MUTED, anchor="w").pack(fill="x",padx=14,pady=(0,4))
        for color, label in [
            (ACCENT_PINK, "Generated Songs"),
            (ACCENT_ORANGE, "Learned Models"),
            (ACCENT_GREEN, "Downloaded Files"),
        ]:
            row = ctk.CTkFrame(sb, fg_color="transparent", height=20)
            row.pack(fill="x", padx=20, pady=1); row.pack_propagate(False)
            ctk.CTkFrame(row, width=8, height=8, fg_color=color,
                         corner_radius=4).pack(side="right", padx=(4,0))
            ctk.CTkLabel(row, text=label, font=(FONT,9), text_color=TEXT_MUTED,
                         anchor="w").pack(side="left")

        ctk.CTkLabel(sb, text="v3.0.0", font=(FONT,9),
                     text_color=TEXT_MUTED).pack(side="bottom", pady=10)

        # ── Divider strip (3px like the Bunifu panel2) ──
        ctk.CTkFrame(self, width=3, fg_color=DEEP_BG,
                      corner_radius=0).pack(side="left", fill="y")

        # ── Content area ──
        self.content = ctk.CTkFrame(self, fg_color=CONTENT_BG, corner_radius=0)
        self.content.pack(side="right", fill="both", expand=True)
        # Title
        tb = ctk.CTkFrame(self.content, fg_color="transparent", height=44)
        tb.pack(fill="x", padx=20, pady=(12,0)); tb.pack_propagate(False)
        self.title_lbl = ctk.CTkLabel(tb, text="DASHBOARD",
                                       font=(FONT_HEADING,14,"bold"),
                                       text_color=TEXT_HEADING)
        self.title_lbl.pack(side="left")
        # Page container
        self.pc = ctk.CTkFrame(self.content, fg_color="transparent")
        self.pc.pack(fill="both", expand=True, padx=20, pady=(6,18))

        # ── Create Pages ──
        self.pages = {}
        self.dash = DashboardPage(self.pc, self)
        self.pages["dashboard"] = self.dash
        self.pages["download"] = DownloadPage(self.pc, self)
        self.pages["analyze"] = AnalyzePage(self.pc, self)
        self.pages["generate"] = GeneratePage(self.pc, self)
        self.pages["youtube"] = YouTubePage(self.pc, self)
        self.pages["theory"] = TheoryPage(self.pc, self)
        self.pages["player"] = PlayerPage(self.pc, self)
        self.pages["database"] = DatabasePage(self.pc, self)
        if _NEW_PAGES_OK:
            self.pages["chord_builder"] = ChordBuilderPage(self.pc, self)
            self.pages["step_seq"] = StepSequencerPage(self.pc, self)
            self.pages["arpeggiator"] = ArpeggiatorPage(self.pc, self)
            self.pages["smart_scale"] = SmartScalePage(self.pc, self)

        self.cur = None
        self.show_page("dashboard")

    def show_page(self, pid):
        if pid not in self.pages:
            return
        if self.cur: self.cur.pack_forget()
        pg = self.pages[pid]
        pg.pack(fill="both", expand=True)
        self.cur = pg
        titles = {
            "dashboard": "DASHBOARD", "download": "DOWNLOAD MIDI FILES",
            "analyze": "ANALYZE MIDI", "generate": "GENERATE SONGS",
            "youtube": "YOUTUBE TO MIDI", "theory": "MUSIC THEORY",
            "player": "PLAYER & PIANO ROLL", "database": "SONG DATABASE",
            "chord_builder": "CHORD BUILDER",
            "step_seq": "STEP SEQUENCER",
            "arpeggiator": "ARPEGGIATOR",
            "smart_scale": "SMART SCALE",
        }
        self.title_lbl.configure(text=titles.get(pid, ""))
        for k, b in self.nav.items():
            b.configure(fg_color=ACTIVE_BG if k == pid else "transparent",
                        text_color=ACCENT_BLUE if k == pid else TEXT_MUTED)

    # ── MIDI port helpers ────────────────────────────────────

    def _refresh_midi_ports(self):
        """Populate the MIDI output port combobox from available devices."""
        if not hasattr(self, "_midi_port_cb"):
            return
        try:
            from src.midi_live import list_output_devices
            devices = list_output_devices()
            if devices:
                names = [f"{idx}: {name}" for idx, name in devices]
                self._midi_port_cb.configure(values=names)
                # Select current device or first in list
                if self._midi_port_cb.get() in ("Loading…", "") or \
                        self._midi_port_cb.get() not in names:
                    self._midi_port_cb.set(names[0])
            else:
                self._midi_port_cb.configure(values=["No MIDI ports found"])
                self._midi_port_cb.set("No MIDI ports found")
        except Exception:
            self._midi_port_cb.configure(values=["Unavailable"])
            self._midi_port_cb.set("Unavailable")

    def _on_midi_port_change(self, selection: str):
        """Switch live MIDI output to the selected port."""
        try:
            idx = int(selection.split(":")[0])
            from src.midi_live import open_device
            open_device(idx)
        except Exception:
            pass

    def load_in_player(self, filepath: str):
        """Load a file in the Player page and switch to it."""
        player_page = self.pages["player"]
        player_page._current_file = filepath
        player_page.file_lbl.configure(text=Path(filepath).name)
        player_page.roll.load_midi(filepath)   # pianoroll guards internally
        player_page.prog.set(0)
        player_page._pause_btn.configure(text="\u23F8 Pause")
        self.show_page("player")


def main():
    app = MidiGeneratorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
