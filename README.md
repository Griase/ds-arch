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

## Game mode and streaming

- **Select** switches between Desktop mode and Game mode (a message shows on both screens). In Game mode the buttons send the keys of a game
  profile, held for as long as the button is held. The built-in profile is for Path of Exile: A/B/Y/X = Q/W/R/E, L1 = left click, R1 = right click,
  L2 = Shift, R2 = T, stick press = 5, D-pad = flasks 1-4, Start = Esc; the stick still moves the mouse.
  To change it, copy `pad.example.json` to `pad.json` on the card (next to `desk.py`) and edit the keys (xdotool key names, `mouse1/2/3`).
- **Moonlight** (taskbar / Menu / App Store) streams games from Sunshine on a PC. The DS has no hardware video decoder; the CPU decodes
  1280x720 at 60 fps with room to spare. Pair once: open Moonlight, add the PC, type the PIN it shows into Sunshine's web page (https://PC:47990).

## License

MIT, see `LICENSE`. Not affiliated with Anbernic. Use at your own risk: this replaces what runs at boot on the DS (the original files are backed up first).

## Wallpapers

Menu > Wallpaper opens a picker with six flat wallpapers. To add your own, put png or jpg pictures (800x600 fits best) in the `Wallpapers` folder on the SD card, which you can open on a PC. `tools/make_wallpapers.py` draws the built-in ones.

## Send files (no FTP program needed)

Menu > Send files shows a web address and a 4-digit PIN. Open the address in any browser on the same Wi-Fi (PC, Mac, phone), type the PIN and drop your files on the page. Pictures go to the wallpaper folder, anything else to `Received`. The wallpaper picker has a "Send from PC" button that does the same. Sharing only runs while that window is open; wrong PINs lock it for a minute. Files are read at `/root/Wallpapers` and `/root/Received` inside the Arch system. To copy files *off* the DS, `scp` over SSH still works.

## DS Chess

Menu > Chess (or the store: Games > DS Chess). Play the bot at seven levels (Beginner to Maximum; the bot is GNU Chess, the three weakest levels also make deliberate mistakes so beginners can win), or play a friend:

- **Host a game**: the window shows an address and a 4-digit PIN. A friend on a phone or PC opens the address in a browser and types the PIN. Nothing to install on their side.
- **Join a game**: another DS lists games it finds on the Wi-Fi by itself, or you type the address. Same PIN.
- Controls: tap the screen, or D-pad + A (Enter) to pick and drop a piece, B (Esc) to cancel.
- `dschess --serve --level 4 --play w --pin 1234` hosts a bot game with no window; `dschess --bench` times the bot at each level.

The page is plain HTTP, so only use it on a Wi-Fi you trust. The PIN keeps others on the network out; five wrong tries lock it for a minute.

