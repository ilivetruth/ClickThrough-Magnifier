# ClickThrough Magnifier (CTM)

A resizable, movable screen magnifier overlay for applications with small or
non-scalable UI elements (e.g., animation toolbars). Unlike most magnifier
tools, CTM properly accounts for system DPI scaling so the magnified region
stays aligned even at screen edges. Click-through mode allows mouse input to
pass through the window to the underlying screen.

## Dependencies
* AutoHotkey v2 (https://www.autohotkey.com/v2/)
* Python Libraries: mss, Pillow, PyQt5, keyboard

---

## Download / Installation

### Windows (Prebuilt Executable)
Download the prebuilt executable from the releases page:

https://github.com/ilivetruth/ClickThrough-Magnifier/releases/tag/master

Steps:
1. Download CTM.exe
2. Install AutoHotkey v2 from https://www.autohotkey.com/v2/
3. Run CTM.exe

*No Python installation required for this method.*

---

## Running from Source

### 1. Get the Code

Option 1 — Clone the repository:

    git clone https://github.com/ilivetruth/ClickThrough-Magnifier.git
    cd ClickThrough-Magnifier

Option 2 — Download ZIP:

1. Download and unzip ClickThrough-Magnifier-master.zip.
2. Open your terminal in that folder: 

    cd ClickThrough-Magnifier-master

### 2. Run the Application

Using uv (Recommended)

If you use the uv package manager, you can run the app with all dependencies in one command:

    uv run --with mss --with Pillow --with PyQt5 --with keyboard magnify.py

Using Standard Python

First, install the required dependencies:

    pip install mss Pillow PyQt5 keyboard

Then, run the script:

    python magnify.py

---

## Credits
Created by Earl B Website: https://ilivetruth.com

![](https://ilivetruth.com/content/images/size/w600/2026/03/VirtualMagnifyingGlass-1.png)

(LEFT) Virtual Magnifying Glass (RIGHT) ClickThrough Magnifier

I made this tool because I was extremely frustrated with Moho for not allowing me to increase the size of their drawing toolbar.

---

## Features

### Adjustable Magnification

- Resize and position the magnifier anywhere on screen
- Adjustable zoom level

### DPI Offset Correction

Most magnifiers fail when used near screen edges on high-DPI displays.

Screen Magnifier allows manual adjustment of:

- **Offset X**
- **Offset Y**

This ensures the magnified content aligns correctly even with unusual DPI configurations.

### Click-Through Mode

Interact directly with the application behind the magnifier.

When enabled:

- Window border turns **green**
- Control buttons are hidden
- Mouse clicks pass through to the underlying application (and the magnifier window disables/enables quickly)

### Click Relay System

Clicks are forwarded using **AutoHotkey v2**, allowing seamless interaction behind the magnifier.

To ensure reliability, the app provides configurable timing controls:

- **Pre-click delay**
- **Post-click delay**
- **Hide/restore delay**

This ensures clicks register correctly even in applications with strict focus behavior or on older machines.

### Window Controls

The magnifier window includes three built-in controls:

| Button | Function |
| --- | --- |
| Bottom Right | Resize / move window |
| Top Right | Minimize |
| Bottom Left | Open settings |

Additional behaviors:

- **Double-click resize handle** to open settings
- Settings accessible via **system tray menu**

### Optional Control Hiding

The **Minimize** and **Settings** buttons can be disabled if you want a cleaner overlay.

### System Tray Integration

Runs quietly in the background with full access from the tray menu.

---

## Hotkeys

Hotkeys are fully configurable.

Default actions include:

- **Toggle Click-Through Mode (Ctrl + 1)**
- **Show / Hide Magnifier (Ctrl +2)**

Hotkeys can be changed from the **Settings** window.

---

## Visual Indicators

| State | Border Color |
| --- | --- |
| Normal Mode | Blue |
| Click- Through Mode | Green |

---

## Settings

Available configuration options:

### Magnification

- Zoom level

### Alignment

- Offset X
- Offset Y
- Click-through toggle
- Click timing adjustments

### Interface

- Enable / disable control buttons

### Hotkeys

- Toggle click-through
- Show / hide magnifier

---

## Use Cases

Screen Magnifier is especially useful when:

- UI elements are too small but must remain clickable
- Applications do not support UI scaling
- High-DPI displays cause traditional magnifiers to misalign
- Precision clicking is required while zoomed

Typical scenarios include:

- animation tools
- graphics software
- legacy applications
- development tools

---

## Requirements

- Python
- AutoHotkey v2 (for click relay)
![](https://ilivetruth.com/content/images/2026/03/menu.jpg)