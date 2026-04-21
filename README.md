# FrankenWallpaper 🧠

> **⚠️ Vibe-coded for $5.**
> This was thrown together in one session with an AI assistant. The code is not pretty, there are no tests, and nobody reviewed it. It works though, and that's literally all I needed. Manage your expectations accordingly.

---

## What is it?

FrankenWallpaper is a small Windows desktop tool that stitches two images together into a single wallpaper spanning multiple monitors.

It detects your monitor layout automatically (positions, resolutions, and vertical offsets) via the Windows API, composites the two images onto a virtual-desktop-sized canvas, and sets the result as a **Span** wallpaper — no more manually editing images in Photoshop just because your second monitor sits 180 px lower than the first.

---

## Features

- 🖥️ **Auto-detects monitor layout** — reads real pixel positions from Windows, so off-centre or vertically offset secondary monitors are handled correctly
- 🖼️ **5 scaling modes per monitor** — Fill, Fit, Stretch, Tile, Center
- 👁️ **Live preview** — each preview pane shows the correct monitor aspect ratio and updates instantly when you change the scaling mode
- 🗂️ **History** — every generated wallpaper is saved to `generated_wallpapers/` named `<left>+<right>_<timestamp>.jpg`
- 🪟 **Virtual desktop indicator** — shows which Windows virtual desktop you're on (polls live every second)
- 🚀 **Silent launcher** — `launch.vbs` starts the app with no console window

---

## Requirements

- Windows 10 / 11
- Python 3.8 or newer — [https://www.python.org/](https://www.python.org/) *(tick "Add Python to PATH" during install)*
- [Pillow](https://python-pillow.org/) — installed automatically by `launch.vbs` if missing

---

## How to run

Double-click **`launch.vbs`**.

That's it. It silently checks for Python and Pillow, installs Pillow if needed, then opens the app. If something is missing it shows a dialog explaining what to do.

To run manually:

```text
python FrankenWallpaper.py
```

---

## How the UI works

![FrankenWallpaper screenshot](images/screenshot.jpg)

```text
┌─────────────────────────────┐  ┌──────────────────────────┐
│                             │  │                          │
│      Left Monitor           │  │     Right Monitor        │
│      3440×1440              │  │     1920×1080            │
│   (click to select)         │  │  (click to select)       │
│                             │  │                          │
└─────────────────────────────┘  └──────────────────────────┘
        [ Fill ▾ ]                       [ Fill ▾ ]

      🖥  Virtual Desktop 1 of 2 — wallpaper will be set here

              [ Combine & Set Wallpaper ]

         Done ✔  forest+city_1745271515.jpg
```

| Element | What it does |
| --- | --- |
| **Preview pane** | Click anywhere on it to open a file picker. The preview updates to show how the image will look on that monitor with the chosen scaling mode. |
| **Scaling dropdown** | Choose how the image is placed on its monitor (see below). Updates the preview live. |
| **Virtual desktop indicator** | Shows which Windows virtual desktop is currently active. Refreshes every second. The wallpaper will be set on whichever desktop is shown here. |
| **Combine & Set Wallpaper** | Composites both images, saves the result to `generated_wallpapers/`, and sets it as your wallpaper in Span mode. |

### Scaling modes

| Mode | Behaviour |
| --- | --- |
| **Fill** | Scales the image to cover the full monitor area, cropping the centre excess. Best for most wallpapers. *(like CSS `background-size: cover`)* |
| **Fit** | Scales the image to fit entirely within the monitor, adding black bars where needed. *(like CSS `background-size: contain`)* |
| **Stretch** | Ignores aspect ratio and stretches the image to the exact monitor resolution. |
| **Tile** | Repeats the image at its original size to fill the monitor. |
| **Center** | Places the image at its original size, centred, with black padding if too small or centre-cropped if too large. |

---

## Output

Generated wallpapers are saved to:

```text
FrankenWallpaper/
└── generated_wallpapers/
    └── <left_image>+<right_image>_<unix_timestamp>.jpg
```

Old wallpapers are never deleted, giving you a full history to roll back to.

---

## License

This project is released under **[The Unlicense](UNLICENSE)** — public domain, no conditions, no attribution required.

Do whatever you want with it. Use it, copy it, modify it, sell it, give it away, run it on a toaster.

---

*Built with Python, Tkinter, and Pillow. Stitched together with vibes and $5.*
