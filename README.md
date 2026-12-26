# Arch desktop for the Anbernic RG DS (Plus)

Boots the DS straight into an Arch Linux desktop (IceWM) on its two screens, with the DS menu **not** running in the
background (it wastes RAM). Top screen = the desktop, bottom screen = trackpad + touch keyboard.
**Quit** (bottom screen), the **power button** or *Menu → Power → Back to DS menu* closes it and the normal DS menu starts.

Made and tested on the RG DS Plus (stock Buildroot Linux 6.1 aarch64, Weston, 1 GB RAM).

## What is in here

| Folder | Goes to | What |
|---|---|---|
| `card/` | the `arch` partition of the SD card (`/tmp/card`) | `desk.py` desktop (screens, trackpad, keyboard), `ds.py` shared code, `yt.py` YouTube, `term.py` terminal, `run.sh` launcher, setup scripts |
| `chroot/` | inside the Arch folder | IceWM menu and theme, Wi-Fi / power helpers, NetSurf set to DuckDuckGo |
| `store/` | inside Arch (`dsapps`) | **App Store** and its `catalog.json` |
| `apps/` | `/mnt/sdcard/Roms/APPS` | the buttons in the DS menu's Apps list |
| `system/` | `/mnt/mod/ctrl`, `/etc/init.d` | the boot hook and early start |

## Install

1. Make a Linux partition labelled `arch` on the SD card with an Arch Linux ARM root in `arch/` (see `card/arch.sh` for how it is entered).
   Never touch the DS's own system partitions (`/dev/mmcblk1`).
2. Copy this folder to the DS, then on the DS:
   ```sh
   sh card/setup.sh        # desktop + bundled apps (pacman), 1 GB swap file
   sh card/yt-setup.sh     # YouTube (mpv, yt-dlp)
   sh install.sh           # copy everything into place
   sh install.sh boot      # optional: start the desktop at power-on
   sh install.sh noboot    # undo the boot hook
   ```
   The boot hook adds one line to `/mnt/mod/ctrl/autostart` (the DS runs it before its menu) and a new file `/etc/init.d/S55arch`
   that starts the desktop a few seconds earlier, as soon as the screen and sound are up. The original is saved
   as `autostart.orig`. If the desktop fails or you create a file called `NO_DESK` on the SD card, the DS menu starts as normal.
   Timings of each boot step are in `desk.log` on the card (lines ending in `up=<seconds>`).

## Controls

- DS buttons on the desktop: left stick = mouse (push harder to go faster), A = Enter, B = Esc, X = Backspace, Y = Tab,
  L1 / R1 = left / right click (hold to drag), L2 / R2 = scroll up / down, Start = start menu, D-pad = arrow keys.
  Select + Start (or the power button) closes the desktop and goes back to the DS menu.

- Bottom screen: drag in the top box = mouse, tap = click, two fingers = scroll. Keys under it: Click, Right, Menu (start menu), A-/A+ (zoom), Vol-/Vol+, Bri-/Bri+, Quit.
- Hardware volume buttons change the DS volume; a bar shows on both screens.
- *Menu → Wi-Fi* connects to a network. *Menu → Power* goes back to the DS menu, restarts or shuts down.

## App Store and GitHub

`dsapps` (taskbar / Menu → App Store) installs apps from `store/catalog.json`. The catalog is read from this GitHub repo, so
adding an app = adding a line there:

```json
{"id": "geany", "name": "Code editor", "cat": "Develop", "desc": "Small editor.", "pkgs": ["geany"], "launch": "geany"}
```
- `pkgs`: Arch packages installed with pacman. `launch`: command for the *Open* button.
- `script`: a shell script in this repo (for example `store/scripts/ytdlp-update.sh`) that runs inside Arch after the packages. `check`: command that succeeds when it is installed. `remove`: command for the *Remove* button.

*Update DS software* downloads this repo and replaces the scripts on the card (the old ones are saved in `backup/`).
The repo it uses is set at the top of `store/dsapps.py` (`REPO`) or in `/root/.config/dsapps.json` inside Arch.

## Notes

- Crash logs: `/tmp/card/logs/crash.log` and `*.prev.log` on the card.
- The desktop is an X server (Xvfb) whose picture is shown by `desk.py`, so apps run in software: light apps are fine, browsers are slow. NetSurf (no JavaScript) is the fast browser.
