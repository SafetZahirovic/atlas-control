<img src="images/splash.png" alt="Atlas Control: power, lights, buttons and downloads for the Acer Predator Atlas 8">

# Atlas Control

A [Decky Loader](https://decky.xyz) plugin for the **Acer Predator Atlas 8 (PA08-I51)**. On other devices it does nothing.

**This is a beta.** Until version 1.0, things can still change or break.

## Features

Everything is in Steam's quick access menu, in five tabs. Switch between them with LB and RB.

### Power

<img src="images/features/power.jpg" width="240" alt="Power tab with the mode slider, fans and charge limit"> <img src="images/features/custom-power.jpg" width="240" alt="Custom mode with P1, P2 and processor speed"> <img src="images/features/fans.jpg" width="240" alt="Fan choice for all modes"> <img src="images/features/screen.jpg" width="240" alt="Charge limit, VRR range and the closed Status row">

- **Power modes:** Ultra quiet 12 W, Quiet 15 W, Balanced 20 W, Performance 25 W and Turbo 30 W (40 W while charging)
- **Custom mode:** a steady limit (P1) of 8-40 W, short bursts (P2) up to 65 W, and low, balanced or high processor speed
- **Fans:** Automatic, Quiet or Balance (the fastest), used in every power mode. Or **your own curve** (experimental): choose the fan speed at four temperatures. It needs a small driver, which the plugin builds on your device. SteamOS can't do that, so drivers for some of its kernels are included (built with `steamos/build.sh`). Needs Secure Boot to be off. Works on Bazzite, not yet tried on SteamOS
- **Keep this mode:** uses the same mode again after a restart
- **Docked**, off by default: a running game takes the resolution of your TV or monitor, up to a limit you choose, and goes back in handheld. No restart needed. Also a separate power mode while docked. Works in borderless, and not in every game. Games with anti-cheat are left alone if the plugin finds it, unless you turn it on at your own risk
- **CPU boost:** on, capped at 3.1 GHz to lower heat peaks, or completely off (1.5 to 1.9 GHz)
- **Ultra quiet in the main menu**, off by default: 12 W while you are in Steam's menus, also with a game in the background. Your own mode is back as soon as you return to the game
- **Freeze the game in the main menu**, off by default: the game stands still until you return. Not for online games, as they lose the connection
- **Battery charge limit:** stops charging at 60-95 %, or no limit
- **Picture:** brightness, contrast, vibrancy and warmth for the whole screen, with presets. Costs some frame rate while it is used (about 14 % in our test). Not for HDR games, and not together with Steam's own Color Filter
- **VRR from 28 Hz** instead of 48 Hz on the built-in screen, for smoother games between 28 and 48 FPS (Bazzite only)
- **Download with screen off:** while Steam downloads, the power button turns the screen off instead of putting the Atlas to sleep. It then uses at most 8 W, turns the joystick lights off (and the back light, with custom lighting on), and sleeps when Steam is done or the battery drops below 20 %. Press the button again to see the progress, and any other button 4 times to go back to Steam
- **Wake with a Bluetooth controller**, off by default: turn on a paired controller to wake the Atlas. While this is on, Bluetooth controllers are turned off when it goes to sleep. Tried with an Xbox controller; please tell which others work. Not for controllers with a cable or a USB receiver
- **Own settings for a game:** power mode, fans, CPU boost, picture and buttons for one game. Your normal settings are back when you close it
- **VRR per screen:** turns Steam's VRR switch off on a TV or monitor without VRR, so the frame rate slider fits, and on again afterwards
- **VRR through a dock (alpha)** with HDMI, off by default and at your own risk: it changes the graphics driver while it runs, and the picture can go black. See the changelog for its limits
- **Hibernate after sleep**, off by default: after some hours asleep the Atlas saves its memory to the SSD and switches off (Bazzite only)
- **Sound after sleep:** protects the sound service while the Atlas wakes up, and corrects a clock that is wrong after waking, which made the sound crackle. **Last sleep** shows the length, the deep sleep and the battery used
- **Status:** fan speeds, CPU temperature, power use, power limits, graphics load and clock, and what holds the graphics back
- **Watts in the overlay:** CPU and GPU power in Steam's performance overlay
- **Updates** from inside the plugin with one press, or by itself if you turn that on. The old version comes back if a new one does not start
- **System check:** shows what works on your system
- **Feedback:** report a problem or share an idea from inside the plugin; it becomes an issue on GitHub

Download mode, before the screen goes dark and when you press the power button again (preview with an example game):

<img src="images/features/download-mode.png" width="480" alt="Finishing downloads before sleeping: the game, its progress, the time left and the queue">

### Lights

<img src="images/features/lights.jpg" width="240" alt="Lights tab with effect, colours and brightness">

- Effects: solid, breathing, flash, colour cycle, wave, rainbow, two colours, chase, heartbeat and fire, or all lights off. The controller plays them by itself. The logo on the back joins in where its light can, and otherwise stays steady
- Ambilight: the rings follow the screen. Each of the eight lights takes the colours of its own part of the screen, with the left half on the left ring and the right half on the right one. The plugin reads a few hundred pixels 12 times a second and stores none of them. It pauses while another program records or streams the screen
- Own colour and brightness for the joystick rings and the logo on the back
- A different colour for each ring
- Turn custom lighting off to get the original joystick lighting back

### Controls

<img src="images/features/buttons.jpg" width="240" alt="List of changed buttons"> <img src="images/features/vibration.jpg" width="240" alt="Vibration strength, softer mode and tests">

- **Turn off the built-in controller** to play with another one, for example on a TV. It comes back when the other controller disconnects, and after a restart
- **Button remapping** through InputPlumber: the face buttons, bumpers, stick presses, D-pad, back buttons (M1 and M2), View, Menu, Guide and the Predator button
- **Tap and hold:** separate actions for holding View, Menu and the Predator button
- **More actions:** a button can also open the Steam menu, quick access menu or on-screen keyboard, take a screenshot, or do nothing
- **Swap** two buttons in one step
- **Safe to try:** new buttons go back by themselves after 15 seconds unless you keep them
- **Vibration strength**, set in the controller itself, with a softer mode for when the lowest strength is still too much
- **Vibration tests** for each motor, and the way games use them

### OptiScaler

<img src="images/features/optiscaler.jpg" width="240" alt="OptiScaler added to a game"> <img src="images/features/frame-generation.jpg" width="240" alt="Frame generation settings">

- Adds [OptiScaler](https://github.com/optiscaler/OptiScaler) to single games, and removes it again
- Also for Windows games you added to Steam yourself, if Steam starts the game's own .exe file (not through Heroic, Lutris or another launcher)
- Nightly builds of OptiScaler 10 for testers, chosen per game. Off by default, as they are not finished
- Adds [OptiPatcher](https://github.com/optiscaler/OptiPatcher) to games it knows, so they offer DLSS and frame generation without pretending to have an NVIDIA GPU
- Shows which upscalers a game has, tells you when it already supports XeSS, and refuses games where it finds anti-cheat software
- **XeSS badge** on covers in the library, on a game's page and in Steam's search (also for games in the store), for games known to support XeSS, installed or not. You can turn it off
  - The [list](xess-games.json) is made once a week from [PCGamingWiki](https://www.pcgamingwiki.com), with their permission, and [our own additions](xess-games-own.json). It is not complete: no badge does not mean no XeSS
  - The plugin downloads the list from GitHub once a week while the badge or the collection is on, and sends nothing about your library
  - Installed games with XeSS files of their own get the badge too
- **XeSS collection**, off by default: a Steam collection with the XeSS games in your library, which grows with the list
  - It is saved to your Steam account, so your other computers show it too. The plugin never changes your other collections
  - Games you take out stay out. Turning it off deletes the collection, not the games. Turn it off before you uninstall the plugin if you don't want to keep it
- Is a game missing or wrong? [Suggest it](https://github.com/SafetZahirovic/atlas-control/issues/new?template=xess-game.yml)
- **Upscalers:** XeSS, FSR 4.1.2 or FSR 4.1.2 Lite (FSR in DirectX 12 games only)
- **Frame generation:** 2x, or 3x and 4x with the XeSS XMX driver
- **Image:** render resolution, sharpness and an FPS display
- **Changes while you play:** many settings apply right away. The panel says when a game needs a restart

### XeSS XMX driver

- Installs, updates and removes [xess-xmx-linux](https://github.com/HHHHanasak1/xess-xmx-linux), which lets XeSS use the XMX cores of the Intel graphics
- Shows the installed and latest version

## Systems

| | Bazzite | SteamOS | CachyOS Handheld |
|---|---|---|---|
| Tested on a real Atlas 8 | Yes (Bazzite 45) | **Not yet** | **Not yet** |
| Power, fans, charge limit, lights, vibration | Works | Expected | Expected |
| Button remapping | Works | Needs InputPlumber to handle the Atlas 8 | Needs InputPlumber to handle the Atlas 8 |
| Turn off the built-in controller | New, needs testers | Needs InputPlumber to handle the Atlas 8 | Needs InputPlumber to handle the Atlas 8 |
| Watts in the overlay | Works | Expected | Expected |
| Ultra quiet and frozen games in the main menu | New, needs testers | Not tried yet | Not tried yet |
| Docked mode | New, needs testers | Not tried yet | Not tried yet |
| VRR from 28 Hz | New, needs testers | Not available | Not available |
| Picture | New, needs testers | Not tried yet | Not tried yet |
| Wake with a Bluetooth controller | New, needs testers | Not tried yet | Not tried yet |
| Own settings for a game | New, needs testers | Not tried yet | Not tried yet |
| Hibernate after sleep | New, needs testers | Not available | Not available |
| VRR through a dock | Alpha, at your own risk, one kernel version | Not available | Not available |
| Clock after sleep | New, needs testers | Not needed without chrony | Not tried yet |
| OptiScaler | Needs a 7z program | Expected | Expected |
| XeSS XMX driver | Works | Tested by its maker on another handheld | Expected |

"Expected" means that the parts it needs should be there, not that somebody tried it. Features that can't work on your system say why.

**Please help testing:** tell what works and what doesn't with *Send feedback* at the bottom of the *System* tab.

### Something doesn't work?

1. Make it happen again, and don't restart yet.
2. Choose *Send feedback*, and answer a few questions.
3. Look through what will be sent. Everybody can read it on GitHub.
4. Choose *Send to GitHub*, and enter the code on your phone. You need a GitHub account. Without one, choose *Save as a file*.

It holds the system check, your settings, hardware details and the latest logs. User and device names, addresses and keys are taken out. The plugin sends nothing by itself, and forgets your GitHub sign-in as soon as the issue is made. That sign-in can only be used for issues in this repository.
If the plugin doesn't open, run this in a terminal and attach the file it makes:

```bash
bash -c '{ head -4 /etc/os-release; uname -r; cd ~/homebrew/logs/"Atlas Control" && { cat system-check.txt; ls -t *.log | head -4 | while read -r f; do echo "== $f"; tail -n 60 "$f"; done; }; echo "== Decky"; journalctl -u plugin_loader -b -o cat --no-pager | grep -v -e inotify -e wsrouter | tail -n 200; } 2>&1 | sed "s/$USER/USER/g" > ~/atlas-report.txt; echo "Saved: ~/atlas-report.txt"'
```

## Install

Copy the zip to the device, then:

```
sudo unzip -o atlas-control-VERSION.zip -d ~/homebrew/plugins/ && sudo systemctl restart plugin_loader
```

From 0.24.2 on, later versions can be installed in the plugin itself: *Updates* in the *System* tab. It looks for a new version on GitHub once a day.

Only use one program at a time for power limits, fans and lights. Turn those off in SimpleDeckyTDP, PowerControl, HueSync and similar plugins.

## Good to know

- The plugin runs as root, because the power limit, fans and lights need it.
- Lights and vibration strength are written to the controller's working memory only. Its stored settings are left alone.
- Changed buttons go back by themselves after 15 seconds unless you confirm them.
- OptiScaler changes game files. **Do not use it in online games with anti-cheat.**
- VRR from 28 Hz adds kernel options and only shows up on the exact panel it was tested with (BOE NS080WUM-LX1). If the screen stays black, choose the previous Bazzite entry in the boot menu, or run over SSH:

```
sudo rpm-ostree kargs --delete-if-present=rd.driver.blacklist=xe --delete-if-present=firmware_class.path=/etc/firmware --delete-if-present=drm.edid_firmware=eDP-1:edid/atlas-28hz.bin
```

## Build

`npm install && npm run build`

The helper that changes OptiScaler's settings in a running game (`py_modules/atlas-live.asi`) is built from `live/`:

```
python3 live/layout.py Config.h > live/layout.h   # Config.h from OptiScaler v0.9.5
x86_64-w64-mingw32-gcc -Os -shared -s -static-libgcc -o py_modules/atlas-live.asi live/atlas-live.c
```

It sets the same values as OptiScaler's own menu, and does nothing unless every known default value is where it should be.

The helper that tells a running game about a new resolution (`py_modules/atlas-fit.exe`) is built with `./dock/build.sh`, which needs clang and Python. It runs in the game's own Wine and does not touch the game's files or memory.

## Release

`./package.sh` makes the zip on your own computer (run `npm ci` first). Releases are made by GitHub when a version tag is pushed:

1. Raise the version: `npm version 0.18.0 --no-git-tag-version`
2. Commit and push that change
3. Tag it: `git tag v0.18.0 && git push origin v0.18.0`

The tag has to match the version, and `CHANGELOG.md` needs a section for it, or the release stops. The notes of every 0.x release say that it is a beta.

## Use of AI

This plugin was made with help from AI ([Claude](https://claude.com/claude-code)). The plugin itself contains no AI. Found something wrong? Please open an issue.

## Thanks

- [PCGamingWiki](https://www.pcgamingwiki.com) and its editors: which games support XeSS. The list in `xess-games.json` includes their data, which is available under Creative Commons Attribution Non-Commercial Share Alike, not under this project's license
- LibHandheld and WSGM by Killer Pixel Crew: device protocols (MIT, see LICENSE-LibHandheld.txt)
- [kbrgb](https://github.com/shwetankg07/kbrgb): the effect numbers of the light chip behind the logo
- [Atlas8Tweaks](https://github.com/KillerPixelCrew/Atlas8Tweaks): the tested VRR range
- OptiScaler, OptiPatcher, xess-xmx-linux and InputPlumber

This is an unofficial project, not affiliated with or endorsed by Acer. Use it at your own risk.
