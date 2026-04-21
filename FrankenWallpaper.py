import ctypes
import os
import time
import winreg
import tkinter as tk
from tkinter import filedialog, ttk
from PIL import Image, ImageTk

# =========================
# CONFIG
# =========================

LEFT_RES_FALLBACK  = (3440, 1440)   # used only if monitor detection fails
RIGHT_RES_FALLBACK = (1920, 1080)

PREVIEW_MAX_W = 700
PREVIEW_MAX_H = 430
PREVIEW_BORDER = 5          # px — outer border around each preview pane

SCALE_MODES = ["Fill", "Fit", "Stretch", "Tile", "Center"]

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "generated_wallpapers")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# =========================
# APP STATE
# =========================

left_image_path  = None
right_image_path = None

# =========================
# MONITOR DETECTION
# =========================

def get_monitors():
    """
    Returns a list of monitor rects (left, top, right, bottom) sorted
    left-to-right by their x position using the Windows API.
    """
    monitors = []

    class RECT(ctypes.Structure):
        _fields_ = [
            ('left',   ctypes.c_long),
            ('top',    ctypes.c_long),
            ('right',  ctypes.c_long),
            ('bottom', ctypes.c_long),
        ]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [
            ('cbSize',    ctypes.c_ulong),
            ('rcMonitor', RECT),
            ('rcWork',    RECT),
            ('dwFlags',   ctypes.c_ulong),
        ]

    MONITORENUMPROC = ctypes.WINFUNCTYPE(
        ctypes.c_bool,
        ctypes.c_ulong, ctypes.c_ulong,
        ctypes.POINTER(RECT),
        ctypes.c_long,
    )

    def _callback(hMonitor, hdcMonitor, lprcMonitor, dwData):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        ctypes.windll.user32.GetMonitorInfoW(hMonitor, ctypes.byref(info))
        monitors.append((
            info.rcMonitor.left,
            info.rcMonitor.top,
            info.rcMonitor.right,
            info.rcMonitor.bottom,
        ))
        return True

    ctypes.windll.user32.EnumDisplayMonitors(
        None, None, MONITORENUMPROC(_callback), 0
    )
    monitors.sort(key=lambda m: m[0])
    return monitors


# Detect at startup so the preview can use the real monitor aspect ratios
_startup_monitors = get_monitors()
if len(_startup_monitors) >= 2:
    LEFT_MONITOR_RES  = (
        _startup_monitors[0][2] - _startup_monitors[0][0],
        _startup_monitors[0][3] - _startup_monitors[0][1],
    )
    RIGHT_MONITOR_RES = (
        _startup_monitors[1][2] - _startup_monitors[1][0],
        _startup_monitors[1][3] - _startup_monitors[1][1],
    )
else:
    LEFT_MONITOR_RES  = LEFT_RES_FALLBACK
    RIGHT_MONITOR_RES = RIGHT_RES_FALLBACK


def _preview_size(mon_w, mon_h):
    """Fit monitor rect inside PREVIEW_MAX_W × PREVIEW_MAX_H, keep aspect ratio."""
    scale = min(PREVIEW_MAX_W / mon_w, PREVIEW_MAX_H / mon_h)
    return max(1, int(mon_w * scale)), max(1, int(mon_h * scale))

LEFT_PREVIEW_W,  LEFT_PREVIEW_H  = _preview_size(*LEFT_MONITOR_RES)
RIGHT_PREVIEW_W, RIGHT_PREVIEW_H = _preview_size(*RIGHT_MONITOR_RES)


# =========================
# SCALING
# =========================

def apply_scale_mode(img: Image.Image, target_w: int, target_h: int, mode: str) -> Image.Image:
    """
    Return a new PIL Image of exactly (target_w × target_h) with the
    chosen scaling mode applied.

    Fill    – zoom to cover, crop centre excess          (like CSS cover)
    Fit     – zoom to fit inside, letterbox/pillarbox    (like CSS contain)
    Stretch – ignore aspect ratio, stretch to exact size
    Tile    – repeat image to fill
    Center  – no scaling, centred; crop if too big, pad if too small
    """
    src_w, src_h = img.size

    if mode == "Stretch":
        return img.resize((target_w, target_h), Image.Resampling.LANCZOS)

    elif mode == "Fill":
        src_ratio    = src_w / src_h
        target_ratio = target_w / target_h
        if src_ratio > target_ratio:          # image is wider → fit height
            new_h = target_h
            new_w = int(new_h * src_ratio)
        else:                                  # image is taller → fit width
            new_w = target_w
            new_h = int(new_w / src_ratio)
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        x = (new_w - target_w) // 2
        y = (new_h - target_h) // 2
        return img.crop((x, y, x + target_w, y + target_h))

    elif mode == "Fit":
        src_ratio    = src_w / src_h
        target_ratio = target_w / target_h
        if src_ratio > target_ratio:          # image is wider → fit width
            new_w = target_w
            new_h = int(new_w / src_ratio)
        else:                                  # image is taller → fit height
            new_h = target_h
            new_w = int(new_h * src_ratio)
        result = Image.new("RGB", (target_w, target_h), (0, 0, 0))
        img    = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        result.paste(img, ((target_w - new_w) // 2, (target_h - new_h) // 2))
        return result

    elif mode == "Tile":
        result = Image.new("RGB", (target_w, target_h), (0, 0, 0))
        for ty in range(0, target_h, src_h):
            for tx in range(0, target_w, src_w):
                result.paste(img, (tx, ty))
        return result

    elif mode == "Center":
        # No scaling – crop centre if too big, pad with black if too small
        result     = Image.new("RGB", (target_w, target_h), (0, 0, 0))
        crop_x     = max(0, (src_w - target_w) // 2)
        crop_y     = max(0, (src_h - target_h) // 2)
        crop_w     = min(src_w, target_w)
        crop_h     = min(src_h, target_h)
        src_region = img.crop((crop_x, crop_y, crop_x + crop_w, crop_y + crop_h))
        result.paste(src_region, ((target_w - crop_w) // 2, (target_h - crop_h) // 2))
        return result

    # Fallback
    return img.resize((target_w, target_h), Image.Resampling.LANCZOS)


# =========================
# WALLPAPER
# =========================

def get_virtual_desktop_info():
    """
    Returns (current_index_1based, total_count) by reading the registry, or
    (None, None) if the information is unavailable.
    """
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\VirtualDesktops",
            0, winreg.KEY_READ,
        )
        current_raw = winreg.QueryValueEx(key, "CurrentVirtualDesktop")[0]  # 16-byte GUID
        all_ids     = winreg.QueryValueEx(key, "VirtualDesktopIDs")[0]      # 16*n bytes
        winreg.CloseKey(key)
        total = len(all_ids) // 16
        for i in range(total):
            if all_ids[i * 16 : (i + 1) * 16] == current_raw:
                return i + 1, total
        return None, total
    except Exception:
        return None, None


def set_wallpaper_span(path):
    """Write 'Span' style to the registry then apply the wallpaper."""
    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Control Panel\Desktop",
        0, winreg.KEY_SET_VALUE,
    )
    winreg.SetValueEx(key, "WallpaperStyle", 0, winreg.REG_SZ, "22")   # Span
    winreg.SetValueEx(key, "TileWallpaper",  0, winreg.REG_SZ, "0")
    winreg.CloseKey(key)
    ctypes.windll.user32.SystemParametersInfoW(20, 0, path, 3)


def create_wallpaper(left_path, right_path, left_mode, right_mode):
    monitors = get_monitors()

    if len(monitors) >= 2:
        m0, m1 = monitors[0], monitors[1]
        min_x = min(m[0] for m in monitors)
        min_y = min(m[1] for m in monitors)

        left_w,  left_h  = m0[2] - m0[0], m0[3] - m0[1]
        right_w, right_h = m1[2] - m1[0], m1[3] - m1[1]

        left_x_pos  = m0[0] - min_x
        left_y_pos  = m0[1] - min_y
        right_x_pos = m1[0] - min_x
        right_y_pos = m1[1] - min_y

        canvas_width  = max(m[2] for m in monitors) - min_x
        canvas_height = max(m[3] for m in monitors) - min_y

        offset_info = (
            f"Detected: {left_w}×{left_h} @ ({left_x_pos},{left_y_pos})  |  "
            f"{right_w}×{right_h} @ ({right_x_pos},{right_y_pos})"
        )
    else:
        left_w,  left_h  = LEFT_RES_FALLBACK
        right_w, right_h = RIGHT_RES_FALLBACK
        left_x_pos,  left_y_pos  = 0, 0
        right_x_pos = LEFT_RES_FALLBACK[0]
        right_y_pos = (max(LEFT_RES_FALLBACK[1], RIGHT_RES_FALLBACK[1]) - RIGHT_RES_FALLBACK[1]) // 2
        canvas_width  = LEFT_RES_FALLBACK[0] + RIGHT_RES_FALLBACK[0]
        canvas_height = max(LEFT_RES_FALLBACK[1], RIGHT_RES_FALLBACK[1])
        offset_info   = "Monitor detection failed — using config fallback"

    print(offset_info)

    canvas = Image.new("RGB", (canvas_width, canvas_height), (0, 0, 0))

    left_img  = apply_scale_mode(Image.open(left_path),  left_w,  left_h,  left_mode)
    right_img = apply_scale_mode(Image.open(right_path), right_w, right_h, right_mode)

    canvas.paste(left_img,  (left_x_pos,  left_y_pos))
    canvas.paste(right_img, (right_x_pos, right_y_pos))

    left_stem  = os.path.splitext(os.path.basename(left_path))[0]
    right_stem = os.path.splitext(os.path.basename(right_path))[0]
    filename   = f"{left_stem}+{right_stem}_{int(time.time())}.jpg"
    output_path = os.path.join(OUTPUT_DIR, filename)
    canvas.save(output_path, "JPEG", quality=95)

    return output_path, offset_info


# =========================
# PREVIEW
# =========================

def load_preview(path, label, monitor_res, mode):
    """
    Show how the image will look on its monitor with the chosen scale mode,
    downscaled to fit the preview pane.
    """
    img = Image.open(path)
    mon_w, mon_h = monitor_res

    # Shrink the virtual monitor rect to fit inside the preview pane
    scale  = min(PREVIEW_MAX_W / mon_w, PREVIEW_MAX_H / mon_h)
    prev_w = max(1, int(mon_w * scale))
    prev_h = max(1, int(mon_h * scale))

    # Tile and Center use the image at its natural pixel size relative to the
    # canvas, so we must pre-scale the source image by the same monitor→preview
    # ratio — otherwise a 1920×1080 image tiled into a 700×293 preview canvas
    # would just show one clipped copy instead of the repeating pattern.
    if mode in ("Tile", "Center"):
        src_w, src_h = img.size
        img = img.resize(
            (max(1, int(src_w * scale)), max(1, int(src_h * scale))),
            Image.Resampling.LANCZOS,
        )

    preview = apply_scale_mode(img, prev_w, prev_h, mode)

    tk_img = ImageTk.PhotoImage(preview)
    label.config(image=tk_img)
    label.image = tk_img   # keep a reference – GC would drop it otherwise


def select_left():
    global left_image_path
    path = filedialog.askopenfilename(
        filetypes=[("Images", "*.jpg *.png *.jpeg *.bmp")]
    )
    if path:
        left_image_path = path
        load_preview(path, left_label, LEFT_MONITOR_RES, left_mode_var.get())


def select_right():
    global right_image_path
    path = filedialog.askopenfilename(
        filetypes=[("Images", "*.jpg *.png *.jpeg *.bmp")]
    )
    if path:
        right_image_path = path
        load_preview(path, right_label, RIGHT_MONITOR_RES, right_mode_var.get())


def on_mode_change(side, _event=None):
    if side == "left" and left_image_path:
        load_preview(left_image_path, left_label, LEFT_MONITOR_RES, left_mode_var.get())
    elif side == "right" and right_image_path:
        load_preview(right_image_path, right_label, RIGHT_MONITOR_RES, right_mode_var.get())


def combine_and_set():
    if not left_image_path or not right_image_path:
        status_label.config(text="Select both images first 😄")
        return

    status_label.config(text="Combining…")
    root.update()

    output_path, offset_info = create_wallpaper(
        left_image_path, right_image_path,
        left_mode_var.get(), right_mode_var.get(),
    )
    set_wallpaper_span(os.path.abspath(output_path))

    status_label.config(
        text=f"Done ✔  {os.path.basename(output_path)}\n{offset_info}"
    )


# =========================
# GUI
# =========================

root = tk.Tk()
root.title("FrankenWallpaper 🧠")
root.resizable(False, False)

frame = tk.Frame(root)
frame.pack(padx=10, pady=10)

# ── Left monitor preview ──────────────────────────────────────────────────────
left_outer = tk.Frame(frame, bg="black",
                      width=LEFT_PREVIEW_W   + 2 * PREVIEW_BORDER,
                      height=LEFT_PREVIEW_H  + 2 * PREVIEW_BORDER)
left_outer.grid(row=0, column=0, padx=5)
left_outer.pack_propagate(False)

left_frame = tk.Frame(left_outer, width=LEFT_PREVIEW_W, height=LEFT_PREVIEW_H)
left_frame.place(x=PREVIEW_BORDER, y=PREVIEW_BORDER)
left_frame.pack_propagate(False)

left_label = tk.Label(left_frame,
                      text=f"Left Monitor\n{LEFT_MONITOR_RES[0]}×{LEFT_MONITOR_RES[1]}\n(click to select)",
                      cursor="hand2", bd=0, anchor="center")
left_label.place(x=0, y=0, relwidth=1.0, relheight=1.0)
left_outer.bind("<Button-1>", lambda e: select_left())
left_frame.bind("<Button-1>", lambda e: select_left())
left_label.bind("<Button-1>", lambda e: select_left())

# Scale-mode dropdown — left
left_mode_var   = tk.StringVar(value="Fill")
left_mode_combo = ttk.Combobox(frame, textvariable=left_mode_var,
                               values=SCALE_MODES, state="readonly")
left_mode_combo.grid(row=1, column=0, pady=(4, 0), sticky="ew", padx=5)
left_mode_combo.bind("<<ComboboxSelected>>", lambda e: on_mode_change("left"))

# ── Right monitor preview ─────────────────────────────────────────────────────
right_outer = tk.Frame(frame, bg="black",
                       width=RIGHT_PREVIEW_W  + 2 * PREVIEW_BORDER,
                       height=RIGHT_PREVIEW_H + 2 * PREVIEW_BORDER)
right_outer.grid(row=0, column=1, padx=5)
right_outer.pack_propagate(False)

right_frame = tk.Frame(right_outer, width=RIGHT_PREVIEW_W, height=RIGHT_PREVIEW_H)
right_frame.place(x=PREVIEW_BORDER, y=PREVIEW_BORDER)
right_frame.pack_propagate(False)

right_label = tk.Label(right_frame,
                       text=f"Right Monitor\n{RIGHT_MONITOR_RES[0]}×{RIGHT_MONITOR_RES[1]}\n(click to select)",
                       cursor="hand2", bd=0, anchor="center")
right_label.place(x=0, y=0, relwidth=1.0, relheight=1.0)
right_outer.bind("<Button-1>", lambda e: select_right())
right_frame.bind("<Button-1>", lambda e: select_right())
right_label.bind("<Button-1>", lambda e: select_right())

# Scale-mode dropdown — right
right_mode_var   = tk.StringVar(value="Fill")
right_mode_combo = ttk.Combobox(frame, textvariable=right_mode_var,
                                values=SCALE_MODES, state="readonly")
right_mode_combo.grid(row=1, column=1, pady=(4, 0), sticky="ew", padx=5)
right_mode_combo.bind("<<ComboboxSelected>>", lambda e: on_mode_change("right"))

# ── Controls ──────────────────────────────────────────────────────────────────
desktop_label = tk.Label(root, text="", fg="gray", justify="center")
desktop_label.pack(pady=(6, 2))

def _refresh_desktop_label():
    vd_curr, vd_total = get_virtual_desktop_info()
    if vd_curr and vd_total:
        text = f"🖥  Virtual Desktop {vd_curr} of {vd_total}  —  wallpaper will be set here"
    elif vd_total:
        text = f"🖥  {vd_total} virtual desktop(s) active  (current index unknown)"
    else:
        text = "🖥  Virtual desktop info unavailable"
    desktop_label.config(text=text)
    root.after(1000, _refresh_desktop_label)   # re-schedule every second

_refresh_desktop_label()   # first call — kicks off the polling loop

combine_button = tk.Button(root, text="Combine & Set Wallpaper",
                           command=combine_and_set)
combine_button.pack(pady=(2, 10), fill="x", padx=10, ipady=6)

status_label = tk.Label(root, text="Select images to begin", justify="center")
status_label.pack(pady=(0, 8))

root.mainloop()
