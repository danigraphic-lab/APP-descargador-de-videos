# -*- coding: utf-8 -*-
"""
Descargador de vídeos — app local para Windows.
Motor: yt-dlp + FFmpeg. Interfaz: PySide6 (Qt).

Instalar o actualizar: doble clic en instalar.bat.
Abrir: acceso directo del escritorio o del menú Inicio (no abrir este .py con doble clic).
"""
import sys
import os
import re
import gc
import hashlib
import html
import json
import math
import wave
import struct
import shutil
import subprocess
import threading
import tempfile
import time
_T0 = time.perf_counter()
import traceback
import urllib.request
from pathlib import Path

from PySide6.QtCore import (Qt, QObject, Signal, QRunnable, QThreadPool, QTimer,
                            QSize, QRectF, QPointF, QStandardPaths, QUrl, QEvent, QRect, QPoint,
                            QPropertyAnimation, QEasingCurve, QCoreApplication)
from PySide6.QtGui import (QIcon, QPixmap, QPainter, QColor, QFont, QImage, QPen,
                           QPainterPath, QLinearGradient, QKeySequence, QShortcut, QPolygonF, QBrush,
                           QDesktopServices, QFontMetrics, QPalette, QGuiApplication)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QWidget, QMainWindow, QHBoxLayout,
                               QVBoxLayout, QLabel, QLineEdit, QPushButton, QComboBox,
                               QListWidget, QListWidgetItem, QStackedWidget,
                               QProgressBar, QFileDialog, QMessageBox, QCheckBox,
                               QFrame, QStyledItemDelegate, QAbstractItemView,
                               QStyle, QGridLayout, QMenu, QToolButton, QScrollArea,
                               QListView, QLayout, QScrollBar, QSizePolicy, QStyleOptionButton)

APP_NAME = "Descargador de vídeos"
APP_VERSION = "2.1.8"
AUTHOR = "danigraphic"
COOKIES_EXT_URL = "https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc"
AUTHOR_URL = "https://www.instagram.com/danigraphic/"
AUTHOR_LINKS = (("instagram", AUTHOR_URL),
                ("tiktok", "https://www.tiktok.com/@danigraphic"),
                ("youtube", "https://www.youtube.com/@danigraphic_yt"),
                ("facebook", "https://www.facebook.com/danigraphic.es/"))
APP_ID = "DaniGraphic.Descargador"
ICON_REV = "2"
APP_DIR = Path(__file__).resolve().parent
CFG_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Descargador"
OLD_DIR = Path(os.environ.get("APPDATA") or Path.home()) / "DescargadorVideos"
ERR_LOG = CFG_DIR / "errores.log"
LOGO_DIRS = (APP_DIR / "assets" / "logos", APP_DIR / "iconos")
CFG_FILE = CFG_DIR / "config.json"
DEFAULT_CFG = {"theme": "system", "browser": "", "cookiefile": "", "sound": True}
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# Orden de las secciones (por frecuencia de uso). Kick, siempre la última.
PLATFORMS = [
    dict(key="youtube", name="YouTube", badge="YT", color="#E5173F",
         rx=r"(^|\.)(youtube\.com|youtu\.be|youtube-nocookie\.com)$"),
    dict(key="instagram", name="Instagram", badge="IG", color="#C13584",
         rx=r"(^|\.)(instagram\.com|instagr\.am)$"),
    dict(key="tiktok", name="TikTok", badge="TT", color="#1B1B1F",
         rx=r"(^|\.)tiktok\.com$"),
    dict(key="pinterest", name="Pinterest", badge="P", color="#E60023",
         rx=r"(^|\.)(pinterest\.[a-z.]+|pin\.it)$"),
    dict(key="facebook", name="Facebook", badge="f", color="#1877F2",
         rx=r"(^|\.)(facebook\.com|fb\.watch|fb\.com)$"),
    dict(key="twitch", name="Twitch", badge="TW", color="#8C45F5",
         rx=r"(^|\.)twitch\.tv$"),
    dict(key="x", name="X", badge="X", color="#1B1B1F",
         rx=r"(^|\.)(x\.com|twitter\.com|t\.co)$"),
    dict(key="threads", name="Threads", badge="@", color="#1B1B1F",
         rx=r"(^|\.)threads\.(net|com)$"),
    dict(key="reddit", name="Reddit", badge="R", color="#FF4500",
         rx=r"(^|\.)(reddit\.com|redd\.it)$"),
    dict(key="kick", name="Kick", badge="K", color="#2FBF2F",
         rx=r"(^|\.)kick\.com$"),
]
PLAT_BY_KEY = {p["key"]: p for p in PLATFORMS}

# Fondos neutros; el turquesa solo en lo destacado
THEMES = {
    "light": dict(bg="#F5F4EE", panel="#FFFFFF", border="#E2E0D7", text="#1F1E1B",
                  muted="#64625B", accent="#0B8579", accent_h="#096E64",
                  on_accent="#FFFFFF", sel="#D5EEEA", hover="#EFEEE7",
                  ok="#1E8E5A", warn="#B7791F", error="#C73B3B",
                  amber="#F2B01E", amber_h="#DDA00F", on_amber="#2A2000",
                  sky="#2F6FDB", sky_h="#E3ECFB"),
    "dark": dict(bg="#262624", panel="#30302E", border="#43423E", text="#EDEBE4",
                 muted="#A9A79F", accent="#2DD4BF", accent_h="#5EEAD4",
                 on_accent="#06302B", sel="#2A4A46", hover="#3A3A37",
                 ok="#4ADE9A", warn="#F0B84A", error="#F27878",
                 amber="#F5C451", amber_h="#FFD166", on_amber="#2A2000",
                 sky="#7FA8FF", sky_h="#223153"),
}
FINISHED = ("done", "error", "cancelled", "interrupted")
SINGLE_NAME = "DaniGraphic.DescargadorVideos.instancia"
HIST_FILE = CFG_DIR / "historial.json"
THUMB_DIR = CFG_DIR / "miniaturas"
MAX_HIST = 50
TMP_ROOT = Path(tempfile.gettempdir()) / "DescargadorVideos"


# ───────────────────────────── utilidades ─────────────────────────────

class Cancelled(Exception):
    pass


class Paused(Exception):
    pass


def remove_tree(path, tries=8):
    """Borra una carpeta temporal; reintenta y fuerza al recolector para soltar archivos abiertos."""
    for _ in range(tries):
        gc.collect()
        shutil.rmtree(path, ignore_errors=True)
        if not os.path.exists(path):
            return True
        time.sleep(0.4)
    return False


def migrate_old_data():
    """Trae los datos de la versión anterior (%APPDATA%\\DescargadorVideos) sin borrar el original."""
    try:
        if not OLD_DIR.exists() or (CFG_DIR / "config.json").exists() or (CFG_DIR / "historial.json").exists():
            return
        CFG_DIR.mkdir(parents=True, exist_ok=True)
        for name in ("config.json", "historial.json", "registro.txt"):
            src = OLD_DIR / name
            if src.exists():
                shutil.copy2(src, CFG_DIR / name)
        for name in ("miniaturas", "rescatados"):
            src = OLD_DIR / name
            if src.is_dir():
                shutil.copytree(src, CFG_DIR / name, dirs_exist_ok=True)
        (CFG_DIR / "migrado_desde.txt").write_text(str(OLD_DIR), encoding="utf-8")
    except Exception:
        log_exception("Migración de datos antiguos")


def log_exception(where, exc_info=None):
    try:
        CFG_DIR.mkdir(parents=True, exist_ok=True)
        et, ev, tb = exc_info or sys.exc_info()
        with open(ERR_LOG, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] v{APP_VERSION} · {where}\n")
            f.write("".join(traceback.format_exception(et, ev, tb)) + "\n")
    except Exception:
        pass


def install_error_log():
    def hook(et, ev, tb):
        log_exception("Error no controlado", (et, ev, tb))
        try:
            sys.__excepthook__(et, ev, tb)
        except Exception:
            pass

    sys.excepthook = hook
    threading.excepthook = lambda a: log_exception(f"Error en hilo {a.thread.name if a.thread else ''}",
                                                   (a.exc_type, a.exc_value, a.exc_traceback))


def find_tool(name):
    """Busca un ejecutable en el PATH y, si no, donde lo deja winget (el PATH no se refresca hasta reiniciar sesión)."""
    p = shutil.which(name)
    if p:
        return p
    exe = name + (".exe" if os.name == "nt" else "")
    la = os.environ.get("LOCALAPPDATA", "")
    cands = []
    if la:
        cands.append(Path(la) / "Microsoft" / "WinGet" / "Links" / exe)
        pk = Path(la) / "Microsoft" / "WinGet" / "Packages"
        if pk.is_dir():
            try:
                for d in pk.iterdir():
                    if d.is_dir():
                        cands += list(d.glob(exe)) + list(d.glob("*/" + exe)) + list(d.glob("*/bin/" + exe))
            except Exception:
                pass
    cands.append(Path.home() / ".deno" / "bin" / exe)
    for c in cands:
        if c.is_file():
            return str(c)
    return None


def setup_tool_paths():
    """Añade al PATH del proceso las carpetas de FFmpeg y Deno si están instalados pero Windows aún no las ve.
    Las rutas encontradas se guardan en herramientas.json para no buscarlas en cada arranque."""
    cache_f = CFG_DIR / "herramientas.json"
    try:
        cache = json.loads(cache_f.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    changed = False
    for name in ("ffmpeg", "ffprobe", "deno"):
        p = cache.get(name)
        if not (p and os.path.isfile(p)):
            p = find_tool(name)
            if p and cache.get(name) != p:
                cache[name] = p
                changed = True
        if p:
            d = os.path.dirname(p)
            if d.lower() not in os.environ.get("PATH", "").lower().split(os.pathsep):
                os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
    if changed:
        try:
            CFG_DIR.mkdir(parents=True, exist_ok=True)
            cache_f.write_text(json.dumps(cache, indent=1), encoding="utf-8")
        except Exception:
            pass


_MARKS = []


def _process_age_ms():
    """Milisegundos desde que Windows creó el proceso (incluye el arranque de Python)."""
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = wintypes.HANDLE   # sin esto, el identificador se corta en 64 bits
        FT = ctypes.POINTER(wintypes.FILETIME)
        k32.GetProcessTimes.argtypes = [wintypes.HANDLE, FT, FT, FT, FT]
        k32.GetProcessTimes.restype = wintypes.BOOL
        c, e, k, u = (wintypes.FILETIME() for _ in range(4))
        if not k32.GetProcessTimes(k32.GetCurrentProcess(), ctypes.byref(c), ctypes.byref(e),
                                   ctypes.byref(k), ctypes.byref(u)):
            raise OSError("GetProcessTimes")
        now = wintypes.FILETIME()
        k32.GetSystemTimeAsFileTime(ctypes.byref(now))
        f = lambda t: (t.dwHighDateTime << 32) | t.dwLowDateTime
        ms = (f(now) - f(c)) / 10000.0
        if not (0 <= ms < 600000):   # dato absurdo: se descarta
            raise ValueError(ms)
        return ms
    except Exception:
        return (time.perf_counter() - _T0) * 1000.0


def mark(stage):
    _MARKS.append((stage, _process_age_ms()))


def write_startup_log():
    """inicio.log: tiempos de cada etapa del arranque (se guardan las últimas 20 aperturas)."""
    try:
        CFG_DIR.mkdir(parents=True, exist_ok=True)
        f = CFG_DIR / "inicio.log"
        line = time.strftime("%Y-%m-%d %H:%M:%S") + f" v{APP_VERSION} · " + " · ".join(
            f"{n} {ms / 1000:.2f} s" for n, ms in _MARKS)
        old = f.read_text(encoding="utf-8").splitlines()[-19:] if f.exists() else []
        f.write_text("\n".join(old + [line]) + "\n", encoding="utf-8")
    except Exception:
        pass


def yt_dlp_version():
    """Versión de yt-dlp sin cargarlo (cargarlo entero tarda 1-3 s)."""
    try:
        from importlib.metadata import version
        return version("yt-dlp")
    except Exception:
        return None


def set_awake(on):
    """Impide que el PC se suspenda mientras hay descargas (y lo restaura al terminar)."""
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if on else 0))
    except Exception:
        pass


def pythonw_path():
    pw = Path(sys.executable).with_name("pythonw.exe")
    return pw if pw.exists() else Path(sys.executable)


def set_window_identity(hwnd, ico):
    """Identidad de la ventana en la barra de tareas: anclarla abre esta app y no pythonw."""
    if os.name != "nt" or not hwnd:
        return
    try:
        import ctypes
        import uuid
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort),
                        ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]

        def guid(txt):
            u = uuid.UUID(txt)
            return GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))

        class PROPERTYKEY(ctypes.Structure):
            _fields_ = [("fmtid", GUID), ("pid", ctypes.c_ulong)]

        class PROPVARIANT(ctypes.Structure):
            _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort),
                        ("r3", ctypes.c_ushort), ("p", ctypes.c_void_p), ("pad", ctypes.c_void_p)]

        iid = guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")
        store = ctypes.c_void_p()
        hr = ctypes.windll.shell32.SHGetPropertyStoreForWindow(wintypes.HWND(hwnd), ctypes.byref(iid),
                                                                ctypes.byref(store))
        if hr != 0 or not store:
            return
        vtbl = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        set_value = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY),
                                       ctypes.POINTER(PROPVARIANT))(vtbl[6])
        commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
        release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
        fmt = guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3")
        keep = []

        def put(pid, text):
            buf = ctypes.create_unicode_buffer(text)
            keep.append(buf)
            pv = PROPVARIANT()
            pv.vt = 31  # VT_LPWSTR
            pv.p = ctypes.cast(buf, ctypes.c_void_p)
            set_value(store, ctypes.byref(PROPERTYKEY(fmt, pid)), ctypes.byref(pv))

        launcher = APP_DIR / "Descargador.pyw"
        put(2, f'"{pythonw_path()}" "{launcher}"')          # RelaunchCommand
        put(4, APP_NAME)                                      # RelaunchDisplayNameResource
        if ico:
            put(3, f"{ico},0")                               # RelaunchIconResource
        put(5, APP_ID)                                        # AppUserModel.ID (siempre el último)
        commit(store)
        release(store)
    except Exception:
        log_exception("Identidad de la ventana")


def rgba(hexcol, alpha255):
    c = hexcol.lstrip("#")
    return f"rgba({int(c[0:2], 16)},{int(c[2:4], 16)},{int(c[4:6], 16)},{alpha255})"


def load_cfg():
    cfg = dict(DEFAULT_CFG)
    try:
        cfg.update(json.loads(CFG_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass
    return cfg


def save_cfg(cfg):
    try:
        CFG_DIR.mkdir(parents=True, exist_ok=True)
        CFG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except Exception:
        pass


def downloads_dir():
    p = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
    return p or str(Path.home() / "Downloads")


def detect_platform(url):
    from urllib.parse import urlparse
    host = (urlparse(url).hostname or "").lower()
    for p in PLATFORMS:
        if re.search(p["rx"], host):
            return p["key"]
    return None


def fmt_time(sec):
    try:
        sec = int(sec)
    except Exception:
        return ""
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def fmt_tag(sec):
    sec = int(sec)
    h, r = divmod(sec, 3600)
    m, x = divmod(r, 60)
    return f"{h}h{m:02d}m{x:02d}s" if h else f"{m}m{x:02d}s"


def parse_time(txt):
    txt = (txt or "").strip().replace(",", ".")
    if not txt:
        return None
    parts = txt.split(":")
    if len(parts) > 3:
        raise ValueError
    v = 0.0
    for part in parts:
        v = v * 60 + float(part)
    if v < 0:
        raise ValueError
    return v


def fmt_size(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.1f} {u}" if u != "B" else f"{int(n)} B"
        n /= 1024


def quality_label(short):
    return {4320: "8K (4320p)", 2160: "4K (2160p)", 1440: "2K (1440p)"}.get(short, f"{short}p")


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", s or "").strip(" .")
    return s or "miniatura"


def unique_path(p):
    p = Path(p)
    if not p.exists():
        return p
    i = 2
    while True:
        q = p.with_name(f"{p.stem} ({i}){p.suffix}")
        if not q.exists():
            return q
        i += 1


def http_get(url, timeout=25):
    headers = {"User-Agent": UA}
    if re.search(r"tiktok|musical\.ly|byteimg|ibyteimg", url, re.I):
        headers["Referer"] = "https://www.tiktok.com/"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def find_js_runtime():
    for rt in ("deno", "node", "bun"):
        if shutil.which(rt):
            return rt
    return None


def has_curl_cffi():
    import importlib.util
    return importlib.util.find_spec("curl_cffi") is not None


def friendly_error(e):
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(e)).replace("ERROR: ", "").strip()
    low = msg.lower()
    if any(k in low for k in ("unable to extract webpage video data", "rehydration", "impersonat",
                              "unable to extract universal data")):
        if not has_curl_cffi():
            return ("TikTok exige imitar un navegador y falta el componente curl_cffi. Cierra la app y "
                    "vuelve a ejecutar instalar.bat: lo instala solo.")
        return ("TikTok ha rechazado la petición. Pulsa «Actualizar yt-dlp» en Ajustes y reabre la app; "
                "si sigue igual, elige en Ajustes el navegador con tu sesión de TikTok iniciada o prueba con otra red.")
    if "ip address is blocked" in low or "blocked from accessing" in low:
        return ("TikTok bloquea tu conexión para esta publicación. Prueba con otra red o con tu sesión "
                "del navegador (Ajustes).")
    if any(k in low for k in ("dpapi", "cookie database", "could not copy", "failed to decrypt",
                              "could not find", "cookies from browser")) and "cookie" in low:
        return ("No se pudieron leer las cookies del navegador elegido. Ciérralo del todo y "
                "reintenta, prueba con Firefox o usa un archivo cookies.txt (Ajustes).")
    if any(k in low for k in ("n challenge", "signature solving failed", "javascript runtime",
                              "only images are available", "js runtime")):
        return ("YouTube necesita un intérprete de JavaScript. Instálalo con «winget install "
                "DenoLand.Deno», reinicia el equipo o la sesión y vuelve a abrir la app.")
    if "unsupported url" in low:
        return "Enlace no compatible o sin vídeo descargable en esa publicación."
    if any(k in low for k in ("sign in", "log in", "login", "private", "authentication",
                              "age-restricted", "not a bot", "members-only", "members only",
                              "cookies", "requires authentication", "rate-limit", "restricted")):
        return ("Este contenido necesita iniciar sesión (por ejemplo, vídeos con restricción de edad). "
                "Ve a Ajustes (abajo a la izquierda), elige el navegador con tu sesión iniciada o carga "
                "un archivo cookies.txt, y vuelve a intentarlo.")
    if "ffmpeg" in low and any(k in low for k in ("not found", "not installed", "no such file")):
        return "No se encuentra FFmpeg. Instálalo con «winget install Gyan.FFmpeg»."
    if any(k in low for k in ("urlopen error", "getaddrinfo", "timed out", "connection reset",
                              "unable to download webpage")):
        return "Sin conexión o la web no responde. Revisa tu red y reintenta."
    if any(k in low for k in ("video unavailable", "not available", "has been removed", "deleted",
                              "this video is")):
        return "El vídeo no está disponible (borrado, privado o bloqueado por región)."
    return msg[:260] or "Error desconocido."


def base_ydl_opts(cfg):
    o = {"quiet": True, "no_warnings": True, "noplaylist": True, "windowsfilenames": True,
         "socket_timeout": 30, "retries": 5, "fragment_retries": 5,
         "concurrent_fragment_downloads": 4, "color": "never"}
    cf = cfg.get("cookiefile")
    if cf and Path(cf).exists():
        o["cookiefile"] = cf
    elif cfg.get("browser"):
        o["cookiesfrombrowser"] = (cfg["browser"],)
    rt = find_js_runtime()
    if rt:
        o["js_runtimes"] = {rt: {}}
    ff = shutil.which("ffmpeg")
    if ff:
        o["ffmpeg_location"] = os.path.dirname(ff)
    return o


def summarize(info):
    """Resume lo que necesita la interfaz a partir de la información de yt-dlp."""
    is_pl = info.get("_type") == "playlist"
    entries = [e for e in (info.get("entries") or []) if e]
    base = entries[0] if (is_pl and entries) else info
    n = len(entries) if is_pl and entries else 1
    fmts = base.get("formats") or []
    vids = []
    for f in fmts:
        if f.get("vcodec") == "none" or not f.get("height"):
            continue
        h = int(f["height"])
        w = int(f.get("width") or 0)
        vids.append((min(w, h) if w else h, h, f))
    if not vids and base.get("height"):
        h = int(base["height"])
        w = int(base.get("width") or 0)
        vids.append((min(w, h) if w else h, h, base))
    max_short = max((s for s, _, _ in vids), default=None)
    levels = {}
    for s, h, _ in vids:
        levels[s] = max(levels.get(s, 0), h)
    top = [f for s, _, f in vids if s == max_short]
    vcodecs = sorted({(f.get("vcodec") or "").split(".")[0] for f in top} - {""})
    aud = [f for f in fmts if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none")]
    ast = {}
    for f in aud:
        k = ((f.get("acodec") or "").split(".")[0], f.get("ext") or "")
        ast[k] = max(ast.get(k, 0.0), float(f.get("abr") or f.get("tbr") or 0))
    anames = {"mp4a": "AAC", "opus": "Opus", "vorbis": "Vorbis", "mp3": "MP3"}
    astreams = sorted(({"codec": anames.get(c, c), "ext": e, "abr": v} for (c, e), v in ast.items()),
                      key=lambda x: -x["abr"])
    best_abr = max((a["abr"] for a in astreams), default=0.0)
    m4a_abr = max((a["abr"] for a in astreams if a["ext"] == "m4a"), default=0.0)
    turl = pick_thumbnail(base, info)
    return {
        "title": base.get("title") or info.get("title") or "",
        "uploader": base.get("uploader") or base.get("channel") or info.get("uploader") or "",
        "duration": base.get("duration"),
        "thumbnail": turl,
        "n": n,
        "max_short": max_short,
        "levels": levels,
        "fps": max((f.get("fps") or 0 for f in top), default=0),
        "portrait": any((f.get("width") or 0) and f.get("height", 0) > f["width"] for f in top),
        "vcodecs": vcodecs,
        "h264_at_max": any((f.get("vcodec") or "").startswith("avc1") for f in top),
        "vexts": sorted({f.get("ext") for _, _, f in vids if f.get("ext")}),
        "aexts": sorted({f.get("ext") for f in aud if f.get("ext")}),
        "astreams": astreams, "best_abr": best_abr, "m4a_abr": m4a_abr,
        "has_webm": any(f.get("ext") == "webm" for _, _, f in vids),
    }


def pick_thumbnail(base, info):
    thumbs = [t for t in (base.get("thumbnails") or []) if t.get("url")]
    ids = {t.get("id") for t in thumbs}
    # TikTok: «cover» es la portada real; «originCover/origin_cover» es solo el primer fotograma
    if ids & {"cover", "originCover", "origin_cover", "dynamicCover", "dynamic_cover"}:
        for want in ("cover", "thumbnail", "originCover", "origin_cover"):
            c = [t for t in thumbs if t.get("id") == want]
            if c:
                return c[0]["url"]
    pool = [t for t in thumbs if not re.search(r"\.webp(\?|$)", t["url"], re.I)] or thumbs
    return pool[-1]["url"] if pool else (base.get("thumbnail") or info.get("thumbnail"))


LOG_FILE = CFG_DIR / "registro.txt"
RESCUE_DIR = CFG_DIR / "rescatados"
PARTIAL_RX = re.compile(r"(\.part|\.ytdl|\.temp|\.tmp|\.part-Frag\d+)$|\.f[0-9a-z_-]+\.[a-z0-9]+$", re.I)


def find_output(folder):
    """Archivo terminado más grande dentro de una carpeta (ignora fragmentos y partes)."""
    best, size = None, -1
    for root, _d, files in os.walk(folder):
        for f in files:
            if PARTIAL_RX.search(f):
                continue
            p = os.path.join(root, f)
            try:
                sz = os.path.getsize(p)
            except OSError:
                continue
            if sz > size:
                best, size = p, sz
    return best if size > 0 else None


def deliver(src, dest_dir):
    """Mueve el archivo terminado a la carpeta de destino y comprueba que ha llegado."""
    src = Path(src)
    target = unique_path(Path(dest_dir) / src.name)
    try:
        shutil.move(str(src), str(target))
    except Exception as e:
        RESCUE_DIR.mkdir(parents=True, exist_ok=True)
        resc = unique_path(RESCUE_DIR / src.name)
        try:
            shutil.move(str(src), str(resc))
            where = f" Se ha guardado en {resc}."
        except Exception:
            where = ""
        raise RuntimeError(f"Windows no deja guardar el archivo en la carpeta de destino ({e.__class__.__name__}: {e})."
                           f"{where} Elige otra carpeta o revisa el «Acceso controlado a carpetas» del antivirus.")
    if not target.exists() or target.stat().st_size == 0:
        raise RuntimeError(f"El archivo no ha llegado a la carpeta de destino ({target}).")
    return str(target)


_log_lock = threading.Lock()


def write_log(job, outcome, extra=""):
    try:
        CFG_DIR.mkdir(parents=True, exist_ok=True)
        with _log_lock:
            if LOG_FILE.exists() and LOG_FILE.stat().st_size > 1_000_000:
                old = LOG_FILE.read_text(encoding="utf-8", errors="replace")[-300_000:]
                LOG_FILE.write_text(old, encoding="utf-8")
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {outcome.upper()} · {job.kind} · {job.label}\n"
                        f"  enlace: {job.url}\n  destino: {job.dest}\n  archivo: {job.path or '-'}\n")
                if extra:
                    f.write("  detalle: " + extra.strip().replace("\n", "\n           ") + "\n")
                for line in job.log[-15:]:
                    f.write("  yt-dlp: " + line + "\n")
                f.write("\n")
    except Exception:
        pass


class JobLogger:
    """Recoge los avisos y errores de yt-dlp de una descarga para el registro."""

    def __init__(self, job):
        self.job = job

    def _add(self, msg):
        msg = re.sub(r"\x1b\[[0-9;]*m", "", str(msg)).strip()
        if msg and not msg.startswith("[download]"):
            self.job.log.append(msg[:400])
            del self.job.log[:-40]

    def debug(self, msg):
        if msg.startswith(("[Merger]", "[MoveFiles]", "[ExtractAudio]", "[VideoRemuxer]", "Deleting")):
            self._add(msg)

    def info(self, msg):
        self._add(msg)

    def warning(self, msg):
        self._add("AVISO: " + str(msg))

    def error(self, msg):
        self._add("ERROR: " + str(msg))


def final_path(info):
    if info.get("_type") == "playlist" and info.get("entries"):
        info = next((e for e in info["entries"] if e), info)
    rd = info.get("requested_downloads") or []
    if rd and rd[0].get("filepath"):
        return rd[0]["filepath"]
    return info.get("filepath") or info.get("_filename")


def system_is_dark():
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:
        return QGuiApplication.palette().color(QPalette.Window).lightness() < 128


# ───────────────────────────── iconos y sonido ─────────────────────────────

def make_app_pixmap(size=256):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0, QColor("#19C3B0"))
    g.setColorAt(1, QColor("#0A6577"))
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size, size), size * 0.23, size * 0.23)
    p.fillPath(path, g)
    gloss = QLinearGradient(0, 0, 0, size * 0.55)
    gloss.setColorAt(0, QColor(255, 255, 255, 70))
    gloss.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(path, gloss)
    pen = QPen(QColor("white"), size * 0.085)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    s = size
    p.drawLine(int(s * .5), int(s * .21), int(s * .5), int(s * .58))
    arrow = QPainterPath()
    arrow.moveTo(s * .33, s * .43)
    arrow.lineTo(s * .5, s * .60)
    arrow.lineTo(s * .67, s * .43)
    p.drawPath(arrow)
    tray = QPainterPath()
    tray.moveTo(s * .25, s * .66)
    tray.lineTo(s * .25, s * .78)
    tray.lineTo(s * .75, s * .78)
    tray.lineTo(s * .75, s * .66)
    p.drawPath(tray)
    p.end()
    return pm


def _glyph_path(text, px, cx, cy, family="Segoe UI", bold=True):
    f = QFont(family)
    f.setPixelSize(px)
    f.setBold(bold)
    path = QPainterPath()
    path.addText(0, 0, f, text)
    br = path.boundingRect()
    path.translate(cx - br.center().x(), cy - br.center().y())
    return path


def _poly(*pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


def _ico_youtube(p):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#FF0000"))
    p.drawRoundedRect(QRectF(3, 20, 94, 60), 20, 20)
    p.setBrush(QColor("white"))
    p.drawPolygon(_poly((41, 35), (41, 65), (67, 50)))


def _ico_instagram(p):
    g = QLinearGradient(0, 100, 100, 0)
    for pos, col in ((0.0, "#FEDA75"), (0.25, "#FA7E1E"), (0.5, "#D62976"),
                     (0.75, "#962FBF"), (1.0, "#4F5BD5")):
        g.setColorAt(pos, QColor(col))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(QRectF(4, 4, 92, 92), 26, 26)
    p.setPen(QPen(QColor("white"), 6.5))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(QRectF(24, 24, 52, 52), 16, 16)
    p.drawEllipse(QPointF(50, 50), 12.5, 12.5)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("white"))
    p.drawEllipse(QPointF(67, 33), 3.8, 3.8)


def _ico_tiktok(p):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#000000"))
    p.drawRoundedRect(QRectF(4, 4, 92, 92), 24, 24)

    def note(d, color):
        pen = QPen(QColor(color), 7)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(42 + d, 66 + d), 11, 11)
        path = QPainterPath()
        path.moveTo(53 + d, 66 + d)
        path.lineTo(53 + d, 27 + d)
        path.cubicTo(54 + d, 38 + d, 61 + d, 43 + d, 71 + d, 44 + d)
        p.drawPath(path)

    note(-2.2, "#25F4EE")
    note(2.2, "#FE2C55")
    note(0, "#FFFFFF")


def _ico_pinterest(p):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#E60023"))
    p.drawEllipse(QRectF(4, 4, 92, 92))
    p.setBrush(QColor("white"))
    p.drawPath(_glyph_path("P", 74, 50, 51))


def _ico_facebook(p):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#1877F2"))
    p.drawEllipse(QRectF(4, 4, 92, 92))
    clip = QPainterPath()
    clip.addEllipse(QRectF(4, 4, 92, 92))
    p.setClipPath(clip)
    f = _glyph_path("f", 112, 0, 0)
    f.translate(57, 104 - f.boundingRect().bottom())
    p.setBrush(QColor("white"))
    p.drawPath(f)
    p.setClipping(False)


def _ico_twitch(p):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#9146FF"))
    p.drawRoundedRect(QRectF(4, 4, 92, 92), 22, 22)
    p.setBrush(QColor("white"))
    p.drawPolygon(_poly((24, 20), (24, 66), (38, 66), (38, 79), (52, 66), (64, 66), (76, 54), (76, 20)))
    p.setBrush(QColor("#9146FF"))
    p.drawRect(QRectF(44, 30, 5.5, 15))
    p.drawRect(QRectF(60, 30, 5.5, 15))


def _ico_x(p):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#000000"))
    p.drawRoundedRect(QRectF(4, 4, 92, 92), 24, 24)
    p.setBrush(QColor("white"))
    p.drawPolygon(_poly((27, 25), (39, 25), (73, 75), (61, 75)))
    pen = QPen(QColor("white"), 4.6)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(29, 75), QPointF(71, 25))


def _ico_threads(p):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#000000"))
    p.drawRoundedRect(QRectF(4, 4, 92, 92), 24, 24)
    p.setBrush(QColor("white"))
    p.drawPath(_glyph_path("@", 66, 50, 52))


def _ico_reddit(p):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#FF4500"))
    p.drawEllipse(QRectF(4, 4, 92, 92))
    p.setBrush(QColor("white"))
    p.drawEllipse(QPointF(50, 60), 28, 19)
    p.drawEllipse(QPointF(24, 50), 6.5, 6.5)
    p.drawEllipse(QPointF(76, 50), 6.5, 6.5)
    p.drawEllipse(QPointF(64, 24), 5.5, 5.5)
    pen = QPen(QColor("white"), 3.2)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(51, 41), QPointF(60, 26))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#FF4500"))
    p.drawEllipse(QPointF(40, 58), 4.6, 4.6)
    p.drawEllipse(QPointF(60, 58), 4.6, 4.6)
    pen = QPen(QColor("#FF4500"), 2.8)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(38, 56, 24, 16), 200 * 16, 140 * 16)


def _ico_kick(p):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#53FC18"))
    p.drawRoundedRect(QRectF(4, 4, 92, 92), 22, 22)
    p.setBrush(QColor("#0B0E0F"))
    p.drawRect(QRectF(27, 26, 14, 48))
    p.drawPolygon(_poly((41, 47), (58, 26), (75, 26), (53, 50)))
    p.drawPolygon(_poly((53, 50), (75, 74), (58, 74), (41, 53)))


ICON_DRAWERS = {"youtube": _ico_youtube, "instagram": _ico_instagram, "tiktok": _ico_tiktok,
                "pinterest": _ico_pinterest, "facebook": _ico_facebook, "twitch": _ico_twitch,
                "x": _ico_x, "threads": _ico_threads, "reddit": _ico_reddit, "kick": _ico_kick}


def platform_pixmap(key, size):
    """Logo desde assets/logos/<clave>.png|svg si existe; si no, el icono dibujado por la app."""
    for folder in LOGO_DIRS:
        for ext in (".svg", ".png", ".webp", ".ico", ".jpg"):
            f = folder / f"{key}{ext}"
            if f.exists():
                pm = QPixmap(str(f))
                if not pm.isNull():
                    return pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.scale(size / 100.0, size / 100.0)
    ICON_DRAWERS[key](p)
    p.end()
    return pm


def font_icon(code, color, size=18):
    """Icono de la fuente Segoe Fluent Icons (respaldo: Segoe MDL2 Assets)."""
    sc = 2
    pm = QPixmap(size * sc, size * sc)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    f = QFont("Segoe Fluent Icons")
    f.setFamilies(["Segoe Fluent Icons", "Segoe MDL2 Assets"])
    f.setPixelSize(int(size * sc * 0.82))
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(QRectF(0, 0, size * sc, size * sc), Qt.AlignCenter, code)
    p.end()
    pm.setDevicePixelRatio(sc)
    return QIcon(pm)


def mono_icon(key, color, size=26):
    """Icono de una plataforma en un solo color: el fondo se tiñe y las zonas blancas quedan transparentes."""
    img = platform_pixmap(key, size * 2).toImage().convertToFormat(QImage.Format_ARGB32)
    c = QColor(color)
    for y in range(img.height()):
        for x in range(img.width()):
            px = img.pixelColor(x, y)
            if px.alpha():
                white = max(0.0, (min(px.red(), px.green(), px.blue()) - 150) / 105.0)
                img.setPixelColor(x, y, QColor(c.red(), c.green(), c.blue(), int(px.alpha() * (1.0 - white))))
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


def glyph_icon(kind, color, size=18):
    """Iconos de línea para los botones: video, audio, image."""
    sc = 2
    pm = QPixmap(size * sc, size * sc)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size * sc / 24.0, size * sc / 24.0)
    c = QColor(color)
    pen = QPen(c, 2.0)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    if kind == "video":
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(4.5, 4.5, 15, 15), 3.8, 3.8)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawPolygon(_poly((10, 8.6), (10, 15.4), (15.6, 12)))
    elif kind == "trash":
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(4, 6.5), QPointF(20, 6.5))
        for pts in (((9, 6.2), (9, 3.5), (15, 3.5), (15, 6.2)),
                    ((6, 6.8), (7, 20.5), (17, 20.5), (18, 6.8))):
            path = QPainterPath(QPointF(*pts[0]))
            for pt in pts[1:]:
                path.lineTo(*pt)
            p.drawPath(path)
        p.drawLine(QPointF(10.2, 10.5), QPointF(10.2, 16.5))
        p.drawLine(QPointF(13.8, 10.5), QPointF(13.8, 16.5))
    elif kind == "audio":
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(8, 17.5), 3.7, 3.1)
        pen.setWidthF(2.2)
        p.setPen(pen)
        p.drawLine(QPointF(11.5, 17), QPointF(11.5, 5))
        path = QPainterPath()
        path.moveTo(11.5, 5)
        path.cubicTo(14, 6.2, 18, 7, 18, 11)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
    else:
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(3.5, 4.5, 17, 15), 3, 3)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(9, 10), 1.7, 1.7)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        path = QPainterPath()
        path.moveTo(5, 17)
        path.lineTo(10, 12.5)
        path.lineTo(13, 15.5)
        path.lineTo(15.5, 13)
        path.lineTo(19, 16.5)
        p.drawPath(path)
    p.end()
    pm.setDevicePixelRatio(sc)
    return QIcon(pm)


def make_theme_icons(theme, name):
    d = Path(tempfile.gettempdir()) / "descargador_icons"
    d.mkdir(exist_ok=True)
    tick = d / "tick.png"
    if not tick.exists():
        pm = QPixmap(18, 18)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("#000000"), 2.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        path = QPainterPath()
        path.moveTo(4.2, 9.3)
        path.lineTo(7.7, 12.8)
        path.lineTo(13.8, 5.2)
        p.drawPath(path)
        p.end()
        pm.save(str(tick), "PNG")
    arrow = d / f"arrow_{name}.png"
    if not arrow.exists():
        pm = QPixmap(12, 12)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(theme["muted"]), 1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        path = QPainterPath()
        path.moveTo(2.2, 4.2)
        path.lineTo(6, 8)
        path.lineTo(9.8, 4.2)
        p.drawPath(path)
        p.end()
        pm.save(str(arrow), "PNG")
    u = lambda x: str(x).replace("\\", "/")
    return {"tick": u(tick), "arrow": u(arrow)}


def ensure_icon():
    """Genera el .ico con un nombre único por versión del dibujo (Windows guarda el icono en caché por ruta)."""
    ico = CFG_DIR / f"icono_{hashlib.md5(('desc-' + ICON_REV).encode()).hexdigest()[:8]}.ico"
    try:
        if not ico.exists():
            CFG_DIR.mkdir(parents=True, exist_ok=True)
            make_app_pixmap(256).toImage().save(str(ico), "ICO")
            for old in CFG_DIR.glob("icono_*.ico"):
                if old != ico:
                    try:
                        old.unlink()
                    except Exception:
                        pass
    except Exception:
        log_exception("Crear icono")
    return ico if ico.exists() else None


def make_bell(path):
    sr, dur = 44100, 1.2
    frames = bytearray()
    for i in range(int(sr * dur)):
        t = i / sr
        env = math.exp(-t * 4.2) * min(1.0, t / 0.006)
        s = (0.55 * math.sin(2 * math.pi * 880 * t) + 0.28 * math.sin(2 * math.pi * 1320 * t)
             + 0.17 * math.sin(2 * math.pi * 2640 * t))
        frames += struct.pack("<h", int(32767 * 0.32 * env * s))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes(frames))


def build_qss(t, ic):
    return f"""
QWidget {{ color: {t['text']}; font-family: "Segoe UI"; font-size: 13px; }}
QMainWindow, QDialog, QMessageBox, #Page, #Root {{ background: {t['bg']}; }}
QLabel {{ background: transparent; }}
#H1 {{ font-size: 24px; font-weight: 700; }}
#H2 {{ font-size: 15px; font-weight: 600; }}
#Muted {{ color: {t['muted']}; }}
#Small {{ color: {t['muted']}; font-size: 12px; }}
#Quality {{ color: {t['accent']}; font-weight: 700; font-size: 14px; }}
#CardTitle {{ font-size: 16px; font-weight: 600; }}
#CardTitle[hot="true"] {{ color: {t['accent']}; text-decoration: underline; }}
#Hint {{ color: {t['warn']}; font-size: 12px; }}
#Thumb {{ background: {t['bg']}; border-radius: 10px; }}
#Sidebar {{ background: {t['panel']}; border-right: 1px solid {t['border']}; }}
#Bottom {{ background: {t['panel']}; border-top: 1px solid {t['border']}; }}
#Banner {{ background: {t['warn']}; color: #1b1b1b; padding: 7px 14px; font-weight: 600; }}
QFrame#Card {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 12px; }}
QListWidget#Nav, QListWidget#Jobs {{ background: transparent; border: none; outline: 0; }}
QListWidget#Nav::item {{ padding: 8px 10px; margin: 1px 8px; border-radius: 8px; }}
QListWidget#Nav::item:hover {{ background: {t['hover']}; }}
QListWidget#Nav::item:selected, QListWidget#Nav::item:selected:!active {{ background: {t['sel']}; color: {t['text']}; }}
QLineEdit {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 8px;
  padding: 8px 10px; selection-background-color: {t['accent']}; selection-color: {t['on_accent']}; }}
QLineEdit:focus {{ border: 1px solid {t['accent']}; }}
QPushButton {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 8px; padding: 8px 14px; }}
QPushButton:hover {{ background: {t['hover']}; }}
QPushButton:pressed {{ background: {t['sel']}; }}
QPushButton:disabled {{ color: {t['muted']}; background: {t['bg']}; }}
QPushButton#Primary {{ background: {t['accent']}; color: {t['on_accent']}; border: none; font-weight: 600; padding: 9px 18px; }}
QPushButton#Primary:hover {{ background: {t['accent_h']}; }}
QPushButton#Primary:disabled {{ background: {t['border']}; color: {t['muted']}; }}
QPushButton#BtnVideo {{ background: {t['accent']}; color: {t['on_accent']}; border: none; font-weight: 600; padding: 9px 18px; }}
QPushButton#BtnVideo:hover {{ background: {t['accent_h']}; }}
QPushButton#BtnAudio {{ background: {t['amber']}; color: {t['on_amber']}; border: none; font-weight: 600; padding: 9px 18px; }}
QPushButton#BtnAudio:hover {{ background: {t['amber_h']}; }}
QPushButton#BtnThumb {{ background: transparent; color: {t['sky']}; border: 2px solid {t['sky']}; font-weight: 600; padding: 7px 16px; }}
QPushButton#BtnThumb:hover {{ background: {t['sky_h']}; }}
QPushButton#BtnVideo:disabled, QPushButton#BtnAudio:disabled {{ background: {t['border']}; color: {t['muted']}; }}
QPushButton#BtnThumb:disabled {{ background: transparent; color: {t['muted']}; border: 2px solid {t['border']}; }}
QComboBox:disabled, QLineEdit:disabled {{ color: {t['muted']}; background: {t['bg']}; }}
QMenu {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 8px; padding: 6px; }}
QMenu::item {{ padding: 7px 22px; border-radius: 6px; }}
QMenu::item:selected {{ background: {t['sel']}; color: {t['text']}; }}
QToolButton#ClearBtn {{ border: none; background: transparent; color: {t['muted']}; font-size: 17px; font-weight: 600; border-radius: 11px; }}
QPushButton#BtnTrash {{ background: {rgba(t['error'], 26)}; border: 1px solid {rgba(t['error'], 90)}; padding: 8px 12px; }}
QPushButton#BtnTrash:hover {{ background: {rgba(t['error'], 90)}; border: 1px solid {t['error']}; }}
QPushButton#BtnTrash:disabled {{ background: {t['bg']}; border: 1px solid {t['border']}; }}
QToolButton#SocialBtn {{ border: none; background: transparent; border-radius: 8px; padding: 5px; }}
QToolButton#SocialBtn:hover {{ background: {t['hover']}; }}
QToolButton#ClearBtn:hover {{ background: {rgba(t['error'], 46)}; color: {t['error']}; }}
QPushButton#NavBtn {{ background: {t['hover']}; border: 1px solid {t['border']}; border-radius: 16px; text-align: left; padding: 9px 16px; margin: 4px 10px; }}
QPushButton#NavBtn:hover {{ background: {t['border']}; }}
QPushButton#NavBtn[active="true"] {{ background: {t['sel']}; border: 1px solid {t['accent']}; font-weight: 600; }}
QComboBox {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 8px; padding: 7px 10px; min-height: 18px; }}
QComboBox:hover, QComboBox:on {{ border: 1px solid {t['accent']}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url({ic['arrow']}); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 10px;
  outline: 0; padding: 5px; }}
QComboBox QAbstractItemView::item {{ min-height: 28px; padding: 3px 10px; border-radius: 6px; }}
QComboBox QAbstractItemView::item:hover {{ background: {t['hover']}; }}
QComboBox QAbstractItemView::item:selected {{ background: {t['sel']}; color: {t['text']}; }}
QScrollArea#PageScroll, QScrollArea#PageScroll > QWidget > QWidget#Page {{ background: {t['bg']}; border: none; }}
#Info {{ color: {t['muted']}; font-size: 12px; }}
#Version {{ color: {t['muted']}; font-size: 12px; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 1px solid {t['muted']}; border-radius: 5px; background: {t['panel']}; }}
QCheckBox::indicator:checked {{ background: {t['accent']}; border: 1px solid {t['accent']}; image: url({ic['tick']}); }}
QProgressBar {{ border: none; border-radius: 4px; background: {t['border']}; max-height: 8px; min-height: 8px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {t['accent']}; border-radius: 4px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['border']}; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover, QScrollBar::handle:vertical:pressed {{ background: {t['accent']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ height: 0; }}
QToolTip {{ background: {t['panel']}; color: {t['text']}; border: 1px solid {t['border']}; padding: 4px; }}
"""


# ───────────────────────────── trabajos de descarga ─────────────────────────────

class Job:
    _n = 0

    def __init__(self, platform, kind, url, title, label, dest, opts, thumb=None, n_entries=1,
                 duration=None):
        Job._n += 1
        self.id = Job._n
        self.platform, self.kind, self.url = platform, kind, url
        self.title, self.label, self.dest, self.opts = title, label, dest, opts
        self.thumb, self.n_entries, self.duration = thumb, max(1, n_entries), duration
        self.state, self.detail, self.progress = "queued", "En cola", 0.0
        self.path, self.item, self.batch = None, None, True
        self.missing, self.interrupted = False, False
        self.log, self.raw_error = [], ""
        self.cancel = threading.Event()
        self.pause_req, self.active, self.gen = False, False, 0
        self.lock = threading.RLock()
        # los archivos a medias viven en una carpeta temporal propia, nunca en la de destino
        self.tmp = str(TMP_ROOT / f"{os.getpid()}_{self.id}")

    def request_pause(self):
        with self.lock:
            if self.state in FINISHED:
                return
            self.pause_req = True
            self.state, self.detail = "paused", "En pausa"

    def request_resume(self, start):
        with self.lock:
            if self.state != "paused":
                return
            self.pause_req = False
            if self.active:
                self.state, self.detail = "running", "Reanudando…"
            else:
                self.state, self.detail = "queued", "En cola"
                start(self)

    def request_cancel(self):
        """Devuelve True si hay un hilo activo (él limpia), False si hay que limpiar desde fuera
        y None si la descarga ya había terminado."""
        with self.lock:
            if self.state in FINISHED:
                return None
            self.cancel.set()
            self.pause_req = False
            self.state, self.detail = "cancelled", "Cancelado"
            return self.active


class AnalysisSignals(QObject):
    done = Signal(int, object, object, str)


class AnalysisRunnable(QRunnable):
    def __init__(self, token, url, platform, cfg, signals):
        super().__init__()
        self.token, self.url, self.platform, self.cfg, self.sig = token, url, platform, cfg, signals

    def run(self):
        try:
            import yt_dlp
            o = base_ydl_opts(self.cfg)
            o["skip_download"] = True
            if self.platform == "youtube":
                o["playlist_items"] = "1"
            with yt_dlp.YoutubeDL(o) as ydl:
                info = ydl.extract_info(self.url, download=False)
            s = summarize(info)
            tb = None
            if s["thumbnail"]:
                try:
                    tb = http_get(s["thumbnail"])
                except Exception:
                    tb = None
            self.sig.done.emit(self.token, s, tb, "")
        except Exception as e:
            self.sig.done.emit(self.token, None, None, friendly_error(e))


class DownloadRunnable(QRunnable):
    def __init__(self, job, cfg, gen, start):
        super().__init__()
        self.job, self.cfg, self.gen, self.start = job, cfg, gen, start

    def check(self):
        j = self.job
        if j.cancel.is_set():
            raise Cancelled()
        if j.pause_req:
            raise Paused()

    def run(self):
        j = self.job
        with j.lock:
            if self.gen != j.gen or j.cancel.is_set() or j.state in FINISHED:
                return
            if j.pause_req:
                j.state, j.detail = "paused", "En pausa"
                return
            j.active = True
            j.state, j.detail = "running", "Iniciando…"
        outcome, detail = "done", ""
        try:
            Path(j.dest).mkdir(parents=True, exist_ok=True)
            Path(j.tmp).mkdir(parents=True, exist_ok=True)
            if j.kind == "thumb":
                self.get_thumb()
            else:
                self.get_media()
            if j.cancel.is_set():
                raise Cancelled()
        except Paused:
            outcome = "paused"
        except Cancelled:
            outcome = "cancelled"
        except Exception as e:
            if j.cancel.is_set():
                outcome = "cancelled"
            elif j.pause_req:
                outcome = "paused"
            else:
                outcome, detail = "error", friendly_error(e)
                j.raw_error = re.sub(r"\x1b\[[0-9;]*m", "", str(e))
        # Fuera del bloque except: ya no quedan trazas que mantengan archivos abiertos
        gc.collect()
        if outcome in ("done", "error", "cancelled"):
            write_log(j, outcome, j.raw_error if outcome == "error" else "")
        if outcome != "paused":
            remove_tree(j.tmp)
        resubmit = False
        with j.lock:
            j.active = False
            if outcome == "done":
                j.state, j.progress, j.detail = "done", 100.0, "Completado"
            elif outcome == "cancelled":
                j.state, j.detail = "cancelled", "Cancelado"
            elif outcome == "error":
                j.state, j.detail = "error", detail
            elif j.cancel.is_set():
                j.state, j.detail = "cancelled", "Cancelado"
            elif j.pause_req:
                j.state, j.detail = "paused", "En pausa"
            else:  # se pidió reanudar mientras el hilo se detenía
                j.state, j.detail = "queued", "En cola"
                resubmit = True
        if outcome == "paused" and j.cancel.is_set():
            remove_tree(j.tmp)
        if resubmit:
            self.start(j)

    # ── miniatura ──
    def get_thumb(self):
        j = self.job
        j.detail, j.progress = "Descargando miniatura…", 20.0
        data = http_get(j.opts["thumb_url"])
        base = Path(j.dest) / (safe_name(j.title)[:120] + " (miniatura)")
        if data[:3] == b"\xff\xd8\xff":
            path = unique_path(base.with_suffix(".jpg"))
            path.write_bytes(data)
        elif data[:8] == b"\x89PNG\r\n\x1a\n":
            path = unique_path(base.with_suffix(".png"))
            path.write_bytes(data)
        else:
            img = QImage.fromData(data)
            if img.isNull():
                raise RuntimeError("No se pudo leer la imagen de la miniatura.")
            path = unique_path(base.with_suffix(".jpg"))
            img.save(str(path), "JPG", 95)
        j.path = str(path)

    # ── vídeo / audio ──
    def get_media(self):
        import yt_dlp
        j, op = self.job, self.job.opts
        o = base_ydl_opts(self.cfg)
        o["paths"] = {"home": j.tmp}
        o["logger"] = JobLogger(j)
        o["overwrites"] = True
        if j.platform == "youtube":
            o["playlist_items"] = "1"
        up = op.get("up")
        share = 48.0 if up else 97.0
        tr = op.get("trim")
        sec_len, trim_sfx = None, ""
        if tr:
            from yt_dlp.utils import download_range_func
            st, en, exact = tr
            o["download_ranges"] = download_range_func([], [(st, en if en is not None else float("inf"))])
            o["force_keyframes_at_cuts"] = bool(exact)
            sec_len = (en - st) if en is not None else None
            trim_sfx = f" [recorte {fmt_tag(st)}-{fmt_tag(en) if en is not None else 'fin'}]"

        if j.kind == "video":
            cap = f"[height<={op['cap']}]" if op.get("cap") else ""
            cont = "mp4" if up else op["container"]
            o["outtmpl"] = f"%(title).100B [%(id)s] ({op['tag']}){trim_sfx}.%(ext)s"
            if cont == "mp4_h264":
                o["format"] = (f"bv*[vcodec^=avc1]{cap}+ba[ext=m4a]/b[ext=mp4]{cap}/"
                               f"bv*{cap}+ba/b{cap}")
                o["format_sort"] = ["res", "fps", "abr"]
                o["merge_output_format"] = "mp4"
            elif cont == "mkv":
                o["format"] = f"bv*{cap}+ba/b{cap}"
                o["format_sort"] = ["res", "fps", "abr"]
                o["merge_output_format"] = "mkv"
            elif cont == "webm":
                o["format"] = f"bv*[ext=webm]{cap}+ba[ext=webm]/bv*{cap}+ba/b{cap}"
                o["format_sort"] = ["res", "fps", "abr"]
                o["merge_output_format"] = "webm"
            else:
                audio = "ba[ext=m4a]" if op.get("prefer_m4a") else "ba"
                o["format"] = f"bv*{cap}+{audio}/bv*{cap}+ba/b{cap}"
                o["format_sort"] = ["res", "fps", "abr", "ext:mp4:m4a"]
                o["merge_output_format"] = "mp4"
        else:
            o["outtmpl"] = f"%(title).100B [%(id)s]{trim_sfx}.%(ext)s"
            o["format"] = "bestaudio/best"
            o["format_sort"] = ["abr", "asr"]
            fmt = op["afmt"]
            if fmt != "orig":
                pp = {"key": "FFmpegExtractAudio", "preferredcodec": fmt}
                q = op.get("kbps") or {"mp3": 320, "m4a": 256, "opus": 192}.get(fmt)
                if q and fmt in ("mp3", "m4a", "opus"):
                    pp["preferredquality"] = str(q)
                o["postprocessors"] = [pp]

        seen, files_by = [], {}

        def hook(d):
            self.check()
            if d.get("status") != "downloading":
                return
            inf = d.get("info_dict") or {}
            eid = inf.get("id") or "x"
            if eid not in seen:
                seen.append(eid)
            fn = d.get("tmpfilename") or d.get("filename") or ""
            lst = files_by.setdefault(eid, [])
            if fn and fn not in lst:
                lst.append(fn)
            tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if tot:
                frac = min(1.0, (d.get("downloaded_bytes") or 0) / tot)
            elif sec_len:
                est = sum((f.get("tbr") or 0) for f in (inf.get("requested_formats") or [inf])) * 125.0 * sec_len
                if est > 0:
                    frac = min(0.98, (d.get("downloaded_bytes") or 0) / est)
                else:
                    el = float(d.get("elapsed") or 0.0)
                    frac = 1.0 - 1.0 / (1.0 + el / max(6.0, sec_len / 5.0))
            else:
                frac = 0.0
            ns = max(1, len(inf.get("requested_formats") or [1]))
            si = min(lst.index(fn), ns - 1) if fn in lst else 0
            overall = (seen.index(eid) + (si + frac) / ns) / j.n_entries
            j.progress = max(j.progress, min(overall, 1.0) * share)
            sp, eta = d.get("speed"), d.get("eta")
            j.detail = ("Descargando" + (f" · {fmt_size(sp)}/s" if sp else "")
                        + (f" · {fmt_time(eta)} restantes" if eta is not None else ""))

        names = {"Merger": "Uniendo vídeo y audio…", "ExtractAudio": "Convirtiendo audio…",
                 "VideoRemuxer": "Preparando archivo…", "VideoConvertor": "Convirtiendo vídeo…"}

        def pp_hook(d):
            self.check()
            if d.get("status") == "started":
                key = re.sub(r"^FFmpeg", "", d.get("postprocessor", ""))
                j.detail = names.get(key, "Procesando…")
                j.progress = max(j.progress, share)

        o["progress_hooks"] = [hook]
        o["postprocessor_hooks"] = [pp_hook]
        with yt_dlp.YoutubeDL(o) as ydl:
            info = ydl.extract_info(j.url, download=True)
        path = final_path(info)
        if not path or not os.path.exists(path):
            j.log.append(f"Ruta indicada por yt-dlp no encontrada: {path}")
            path = find_output(j.tmp)
        if not path:
            raise RuntimeError("yt-dlp terminó sin generar ningún archivo. Actualiza yt-dlp en Ajustes y reintenta.")
        if j.kind == "video" and up:
            path = self.upscale(path, up, op.get("portrait", False), j.duration, share)
        self.check()
        j.detail = "Guardando en la carpeta de destino…"
        j.path = deliver(path, j.dest)

    def upscale(self, src, short, portrait, duration, base):
        j = self.job
        ff = shutil.which("ffmpeg") or "ffmpeg"
        src = Path(src)
        stem = re.sub(r"\(\d+p\)$", f"({short}p ampliado)", src.stem)
        if stem == src.stem:
            stem += f" (ampliado a {short}p)"
        out = src.with_name(stem + ".mp4")
        vf = f"scale={short}:-2:flags=lanczos" if portrait else f"scale=-2:{short}:flags=lanczos"
        encoders = [["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "17", "-b:v", "0"],
                    ["-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p"]]
        j.detail = "Ampliando resolución…"
        ok = False
        for enc in encoders:
            cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vf", vf,
                   *enc, "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart",
                   "-progress", "pipe:1", "-nostats", str(out)]
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
            for line in p.stdout:
                self.check_kill(p, out)
                m = re.match(r"out_time_(?:us|ms)=(\d+)", line)
                if m and duration:
                    frac = min(1.0, int(m.group(1)) / 1e6 / float(duration))
                    j.progress = max(j.progress, base + frac * (97.0 - base))
            p.wait()
            if p.returncode == 0:
                ok = True
                break
            try:
                out.unlink()
            except Exception:
                pass
        if not ok:
            raise RuntimeError("FFmpeg no pudo ampliar la resolución del vídeo.")
        try:
            src.unlink()
        except Exception:
            pass
        return str(out)

    def check_kill(self, proc, out):
        try:
            self.check()
        except (Cancelled, Paused):
            proc.kill()
            proc.wait()
            try:
                out.unlink()
            except Exception:
                pass
            raise


# ───────────────────────────── lista de descargas ─────────────────────────────

class NavDelegate(QStyledItemDelegate):
    """Barra lateral: el recuadro de la sección activa va al fondo; icono y texto encima, sin tintar."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win

    def paint(self, p, option, index):
        t = self.win.theme
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(option.rect).adjusted(8, 1, -8, -1)
        if option.state & QStyle.State_Selected:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["sel"]))
            p.drawRoundedRect(r, 8, 8)
        elif option.state & QStyle.State_MouseOver:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["hover"]))
            p.drawRoundedRect(r, 8, 8)
        icon = index.data(Qt.DecorationRole)
        sz = 26
        x = r.left() + 10
        if isinstance(icon, QIcon):
            pm = icon.pixmap(QSize(sz, sz), QIcon.Normal)  # siempre el modo normal: sin el tinte de selección
            p.drawPixmap(int(x), int(r.center().y() - sz / 2), pm)
        txt = (index.data(Qt.DisplayRole) or "").strip()
        if txt:
            f = QFont(option.font)
            f.setBold(bool(option.state & QStyle.State_Selected))
            p.setFont(f)
            p.setPen(QColor(t["text"]))
            p.drawText(QRectF(x + sz + 12, r.top(), r.right() - x - sz - 16, r.height()),
                       Qt.AlignLeft | Qt.AlignVCenter, txt)
        p.restore()

    def sizeHint(self, option, index):
        return QSize(0, 40)


def open_web(url):
    """Abre un enlace en el navegador predeterminado (solo http y https)."""
    if re.match(r"https?://\S+$", url or "", re.I):
        QDesktopServices.openUrl(QUrl(url))


class LinkTitle(QLabel):
    """Título que abre el enlace del vídeo; solo responde sobre el texto, no en el hueco de al lado."""

    def __init__(self):
        super().__init__()
        self.url, self._hot, self._down = "", False, False
        self.setTextFormat(Qt.PlainText)
        self.setMouseTracking(True)

    def _on_text(self, pos):
        r = self.fontMetrics().boundingRect(self.contentsRect(), int(Qt.TextWordWrap | self.alignment()), self.text())
        return bool(self.url) and r.contains(pos)

    def _set_hot(self, on):
        if on != self._hot:
            self._hot = on
            self.setProperty("hot", on)
            self.style().unpolish(self)
            self.style().polish(self)
            self.setCursor(Qt.PointingHandCursor if on else Qt.ArrowCursor)

    def mouseMoveEvent(self, e):
        self._set_hot(self._on_text(e.position().toPoint()))

    def leaveEvent(self, e):
        self._set_hot(False)
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        self._down = e.button() == Qt.LeftButton and self._on_text(e.position().toPoint())

    def mouseReleaseEvent(self, e):
        if self._down and self._on_text(e.position().toPoint()):
            open_web(self.url)
        self._down = False


class JobDelegate(QStyledItemDelegate):
    def __init__(self, win):
        super().__init__(win)
        self.win = win

    def sizeHint(self, option, index):
        return QSize(0, 72)

    @staticmethod
    def x_rect(r):
        return QRectF(r.right() - 32, r.top() + 7, 22, 22)

    @staticmethod
    def title_layout(r, font, title):
        """Fuente, texto recortado y zona exacta que ocupa el título dentro de la fila."""
        f = QFont(font)
        f.setPixelSize(13)
        f.setBold(True)
        fm = QFontMetrics(f)
        x0 = r.left() + 104
        w = r.right() - 14 - x0 - 34
        txt = fm.elidedText(title or "Sin título", Qt.ElideRight, int(w))
        return f, txt, QRectF(x0, r.top() + 8, min(w, fm.horizontalAdvance(txt) + 2), 20)

    def paint(self, p, option, index):
        job = self.win.jobs.get(index.data(Qt.UserRole))
        if job is None:
            return
        t = self.win.theme
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(option.rect).adjusted(2, 3, -2, -3)
        sel = bool(option.state & QStyle.State_Selected)
        hov = bool(option.state & QStyle.State_MouseOver)
        p.setPen(Qt.NoPen if sel else QPen(QColor(t["border"]), 1))
        p.setBrush(QColor(t["sel"] if sel else t["hover"] if hov else t["panel"]))
        p.drawRoundedRect(r, 9, 9)

        # miniatura
        tr = QRectF(r.left() + 10, r.top() + (r.height() - 45) / 2, 80, 45)
        clip = QPainterPath()
        clip.addRoundedRect(tr, 6, 6)
        p.save()
        p.setClipPath(clip)
        if job.thumb is not None and not job.thumb.isNull():
            pm = job.thumb.scaled(QSize(80, 45), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            p.drawPixmap(int(tr.left() + (80 - pm.width()) / 2), int(tr.top() + (45 - pm.height()) / 2), pm)
        else:
            p.fillRect(tr, QColor(t["border"]))
        p.restore()

        x0, x1 = r.left() + 104, r.right() - 14
        f, title, trect = self.title_layout(r, option.widget.font() if option.widget else p.font(), job.title)
        link = getattr(option.widget, "hover_title", None) == job.id
        ft = QFont(f)
        ft.setUnderline(link)
        p.setFont(ft)
        p.setPen(QColor(t["accent"] if link else t["text"]))
        p.drawText(trect, Qt.AlignLeft | Qt.AlignVCenter | Qt.TextDontClip, title)

        colors = {"done": t["ok"], "error": t["error"], "paused": t["warn"], "cancelled": t["muted"],
                  "interrupted": t["warn"]}
        c = QColor(colors.get(job.state, t["accent"]))
        if getattr(job, "missing", False):
            c = QColor(t["warn"])
        f2 = QFont(f)
        f2.setBold(False)
        f2.setPixelSize(12)
        p.setFont(f2)
        pct = (f"{int(job.progress)} %" if job.state not in ("error", "cancelled")
               and not getattr(job, "missing", False) else "")
        pw = QFontMetrics(f2).horizontalAdvance(pct) + 4
        p.setPen(QColor(t["muted"]))
        line = QFontMetrics(f2).elidedText(f"{job.label} · {job.detail}", Qt.ElideRight, int(x1 - x0 - pw))
        p.drawText(QRectF(x0, r.top() + 28, x1 - x0 - pw, 18), Qt.AlignLeft | Qt.AlignVCenter, line)
        if pct:
            p.setPen(c)
            p.drawText(QRectF(x1 - pw, r.top() + 28, pw, 18), Qt.AlignRight | Qt.AlignVCenter, pct)

        bar = QRectF(x0, r.bottom() - 14, x1 - x0, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["border"]) if not sel else QColor(t["bg"]))
        p.drawRoundedRect(bar, 3, 3)
        frac = 1.0 if job.state == "done" else max(0.0, min(1.0, job.progress / 100.0))
        if frac > 0 and job.state not in ("error", "cancelled"):
            p.setBrush(c)
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), max(6.0, bar.width() * frac), 6), 3, 3)

        # botón X para quitar de la lista
        xr = self.x_rect(r)
        hot = getattr(option.widget, "hover_id", None) == job.id
        if hot:
            bgx = QColor(t["error"])
            bgx.setAlpha(50)
            p.setPen(Qt.NoPen)
            p.setBrush(bgx)
            p.drawEllipse(xr)
        pen = QPen(QColor(t["error"] if hot else t["muted"]), 1.9)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        cx, cy = xr.center().x(), xr.center().y()
        p.drawLine(QPointF(cx - 4.5, cy - 4.5), QPointF(cx + 4.5, cy + 4.5))
        p.drawLine(QPointF(cx - 4.5, cy + 4.5), QPointF(cx + 4.5, cy - 4.5))
        p.restore()


class Combo(QComboBox):
    """Desplegable: lista con esquinas redondeadas y la rueda no cambia el valor si no tiene el foco."""

    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)
        self.setView(QListView())
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(8)
        try:
            w = self.view().window()
            w.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
            w.setAttribute(Qt.WA_TranslucentBackground)
        except Exception:
            pass

    def wheelEvent(self, e):
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()  # sin el foco, la rueda desplaza la página

    def keyPressEvent(self, e):
        # una letra salta a la primera opción que empieza por ella (ignorando símbolos y tildes);
        # repetirla pasa a la siguiente
        txt = e.text()
        if txt and txt.isprintable() and not txt.isspace() and not (e.modifiers() & (Qt.ControlModifier | Qt.AltModifier)):
            key = _fold(txt)
            n = self.count()
            start = self.currentIndex()
            for k in range(1, n + 1):
                i = (start + k) % n
                if _fold(re.sub(r"^\W+", "", self.itemText(i)))[:1] == key:
                    self.setCurrentIndex(i)
                    return
            return
        super().keyPressEvent(e)


def _fold(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))


class Check(QCheckBox):
    """Casilla que solo se marca al pulsar el cuadradito, no el texto."""

    def hitButton(self, pos):
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        r = self.style().subElementRect(QStyle.SE_CheckBoxIndicator, opt, self)
        return r.adjusted(-3, -3, 3, 3).contains(pos)


class FlowLayout(QLayout):
    """Fila que pasa a la línea siguiente cuando no cabe (botones y barras al estrechar la ventana)."""

    def __init__(self, parent=None, hspacing=8, vspacing=8):
        super().__init__(parent)
        self._items, self._h, self._v = [], hspacing, vspacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do(self, rect, test):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line = r.x(), r.y(), 0
        for it in self._items:
            if it.isEmpty():
                continue
            sz = it.sizeHint()
            if x + sz.width() > r.right() + 1 and line > 0:
                x, y, line = r.x(), y + line + self._v, 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), sz))
            x += sz.width() + self._h
            line = max(line, sz.height())
        return y + line - rect.y() + m.bottom()


class SmoothScroll(QObject):
    """Desplazamiento suave con la rueda (animado y acumulable, como en Chrome)."""

    def __init__(self, area):
        super().__init__(area)
        self.bar = area.verticalScrollBar()
        self.anim = QPropertyAnimation(self.bar, b"value", self)
        self.anim.setDuration(220)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.target = None
        area.viewport().installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Wheel and not (ev.modifiers() & Qt.ControlModifier):
            dy = ev.angleDelta().y()
            if dy == 0 or self.bar.maximum() <= 0:
                return False
            if self.anim.state() != QPropertyAnimation.Running or self.target is None:
                self.target = self.bar.value()
            step = max(40, self.bar.singleStep() * 3)
            self.target = max(self.bar.minimum(), min(self.bar.maximum(), self.target - dy / 120.0 * step))
            self.anim.stop()
            self.anim.setStartValue(self.bar.value())
            self.anim.setEndValue(int(self.target))
            self.anim.start()
            return True
        return False


def page_scroll():
    a = QScrollArea()
    a.setObjectName("PageScroll")
    a.setWidgetResizable(True)
    a.setFrameShape(QFrame.NoFrame)
    a.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    SmoothScroll(a)
    return a


class ClearLineEdit(QLineEdit):
    """Campo de texto con botón × propio (se pone rojo al pasar el ratón)."""

    def __init__(self):
        super().__init__()
        self.btn = QToolButton(self)
        self.btn.setObjectName("ClearBtn")
        self.btn.setText("×")
        self.btn.setToolTip("Borrar enlace")
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setFocusPolicy(Qt.NoFocus)
        self.btn.setFixedSize(22, 22)
        self.btn.hide()
        self.btn.clicked.connect(self._clear)
        self.setTextMargins(0, 0, 28, 0)
        self.textChanged.connect(lambda t: self.btn.setVisible(bool(t)))

    def _clear(self):
        self.clear()
        self.setFocus()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.btn.move(self.width() - 28, (self.height() - self.btn.height()) // 2)


class JobList(QListWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.hover_id = None
        self.hover_title, self._press = None, None
        self.setMouseTracking(True)

    def _title_job(self, pos):
        """Descarga cuyo título (solo el texto) está bajo el cursor."""
        idx = self.indexAt(pos)
        j = self.page.win.jobs.get(idx.data(Qt.UserRole)) if idx.isValid() else None
        if j is None or not j.url:
            return None
        rect = QRectF(self.visualRect(idx)).adjusted(2, 3, -2, -3)
        return j if JobDelegate.title_layout(rect, self.font(), j.title)[2].contains(QPointF(pos)) else None

    def mouseReleaseEvent(self, e):
        press, self._press = self._press, None
        super().mouseReleaseEvent(e)
        if press and e.button() == Qt.LeftButton:
            pos = e.position().toPoint()
            if (pos - press[1]).manhattanLength() < QApplication.startDragDistance() and self._title_job(pos) is press[0]:
                open_web(press[0].url)

    def mouseDoubleClickEvent(self, e):
        self._press = None
        if self._title_job(e.position().toPoint()) is not None:
            e.accept()   # el primer clic ya ha abierto el enlace
            return
        super().mouseDoubleClickEvent(e)

    def _on_x(self, idx, pos):
        rect = QRectF(self.visualRect(idx)).adjusted(2, 3, -2, -3)
        return JobDelegate.x_rect(rect).contains(QPointF(pos))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            pos = e.position().toPoint()
            idx = self.indexAt(pos)
            if not idx.isValid():
                self.clearSelection()
            if idx.isValid() and self._on_x(idx, pos):
                job = self.page.win.jobs.get(idx.data(Qt.UserRole))
                sel = self.page.selected_jobs()
                if job is not None and job in sel and len(sel) > 1:
                    for j in sel:
                        self.page.remove_job(j)
                elif job is not None:
                    self.page.remove_job(job)
                e.accept()
                return
            j = self._title_job(pos)
            # con Ctrl o Mayús se está seleccionando: no se abre el enlace
            if j is not None and not (e.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier)):
                self._press = (j, pos)
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        idx = self.indexAt(pos)
        hot = idx.isValid() and self._on_x(idx, pos)
        new = idx.data(Qt.UserRole) if hot else None
        if new != self.hover_id:
            self.hover_id = new
            self.viewport().update()
        tj = None if hot else self._title_job(pos)
        nt = tj.id if tj is not None else None
        if nt != self.hover_title:
            self.hover_title = nt
            self.viewport().update()
        tip = ""
        if hot:
            tip = "Quitar de la lista"
        elif idx.isValid():
            j = self.page.win.jobs.get(idx.data(Qt.UserRole))
            if j is not None:
                if j.state == "done" and j.path:
                    tip = ("Guardado en:\n" if not j.missing else "No encontrado:\n") + j.path
                elif j.state == "error":
                    tip = j.detail + "\n(doble clic para ver el detalle)"
        if tip != self.viewport().toolTip():
            self.viewport().setToolTip(tip)
        self.viewport().setCursor(Qt.PointingHandCursor if hot or nt is not None else Qt.ArrowCursor)
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        if self.hover_id is not None or self.hover_title is not None:
            self.hover_id = self.hover_title = None
            self.viewport().update()
        super().leaveEvent(e)

    def contextMenuEvent(self, e):
        idx = self.indexAt(e.pos())
        if not idx.isValid():
            return
        it = self.item(idx.row())
        if not it.isSelected():
            self.clearSelection()
            it.setSelected(True)
            self.setCurrentItem(it)
        m = QMenu(self)
        for txt, fn in (("Pausar / Reanudar", self.page.toggle_pause), ("Cancelar", self.page.cancel_sel),
                        ("Reintentar", self.page.retry_sel),
                        ("Quitar de la lista", self.page.remove_sel),
                        ("Mostrar en carpeta", self.page.open_sel)):
            m.addAction(txt).triggered.connect(lambda _c=False, f=fn: f())
        m.exec(e.globalPos())


# ───────────────────────────── página de plataforma ─────────────────────────────

class PlatformPage(QWidget):
    def __init__(self, win, plat):
        super().__init__()
        self.setObjectName("Page")
        self.win, self.plat = win, plat
        self.info, self.pix, self.token = None, None, 0
        self.sig = AnalysisSignals()
        self.sig.done.connect(self.on_analyzed)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(700)
        self.debounce.timeout.connect(self.analyze)
        self._thumb_w = 256

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = page_scroll()
        outer.addWidget(self.scroll)
        content = QWidget()
        content.setObjectName("Page")
        self.scroll.setWidget(content)
        root = QVBoxLayout(content)
        root.setContentsMargins(28, 22, 28, 14)
        root.setSpacing(12)
        hrow = QHBoxLayout()
        hrow.setSpacing(12)
        ico = QLabel()
        ico.setFixedSize(38, 38)
        pmi = platform_pixmap(plat["key"], 76)
        pmi.setDevicePixelRatio(2.0)
        ico.setPixmap(pmi)
        h1 = QLabel(plat["name"])
        h1.setObjectName("H1")
        hrow.addWidget(ico)
        hrow.addWidget(h1)
        hrow.addStretch(1)
        sub = QLabel(f"Pega el enlace de un vídeo de {plat['name']} para descargarlo.")
        sub.setObjectName("Muted")
        sub.setWordWrap(True)
        root.addLayout(hrow)
        root.addWidget(sub)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.url = ClearLineEdit()
        self.url.setPlaceholderText(f"https://… (enlace de {plat['name']})")
        self.url.textChanged.connect(self.on_text)
        self.url.returnPressed.connect(self.analyze)
        b_paste = QPushButton("Pegar")
        b_paste.clicked.connect(self.paste)
        self.b_an = QPushButton("Analizar")
        self.b_an.setObjectName("Primary")
        self.b_an.clicked.connect(self.analyze)
        row.addWidget(self.url, 1)
        row.addWidget(b_paste)
        row.addWidget(self.b_an)
        root.addLayout(row)

        srow = QHBoxLayout()
        srow.setSpacing(10)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.hide()
        self.b_cfg = QPushButton("Abrir Ajustes")
        self.b_cfg.hide()
        self.b_cfg.clicked.connect(self.win.show_settings)
        srow.addWidget(self.status, 1)
        srow.addWidget(self.b_cfg, 0, Qt.AlignTop)
        root.addLayout(srow)

        # tarjeta con la información del vídeo
        self.card = QFrame()
        self.card.setObjectName("Card")
        self.card.hide()
        cl = QVBoxLayout(self.card)
        cl.setContentsMargins(16, 16, 16, 16)
        cl.setSpacing(12)
        top = QHBoxLayout()
        top.setSpacing(16)
        self.thumb = QLabel()
        self.thumb.setObjectName("Thumb")
        self.thumb.setFixedSize(256, 144)
        self.thumb.setAlignment(Qt.AlignCenter)
        top.addWidget(self.thumb, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(4)
        self.l_title = LinkTitle()
        self.l_title.setObjectName("CardTitle")
        self.l_title.setWordWrap(True)
        self.l_meta = QLabel()
        self.l_meta.setObjectName("Muted")
        self.l_quality = QLabel()
        self.l_quality.setObjectName("Quality")
        self.l_detail = QLabel()
        self.l_detail.setObjectName("Small")
        self.l_detail.setWordWrap(True)
        self.l_hint = QLabel()
        self.l_hint.setObjectName("Hint")
        self.l_hint.setWordWrap(True)
        for w in (self.l_title, self.l_meta, self.l_quality, self.l_detail, self.l_hint):
            col.addWidget(w)
        col.addStretch(1)
        top.addLayout(col, 1)
        cl.addLayout(top)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        self.cb_q, self.cb_v = Combo(), Combo()
        self.cb_a, self.cb_k = Combo(), Combo()
        for (r_, c_), txt, cb in (((0, 0), "Calidad de vídeo", self.cb_q),
                                  ((0, 1), "Formato de vídeo", self.cb_v),
                                  ((2, 0), "Formato de audio", self.cb_a),
                                  ((2, 1), "Calidad de audio (kbps)", self.cb_k)):
            lb = QLabel(txt)
            lb.setObjectName("Small")
            grid.addWidget(lb, r_, c_)
            grid.addWidget(cb, r_ + 1, c_)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.l_ahint = QLabel()
        self.l_ahint.setObjectName("Small")
        self.l_ahint.setWordWrap(True)
        self.l_ahint.hide()
        grid.addWidget(self.l_ahint, 4, 0, 1, 2)
        cl.addLayout(grid)
        self.cb_v.currentIndexChanged.connect(self.update_labels)
        self.cb_a.currentIndexChanged.connect(self.on_audio_fmt)
        self.cb_k.currentIndexChanged.connect(self.update_audio_hint)

        trow = FlowLayout(hspacing=8, vspacing=6)
        self.chk_trim = Check("Descargar solo un fragmento")
        lb1, lb2 = QLabel("Inicio"), QLabel("Fin")
        lb1.setObjectName("Small")
        lb2.setObjectName("Small")
        self.t_start, self.t_end = QLineEdit(), QLineEdit()
        for w, ph in ((self.t_start, "0:00"), (self.t_end, "1:30")):
            w.setFixedWidth(92)
            w.setPlaceholderText(ph)
        self.chk_exact = Check("Corte exacto (recodifica, más lento)")
        for w in (lb1, lb2):
            w.setMinimumHeight(30)
        for w in (self.chk_trim, lb1, self.t_start, lb2, self.t_end, self.chk_exact):
            w.setMinimumHeight(36)   # misma altura para que queden alineados
            trow.addWidget(w)
        cl.addLayout(trow)
        self.chk_trim.toggled.connect(self.on_trim_toggled)
        self.on_trim_toggled(False)

        btns = FlowLayout(hspacing=8, vspacing=8)
        self.b_video = QPushButton("Descargar MP4")
        self.b_video.setObjectName("BtnVideo")
        self.b_audio = QPushButton("Descargar MP3")
        self.b_audio.setObjectName("BtnAudio")
        self.b_thumb = QPushButton("Descargar miniatura")
        self.b_thumb.setObjectName("BtnThumb")
        for b in (self.b_video, self.b_audio, self.b_thumb):
            b.setIconSize(QSize(18, 18))
            b.setCursor(Qt.PointingHandCursor)
        self.b_video.clicked.connect(lambda: self.queue("video"))
        self.b_audio.clicked.connect(lambda: self.queue("audio"))
        self.b_thumb.clicked.connect(lambda: self.queue("thumb"))
        for b in (self.b_video, self.b_audio, self.b_thumb):
            btns.addWidget(b)
        cl.addLayout(btns)
        root.addWidget(self.card)

        # cola
        h2 = QLabel("Descargas")
        h2.setObjectName("H2")
        root.addSpacing(4)
        root.addWidget(h2)
        bar = FlowLayout(hspacing=6, vspacing=6)
        self.b_all = QPushButton("Seleccionar todo")
        self.b_none = QPushButton("Quitar selección")
        self.b_pause = QPushButton("Pausar")
        self.b_cancel = QPushButton("Cancelar")
        self.b_show = QPushButton("Mostrar en carpeta")
        self.b_all.clicked.connect(self.select_all)
        self.b_none.clicked.connect(self.clear_selection)
        self.b_pause.clicked.connect(self.toggle_pause)
        self.b_cancel.clicked.connect(self.cancel_sel)
        self.b_show.clicked.connect(self.open_sel)
        self.b_trash = QPushButton()   # quita de la lista lo seleccionado, igual que Supr
        self.b_trash.setObjectName("BtnTrash")
        self.b_trash.setAccessibleName("Quitar de la lista")
        self.b_trash.setIconSize(QSize(18, 18))
        self.b_trash.clicked.connect(self.remove_sel)
        self.b_pause.setMinimumWidth(QFontMetrics(self.b_pause.font()).horizontalAdvance("Reanudar") + 40)
        self.b_cancel.setToolTip("Cancela las descargas seleccionadas")
        self.b_none.setToolTip("Quita la selección (Esc)")
        for b in (self.b_all, self.b_none, self.b_pause, self.b_cancel, self.b_show, self.b_trash):
            bar.addWidget(b)
        root.addLayout(bar)
        info = QHBoxLayout()
        info.setSpacing(12)
        self.q_info = QLabel("")
        self.q_info.setObjectName("Info")
        self.q_msg = QLabel("")
        self.q_msg.setObjectName("Hint")
        for w in (self.q_info, self.q_msg):
            w.setFixedHeight(18)
        info.addWidget(self.q_info)
        info.addWidget(self.q_msg)
        info.addStretch(1)
        root.addLayout(info)
        self.empty = QLabel("Aquí aparecerán tus descargas. Pega un enlace, analízalo y pulsa un botón de descarga.")
        self.empty.setObjectName("Muted")
        self.empty.setWordWrap(True)
        root.addWidget(self.empty)
        self.list = JobList(self)
        self.list.setObjectName("Jobs")
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list.setSelectionRectVisible(True)
        self.list.setMouseTracking(True)
        self.list.setSpacing(2)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setItemDelegate(win.delegate)
        self.list.itemDoubleClicked.connect(self.on_double)
        self.list.itemSelectionChanged.connect(self.update_toolbar)
        self.list.setMinimumHeight(230)
        SmoothScroll(self.list)
        sc = QShortcut(QKeySequence(Qt.Key_Delete), self.list)
        sc.setContext(Qt.WidgetWithChildrenShortcut)
        sc.activated.connect(self.remove_sel)
        esc = QShortcut(QKeySequence(Qt.Key_Escape), self.list)
        esc.setContext(Qt.WidgetWithChildrenShortcut)
        esc.activated.connect(self.clear_selection)
        root.addWidget(self.list, 1)
        self.update_empty()
        self.refresh_icons()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        w = 256 if self.width() >= 760 else 176
        if w != self._thumb_w:
            self._thumb_w = w
            self._set_thumb()

    def _set_thumb(self):
        w, h = self._thumb_w, int(self._thumb_w * 9 / 16)
        self.thumb.setFixedSize(w, h)
        if self.pix:
            self.thumb.setPixmap(self.pix.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def refresh_icons(self):
        t = self.win.theme
        self.b_video.setIcon(glyph_icon("video", t["on_accent"]))
        self.b_audio.setIcon(glyph_icon("audio", t["on_amber"]))
        self.b_thumb.setIcon(glyph_icon("image", t["sky"]))
        self.b_trash.setIcon(glyph_icon("trash", t["error"]))

    def keeps_selection(self, w):
        """Zonas donde un clic no quita la selección: la lista, sus botones y las barras de desplazamiento."""
        if isinstance(w, QScrollBar):
            return True
        return any(w is k or k.isAncestorOf(w) for k in
                   (self.list, self.b_all, self.b_none, self.b_pause, self.b_cancel, self.b_show, self.b_trash))

    def on_trim_toggled(self, on):
        for w in (self.t_start, self.t_end, self.chk_exact):
            w.setEnabled(bool(on))
            w.setToolTip("" if on else "Activa «Descargar solo un fragmento» para elegir el inicio y el fin.")

    def on_audio_fmt(self, *_):
        self.fill_kbps()
        self.update_labels()

    def fill_kbps(self):
        a = self.cb_a.currentData()
        self.cb_k.blockSignals(True)
        self.cb_k.clear()
        opts = {"mp3": [320, 256, 192, 160, 128, 96], "m4a": [256, 192, 160, 128],
                "opus": [192, 160, 128, 96, 64]}.get(a)
        if opts:
            for i, k in enumerate(opts):
                self.cb_k.addItem(f"{k} kbps" + (" (Recomendado)" if i == 0 else ""), k)
            self.cb_k.setEnabled(True)
        else:
            self.cb_k.addItem("Sin pérdida / calidad original", 0)
            self.cb_k.setEnabled(False)
        self.cb_k.setToolTip("" if opts else "Este formato no usa kbps: guarda el audio sin pérdida o tal cual llega.")
        self.cb_k.blockSignals(False)
        self.update_audio_hint()

    def update_audio_hint(self, *_):
        s, k, txt = self.info, self.cb_k.currentData(), ""
        if s and k and s["best_abr"]:
            ab = int(round(s["best_abr"]))
            if k < 0.9 * s["best_abr"]:
                txt = f"El audio original es de unos {ab} kbps: con {k} kbps perderás calidad respecto al original."
            elif k > 1.3 * s["best_abr"]:
                txt = (f"El audio original es de unos {ab} kbps: subir los kbps no lo mejora, "
                       "pero evita pérdidas al convertir. Para la máxima fidelidad usa «Original sin convertir».")
        self.l_ahint.setText(txt)
        self.l_ahint.setVisible(bool(txt))

    # ── entrada de enlace ──
    def paste(self):
        self.url.setText(QApplication.clipboard().text().strip())
        self.url.setFocus()

    def on_text(self, t):
        self.win.schedule_save()
        t = t.strip()
        if not t:
            self.token += 1
            self.card.hide()
            self.status.hide()
            self.b_cfg.hide()
            self.info = None
            return
        if re.match(r"https?://", t, re.I):
            self.debounce.start()

    def set_status(self, text, error=False):
        self.b_cfg.setVisible(bool(text) and error and "Ajustes" in text)
        if not text:
            self.status.hide()
            return
        color = self.win.theme["error"] if error else self.win.theme["muted"]
        self.status.setText(f'<span style="color:{color}">{html.escape(text)}</span>')
        self.status.show()

    def set_busy(self, busy):
        self.b_an.setEnabled(not busy)
        self.b_an.setText("Analizando…" if busy else "Analizar")
        if busy:
            self.set_status("Analizando el enlace…")

    def analyze(self):
        self.debounce.stop()
        url = self.url.text().strip()
        if not re.match(r"https?://\S+$", url, re.I):
            self.set_status("Introduce un enlace válido que empiece por http:// o https://", True)
            return
        key = detect_platform(url)
        if key and key != self.plat["key"] and self.win.offer_switch(key, url, self):
            return
        self.token += 1
        self.card.hide()
        self.l_title.url = url
        self.set_busy(True)
        self.win.pool_an.start(AnalysisRunnable(self.token, url, self.plat["key"],
                                                dict(self.win.cfg), self.sig))

    def on_analyzed(self, token, summary, thumb_bytes, err):
        if token != self.token:
            return
        self.set_busy(False)
        if err or not summary:
            self.info = None
            self.card.hide()
            self.set_status(err or "No se pudo analizar el enlace.", True)
            return
        self.set_status("")
        self.info = summary
        self.pix = None
        if thumb_bytes:
            img = QImage.fromData(thumb_bytes)
            if not img.isNull():
                self.pix = QPixmap.fromImage(img)
        self.populate()

    def populate(self):
        s = self.info
        self.thumb.clear()
        if self.pix:
            self._set_thumb()
        else:
            self.thumb.setText("Sin miniatura")
        self.l_title.setText(s["title"] or "Sin título")
        meta = [s["uploader"], fmt_time(s["duration"]) if s["duration"] else "",
                f"{s['n']} elementos en la publicación" if s["n"] > 1 else ""]
        self.l_meta.setText(" · ".join(x for x in meta if x))
        ms = s["max_short"]
        if ms:
            q = f"Calidad original: {quality_label(ms)}"
            if s["fps"]:
                q += f" · {int(round(s['fps']))} fps"
            self.l_quality.setText(q)
        else:
            self.l_quality.setText("Calidad original: no indicada por la web")
        det = []
        if s["vcodecs"]:
            det.append("Códec de vídeo: " + ", ".join(s["vcodecs"]))
        if s["vexts"]:
            det.append("Formatos de vídeo: " + ", ".join(s["vexts"]))
        if s["astreams"]:
            det.append("Audio original: " + ", ".join(
                (f"{a['codec']} {int(round(a['abr']))} kbps ({a['ext']})" if a["abr"] else f"{a['codec']} ({a['ext']})")
                for a in s["astreams"]))
        elif s["aexts"]:
            det.append("Formatos de audio: " + ", ".join(s["aexts"]))
        self.l_detail.setText("   ·   ".join(det))
        hint = ""
        if ms and ms < 720:
            hint = ("Este vídeo tiene poca resolución. Puedes ampliarlo, pero el reescalado no "
                    "añade detalle real.")
        elif ms and not s["h264_at_max"] and any(c.startswith(("vp9", "vp09", "av01")) for c in s["vcodecs"]):
            hint = ("En su máxima calidad este vídeo usa VP9/AV1, que Premiere puede no abrir. "
                    "Para editarlo elige «MP4 compatible con editores (H.264)».")
        if s["best_abr"] and s["m4a_abr"] and s["m4a_abr"] < 0.92 * s["best_abr"]:
            top0 = s["astreams"][0]
            extra = (f"En «MP4 (Recomendado)» se usa el audio {top0['codec']} de {int(round(top0['abr']))} kbps "
                     f"(mejor que el AAC de {int(round(s['m4a_abr']))} kbps). Para Premiere usa «MP4 compatible con editores».")
            hint = (hint + " " + extra).strip()
        self.l_hint.setText(hint)
        self.l_hint.setVisible(bool(hint))

        # calidad
        self.cb_q.clear()
        if ms:
            self.cb_q.addItem(f"Máxima disponible: {quality_label(ms)} (Recomendado)",
                              {"mode": "best", "tag": f"{ms}p"})
            for short in sorted(s["levels"], reverse=True)[1:]:
                self.cb_q.addItem(quality_label(short),
                                  {"mode": "cap", "cap": s["levels"][short], "tag": f"{short}p"})
            for up in (720, 1080, 1440, 2160):
                if up > ms:
                    self.cb_q.addItem(f"Ampliar a {up}p (reescalado, sin detalle extra)",
                                      {"mode": "up", "up": up, "tag": f"{ms}p"})
        else:
            self.cb_q.addItem("Máxima disponible (Recomendado)", {"mode": "best", "tag": "max"})

        # formato de vídeo
        self.cb_v.blockSignals(True)
        self.cb_v.clear()
        self.cb_v.addItem("MP4 (Recomendado)", "mp4")
        self.cb_v.addItem("MP4 compatible con editores (H.264/AAC)", "mp4_h264")
        self.cb_v.addItem("MKV (sin recodificar)", "mkv")
        if s["has_webm"]:
            self.cb_v.addItem("WebM (formato original)", "webm")
        self.cb_v.blockSignals(False)

        # formato de audio
        self.cb_a.blockSignals(True)
        self.cb_a.clear()
        self.cb_a.addItem("MP3 (Recomendado)", "mp3")
        top = s["astreams"][0] if s["astreams"] else None
        if top and top["abr"]:
            orig = f"{top['codec']} {int(round(top['abr']))} kbps"
        else:
            orig = ", ".join(s["aexts"]) if s["aexts"] else "formato original"
        self.cb_a.addItem(f"Original sin convertir ({orig})", "orig")
        self.cb_a.addItem("M4A (AAC)", "m4a")
        self.cb_a.addItem("Opus", "opus")
        self.cb_a.addItem("FLAC (sin pérdida)", "flac")
        self.cb_a.addItem("WAV (sin comprimir)", "wav")
        self.cb_a.blockSignals(False)

        self.b_video.setEnabled(True)
        self.b_audio.setEnabled(True)
        self.b_thumb.setEnabled(bool(s["thumbnail"]))
        self.b_thumb.setToolTip("" if s["thumbnail"] else "Esta publicación no tiene miniatura.")
        self.fill_kbps()
        self.chk_trim.setChecked(False)
        self.chk_trim.setEnabled(s["n"] == 1)
        self.chk_trim.setToolTip("" if s["n"] == 1 else
                                 "Solo se puede recortar en publicaciones con un único vídeo.")
        self.t_start.setText("0:00")
        self.t_end.setText(fmt_time(s["duration"]) if s["duration"] else "")
        self.update_labels()
        self.card.show()

    def update_labels(self, *_):
        v = self.cb_v.currentData()
        a = self.cb_a.currentData()
        if v:
            self.b_video.setText("Descargar " + {"mkv": "MKV", "webm": "WebM"}.get(v, "MP4"))
        if a:
            self.b_audio.setText("Descargar audio original" if a == "orig" else f"Descargar {a.upper()}")

    # ── cola ──
    def queue(self, kind):
        s = self.info
        if not s:
            return
        url = self.url.text().strip()
        trim, dur = None, s["duration"]
        if kind in ("video", "audio") and self.chk_trim.isChecked():
            try:
                st = parse_time(self.t_start.text()) or 0.0
                en = parse_time(self.t_end.text())
            except ValueError:
                QMessageBox.warning(self, APP_NAME, "Tiempo no válido. Usa h:mm:ss, mm:ss o segundos.")
                return
            total = s["duration"]
            if total and (en is None or en > total):
                en = float(total)
            if (en is not None and en <= st) or (total and st >= total):
                QMessageBox.warning(self, APP_NAME, "El inicio debe ser anterior al final y estar dentro de la duración del vídeo.")
                return
            trim = (st, en, self.chk_exact.isChecked())
            dur = (en - st) if en is not None else None
        if kind == "video":
            q = self.cb_q.currentData() or {"mode": "best", "tag": "max"}
            prefer = bool(s["m4a_abr"] and s["m4a_abr"] >= 0.92 * s["best_abr"])
            opts = {"container": self.cb_v.currentData(), "cap": q.get("cap"), "up": q.get("up"),
                    "tag": q.get("tag", "max"), "portrait": s["portrait"], "prefer_m4a": prefer}
            qtxt = f"ampliado a {q['up']}p" if q.get("up") else (q.get("tag") if q.get("tag") != "max" else "máx. calidad")
            label = f"{self.b_video.text().replace('Descargar ', '')} · {qtxt}"
        elif kind == "audio":
            a = self.cb_a.currentData()
            k = self.cb_k.currentData() or 0
            opts = {"afmt": a, "kbps": k}
            label = "Audio original" if a == "orig" else a.upper() + (f" {k} kbps" if k else "")
        else:
            opts = {"thumb_url": s["thumbnail"]}
            label = "Miniatura"
        if trim:
            opts["trim"] = trim
            label += " · recorte"
        opts["dur"] = dur
        self.win.add_job(self, kind, url, s, opts, label)

    def update_empty(self):
        self.empty.setVisible(self.list.count() == 0)
        self.update_toolbar()

    def select_all(self):
        self.list.selectAll()
        self.list.setFocus()

    def clear_selection(self):
        self.list.clearSelection()

    def update_toolbar(self):
        sel = self.selected_jobs()
        act = [j for j in sel if j.state not in FINISHED]
        n = self.list.count()
        self.b_all.setEnabled(n > 0 and len(sel) < n)
        self.b_none.setEnabled(bool(sel))
        self.b_pause.setEnabled(bool(act))
        self.b_pause.setText("Reanudar" if act and all(j.state == "paused" for j in act) else "Pausar")
        self.b_cancel.setEnabled(bool(act))
        self.b_show.setEnabled(bool(sel))
        self.b_trash.setEnabled(bool(sel))
        txt = ("1 descarga" if n == 1 else f"{n} descargas") if n else ""
        if sel:
            txt += f" · {len(sel)} seleccionada" + ("s" if len(sel) != 1 else "")
        if self.q_info.text() != txt:
            self.q_info.setText(txt)

    def on_double(self, item):
        j = self.win.jobs.get(item.data(Qt.UserRole))
        if j is None:
            return
        if j.state in ("error", "interrupted", "cancelled"):
            self.show_detail(j)
        else:
            self.open_sel()

    def show_detail(self, j):
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Warning if j.state == "error" else QMessageBox.Information)
        box.setText(f"<b>{html.escape(j.title or 'Descarga')}</b><br>{html.escape(j.detail)}")
        info = []
        if j.raw_error:
            info.append("Error de yt-dlp:\n" + j.raw_error.strip())
        if j.log:
            info.append("Últimas líneas del registro:\n" + "\n".join(j.log[-12:]))
        info.append(f"Enlace: {j.url}\nRegistro completo: {LOG_FILE}")
        box.setDetailedText("\n\n".join(info))
        retry = box.addButton("Reintentar", QMessageBox.AcceptRole) if j.state in ("error", "interrupted", "cancelled") else None
        box.addButton("Cerrar", QMessageBox.RejectRole)
        box.exec()
        if retry is not None and box.clickedButton() is retry:
            self.win.retry_job(j)

    def flash(self, text):
        self.q_msg.setText(text)
        QTimer.singleShot(4500, lambda: self.q_msg.setText(""))

    def selected_jobs(self):
        out = []
        for it in self.list.selectedItems():
            j = self.win.jobs.get(it.data(Qt.UserRole))
            if j is not None:
                out.append(j)
        return out

    def page_jobs(self):
        out = []
        for r in range(self.list.count()):
            j = self.win.jobs.get(self.list.item(r).data(Qt.UserRole))
            if j is not None:
                out.append(j)
        return out

    def toggle_pause(self):
        act = [j for j in self.selected_jobs() if j.state not in FINISHED]
        if not act:
            self.flash("Selecciona primero una descarga en curso.")
            return
        if any(j.state == "paused" for j in act):
            for j in act:
                j.request_resume(self.win.start_job)
        else:
            for j in act:
                j.request_pause()
        self.list.viewport().update()
        self.update_toolbar()

    def cancel_job(self, j):
        active = j.request_cancel()
        if active is False:  # sin hilo activo: limpiar los temporales desde aquí
            threading.Thread(target=remove_tree, args=(j.tmp,), daemon=True).start()

    def cancel_sel(self):
        sel = self.selected_jobs()
        if not sel:
            self.flash("Selecciona primero una o varias descargas de la lista.")
            return
        act = [j for j in sel if j.state not in FINISHED]
        if not act:
            self.flash("Las descargas seleccionadas ya han terminado.")
            return
        for j in act:
            self.cancel_job(j)
        self.list.viewport().update()
        self.update_toolbar()

    def remove_job(self, j):
        if j.state not in FINISHED:
            self.cancel_job(j)
        row = self.list.row(j.item) if j.item is not None else -1
        if row >= 0:
            self.list.takeItem(row)
        self.win.jobs.pop(j.id, None)
        self.update_empty()

    def remove_sel(self):
        sel = self.selected_jobs()
        if not sel:
            self.flash("Selecciona primero una o varias descargas de la lista.")
            return
        for j in sel:
            self.remove_job(j)

    def retry_sel(self):
        sel = self.selected_jobs()
        if not sel:
            self.flash("Selecciona primero una o varias descargas de la lista.")
            return
        js = [j for j in sel if j.state in ("interrupted", "error", "cancelled")]
        if not js:
            self.flash("Solo se pueden reintentar las descargas interrumpidas, con error o canceladas.")
            return
        for j in js:
            self.win.retry_job(j)

    def open_sel(self):
        js = self.selected_jobs()
        j = js[0] if js else None
        if j and j.path and os.path.exists(j.path):
            try:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(j.path)])
                return
            except Exception:
                pass
        if j and j.state == "done" and j.path and not os.path.exists(j.path):
            j.missing, j.detail = True, "Archivo no encontrado"
            self.flash("El archivo ya no existe; se abre la carpeta de destino.")
        QDesktopServices.openUrl(QUrl.fromLocalFile(j.dest if j else self.win.dest.text()))

# ───────────────────────────── ajustes ─────────────────────────────

class SettingsPage(QWidget):
    updated = Signal(str)

    def __init__(self, win):
        super().__init__()
        self.setObjectName("Page")
        self.win = win
        cfg = win.cfg
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = page_scroll()
        outer.addWidget(scroll)
        content = QWidget()
        content.setObjectName("Page")
        scroll.setWidget(content)
        root = QVBoxLayout(content)
        root.setContentsMargins(28, 22, 28, 14)
        root.setSpacing(10)
        h1 = QLabel("Ajustes")
        h1.setObjectName("H1")
        root.addWidget(h1)

        def title(txt):
            lb = QLabel(txt)
            lb.setObjectName("H2")
            root.addSpacing(8)
            root.addWidget(lb)

        def note(txt):
            lb = QLabel(txt)
            lb.setObjectName("Small")
            lb.setWordWrap(True)
            root.addWidget(lb)

        title("Apariencia")
        self.cb_theme = Combo()
        for txt, k in (("Sistema (Recomendado)", "system"), ("Claro", "light"), ("Oscuro", "dark")):
            self.cb_theme.addItem(txt, k)
        self.cb_theme.setCurrentIndex(max(0, self.cb_theme.findData(cfg["theme"])))
        self.cb_theme.currentIndexChanged.connect(self.on_theme)
        root.addWidget(self.cb_theme)

        title("Cuenta e inicio de sesión")
        note("Solo hace falta si un vídeo te pide iniciar sesión, por ejemplo los que tienen restricción de edad "
             "o contenido sensible, y algunos de Instagram, X o Facebook. La mayoría de vídeos públicos se "
             "descargan sin tocar nada aquí.")
        note("Las cookies son lo que le indica a la web que ya has iniciado sesión. La app las usa para ver lo mismo que "
             "ves tú en el navegador; no te pide ni guarda la contraseña. Tu cuenta tiene que poder ver el vídeo.")
        note("Con Firefox, elígelo en la lista y ya está. Con Chrome, Edge o Brave, la lista suele fallar porque "
             "protegen sus cookies: usa un archivo cookies.txt.")
        self.cb_browser = Combo()
        self.cb_browser.addItem("Ninguno (sin sesión)", "")
        for name in ("Firefox", "Chrome", "Edge", "Brave", "Opera", "Vivaldi", "Chromium"):
            self.cb_browser.addItem(name, name.lower())
        self.cb_browser.setCurrentIndex(max(0, self.cb_browser.findData(cfg["browser"])))
        self.cb_browser.currentIndexChanged.connect(self.on_browser)
        root.addWidget(self.cb_browser)
        row = QHBoxLayout()
        self.cookie = QLineEdit(cfg["cookiefile"])
        self.cookie.setReadOnly(True)
        self.cookie.setPlaceholderText("Archivo cookies.txt (opcional, tiene prioridad sobre el navegador)")
        b1 = QPushButton("Examinar…")
        b1.clicked.connect(self.pick_cookie)
        b2 = QPushButton("Quitar")
        b2.clicked.connect(self.clear_cookie)
        row.addWidget(self.cookie, 1)
        row.addWidget(b1)
        row.addWidget(b2)
        root.addLayout(row)

        # guía plegable para conseguir el cookies.txt
        self.b_guide = QPushButton("Cómo conseguir el archivo cookies.txt")
        self.b_guide.clicked.connect(self.toggle_guide)
        root.addWidget(self.b_guide, 0, Qt.AlignLeft)
        self.guide = QFrame()
        self.guide.setObjectName("Card")
        gl = QVBoxLayout(self.guide)
        gl.setContentsMargins(18, 14, 18, 14)
        self.l_guide = QLabel()
        self.l_guide.setWordWrap(True)
        self.l_guide.setTextFormat(Qt.RichText)
        self.l_guide.setOpenExternalLinks(True)
        gl.addWidget(self.l_guide)
        self.guide.hide()
        root.addWidget(self.guide)

        title("Sonido")
        self.chk_sound = Check("Reproducir una campanita al terminar las descargas")
        self.chk_sound.setChecked(bool(cfg["sound"]))
        self.chk_sound.toggled.connect(self.on_sound)
        root.addWidget(self.chk_sound)

        title("Mantenimiento")
        self.l_engine = QLabel()
        self.l_engine.setWordWrap(True)
        self.l_engine.setObjectName("Muted")
        root.addWidget(self.l_engine)
        self.b_upd = QPushButton("Actualizar yt-dlp")
        self.b_upd.clicked.connect(self.update_engine)
        root.addWidget(self.b_upd, 0, Qt.AlignLeft)
        note("Las redes cambian a menudo: si una descarga deja de funcionar, actualiza yt-dlp "
             "y vuelve a abrir la app.")
        b_data = QPushButton("Abrir carpeta de datos")
        b_data.setToolTip("Historial, registro.txt (cada descarga) y errores.log")
        b_data.clicked.connect(lambda: (CFG_DIR.mkdir(parents=True, exist_ok=True),
                                        QDesktopServices.openUrl(QUrl.fromLocalFile(str(CFG_DIR)))))
        root.addWidget(b_data, 0, Qt.AlignLeft)
        title("Uso responsable")
        note("Esta app sirve para descargar vídeos públicos de las plataformas. Cualquier otro uso, y lo que "
             "se haga con los vídeos descargados, es responsabilidad de cada usuario.")
        note("Que un vídeo sea público no significa que sea libre de derechos: descarga contenido propio, con "
             "permiso de su autor o con una licencia que lo permita, y respeta las condiciones de cada plataforma. "
             "La app no tiene relación con ninguna de las redes que aparecen en ella.")
        title("Acerca de")
        self.l_about = QLabel()
        self.l_about.setObjectName("Muted")
        self.l_about.setWordWrap(True)
        self.l_about.setOpenExternalLinks(True)
        root.addWidget(self.l_about)
        srow = QHBoxLayout()
        srow.setSpacing(6)
        self.social = []
        for key, url in AUTHOR_LINKS:
            b = QToolButton()
            b.setObjectName("SocialBtn")
            b.setAccessibleName(f"{PLAT_BY_KEY[key]['name']} de {AUTHOR}")
            b.setIconSize(QSize(26, 26))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _c=False, u=url: QDesktopServices.openUrl(QUrl(u)))
            srow.addWidget(b)
            self.social.append((key, b))
        srow.addStretch(1)
        root.addLayout(srow)
        note("Los iconos de las plataformas se han dibujado desde cero para esta app. Se inspiran en la imagen de cada "
             "una solo para identificarla y distinguirla de las demás, pero no son sus logos oficiales: no se ha usado "
             "ningún logo oficial. Las marcas pertenecen a sus propietarios.")
        self.refresh_about()
        self.updated.connect(self.on_updated)
        root.addStretch(1)
        self.refresh_engine()

    def toggle_guide(self):
        show = self.guide.isHidden()
        self.guide.setVisible(show)
        self.b_guide.setText("Ocultar la guía" if show else "Cómo conseguir el archivo cookies.txt")

    def refresh_about(self):
        c = self.win.theme["accent"]
        self.l_guide.setText(
            "<b>Ejemplo con YouTube en Chrome</b> (igual en Edge y Brave)"
            "<ol>"
            f'<li>Instala la extensión <a href="{COOKIES_EXT_URL}" style="color:{c}">Get cookies.txt LOCALLY</a>. '
            "Comprueba que el nombre termina en «LOCALLY»: hay otras parecidas que no son de fiar.</li>"
            "<li>En <b>chrome://extensions</b>, pulsa «Detalles» en la extensión y activa «Permitir en modo Incógnito».</li>"
            "<li>Abre una ventana de incógnito, entra en YouTube, inicia sesión y comprueba que puedes ver el vídeo.</li>"
            "<li>En esa misma pestaña, abre <b>youtube.com/robots.txt</b>. Se verá una página de texto: es normal.</li>"
            "<li>Pulsa el icono de la extensión, elige el formato «Netscape» y pulsa «Export».</li>"
            "<li>Cierra la ventana de incógnito <b>sin cerrar la sesión</b>: si la cierras, el archivo deja de valer.</li>"
            "<li>Aquí, pulsa «Examinar…», elige el archivo y vuelve a analizar el enlace.</li>"
            "</ol>"
            "<b>Para otra red</b> (Instagram, X, Facebook…), haz lo mismo en su web, sin el paso 4. Cada archivo sirve "
            "para la web de la que lo exportas, y la app usa uno cada vez.<br><br>"
            "<b>Si deja de funcionar</b>, el archivo ha caducado: expórtalo de nuevo.<br><br>"
            "<b>No compartas nunca este archivo:</b> da acceso a tu cuenta. Guárdalo en una carpeta tuya y no lo muevas, "
            "porque la app lo lee desde ahí. Descargar mucho con tu sesión puede hacer que la plataforma limite tu cuenta.")
        self.l_about.setText(f"{APP_NAME} · versión {APP_VERSION}<br>"
                             f"Desarrollado con IA por {self.win.author_link('@')}")
        for key, b in self.social:
            b.setIcon(mono_icon(key, self.win.theme["muted"]))

    def refresh_engine(self):
        ver = yt_dlp_version() or "no instalado"
        ff = shutil.which("ffmpeg") or find_tool("ffmpeg")
        js = find_js_runtime()
        self.l_engine.setText(
            f"yt-dlp: {ver}<br>FFmpeg: {ff or 'no encontrado (necesario para unir vídeo y audio y convertir a MP3)'}"
            f"<br>Intérprete de JavaScript (YouTube): {js or 'no encontrado (instala Deno con winget install DenoLand.Deno)'}"
            f"<br>Imitación de navegador (TikTok): {'instalada' if has_curl_cffi() else 'NO instalada (ejecuta instalar.bat)'}")

    def on_theme(self):
        self.win.cfg["theme"] = self.cb_theme.currentData()
        save_cfg(self.win.cfg)
        self.win.apply_theme()

    def on_browser(self):
        self.win.cfg["browser"] = self.cb_browser.currentData()
        save_cfg(self.win.cfg)

    def pick_cookie(self):
        f, _ = QFileDialog.getOpenFileName(self, "Elegir cookies.txt", "", "Texto (*.txt);;Todos (*.*)")
        if f:
            self.cookie.setText(f)
            self.win.cfg["cookiefile"] = f
            save_cfg(self.win.cfg)

    def clear_cookie(self):
        self.cookie.clear()
        self.win.cfg["cookiefile"] = ""
        save_cfg(self.win.cfg)

    def on_sound(self, v):
        self.win.cfg["sound"] = bool(v)
        save_cfg(self.win.cfg)

    def update_engine(self):
        self.b_upd.setEnabled(False)
        self.b_upd.setText("Actualizando…")

        def work():
            try:
                py = Path(sys.executable).with_name("python.exe")
                py = str(py) if py.exists() else sys.executable
                r = subprocess.run([py, "-m", "pip", "install", "-U", "yt-dlp[default,curl-cffi]"],
                                   capture_output=True, text=True, creationflags=NO_WINDOW)
                self.updated.emit("ok" if r.returncode == 0 else "error")
            except Exception:
                self.updated.emit("error")

        threading.Thread(target=work, daemon=True).start()

    def on_updated(self, res):
        self.b_upd.setEnabled(True)
        self.b_upd.setText("Actualizar yt-dlp")
        if res == "ok":
            QMessageBox.information(self, APP_NAME, "yt-dlp actualizado. Cierra y vuelve a abrir la app para usar la nueva versión.")
        else:
            QMessageBox.warning(self, APP_NAME, "No se pudo actualizar yt-dlp. Comprueba tu conexión a internet.")


# ───────────────────────────── ventana principal ─────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.ico = ensure_icon()
        self.setWindowIcon(QIcon(str(self.ico)) if self.ico else QIcon(make_app_pixmap(256)))
        scr = QGuiApplication.primaryScreen().availableGeometry()
        self.resize(min(1180, int(scr.width() * 0.9)), min(800, int(scr.height() * 0.9)))
        self.setMinimumSize(640, 460)
        self._compact = None
        self._force_quit = False
        self._awake = False
        self.cfg = load_cfg()
        self.jobs = {}
        self.theme, self.theme_name = THEMES["light"], "light"
        self.pool_an = QThreadPool()
        self.pool_an.setMaxThreadCount(4)
        self.pool_dl = QThreadPool()
        self.pool_dl.setMaxThreadCount(3)
        self.delegate = JobDelegate(self)
        self.bell = Path(tempfile.gettempdir()) / "descargador_campanita.wav"
        self.batch_done = False
        self.reset_timer = QTimer(self)
        self.reset_timer.setSingleShot(True)
        self.reset_timer.setInterval(15000)
        self.reset_timer.timeout.connect(self.reset_batch)
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(700)
        self.save_timer.timeout.connect(self.save_history_now)
        self._sig = None

        central = QWidget()
        central.setObjectName("Root")
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.banner = QLabel("")
        self.banner.setObjectName("Banner")
        self.banner.setWordWrap(True)
        self.banner.hide()
        outer.addWidget(self.banner)

        body = QHBoxLayout()
        body.setSpacing(0)
        outer.addLayout(body, 1)

        # barra lateral
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(210)
        self.side = side
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 16, 0, 10)
        sl.setSpacing(6)
        head = QHBoxLayout()
        head.setContentsMargins(18, 0, 12, 8)
        logo = QLabel()
        logo.setPixmap(make_app_pixmap(64).scaled(30, 30, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        ttl = QLabel("Descargador")
        ttl.setObjectName("H2")
        self.side_title = ttl
        head.addWidget(logo)
        head.addWidget(ttl)
        head.addStretch(1)
        sl.addLayout(head)
        self.nav = QListWidget()
        self.nav.setObjectName("Nav")
        self.nav.setIconSize(QSize(26, 26))
        self.nav.setFocusPolicy(Qt.NoFocus)
        self.nav.setMouseTracking(True)
        self.nav_delegate = NavDelegate(self)
        self.nav.setItemDelegate(self.nav_delegate)
        for p in PLATFORMS:
            it = QListWidgetItem(QIcon(platform_pixmap(p["key"], 64)), "  " + p["name"])
            it.setSizeHint(QSize(0, 40))
            it.setToolTip(p["name"])
            self.nav.addItem(it)
        sl.addWidget(self.nav, 1)
        self.b_set = QPushButton("Ajustes")
        self.b_set.setObjectName("NavBtn")
        self.b_set.clicked.connect(self.show_settings)
        sl.addWidget(self.b_set)
        self.side_about = QLabel()
        self.side_about.setObjectName("Version")
        self.side_about.setContentsMargins(26, 0, 8, 6)
        self.side_about.setOpenExternalLinks(True)
        sl.addWidget(self.side_about)
        body.addWidget(side)

        self.stack = QStackedWidget()
        # Solo se crea la sección que se ve; las demás, al entrar en ellas por primera vez
        self.pages = [None] * len(PLATFORMS)
        self._holders = []
        for _ in PLATFORMS:
            h = QWidget()
            h.setObjectName("Page")
            self._holders.append(h)
            self.stack.addWidget(h)
        self.settings = None
        self._history_loaded = False
        self.page(0)
        body.addWidget(self.stack, 1)
        self.nav.currentRowChanged.connect(self.on_nav)

        # barra inferior: carpeta y progreso general
        bottom = QFrame()
        bottom.setObjectName("Bottom")
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(20, 10, 20, 10)
        bl.setSpacing(8)
        r1 = QHBoxLayout()
        r1.setSpacing(8)
        lb = QLabel("Guardar en:")
        lb.setObjectName("Muted")
        self.dest = QLineEdit(downloads_dir())
        self.dest.setReadOnly(True)
        self.dest.setMinimumWidth(110)
        b_br = QPushButton("Examinar…")
        b_br.clicked.connect(self.pick_dest)
        b_def = QPushButton("Carpeta Descargas")
        b_def.clicked.connect(lambda: self.dest.setText(downloads_dir()))
        b_op = QPushButton("Abrir carpeta")
        b_op.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.dest.text())))
        for w in (lb, self.dest):
            r1.addWidget(w, 1 if w is self.dest else 0)
        for b in (b_br, b_def, b_op):
            r1.addWidget(b)
        bl.addLayout(r1)
        r2 = QHBoxLayout()
        r2.setSpacing(12)
        self.gbar = QProgressBar()
        self.gbar.setRange(0, 1000)
        self.gbar.setTextVisible(False)
        self.glabel = QLabel("Sin descargas activas")
        self.glabel.setObjectName("Muted")
        self.glabel.setMinimumWidth(170)
        self.glabel.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        r2.addWidget(self.gbar, 1)
        r2.addWidget(self.glabel)
        bl.addLayout(r2)
        outer.addWidget(bottom)

        self.apply_theme()
        self.nav.setCurrentRow(0)
        QApplication.instance().installEventFilter(self)

        self.ui_timer = QTimer(self)
        self.ui_timer.setInterval(150)
        self.ui_timer.timeout.connect(self.tick)
        self.ui_timer.start()
        self.sys_timer = QTimer(self)
        self.sys_timer.setInterval(4000)
        self.sys_timer.timeout.connect(self.watch_system_theme)
        self.sys_timer.start()

    def page(self, i):
        """Devuelve la sección i, creándola si aún no existe."""
        pg = self.pages[i]
        if pg is None:
            pg = PlatformPage(self, PLATFORMS[i])
            self.pages[i] = pg
            cur = self.stack.currentIndex()
            holder = self._holders[i]
            self.stack.insertWidget(i, pg)
            self.stack.removeWidget(holder)
            holder.deleteLater()
            self.stack.setCurrentIndex(cur if cur >= 0 else i)
        return pg

    def built_pages(self):
        return [pg for pg in self.pages if pg is not None]

    def after_show(self):
        """Lo que no hace falta para ver la ventana se hace justo después de mostrarla."""
        mark("ventana visible")
        self.load_history()
        self.check_tools()
        mark("historial cargado")

        def warm():
            try:
                import yt_dlp  # noqa: F401  (cargarlo ahora evita esperar en el primer «Analizar»)
            except Exception:
                pass
            mark("yt-dlp listo")
            write_startup_log()

        threading.Thread(target=warm, name="precarga-yt-dlp", daemon=True).start()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        compact = self.width() < 900
        if compact == self._compact:
            return
        self._compact = compact
        self.side.setFixedWidth(64 if compact else 210)
        self.side_title.setVisible(not compact)
        self.side_about.setVisible(not compact)
        for i, p in enumerate(PLATFORMS):
            self.nav.item(i).setText("" if compact else "  " + p["name"])
        self.b_set.setText("" if compact else "  Ajustes")
        self.b_set.setToolTip("Ajustes" if compact else "")

    def showEvent(self, e):
        super().showEvent(e)
        if not getattr(self, "_identity_done", False):
            self._identity_done = True
            QTimer.singleShot(0, lambda: set_window_identity(int(self.winId()), self.ico))

    # ── tema ──
    def apply_theme(self):
        mode = self.cfg.get("theme", "system")
        name = ("dark" if system_is_dark() else "light") if mode == "system" else mode
        self.theme, self.theme_name = THEMES[name], name
        ic = make_theme_icons(self.theme, name)
        QApplication.instance().setStyleSheet(build_qss(self.theme, ic))
        for pg in self.built_pages():
            pg.refresh_icons()
            pg.list.viewport().update()
        self.b_set.setIcon(font_icon("\uE713", self.theme["muted"], 18))
        self.nav.viewport().update()
        self.side_about.setText(f"Versión {APP_VERSION}<br>Creado por {self.author_link(side=True)}")
        if self.settings is not None:
            self.settings.refresh_about()

    def author_link(self, prefix="", side=False):
        """Nombre del autor con enlace a su Instagram (solo se abre al pulsarlo)."""
        if side:  # barra lateral: en negrita y más destacado que «Creado por», sin color
            style = f"color:{'#D8D7D3' if self.theme_name == 'dark' else '#33322D'}; font-weight:700"
        else:
            style = f"color:{self.theme['accent']}"
        return f'<a href="{AUTHOR_URL}" style="{style}; text-decoration:none">{prefix}{AUTHOR}</a>'

    def watch_system_theme(self):
        if self.cfg.get("theme") == "system":
            name = "dark" if system_is_dark() else "light"
            if name != self.theme_name:
                self.apply_theme()

    # ── navegación ──
    def on_nav(self, row):
        if row >= 0:
            self.page(row)
            self.stack.setCurrentIndex(row)
            self.b_set.setProperty("active", False)
            self.b_set.style().unpolish(self.b_set)
            self.b_set.style().polish(self.b_set)

    def show_settings(self):
        self.nav.blockSignals(True)
        self.nav.setCurrentRow(-1)
        self.nav.clearSelection()
        self.nav.blockSignals(False)
        if self.settings is None:
            self.settings = SettingsPage(self)
            self.stack.addWidget(self.settings)
        self.stack.setCurrentWidget(self.settings)
        self.settings.refresh_engine()
        self.b_set.setProperty("active", True)
        self.b_set.style().unpolish(self.b_set)
        self.b_set.style().polish(self.b_set)

    def offer_switch(self, key, url, page):
        target = PLAT_BY_KEY[key]["name"]
        r = QMessageBox.question(self, APP_NAME,
                                 f"Este enlace parece de {target}. ¿Quieres llevarlo a la sección de {target}?",
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r != QMessageBox.Yes:
            return False
        idx = [p["key"] for p in PLATFORMS].index(key)
        page.url.blockSignals(True)
        page.url.clear()
        page.url.blockSignals(False)
        self.nav.setCurrentRow(idx)
        self.page(idx).url.setText(url)
        return True

    def check_tools(self):
        msgs = []
        if not (shutil.which("ffmpeg") or find_tool("ffmpeg")):
            msgs.append("No se encuentra FFmpeg: hace falta para unir vídeo y audio y convertir a MP3. "
                        "Vuelve a ejecutar instalar.bat.")
        if not yt_dlp_version():
            msgs.append("Falta yt-dlp: ejecuta instalar.bat.")
        if not has_curl_cffi():
            msgs.append("Falta curl_cffi: TikTok no funcionará. Ejecuta instalar.bat.")
        if msgs:
            self.banner.setText("  ".join(msgs))
            self.banner.show()

    def pick_dest(self):
        d = QFileDialog.getExistingDirectory(self, "Elegir carpeta de destino", self.dest.text())
        if d:
            self.dest.setText(os.path.normpath(d))

    # ── descargas ──
    def add_job(self, page, kind, url, s, opts, label):
        dest = self.dest.text()
        try:
            Path(dest).mkdir(parents=True, exist_ok=True)
        except Exception:
            QMessageBox.warning(self, APP_NAME, "No se puede usar la carpeta de destino. Elige otra.")
            return
        thumb = page.pix.scaled(160, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation) if page.pix else None
        job = Job(page.plat["key"], kind, url, s["title"], label, dest, opts, thumb,
                  s["n"], opts.get("dur", s["duration"]))
        self.jobs[job.id] = job
        item = QListWidgetItem()
        item.setData(Qt.UserRole, job.id)
        item.setSizeHint(QSize(0, 72))
        page.list.addItem(item)
        job.item = item
        # historial limitado: se descartan las entradas terminadas más antiguas
        while page.list.count() > MAX_HIST:
            old = next((j for j in page.page_jobs() if j.state in FINISHED), None)
            if old is None:
                break
            page.remove_job(old)
        page.update_empty()
        self.reset_timer.stop()
        self.batch_done = False
        self.start_job(job)

    def retry_job(self, j):
        with j.lock:
            if j.state not in ("interrupted", "error", "cancelled"):
                return
            j.cancel = threading.Event()
            j.pause_req, j.active = False, False
            j.interrupted, j.missing = False, False
            j.state, j.detail, j.progress, j.batch = "queued", "En cola", 0.0, True
        self.reset_timer.stop()
        self.batch_done = False
        self.start_job(j)

    # ── memoria entre sesiones ──
    def schedule_save(self):
        if hasattr(self, "save_timer"):
            self.save_timer.start()

    def save_history_now(self):
        if not self._history_loaded:
            return
        try:
            data = {"version": 1, "drafts": {}, "jobs": {}}
            keep = set()
            for pg in self.built_pages():
                k = pg.plat["key"]
                data["drafts"][k] = pg.url.text()
                arr = []
                for j in pg.page_jobs()[-MAX_HIST:]:
                    st = "interrupted" if (j.state not in FINISHED or j.interrupted) else j.state
                    tfile = ""
                    if j.thumb is not None and not j.thumb.isNull():
                        tfile = hashlib.md5(f"{j.url}|{j.title}".encode("utf-8")).hexdigest()[:16] + ".jpg"
                        tp = THUMB_DIR / tfile
                        if not tp.exists():
                            THUMB_DIR.mkdir(parents=True, exist_ok=True)
                            j.thumb.save(str(tp), "JPG", 85)
                        keep.add(tfile)
                    opts = dict(j.opts)
                    if opts.get("trim"):
                        opts["trim"] = list(opts["trim"])
                    arr.append({"kind": j.kind, "url": j.url, "title": j.title, "label": j.label,
                                "dest": j.dest, "path": j.path, "state": st, "progress": j.progress,
                                "n": j.n_entries, "duration": j.duration, "opts": opts, "thumb": tfile})
                data["jobs"][k] = arr
            CFG_DIR.mkdir(parents=True, exist_ok=True)
            tmp = HIST_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, HIST_FILE)
            if THUMB_DIR.exists():
                for f in THUMB_DIR.iterdir():
                    if f.name not in keep:
                        try:
                            f.unlink()
                        except Exception:
                            pass
        except Exception:
            pass

    def load_history(self):
        if self._history_loaded:
            return
        try:
            data = json.loads(HIST_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        finally:
            self._history_loaded = True
        for i, p in enumerate(PLATFORMS):
            k = p["key"]
            txt = (data.get("drafts") or {}).get(k, "")
            entries = ((data.get("jobs") or {}).get(k) or [])[-MAX_HIST:]
            if not txt and not entries:
                continue
            pg = self.page(i)
            if txt:
                pg.url.blockSignals(True)
                pg.url.setText(txt)
                pg.url.blockSignals(False)
                pg.url.btn.setVisible(True)
            for e in entries:
                try:
                    self._restore_job(pg, e)
                except Exception:
                    continue
            pg.update_empty()

    def _restore_job(self, pg, e):
        opts = dict(e.get("opts") or {})
        if opts.get("trim"):
            opts["trim"] = tuple(opts["trim"])
        thumb = None
        if e.get("thumb"):
            pm = QPixmap(str(THUMB_DIR / e["thumb"]))
            thumb = pm if not pm.isNull() else None
        job = Job(pg.plat["key"], e["kind"], e["url"], e.get("title", ""), e.get("label", ""),
                  e.get("dest") or self.dest.text(), opts, thumb, e.get("n", 1), e.get("duration"))
        job.batch = False
        st = e.get("state", "interrupted")
        job.state, job.path = st, e.get("path")
        job.progress = float(e.get("progress") or 0.0)
        if st == "done":
            job.progress = 100.0
            if job.path and not os.path.exists(job.path):
                job.missing, job.detail = True, "Archivo no encontrado"
            else:
                job.detail = "Completado"
        elif st == "error":
            job.detail = "Con error · clic derecho → Reintentar"
        elif st == "cancelled":
            job.detail = "Cancelado"
        else:
            job.state, job.detail = "interrupted", "Interrumpida · clic derecho → Reintentar"
        self.jobs[job.id] = job
        item = QListWidgetItem()
        item.setData(Qt.UserRole, job.id)
        item.setSizeHint(QSize(0, 72))
        pg.list.addItem(item)
        job.item = item

    def start_job(self, job):
        with job.lock:
            job.gen += 1
            gen = job.gen
        self.pool_dl.start(DownloadRunnable(job, dict(self.cfg), gen, self.start_job))

    def eventFilter(self, obj, ev):
        # sin recuadros de ayuda al pasar el ratón (decisión de diseño)
        if ev.type() == QEvent.ToolTip:
            return True
        # un clic fuera de un campo de texto le quita el foco (deja de estar «en verde»)
        if ev.type() == QEvent.MouseButtonPress:
            try:
                fw = QApplication.focusWidget()
                if isinstance(fw, QLineEdit):
                    w = QApplication.widgetAt(ev.globalPosition().toPoint())
                    if w is None or (w is not fw and not fw.isAncestorOf(w)):
                        fw.clearFocus()
                self.deselect_outside(ev)
            except Exception:
                pass
        return False

    def deselect_outside(self, ev):
        """Un clic fuera de la lista quita la selección, salvo al cambiar de sección (se conserva)."""
        pg = self.stack.currentWidget()
        if not isinstance(pg, PlatformPage) or QApplication.activePopupWidget() or QApplication.activeModalWidget():
            return
        if ev.button() != Qt.LeftButton or not pg.list.selectedItems():
            return
        pos = ev.globalPosition().toPoint()
        w = self.childAt(self.mapFromGlobal(pos))
        if w is None or pg.keeps_selection(w):
            return
        if w is self.b_set or (w is self.nav.viewport() and self.nav.itemAt(w.mapFromGlobal(pos)) is not None):
            return
        pg.clear_selection()

    def bring_to_front(self):
        st = Qt.WindowMaximized if self.isMaximized() else Qt.WindowNoState
        self.setWindowState(st | Qt.WindowActive)
        self.show()
        self.raise_()
        self.activateWindow()
        try:
            import ctypes
            ctypes.windll.user32.SetForegroundWindow(int(self.winId()))
        except Exception:
            pass
        if not self.isActiveWindow():
            QApplication.alert(self, 0)

    def on_second_instance(self):
        srv = self._server
        quit_now = False
        while srv.hasPendingConnections():
            c = srv.nextPendingConnection()
            c.waitForReadyRead(300)
            data = bytes(c.readAll())
            if b"salir" in data:
                quit_now = True
                self._quit_sock = c  # se cierra solo al terminar el proceso
            else:
                c.disconnectFromServer()
        if quit_now:
            self.quit_now()
        else:
            self.bring_to_front()

    def quit_now(self):
        """Cierre pedido por instalar.bat: sin preguntar; lo que esté en curso queda «Interrumpida»."""
        self._force_quit = True
        for j in self.jobs.values():
            if j.state not in FINISHED:
                j.interrupted = True
                j.cancel.set()
                j.pause_req = False
        self.pool_dl.waitForDone(6000)
        self.save_history_now()
        remove_tree(str(TMP_ROOT), tries=2)
        set_awake(False)
        QApplication.quit()

    def tick(self):
        sig = tuple((j.id, j.state, j.missing) for j in self.jobs.values())
        if sig != self._sig:
            self._sig = sig
            self.schedule_save()
        cur = self.stack.currentWidget()
        if isinstance(cur, PlatformPage):
            cur.list.viewport().update()
            cur.update_toolbar()
        busy = any(j.state in ("queued", "running") for j in self.jobs.values())
        if busy != self._awake:
            self._awake = busy
            set_awake(busy)
        batch = [j for j in self.jobs.values() if j.batch]
        if not batch:
            if self.gbar.value():
                self.reset_batch()
            return
        done = sum(1 for j in batch if j.state in FINISHED)
        total = sum(100.0 if j.state in FINISHED else j.progress for j in batch) / len(batch)
        self.gbar.setValue(int(total * 10))
        if done < len(batch):
            self.glabel.setText(f"{done} de {len(batch)} completadas · {int(total)} %")
        elif not self.batch_done:
            self.batch_done = True
            ok = sum(1 for j in batch if j.state == "done")
            self.gbar.setValue(1000)
            self.glabel.setText(f"{ok} de {len(batch)} descargadas correctamente")
            if ok and self.cfg.get("sound", True):
                self.play_bell()
            self.reset_timer.start()

    def reset_batch(self):
        for j in self.jobs.values():
            j.batch = False
        self.gbar.setValue(0)
        self.glabel.setText("Sin descargas activas")

    def play_bell(self):
        try:
            if not self.bell.exists():
                make_bell(self.bell)
            import winsound
            winsound.PlaySound(str(self.bell), winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception:
            QApplication.beep()

    def closeEvent(self, e):
        if self._force_quit:
            e.accept()
            return
        active = [j for j in self.jobs.values() if j.state not in FINISHED]
        if active:
            r = QMessageBox.question(self, APP_NAME,
                                     "Hay descargas en curso. ¿Salir y cancelarlas? Quedarán como «Interrumpida» para reintentarlas.",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                e.ignore()
                return
            for j in active:
                j.interrupted = True
                j.cancel.set()
                j.pause_req = False
            self.pool_dl.waitForDone(5000)
        self.save_history_now()
        remove_tree(str(TMP_ROOT), tries=2)
        set_awake(False)
        e.accept()


# ───────────────────────────── acceso directo y arranque ─────────────────────────────

def cli_salir():
    """instalar.bat: pide a la app abierta que se cierre bien y espera a que termine."""
    app = QCoreApplication(sys.argv)  # noqa: F841
    sock = QLocalSocket()
    sock.connectToServer(SINGLE_NAME)
    if not sock.waitForConnected(800):
        return 0
    sock.write(b"salir")
    sock.flush()
    sock.waitForBytesWritten(2000)
    sock.waitForDisconnected(15000)
    return 0


def main():
    args = sys.argv[1:]
    if "--salir" in args:
        sys.exit(cli_salir())
    if "--comprobar-ffmpeg" in args or "--comprobar-deno" in args:
        name = "ffmpeg" if "--comprobar-ffmpeg" in args else "deno"
        p = find_tool(name)
        print(p or f"{name} no encontrado")
        sys.exit(0 if p else 1)
    if "--crear-icono" in args:
        app = QApplication(sys.argv)  # noqa: F841
        ico = ensure_icon()
        print(ico or "")
        sys.exit(0 if ico else 1)

    mark("Python y Qt cargados")
    install_error_log()
    migrate_old_data()
    setup_tool_paths()
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass
    app = QApplication(sys.argv)
    # Instancia única: si ya hay una abierta, se le pide que se muestre y esta se cierra
    try:
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(-1)
    except Exception:
        pass
    sock = QLocalSocket()
    sock.connectToServer(SINGLE_NAME)
    if sock.waitForConnected(400):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(1000)
        sock.disconnectFromServer()
        return
    server = QLocalServer()
    QLocalServer.removeServer(SINGLE_NAME)
    server.listen(SINGLE_NAME)
    shutil.rmtree(TMP_ROOT, ignore_errors=True)  # restos de sesiones anteriores (solo la primera instancia)
    app.setStyle("Fusion")
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    win = MainWindow()
    mark("ventana creada")
    win._server = server
    server.newConnection.connect(win.on_second_instance)
    win.show()
    QTimer.singleShot(0, win.after_show)
    if server.hasPendingConnections():
        win.on_second_instance()
    code = app.exec()
    set_awake(False)
    sys.exit(code)


if __name__ == "__main__":
    main()
