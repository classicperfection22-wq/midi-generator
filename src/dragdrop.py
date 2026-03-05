"""
Windows OLE drag-and-drop support for MIDI files.

Implements IDataObject + IDropSource via ctypes so that dragging
from the app performs a real Windows OLE drag — DAWs (Ableton,
FL Studio, Reaper, etc.) will receive the file as a proper drop.

Also exposes copy_files_to_clipboard for clipboard-paste workflows.
Includes error handling and logging for production use.
"""
import os
import sys
import struct
import ctypes
from pathlib import Path
from typing import Optional, Callable, Union
import logging


# Setup logging
logger = logging.getLogger(__name__)

if sys.platform != "win32":
    # Non-Windows stubs
    def start_file_drag(paths, on_complete: Optional[Callable] = None): 
        logger.warning("Drag-and-drop not available on non-Windows platforms")
        if on_complete:
            on_complete(False, "Not available on this platform")
    
    def copy_files_to_clipboard(paths): 
        logger.warning("Clipboard not available on non-Windows platforms")
    
    def open_in_explorer_selected(file_path):
        logger.warning("Explorer not available on non-Windows platforms")
else:
    _k32   = ctypes.windll.kernel32
    _u32   = ctypes.windll.user32
    _ole32 = ctypes.windll.ole32

    # ── HRESULT constants ────────────────────────────────────────────
    S_OK                     = 0
    S_FALSE                  = 1
    E_NOTIMPL                = ctypes.c_long(0x80004001).value
    E_NOINTERFACE            = ctypes.c_long(0x80004002).value
    E_OUTOFMEMORY            = ctypes.c_long(0x8007000E).value
    DV_E_FORMATETC           = ctypes.c_long(0x80040064).value
    OLE_E_ADVISENOTSUPPORTED = ctypes.c_long(0x80040003).value

    DROPEFFECT_COPY              = 1
    DRAGDROP_S_DROP              = 0x00040100
    DRAGDROP_S_CANCEL            = 0x00040101
    DRAGDROP_S_USEDEFAULTCURSORS = 0x00040102

    CF_HDROP      = 15
    GHND          = 0x0042          # GMEM_MOVEABLE | GMEM_ZEROINIT
    TYMED_HGLOBAL = 1
    MK_LBUTTON    = 0x0001
    MK_RBUTTON    = 0x0002

    # ── Interface GUIDs (Windows GUID memory layout) ─────────────────
    # Data1 stored little-endian, Data4 as raw bytes
    _IID_IUnknown    = bytes([0x00,0x00,0x00,0x00, 0x00,0x00, 0x00,0x00,
                               0xC0,0x00, 0x00,0x00,0x00,0x00,0x00,0x46])
    _IID_IDataObject = bytes([0x0E,0x01,0x00,0x00, 0x00,0x00, 0x00,0x00,
                               0xC0,0x00, 0x00,0x00,0x00,0x00,0x00,0x46])
    _IID_IDropSource = bytes([0x21,0x01,0x00,0x00, 0x00,0x00, 0x00,0x00,
                               0xC0,0x00, 0x00,0x00,0x00,0x00,0x00,0x46])

    WF = ctypes.WINFUNCTYPE
    HR = ctypes.HRESULT

    # ── COM structures ───────────────────────────────────────────────
    class FORMATETC(ctypes.Structure):
        _fields_ = [
            ("cfFormat", ctypes.c_ushort),
            ("ptd",      ctypes.c_void_p),
            ("dwAspect", ctypes.c_ulong),
            ("lindex",   ctypes.c_long),
            ("tymed",    ctypes.c_ulong),
        ]

    class STGMEDIUM(ctypes.Structure):
        _fields_ = [
            ("tymed",          ctypes.c_ulong),
            ("hGlobal",        ctypes.c_void_p),   # union — only hGlobal used
            ("pUnkForRelease", ctypes.c_void_p),
        ]

    # ── Helpers ──────────────────────────────────────────────────────
    def _build_dropfiles_hglobal(paths: list[str]) -> Optional[int]:
        """Build an HGLOBAL holding a DROPFILES header + UTF-16LE paths."""
        try:
            blob = b"".join(p.encode("utf-16-le") + b"\x00\x00" for p in paths) + b"\x00\x00"
            # DROPFILES: pFiles=20, pt=(0,0), fNC=0, fWide=1
            data = struct.pack("<IIIII", 20, 0, 0, 0, 1) + blob
            hm = _k32.GlobalAlloc(GHND, len(data))
            if not hm:
                logger.error("Failed to allocate global memory for drag data")
                return None
            ptr = _k32.GlobalLock(hm)
            ctypes.memmove(ptr, data, len(data))
            _k32.GlobalUnlock(hm)
            return hm
        except Exception as e:
            logger.error(f"Failed to build dropfiles hglobal: {e}")
            return None

    def _read_iid(riid) -> bytes:
        """Read 16-byte GUID from a REFIID pointer (ctypes c_void_p value)."""
        if not riid:
            return b"\x00" * 16
        try:
            return bytes((ctypes.c_byte * 16).from_address(riid))
        except Exception:
            return b"\x00" * 16

    # ── IDropSource vtable ───────────────────────────────────────────
    _DSS_QI  = WF(HR, ctypes.c_void_p, ctypes.c_void_p,
                  ctypes.POINTER(ctypes.c_void_p))
    _DSS_AR  = WF(ctypes.c_ulong, ctypes.c_void_p)
    _DSS_RL  = WF(ctypes.c_ulong, ctypes.c_void_p)
    _DSS_QCD = WF(HR, ctypes.c_void_p, ctypes.c_int, ctypes.c_ulong)
    _DSS_GFB = WF(HR, ctypes.c_void_p, ctypes.c_ulong)

    class _DSSVtbl(ctypes.Structure):
        _fields_ = [
            ("QueryInterface",    _DSS_QI),
            ("AddRef",            _DSS_AR),
            ("Release",           _DSS_RL),
            ("QueryContinueDrag", _DSS_QCD),
            ("GiveFeedback",      _DSS_GFB),
        ]

    class _DSSObj(ctypes.Structure):
        _fields_ = [("lpVtbl", ctypes.POINTER(_DSSVtbl))]

    def _make_drop_source():
        rc = [1]

        def qi(this, riid, ppv):
            g = _read_iid(riid)
            if g in (_IID_IUnknown, _IID_IDropSource):
                ppv[0] = this
                return S_OK
            ppv[0] = None
            return E_NOINTERFACE

        def ar(this): rc[0] += 1; return rc[0]
        def rl(this): rc[0] -= 1; return rc[0]

        def qcd(this, esc, ks):
            if esc:
                return DRAGDROP_S_CANCEL
            if not (ks & (MK_LBUTTON | MK_RBUTTON)):
                return DRAGDROP_S_DROP
            return S_OK

        def gfb(this, eff):
            return DRAGDROP_S_USEDEFAULTCURSORS

        cbs = (_DSS_QI(qi), _DSS_AR(ar), _DSS_RL(rl),
               _DSS_QCD(qcd), _DSS_GFB(gfb))
        vtbl = _DSSVtbl(*cbs)
        vtbl._cbs = cbs          # keep Python callbacks alive
        obj = _DSSObj(ctypes.pointer(vtbl))
        return obj, vtbl

    # ── IDataObject vtable ───────────────────────────────────────────
    _DO_QI   = WF(HR, ctypes.c_void_p, ctypes.c_void_p,
                  ctypes.POINTER(ctypes.c_void_p))
    _DO_AR   = WF(ctypes.c_ulong, ctypes.c_void_p)
    _DO_RL   = WF(ctypes.c_ulong, ctypes.c_void_p)
    _DO_GD   = WF(HR, ctypes.c_void_p, ctypes.POINTER(FORMATETC),
                  ctypes.POINTER(STGMEDIUM))
    _DO_GDH  = WF(HR, ctypes.c_void_p, ctypes.POINTER(FORMATETC),
                  ctypes.POINTER(STGMEDIUM))
    _DO_QGD  = WF(HR, ctypes.c_void_p, ctypes.POINTER(FORMATETC))
    _DO_GCFE = WF(HR, ctypes.c_void_p, ctypes.POINTER(FORMATETC),
                  ctypes.POINTER(FORMATETC))
    _DO_SD   = WF(HR, ctypes.c_void_p, ctypes.POINTER(FORMATETC),
                  ctypes.POINTER(STGMEDIUM), ctypes.c_int)
    _DO_EFE  = WF(HR, ctypes.c_void_p, ctypes.c_ulong,
                  ctypes.POINTER(ctypes.c_void_p))
    _DO_DA   = WF(HR, ctypes.c_void_p, ctypes.POINTER(FORMATETC),
                  ctypes.c_ulong, ctypes.c_void_p,
                  ctypes.POINTER(ctypes.c_ulong))
    _DO_DU   = WF(HR, ctypes.c_void_p, ctypes.c_ulong)
    _DO_EDA  = WF(HR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))

    class _DOVtbl(ctypes.Structure):
        _fields_ = [
            ("QueryInterface",        _DO_QI),
            ("AddRef",                _DO_AR),
            ("Release",               _DO_RL),
            ("GetData",               _DO_GD),
            ("GetDataHere",           _DO_GDH),
            ("QueryGetData",          _DO_QGD),
            ("GetCanonicalFormatEtc", _DO_GCFE),
            ("SetData",               _DO_SD),
            ("EnumFormatEtc",         _DO_EFE),
            ("DAdvise",               _DO_DA),
            ("DUnadvise",             _DO_DU),
            ("EnumDAdvise",           _DO_EDA),
        ]

    class _DOObj(ctypes.Structure):
        _fields_ = [("lpVtbl", ctypes.POINTER(_DOVtbl))]

    def _make_data_object(hglobal):
        rc = [1]

        def qi(this, riid, ppv):
            g = _read_iid(riid)
            if g in (_IID_IUnknown, _IID_IDataObject):
                ppv[0] = this
                return S_OK
            ppv[0] = None
            return E_NOINTERFACE

        def ar(this): rc[0] += 1; return rc[0]
        def rl(this): rc[0] -= 1; return rc[0]

        def gd(this, pfe, psm):
            fe = pfe[0]
            if fe.cfFormat == CF_HDROP and (fe.tymed & TYMED_HGLOBAL):
                sz  = _k32.GlobalSize(hglobal)
                dup = _k32.GlobalAlloc(GHND, sz)
                if not dup:
                    return ctypes.c_long(0x8007000E).value   # E_OUTOFMEMORY
                sp = _k32.GlobalLock(hglobal)
                dp = _k32.GlobalLock(dup)
                ctypes.memmove(dp, sp, sz)
                _k32.GlobalUnlock(hglobal)
                _k32.GlobalUnlock(dup)
                psm[0].tymed          = TYMED_HGLOBAL
                psm[0].hGlobal        = dup
                psm[0].pUnkForRelease = None
                return S_OK
            return DV_E_FORMATETC

        def gdh(this, pfe, psm):  return E_NOTIMPL
        def qgd(this, pfe):       return S_OK if pfe[0].cfFormat == CF_HDROP else S_FALSE
        def gcfe(this, pfi, pfo): return E_NOTIMPL
        def sd(this, pfe, psm, frel): return E_NOTIMPL
        def efe(this, dir_, pp):  return E_NOTIMPL
        def da(this, pfe, adv, sink, conn): return OLE_E_ADVISENOTSUPPORTED
        def du(this, conn):       return OLE_E_ADVISENOTSUPPORTED
        def eda(this, pp):        return OLE_E_ADVISENOTSUPPORTED

        cbs = (_DO_QI(qi),  _DO_AR(ar),   _DO_RL(rl),
               _DO_GD(gd),  _DO_GDH(gdh), _DO_QGD(qgd), _DO_GCFE(gcfe),
               _DO_SD(sd),  _DO_EFE(efe), _DO_DA(da),   _DO_DU(du),
               _DO_EDA(eda))
        vtbl = _DOVtbl(*cbs)
        vtbl._cbs = cbs          # keep Python callbacks alive
        obj = _DOObj(ctypes.pointer(vtbl))
        return obj, vtbl

    # ── OLE initialisation (once per thread) ─────────────────────────
    _ole_ready = False

    def _ensure_ole():
        global _ole_ready
        if not _ole_ready:
            _ole32.OleInitialize(None)
            _ole_ready = True

    # ── Public API ───────────────────────────────────────────────────
    def start_file_drag(
        file_paths: list[Union[str, Path]],
        on_complete: Optional[Callable[[bool, str], None]] = None,
    ) -> bool:
        """
        Perform a real Windows OLE drag-and-drop.
        Blocks until the user drops or cancels (DoDragDrop runs its
        own message pump, so the UI stays responsive during the drag).
        DAWs, Explorer, and other OLE drop targets will receive the file.
        
        Args:
            file_paths: List of file paths to drag
            on_complete: Optional callback(success, message)
        
        Returns:
            True if drag was initiated successfully
        """
        try:
            if not file_paths:
                msg = "No files provided for drag operation"
                logger.warning(msg)
                if on_complete:
                    on_complete(False, msg)
                return False
            
            # Convert to absolute paths and validate
            paths = []
            for p in file_paths:
                abs_p = os.path.abspath(str(p))
                if not os.path.exists(abs_p):
                    msg = f"File not found: {abs_p}"
                    logger.error(msg)
                    if on_complete:
                        on_complete(False, msg)
                    return False
                paths.append(abs_p)

            _ensure_ole()

            hglobal = _build_dropfiles_hglobal(paths)
            if not hglobal:
                msg = "Failed to build drag data"
                logger.error(msg)
                if on_complete:
                    on_complete(False, msg)
                return False

            try:
                do_obj, do_vtbl = _make_data_object(hglobal)
                ds_obj, ds_vtbl = _make_drop_source()

                effect = ctypes.c_ulong(0)
                result = _ole32.DoDragDrop(
                    ctypes.byref(do_obj),
                    ctypes.byref(ds_obj),
                    ctypes.c_ulong(DROPEFFECT_COPY),
                    ctypes.byref(effect),
                )
                
                success = result == DRAGDROP_S_DROP
                msg = (
                    "File dropped successfully" if success
                    else "Drag operation cancelled"
                )
                logger.info(f"Drag result: {msg} (code: {result})")
                if on_complete:
                    on_complete(success, msg)
                
                return success
                
            finally:
                _k32.GlobalFree(hglobal)
                
        except Exception as e:
            msg = f"Drag-and-drop error: {e}"
            logger.error(msg, exc_info=True)
            if on_complete:
                on_complete(False, msg)
            return False

    def copy_files_to_clipboard(file_paths: list[Union[str, Path]]) -> bool:
        """
        Copy file paths to the Windows clipboard as CF_HDROP.
        The user can then paste (Ctrl+V) into Explorer, DAWs, etc.
        
        Args:
            file_paths: List of file paths to copy
        
        Returns:
            True if successful
        """
        try:
            if not file_paths:
                logger.warning("No files provided for clipboard copy")
                return False
            
            paths = [os.path.abspath(str(p)) for p in file_paths]
            
            try:
                blob = b"".join(
                    p.encode("utf-16-le") + b"\x00\x00" for p in paths
                ) + b"\x00\x00"
                data = struct.pack("<IIIII", 20, 0, 0, 0, 1) + blob
                
                hm = _k32.GlobalAlloc(GHND, len(data))
                if not hm:
                    logger.error("Failed to allocate memory for clipboard")
                    return False
                
                ptr = _k32.GlobalLock(hm)
                ctypes.memmove(ptr, data, len(data))
                _k32.GlobalUnlock(hm)
                
                if _u32.OpenClipboard(0):
                    try:
                        _u32.EmptyClipboard()
                        _u32.SetClipboardData(CF_HDROP, hm)
                        logger.info(f"Copied {len(paths)} file(s) to clipboard")
                        return True
                    finally:
                        _u32.CloseClipboard()
                else:
                    logger.error("Failed to open clipboard")
                    _k32.GlobalFree(hm)
                    return False
                    
            except Exception as e:
                logger.error(f"Failed to copy to clipboard: {e}", exc_info=True)
                return False
                
        except Exception as e:
            logger.error(f"Clipboard copy error: {e}", exc_info=True)
            return False

    def open_in_explorer_selected(file_path: Union[str, Path]) -> bool:
        """
        Open Explorer with the file selected.
        
        Args:
            file_path: Path to file to show in explorer
        
        Returns:
            True if successful
        """
        try:
            abs_path = os.path.abspath(str(file_path))
            if not os.path.exists(abs_path):
                logger.error(f"File not found: {abs_path}")
                return False
            
            os.system(f'explorer /select,"{abs_path}"')
            logger.info(f"Opened explorer for: {abs_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to open explorer: {e}", exc_info=True)
            return False

    def safe_file_drag(
        file_path: Union[str, Path],
        on_complete: Optional[Callable[[bool, str], None]] = None,
    ) -> bool:
        """
        Safely drag a single MIDI file to a DAW.
        Handles all errors gracefully and provides user feedback.
        
        Args:
            file_path: MIDI file to drag
            on_complete: Callback with (success, message)
        
        Returns:
            True if successful
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            msg = f"File not found: {file_path}"
            logger.error(msg)
            if on_complete:
                on_complete(False, msg)
            return False
        
        if file_path.suffix.lower() not in ['.mid', '.midi']:
            msg = f"Not a MIDI file: {file_path}"
            logger.error(msg)
            if on_complete:
                on_complete(False, msg)
            return False
        
        return start_file_drag([str(file_path)], on_complete)
