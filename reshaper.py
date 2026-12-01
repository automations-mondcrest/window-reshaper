"""Window Reshaper: pick any open window, set custom size, position and portrait/landscape shape."""
import ctypes
import ctypes.wintypes as wt
import json
import math
import os
import tkinter as tk
import sys
from ctypes import Structure, byref, c_int, c_long, c_void_p, sizeof, windll

try:
    windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

u32, g32, sh, dwm = windll.user32, windll.gdi32, windll.shell32, windll.dwmapi
H = c_void_p
u32.GetWindowThreadProcessId.argtypes = [H, ctypes.POINTER(wt.DWORD)]
for fn in ("IsWindowVisible", "IsWindow", "IsIconic", "IsZoomed", "GetWindowTextLengthW"):
    getattr(u32, fn).argtypes = [H]
u32.GetWindowTextW.argtypes = [H, wt.LPWSTR, c_int]
u32.GetWindowLongW.argtypes = [H, c_int]
u32.SetWindowLongW.argtypes = [H, c_int, c_long]
u32.SetLayeredWindowAttributes.argtypes = [H, wt.DWORD, ctypes.c_ubyte, wt.DWORD]
u32.GetWindow.argtypes = [H, wt.UINT]
u32.GetWindow.restype = H
u32.GetWindowRect.argtypes = [H, ctypes.POINTER(wt.RECT)]
u32.SetWindowPos.argtypes = [H, H, c_int, c_int, c_int, c_int, wt.UINT]
u32.ShowWindow.argtypes = [H, c_int]
u32.MonitorFromWindow.argtypes = [H, wt.DWORD]
u32.MonitorFromWindow.restype = H
u32.GetMonitorInfoW.argtypes = [H, c_void_p]
u32.GetIconInfo.argtypes = [H, c_void_p]
u32.DestroyIcon.argtypes = [H]
u32.SetForegroundWindow.argtypes = [H]
u32.GetForegroundWindow.restype = H
u32.GetParent.argtypes = [H]
u32.GetParent.restype = H
g32.GetObjectW.argtypes = [H, c_int, c_void_p]
g32.GetDIBits.argtypes = [H, H, wt.UINT, wt.UINT, c_void_p, c_void_p, wt.UINT]
g32.CreateCompatibleDC.argtypes = [H]
g32.CreateCompatibleDC.restype = H
g32.DeleteDC.argtypes = [H]
g32.DeleteObject.argtypes = [H]
dwm.DwmGetWindowAttribute.argtypes = [H, wt.DWORD, c_void_p, wt.DWORD]
sh.ExtractIconExW.argtypes = [wt.LPCWSTR, c_int, ctypes.POINTER(H), ctypes.POINTER(H), wt.UINT]
windll.kernel32.OpenProcess.restype = H
windll.kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
windll.kernel32.CloseHandle.argtypes = [H]
windll.kernel32.QueryFullProcessImageNameW.argtypes = [H, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]

u32.GetDC.argtypes = [H]
u32.GetDC.restype = H
u32.ReleaseDC.argtypes = [H, H]
u32.PrintWindow.argtypes = [H, H, wt.UINT]
u32.ScreenToClient.argtypes = [H, ctypes.POINTER(wt.POINT)]
u32.ClientToScreen.argtypes = [H, ctypes.POINTER(wt.POINT)]
u32.ChildWindowFromPointEx.argtypes = [H, wt.POINT, wt.UINT]
u32.ChildWindowFromPointEx.restype = H
u32.PostMessageW.argtypes = [H, wt.UINT, c_void_p, c_void_p]
g32.CreateCompatibleBitmap.argtypes = [H, c_int, c_int]
g32.CreateCompatibleBitmap.restype = H
g32.SelectObject.argtypes = [H, H]
g32.SelectObject.restype = H

ENUM = ctypes.WINFUNCTYPE(wt.BOOL, H, wt.LPARAM)
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x1, 0x2, 0x4, 0x10
ICON_PX = 28


class ICONINFO(Structure):
    _fields_ = [("fIcon", wt.BOOL), ("xH", wt.DWORD), ("yH", wt.DWORD), ("hbmMask", H), ("hbmColor", H)]


class BITMAP(Structure):
    _fields_ = [("t", c_long), ("w", c_long), ("h", c_long), ("wb", c_long), ("pl", wt.WORD), ("bpp", wt.WORD), ("bits", H)]


class BMIH(Structure):
    _fields_ = [("sz", wt.DWORD), ("w", c_long), ("h", c_long), ("pl", wt.WORD), ("bpp", wt.WORD), ("comp", wt.DWORD),
                ("simg", wt.DWORD), ("xp", c_long), ("yp", c_long), ("cu", wt.DWORD), ("ci", wt.DWORD)]


class MONITORINFO(Structure):
    _fields_ = [("cb", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("flags", wt.DWORD)]


def _bits(hdc, hbm, w, h):
    bmi = BMIH(sizeof(BMIH), w, -h, 1, 32, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    g32.GetDIBits(hdc, hbm, 0, h, buf, byref(bmi), 0)
    return buf.raw


def hicon_to_image(hicon):
    ii = ICONINFO()
    if not u32.GetIconInfo(hicon, byref(ii)):
        return None
    try:
        if not ii.hbmColor:
            return None
        bm = BITMAP()
        g32.GetObjectW(ii.hbmColor, sizeof(BITMAP), byref(bm))
        w, h = bm.w, bm.h
        if w <= 0 or h <= 0:
            return None
        hdc = g32.CreateCompatibleDC(None)
        try:
            color = _bits(hdc, ii.hbmColor, w, h)
            img = Image.frombytes("RGBA", (w, h), color, "raw", "BGRA")
            if not any(color[3::4]):  # no alpha channel: use the AND mask
                mask = _bits(hdc, ii.hbmMask, w, h)
                img.putalpha(Image.frombytes("L", (w, h), bytes(0 if mask[i] else 255 for i in range(0, len(mask), 4))))
            return img
        finally:
            g32.DeleteDC(hdc)
    finally:
        if ii.hbmMask:
            g32.DeleteObject(ii.hbmMask)
        if ii.hbmColor:
            g32.DeleteObject(ii.hbmColor)


def exe_icon(path):
    large, small = H(), H()
    try:
        n = sh.ExtractIconExW(path, 0, byref(large), byref(small), 1)
    except Exception:
        return None
    img = hicon_to_image(large) if n and large.value else None
    for hi in (large, small):
        if hi.value:
            u32.DestroyIcon(hi)
    return img


def window_icon(h):
    r = c_void_p()
    windll.user32.SendMessageTimeoutW.argtypes = [H, wt.UINT, c_void_p, c_void_p, wt.UINT, wt.UINT, ctypes.POINTER(c_void_p)]
    for wp in (1, 2):  # ICON_BIG, ICON_SMALL
        if u32.SendMessageTimeoutW(h, 0x7F, wp, 0, 2, 100, byref(r)) and r.value:
            img = hicon_to_image(r.value)
            if img:
                return img
    return None


def proc_path(pid):
    hp = windll.kernel32.OpenProcess(0x1000, False, pid)
    if not hp:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wt.DWORD(1024)
        return buf.value if windll.kernel32.QueryFullProcessImageNameW(hp, 0, buf, byref(n)) else ""
    finally:
        windll.kernel32.CloseHandle(hp)


def list_windows():
    out, me = [], os.getpid()

    def cb(h, _):
        if not u32.IsWindowVisible(h) or u32.GetWindow(h, 4):
            return True
        cloaked = c_int(0)
        dwm.DwmGetWindowAttribute(h, 14, byref(cloaked), 4)
        ex = u32.GetWindowLongW(h, -20)
        if cloaked.value or (ex & 0x80 and not ex & 0x40000):
            return True
        n = u32.GetWindowTextLengthW(h)
        if not n:
            return True
        b = ctypes.create_unicode_buffer(n + 1)
        u32.GetWindowTextW(h, b, n + 1)
        if b.value == "Program Manager":
            return True
        pid = wt.DWORD()
        u32.GetWindowThreadProcessId(h, byref(pid))
        if pid.value == me:
            return True
        path = proc_path(pid.value)
        out.append({"hwnd": h, "title": b.value, "path": path, "exe": os.path.basename(path) or "?"})
        return True

    u32.EnumWindows(ENUM(cb), 0)
    return out


def get_rect(h):
    r = wt.RECT()
    u32.GetWindowRect(h, byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def work_area(h):
    mi = MONITORINFO(sizeof(MONITORINFO))
    u32.GetMonitorInfoW(u32.MonitorFromWindow(h, 2), byref(mi))
    r = mi.rcWork
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def capture(h):
    """Grab the window's pixels (works even when covered). Returns PIL RGB image or None."""
    _, _, w, hh = get_rect(h)
    if w <= 0 or hh <= 0 or u32.IsIconic(h):
        return None
    sdc = u32.GetDC(None)
    mdc = g32.CreateCompatibleDC(sdc)
    bmp = g32.CreateCompatibleBitmap(sdc, w, hh)
    old = g32.SelectObject(mdc, bmp)
    try:
        u32.PrintWindow(h, mdc, 2)  # PW_RENDERFULLCONTENT
        g32.SelectObject(mdc, old)
        raw = _bits(sdc, bmp, w, hh)
        return Image.frombytes("RGB", (w, hh), raw, "raw", "BGRX")
    finally:
        g32.DeleteObject(bmp)
        g32.DeleteDC(mdc)
        u32.ReleaseDC(None, sdc)


def deep_child(h, sx, sy):
    """Deepest child window under screen point; returns (hwnd, client_x, client_y)."""
    while True:
        pt = wt.POINT(sx, sy)
        u32.ScreenToClient(h, byref(pt))
        c = u32.ChildWindowFromPointEx(h, pt, 0x5)
        if not c or c == h:
            return h, pt.x, pt.y
        h = c


def _lp(x, y):
    return ((y & 0xFFFF) << 16) | (x & 0xFFFF)


class Viewer(tk.Toplevel):
    """Live view of another window, rotated by any angle, with mouse/keyboard forwarded back."""

    def __init__(self, app, hwnd, title, deg):
        super().__init__(app)
        self.app, self.hwnd, self.deg = app, hwnd, deg
        self.title(f"{title[:60]} (rotated)")
        self.configure(bg="#111111")
        self.geometry("720x720")
        self.canvas = tk.Canvas(self, bg="#111111", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.geo = None
        self.photo = None
        self.last_hash = None
        self.buttons = 0
        self.protocol("WM_DELETE_WINDOW", app.stop_view)
        c = self.canvas
        c.bind("<Motion>", lambda e: self._mouse(e, 0x200))
        c.bind("<B1-Motion>", lambda e: self._mouse(e, 0x200))
        for n, (dn, up, dbl, flag) in {1: (0x201, 0x202, 0x203, 1), 2: (0x207, 0x208, 0x209, 0x10), 3: (0x204, 0x205, 0x206, 2)}.items():
            c.bind(f"<ButtonPress-{n}>", lambda e, dn=dn, f=flag: self._press(e, dn, f))
            c.bind(f"<ButtonRelease-{n}>", lambda e, up=up, f=flag: self._release(e, up, f))
            c.bind(f"<Double-Button-{n}>", lambda e, d=dbl, f=flag: self._press(e, d, f))
        c.bind("<MouseWheel>", self._wheel)
        self.bind("<FocusIn>", lambda e: self.after(20, self._focus_source))
        self.after(10, self.loop)

    def set_deg(self, deg):
        self.deg = deg
        self.last_hash = None

    # --- drawing ---
    def loop(self):
        if not u32.IsWindow(self.hwnd):
            return self.app.stop_view()
        img = capture(self.hwnd)
        if img is not None:
            hsh = hash(img.tobytes()[::97]), self.deg, self.canvas.winfo_width(), self.canvas.winfo_height()
            if hsh != self.last_hash:
                self.last_hash = hsh
                self._draw(img)
        self.after(25, self.loop)

    def _draw(self, img):
        d = self.deg % 360
        if d == 0:
            rot = img
        elif d in (90, 180, 270):
            rot = img.transpose({90: Image.ROTATE_270, 180: Image.ROTATE_180, 270: Image.ROTATE_90}[d])
        else:
            rot = img.rotate(-d, expand=True, resample=Image.BILINEAR, fillcolor=(17, 17, 17))
        cw, ch = max(self.canvas.winfo_width(), 1), max(self.canvas.winfo_height(), 1)
        sc = min(cw / rot.width, ch / rot.height)
        view = rot.resize((max(1, int(rot.width * sc)), max(1, int(rot.height * sc))), Image.BILINEAR if sc < 1 else Image.NEAREST)
        self.photo = ImageTk.PhotoImage(view)
        ox, oy = (cw - view.width) / 2, (ch - view.height) / 2
        self.canvas.delete("all")
        self.canvas.create_image(ox, oy, image=self.photo, anchor="nw")
        self.geo = (ox, oy, sc, rot.width, rot.height, img.width, img.height)

    # --- input mapping ---
    def _to_src(self, e):
        if not self.geo:
            return None
        ox, oy, sc, rw, rh, W, H_ = self.geo
        dxr, dyr = (e.x - ox) / sc - rw / 2, (e.y - oy) / sc - rh / 2
        th = math.radians(-(self.deg % 360))  # PIL rotate angle is CCW
        dx = dxr * math.cos(th) - dyr * math.sin(th)
        dy = dxr * math.sin(th) + dyr * math.cos(th)
        sx, sy = dx + W / 2, dy + H_ / 2
        if not (0 <= sx < W and 0 <= sy < H_):
            return None
        wx, wy, _, _ = get_rect(self.hwnd)
        return int(wx + sx), int(wy + sy)

    def _send(self, e, msg, wparam):
        p = self._to_src(e)
        if not p or not u32.IsWindow(self.hwnd):
            return None
        t, cx, cy = deep_child(self.hwnd, *p)
        org = wt.POINT(0, 0)
        u32.ClientToScreen(self.hwnd, byref(org))
        if t == self.hwnd and (p[0] < org.x or p[1] < org.y):
            return None  # title bar / borders: not forwarded
        u32.PostMessageW(t, msg, wparam, _lp(cx, cy))
        return t

    def _mouse(self, e, msg):
        self._send(e, msg, self.buttons)

    def _press(self, e, msg, flag):
        self.buttons |= flag
        self._send(e, msg, self.buttons)
        self._focus_source()

    def _focus_source(self):
        """Real keyboard focus goes to the original app; the viewer is re-raised without stealing it."""
        if not u32.IsWindow(self.hwnd) or u32.GetForegroundWindow() == self.hwnd:
            return
        fg = u32.GetForegroundWindow()
        t_fg = u32.GetWindowThreadProcessId(fg, None) if fg else 0
        t_me = windll.kernel32.GetCurrentThreadId()
        if t_fg and t_fg != t_me:  # lets SetForegroundWindow succeed even when we are not foreground
            u32.AttachThreadInput(t_me, t_fg, True)
        u32.SetForegroundWindow(self.hwnd)
        if t_fg and t_fg != t_me:
            u32.AttachThreadInput(t_me, t_fg, False)
        me = u32.GetParent(self.winfo_id()) or self.winfo_id()
        u32.SetWindowPos(me, 0, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    def _release(self, e, msg, flag):
        self._send(e, msg, self.buttons)
        self.buttons &= ~flag

    def _wheel(self, e):
        p = self._to_src(e)
        if p and u32.IsWindow(self.hwnd):
            t, _, _ = deep_child(self.hwnd, *p)
            u32.PostMessageW(t, 0x20A, (e.delta & 0xFFFF) << 16, _lp(*p))


def asset(name):
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), name)


def make_default_icon():
    img = Image.new("RGBA", (ICON_PX, ICON_PX), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((3, 3, ICON_PX - 4, ICON_PX - 4), 6, fill=(110, 118, 135, 255))
    return img


BUILTIN = [("1080p", 1920, 1080), ("720p", 1280, 720), ("Vertical 9:16", 1080, 1920), ("Portrait 4:5", 1080, 1350),
           ("Square", 1080, 1080), ("4:3", 1024, 768), ("Phone", 390, 844), ("Tablet", 820, 1180)]
PRESET_FILE = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "WindowReshaper", "presets.json")
ACCENT = "#3b82f6"


def load_presets():
    try:
        with open(PRESET_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_presets(p):
    os.makedirs(os.path.dirname(PRESET_FILE), exist_ok=True)
    with open(PRESET_FILE, "w", encoding="utf-8") as f:
        json.dump(p, f)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.title("Window Reshaper")
        self.geometry("1060x780")
        self.minsize(1000, 740)
        self.after(250, self._set_icon)
        self.icons, self.rows, self.sig = {}, {}, None
        self.default_img = ctk.CTkImage(make_default_icon(), size=(ICON_PX, ICON_PX))
        self.hwnd = None
        self.viewer = None
        self.deg = 0
        self.ratio = None
        self._busy = False
        self._live_job = None
        self.presets = load_presets()
        self.v = {k: ctk.StringVar() for k in ("w", "h", "x", "y")}
        self.search = ctk.StringVar()
        self.search.trace_add("write", lambda *_: self.refresh(force=True))
        self.lock = ctk.BooleanVar(value=False)
        self.live = ctk.BooleanVar(value=False)
        self.top = ctk.BooleanVar(value=False)
        self._build()
        for k in ("w", "h"):
            self.v[k].trace_add("write", lambda *_, k=k: self._on_dim(k))
        self.refresh(force=True)
        self.protocol("WM_DELETE_WINDOW", self._quit)
        self._tick()

    def _quit(self):
        self.stop_view()
        self.destroy()

    def _set_icon(self):
        try:
            self.iconbitmap(asset("app.ico"))
        except Exception:
            pass

    # ---------- layout ----------
    def _build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        left = ctk.CTkFrame(self, width=360, corner_radius=0)
        left.grid(row=0, column=0, sticky="nsew")
        left.grid_propagate(False)
        left.grid_rowconfigure(2, weight=1)
        left.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(left, text="Open windows", font=ctk.CTkFont(size=18, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=16, pady=(16, 6))
        ctk.CTkEntry(left, textvariable=self.search, placeholder_text="Search windows...", height=34).grid(
            row=1, column=0, sticky="ew", padx=16, pady=(0, 8))
        self.listf = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.listf.grid(row=2, column=0, sticky="nsew", padx=6)
        self.count = ctk.CTkLabel(left, text="", text_color="gray60", font=ctk.CTkFont(size=11))
        self.count.grid(row=3, column=0, sticky="w", padx=16, pady=(4, 10))

        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=20, pady=16)
        right.grid_columnconfigure(0, weight=1)
        hdr = ctk.CTkFrame(right, corner_radius=12)
        hdr.grid(row=0, column=0, sticky="ew")
        self.h_icon = ctk.CTkLabel(hdr, text="", image=self.default_img, width=40)
        self.h_icon.grid(row=0, column=0, rowspan=2, padx=14, pady=12)
        self.h_title = ctk.CTkLabel(hdr, text="No window selected", anchor="w", font=ctk.CTkFont(size=16, weight="bold"))
        self.h_title.grid(row=0, column=1, sticky="w", pady=(12, 0))
        self.h_sub = ctk.CTkLabel(hdr, text="Pick one from the list on the left", anchor="w", text_color="gray60")
        self.h_sub.grid(row=1, column=1, sticky="w", pady=(0, 12))

        card = ctk.CTkFrame(right, corner_radius=12)
        card.grid(row=1, column=0, sticky="ew", pady=12)
        for c in (1, 3):
            card.grid_columnconfigure(c, weight=1)
        for i, (k, lab) in enumerate((("w", "Width"), ("h", "Height"), ("x", "X"), ("y", "Y"))):
            r, c = divmod(i, 2)
            ctk.CTkLabel(card, text=lab + " (px)").grid(row=r, column=c * 2, padx=(16, 6), pady=10, sticky="e")
            ctk.CTkEntry(card, textvariable=self.v[k], width=110, height=34,
                         placeholder_text="keep" if k in "xy" else "").grid(row=r, column=c * 2 + 1, padx=(0, 16), sticky="w")
        self.orient = ctk.CTkSegmentedButton(card, values=["Landscape", "Portrait"], command=self._on_orient)
        self.orient.grid(row=2, column=0, columnspan=2, padx=16, pady=(4, 14), sticky="w")
        ctk.CTkButton(card, text="Swap W/H", width=90, fg_color="gray30", hover_color="gray40",
                      command=self.swap).grid(row=2, column=2, padx=6, pady=(4, 14), sticky="w")
        ctk.CTkButton(card, text="Read current", width=100, fg_color="gray30", hover_color="gray40",
                      command=self.read_current).grid(row=2, column=3, padx=6, pady=(4, 14), sticky="w")

        rot = ctk.CTkFrame(right, corner_radius=12)
        rot.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        rot.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(rot, text="Rotate app", font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, padx=16, pady=(10, 0), sticky="w")
        self.deg_lbl = ctk.CTkLabel(rot, text="0 deg", width=60)
        self.deg_lbl.grid(row=0, column=2, padx=16, pady=(10, 0), sticky="e")
        self.deg_slider = ctk.CTkSlider(rot, from_=0, to=359, number_of_steps=359, command=self._on_deg)
        self.deg_slider.set(0)
        self.deg_slider.grid(row=1, column=0, columnspan=3, padx=16, pady=6, sticky="ew")
        rb = ctk.CTkFrame(rot, fg_color="transparent")
        rb.grid(row=2, column=0, columnspan=3, sticky="w", padx=12, pady=(0, 12))
        for i, (t, f) in enumerate((("Left 90", lambda: self._step(-90)), ("Right 90", lambda: self._step(90)),
                                    ("180", lambda: self._step(180)), ("Reset", lambda: self._set_deg(0)))):
            ctk.CTkButton(rb, text=t, width=80, fg_color="gray30", hover_color="gray40", command=f).grid(row=0, column=i, padx=4)
        self.view_btn = ctk.CTkButton(rb, text="Start rotated view", width=150, command=self.toggle_view)
        self.view_btn.grid(row=0, column=4, padx=(14, 4))
        ctk.CTkLabel(right, text="Presets", font=ctk.CTkFont(weight="bold")).grid(row=3, column=0, sticky="w")
        chips = ctk.CTkFrame(right, fg_color="transparent")
        chips.grid(row=4, column=0, sticky="ew", pady=(6, 6))
        for i, (n, w, h) in enumerate(BUILTIN):
            ctk.CTkButton(chips, text=f"{n}  {w}x{h}", height=28, fg_color="gray25", hover_color="gray35",
                          font=ctk.CTkFont(size=12), command=lambda w=w, h=h: self.set_dims(w, h)).grid(
                row=i // 3, column=i % 3, padx=3, pady=3, sticky="ew")
        for c in range(3):
            chips.grid_columnconfigure(c, weight=1)
        mine = ctk.CTkFrame(right, fg_color="transparent")
        mine.grid(row=5, column=0, sticky="w", pady=(2, 8))
        self.mine_menu = ctk.CTkOptionMenu(mine, values=["(none saved)"], width=200, command=self._load_mine)
        self.mine_menu.grid(row=0, column=0, padx=(0, 6))
        ctk.CTkButton(mine, text="Save current", width=100, command=self.save_mine).grid(row=0, column=1, padx=3)
        ctk.CTkButton(mine, text="Delete", width=70, fg_color="gray30", hover_color="#b91c1c",
                      command=self.del_mine).grid(row=0, column=2, padx=3)
        self._refresh_mine()

        opts = ctk.CTkFrame(right, fg_color="transparent")
        opts.grid(row=6, column=0, sticky="w", pady=4)
        ctk.CTkSwitch(opts, text="Lock aspect ratio", variable=self.lock, command=self._on_lock).grid(row=0, column=0, padx=(0, 18))
        ctk.CTkSwitch(opts, text="Live apply", variable=self.live).grid(row=0, column=1, padx=(0, 18))
        ctk.CTkSwitch(opts, text="Always on top", variable=self.top, command=self.toggle_top).grid(row=0, column=2)

        acts = ctk.CTkFrame(right, fg_color="transparent")
        acts.grid(row=7, column=0, sticky="ew", pady=(14, 6))
        ctk.CTkButton(acts, text="Apply", height=40, width=140, font=ctk.CTkFont(size=14, weight="bold"),
                      command=self.apply).grid(row=0, column=0, padx=(0, 8))
        for i, (t, f) in enumerate((("Center", self.center), ("Max / Restore", self.maximize), ("To front", self.front))):
            ctk.CTkButton(acts, text=t, height=40, fg_color="gray30", hover_color="gray40", command=f).grid(
                row=0, column=i + 1, padx=4)
        self.status = ctk.CTkLabel(right, text="", anchor="w", text_color="gray60")
        self.status.grid(row=8, column=0, sticky="w", pady=(8, 0))

    # ---------- window list ----------
    def icon_for(self, path, hwnd=None):
        key = (path, hwnd) if hwnd and path.lower().endswith("applicationframehost.exe") else path
        if key not in self.icons:
            img = (window_icon(hwnd) if key != path else None) or (exe_icon(path) if path else None)
            self.icons[key] = ctk.CTkImage(img.resize((ICON_PX, ICON_PX), Image.LANCZOS), size=(ICON_PX, ICON_PX)) if img else self.default_img
        return self.icons[key]

    def _tick(self):
        self.refresh()
        self.after(1500, self._tick)

    def refresh(self, force=False):
        q = self.search.get().lower().strip()
        wins = [w for w in list_windows() if q in w["title"].lower() or q in w["exe"].lower()]
        wins.sort(key=lambda w: (w["exe"].lower(), w["title"].lower()))
        sig = tuple((int(w["hwnd"]), w["title"]) for w in wins)
        if self.hwnd and not u32.IsWindow(self.hwnd):
            self.hwnd = None
            self._show_selected()
        if force or sig != self.sig:
            self.sig = sig
            for r in self.rows.values():
                r["frame"].destroy()
            self.rows = {}
            for w in wins:
                self._make_row(w)
        for w in wins:
            r = self.rows.get(w["hwnd"])
            if r:
                if u32.IsIconic(w["hwnd"]):
                    r["sub"].configure(text=f"{w['exe']}  -  minimized")
                else:
                    _, _, ww, hh = get_rect(w["hwnd"])
                    r["sub"].configure(text=f"{w['exe']}  -  {ww} x {hh}")
        self.count.configure(text=f"{len(wins)} windows")
        self._hilite()

    def _make_row(self, w):
        hw = w["hwnd"]
        f = ctk.CTkFrame(self.listf, fg_color="transparent", corner_radius=8)
        f.pack(fill="x", pady=2, padx=4)
        f.grid_columnconfigure(1, weight=1)
        ic = ctk.CTkLabel(f, text="", image=self.icon_for(w["path"], hw), width=36)
        ic.grid(row=0, column=0, rowspan=2, padx=(8, 6), pady=7)
        t = w["title"] if len(w["title"]) < 34 else w["title"][:33] + "..."
        tl = ctk.CTkLabel(f, text=t, anchor="w", font=ctk.CTkFont(size=13, weight="bold"))
        tl.grid(row=0, column=1, sticky="ew", pady=(6, 0))
        sl = ctk.CTkLabel(f, text="", anchor="w", text_color="gray60", font=ctk.CTkFont(size=11))
        sl.grid(row=1, column=1, sticky="ew", pady=(0, 6))
        for wd in (f, ic, tl, sl):
            wd.bind("<Button-1>", lambda e, w=w: self.select(w))
        self.rows[hw] = {"frame": f, "sub": sl, "w": w}

    def _hilite(self):
        for hw, r in self.rows.items():
            r["frame"].configure(fg_color="#1e3a5f" if hw == self.hwnd else "transparent")

    def select(self, w):
        self.hwnd, self.sel = w["hwnd"], w
        self._hilite()
        self._show_selected()
        self.read_current()
        self.top.set(bool(u32.GetWindowLongW(self.hwnd, -20) & 0x8))

    def _show_selected(self):
        if self.hwnd:
            w = self.sel
            self.h_icon.configure(image=self.icon_for(w["path"], self.hwnd))
            self.h_title.configure(text=w["title"] if len(w["title"]) < 50 else w["title"][:49] + "...")
            self.h_sub.configure(text=w["exe"])
        else:
            self.h_icon.configure(image=self.default_img)
            self.h_title.configure(text="No window selected")
            self.h_sub.configure(text="Pick one from the list on the left")

    # ---------- fields ----------
    def set_dims(self, w, h, x=None, y=None):
        self._busy = True
        self.v["w"].set(w)
        self.v["h"].set(h)
        if x is not None:
            self.v["x"].set(x)
            self.v["y"].set(y)
        self._busy = False
        self._sync_orient()
        if self.lock.get():
            self.ratio = w / h if h else None
        self._live()

    def read_current(self):
        if self.hwnd and u32.IsWindow(self.hwnd):
            x, y, w, h = get_rect(self.hwnd)
            self.set_dims(w, h, x, y)

    def _ints(self, keys):
        try:
            return [int(self.v[k].get()) for k in keys]
        except ValueError:
            return None

    def _on_dim(self, k):
        if self._busy:
            return
        if self.lock.get() and self.ratio:
            try:
                val = int(self.v[k].get())
            except ValueError:
                return
            self._busy = True
            if k == "w":
                self.v["h"].set(max(1, round(val / self.ratio)))
            else:
                self.v["w"].set(max(1, round(val * self.ratio)))
            self._busy = False
        self._sync_orient()
        self._live()

    def _on_lock(self):
        d = self._ints("wh")
        self.ratio = d[0] / d[1] if self.lock.get() and d and d[1] else None

    def _sync_orient(self):
        d = self._ints("wh")
        if d and d[0] != d[1]:
            self.orient.set("Portrait" if d[1] > d[0] else "Landscape")

    def _on_orient(self, val):
        d = self._ints("wh")
        if d and (d[1] > d[0]) != (val == "Portrait"):
            self.swap()

    def swap(self):
        d = self._ints("wh")
        if d:
            self.set_dims(d[1], d[0])
            if self.lock.get() and d[0]:
                self.ratio = d[1] / d[0]

    def _live(self):
        if self.live.get() and self.hwnd:
            if self._live_job:
                self.after_cancel(self._live_job)
            self._live_job = self.after(350, lambda: self.apply(quiet=True))

    # ---------- presets ----------
    def _refresh_mine(self):
        names = sorted(self.presets) or ["(none saved)"]
        self.mine_menu.configure(values=names)
        self.mine_menu.set(names[0] if self.presets else "(none saved)")

    def _load_mine(self, name):
        if name in self.presets:
            self.set_dims(*self.presets[name])

    def save_mine(self):
        d = self._ints("wh")
        if not d or min(d) < 1:
            return self._say("Enter width and height first.")
        name = ctk.CTkInputDialog(text="Preset name:", title="Save preset").get_input()
        if name and name.strip():
            self.presets[name.strip()] = d
            save_presets(self.presets)
            self._refresh_mine()
            self.mine_menu.set(name.strip())
            self._say(f"Saved preset '{name.strip()}'.")

    def del_mine(self):
        n = self.mine_menu.get()
        if n in self.presets:
            del self.presets[n]
            save_presets(self.presets)
            self._refresh_mine()
            self._say(f"Deleted '{n}'.")

    # ---------- actions ----------
    def _say(self, t):
        self.status.configure(text=t)

    def _need(self):
        if self.hwnd and u32.IsWindow(self.hwnd):
            return True
        self._say("Select a window first.")
        return False

    def apply(self, quiet=False):
        if not self._need():
            return
        d = self._ints("wh")
        if not d or min(d) < 100:
            return self._say("Width and height must be numbers, 100 or more.")
        cx, cy, _, _ = get_rect(self.hwnd)
        xy = self._ints("xy")
        x, y = xy if xy else (cx, cy)
        if u32.IsZoomed(self.hwnd) or u32.IsIconic(self.hwnd):
            u32.ShowWindow(self.hwnd, 9)
        ok = u32.SetWindowPos(self.hwnd, None, x, y, d[0], d[1], SWP_NOZORDER | SWP_NOACTIVATE)
        if not ok:
            return self._say("Failed. App may be running as admin: run Reshaper as admin too.")
        _, _, aw, ah = get_rect(self.hwnd)
        self._say(f"Applied {aw} x {ah}." if (aw, ah) == tuple(d) else
                  f"Applied, but the app limited it to {aw} x {ah}.")

    def center(self):
        if not self._need():
            return
        if u32.IsZoomed(self.hwnd):
            u32.ShowWindow(self.hwnd, 9)
        x, y, w, h = get_rect(self.hwnd)
        ax, ay, aw, ah = work_area(self.hwnd)
        nx, ny = ax + (aw - w) // 2, ay + (ah - h) // 2
        u32.SetWindowPos(self.hwnd, None, nx, ny, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
        self.set_dims(w, h, nx, ny)
        self._say("Centered.")

    def maximize(self):
        if self._need():
            u32.ShowWindow(self.hwnd, 9 if u32.IsZoomed(self.hwnd) else 3)

    def front(self):
        if self._need():
            if u32.IsIconic(self.hwnd):
                u32.ShowWindow(self.hwnd, 9)
            u32.SetForegroundWindow(self.hwnd)

    # ---------- rotate ----------
    def _set_deg(self, d):
        self.deg = d % 360
        self.deg_slider.set(self.deg)
        self.deg_lbl.configure(text=f"{self.deg} deg")
        if self.viewer:
            self.viewer.set_deg(self.deg)

    def _on_deg(self, v):
        self._set_deg(int(round(v)))

    def _step(self, d):
        self._set_deg(self.deg + d)

    def toggle_view(self):
        if self.viewer:
            return self.stop_view()
        if not self._need():
            return
        if u32.IsIconic(self.hwnd):
            u32.ShowWindow(self.hwnd, 9)
        self.viewer = Viewer(self, self.hwnd, self.sel["title"], self.deg)
        self.view_btn.configure(text="Stop rotated view", fg_color="#b91c1c", hover_color="#991b1b")
        self._say("Rotated view open. The original window stays behind it: click and type in the rotated view.")

    def stop_view(self):
        if self.viewer:
            self.viewer.destroy()
            self.viewer = None
        self.view_btn.configure(text="Start rotated view", fg_color=("#3b8ed0", "#1f6aa5"), hover_color=("#36719f", "#144870"))

    def toggle_top(self):
        if not self._need():
            self.top.set(False)
            return
        u32.SetWindowPos(self.hwnd, -1 if self.top.get() else -2, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
        self._say("Pinned on top." if self.top.get() else "Unpinned.")


if __name__ == "__main__":
    App().mainloop()
