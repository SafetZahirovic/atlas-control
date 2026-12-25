<img src="images/splash.png" alt="Atlas Control: power, lights, buttons and downloads for the Acer Predator Atlas 8">

# Atlas Control

A [Decky Loader](https://decky.xyz) plugin for the **Acer Predator Atlas 8 (PA08-I51)** on Linux: power, fans, screen, lights, buttons, sleep and OptiScaler, all in Steam's quick access menu.

**[Download the latest version](https://github.com/SafetZahirovic/atlas-control/releases/latest)** · [Changelog](CHANGELOG.md) · [Report a problem](docs/help.md#report-a-problem)

> [!NOTE]
> **This is a beta.** Until version 1.0, things can still change or break. It is made and tested on Bazzite. SteamOS and CachyOS need testers.

## Contents

- [Install](#install)
- [First steps](#first-steps)
- [Features](#features)
  - [Power](#power)
  - [Screen](#screen)
  - [Lights](#lights)
  - [Controls](#controls)
  - [OptiScaler and XeSS](#optiscaler-and-xess)
  - [System](#system)
- [Does it work on my system?](#does-it-work-on-my-system)
- [Good to know](#good-to-know)
- [Help and feedback](#help-and-feedback)
- [Development](#development)
- [Use of AI](#use-of-ai)
- [Thanks](#thanks)

## Install

You need [Decky Loader](https://decky.xyz).

1. Download the zip from the [latest release](https://github.com/SafetZahirovic/atlas-control/releases/latest) to your Atlas.
2. Open a terminal in the folder with the zip. Run this, with the version you downloaded instead of `VERSION`:

```bash
sudo unzip -o atlas-control-VERSION.zip -d ~/homebrew/plugins/ && sudo systemctl restart plugin_loader
```

After that, the plugin can [update itself](docs/system.md#updates).

## First steps

1. Open the quick access menu, then Decky, then **Atlas Control**. Switch between the six tabs with LB and RB.
2. Turn off power limits, fans and lights in SimpleDeckyTDP, PowerControl, HueSync and similar plugins. Only one program should control them.
3. Choose a power mode, and turn on **Keep this mode**.
4. Open **System check** at the bottom of the Power tab to see what works on your system.

## Features

### Power

<img src="images/docs/power-mode.jpg" width="250" align="top" alt="Power mode, fans and CPU boost"> <img src="images/docs/fan-curve.jpg" width="250" align="top" alt="Your own fan curve"> <img src="images/docs/main-menu.jpg" width="250" align="top" alt="Ultra quiet and freeze in the main menu">

- Power modes from 12 W to 40 W, and a custom one with your own limits
- Fans: automatic, quiet, balance, or your own curve (experimental)
- CPU boost on, capped or off
- Own settings for each game
- Ultra quiet, or a frozen game, while you are in Steam's menus
- Battery charge limit, and downloads with the screen off
- Watts in Steam's performance overlay

**[Read more about Power](docs/power.md)**

### Screen

<img src="images/docs/docked-short.jpg" width="250" align="top" alt="Docked"> <img src="images/docs/picture.jpg" width="250" align="top" alt="Picture"> <img src="images/docs/refresh-rate.jpg" width="250" align="top" alt="Refresh rate and VRR">

- Games that follow the resolution of your TV or monitor, without a restart
- Another power mode while docked
- Brightness, contrast, vibrancy and warmth
- VRR from 28 Hz instead of 48 Hz on the built-in screen (Bazzite only)
- VRR through a dock (alpha, at your own risk)

**[Read more about Screen](docs/screen.md)**

### Lights

<img src="images/docs/light-effects.jpg" width="250" align="top" alt="Light effects">

- Ten effects, own colours and brightness for the joystick rings and the logo on the back
- **Ambilight:** the rings follow the colours on the screen

**[Read more about Lights](docs/lights.md)**

### Controls

<img src="images/docs/controller.jpg" width="250" align="top" alt="Built-in controller"> <img src="images/docs/buttons.jpg" width="250" align="top" alt="Buttons"> <img src="images/docs/vibration.jpg" width="250" align="top" alt="Vibration">

- Change what almost every button does, with separate actions for tap and hold
- Vibration strength, with an extra soft mode
- Turn off the built-in controller to play with another one

**[Read more about Controls](docs/controls.md)**

### OptiScaler and XeSS

<img src="images/docs/xess-badge.jpg" width="640" alt="The XeSS badge on a game's page in Steam">

<img src="images/docs/optiscaler.jpg" width="250" align="top" alt="OptiScaler added to a game"> <img src="images/docs/frame-generation.jpg" width="250" align="top" alt="Frame generation"> <img src="images/docs/library.jpg" width="250" align="top" alt="XeSS badge and collection">

- Add OptiScaler to a game with a few presses, also to Windows games you added to Steam yourself
- XeSS, FSR 4.1.2 or FSR 4.1.2 Lite, and 2x, 3x or 4x frame generation
- An XeSS badge and collection for the games in your library
- The driver that lets XeSS use the XMX cores of the Intel graphics

**[Read more about OptiScaler and XeSS](docs/optiscaler.md)**

### System

<img src="images/docs/updates.jpg" width="250" align="top" alt="Updates"> <img src="images/docs/sleep.jpg" width="250" align="top" alt="Sleep">

- Updates from inside the plugin
- Wake the Atlas with a Bluetooth controller
- Hibernate instead of sleep, or after some hours asleep (Bazzite only)
- Fixes for crackling sound after sleep
- Feedback from inside the plugin

**[Read more about System](docs/system.md)**

## Does it work on my system?

| | Bazzite | SteamOS | CachyOS Handheld |
|---|---|---|---|
| Tested by us on a real Atlas 8 | Yes (Bazzite 45) | **Not yet** | **Not yet** |

Some features are new or only for Bazzite. **[See every feature and system](docs/compatibility.md)**

## Good to know

- The plugin runs as root, because the power limit, fans and lights need it.
- Lights and vibration strength are written to the controller's working memory only. Its stored settings are left alone.
- Changed buttons go back by themselves after 15 seconds unless you confirm them.
- OptiScaler changes game files. **Do not use it in online games with anti-cheat.**
- Don't start Windows while the Atlas is hibernated. That can damage files.

## Help and feedback

Something doesn't work? Look at **[Help](docs/help.md)**, or choose **Send feedback** at the bottom of the System tab. If the plugin doesn't open, [this command](docs/help.md#the-plugin-doesnt-open) makes a report. Ideas are welcome too.

## Development

How to build and release the plugin: **[Development](docs/development.md)**

## Use of AI

This plugin was made with help from AI ([Claude](https://claude.com/claude-code)). The plugin itself contains no AI. Found something wrong? Please open an issue.

## Thanks

- [PCGamingWiki](https://www.pcgamingwiki.com) and its editors: which games support XeSS. The list in `xess-games.json` includes their data, which is available under Creative Commons Attribution Non-Commercial Share Alike, not under this project's license
- LibHandheld and WSGM by Killer Pixel Crew: device protocols (MIT, see LICENSE-LibHandheld.txt)
- [kbrgb](https://github.com/shwetankg07/kbrgb): the effect numbers of the light chip behind the logo
- [Atlas8Tweaks](https://github.com/KillerPixelCrew/Atlas8Tweaks): the tested VRR range
- OptiScaler, OptiPatcher, xess-xmx-linux and InputPlumber

This is an unofficial project, not affiliated with or endorsed by Acer. Use it at your own risk.
