# Window Reshaper

Windows tool to resize, move and visually rotate any open window.

A quality-of-life project by **[Mondcrest Automations](https://mondcrest.com)**, an AI automation agency.

- Window list with real app icons, search, live sizes
- Custom width, height, X, Y; Portrait/Landscape toggle and Swap
- Presets (1080p, 9:16, 4:5, square, phone, tablet) plus your own saved presets
- Lock aspect ratio, live apply, always on top, center, maximize, bring to front
- Rotated view: a live copy of the app at any angle (0-359), with mouse and keyboard passed back to the real app

## Limits

Windows cannot rotate another app's real window. The rotated view is a live capture shown in a second window, so:

- the original window stays open behind it
- title bar and border clicks are not forwarded
- GPU-heavy apps (games, some video) may show black
- apps running as admin need Reshaper run as admin

## Run

```
pip install -r requirements.txt
python reshaper.py
```

Build a single exe:

```
pip install pyinstaller
pyinstaller --onefile --noconsole --name WindowReshaper --icon app.ico --add-data "app.ico;." --collect-all customtkinter reshaper.py
```

MIT licence. [Mondcrest Automations](https://mondcrest.com).
