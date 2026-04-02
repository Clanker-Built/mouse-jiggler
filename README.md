# Mouse Jiggler

A lightweight GUI application for Linux that prevents screen lock and sleep by periodically moving the mouse cursor. Lives in your system tray with an animated countdown indicator.

## Features

- **Multiple movement patterns** — Circle, Zigzag, Random, Bounce
- **Invisible mode** — moves the cursor and immediately returns it, so the system registers activity without visible movement
- **Configurable interval** (1–300 seconds) and **distance** (1–200 pixels)
- **Randomize interval** — adds ±50% variance for a more natural pattern
- **System tray icon** with animated cyan countdown ring
- **Minimize to tray** — closing the window hides to tray, not quit

## Screenshot

![Mouse Jiggler](data/mouse-jiggler.svg)

## Install from PPA

```bash
sudo add-apt-repository ppa:Clanker-Built/mouse-jiggler
sudo apt update
sudo apt install mouse-jiggler
```

## Install from source

### Dependencies

```bash
sudo apt install python3 python3-gi python3-gi-cairo gir1.2-gtk-3.0 \
    gir1.2-ayatanaappindicator3-0.1 xdotool
```

### Run directly

```bash
python3 jiggler.py
```

### System-wide install

```bash
sudo make install
mouse-jiggler
```

### Uninstall

```bash
sudo make uninstall
```

## Build .deb package

```bash
sudo apt install debhelper devscripts
dpkg-buildpackage -us -uc -b
```

The `.deb` will be in the parent directory.

## License

MIT
