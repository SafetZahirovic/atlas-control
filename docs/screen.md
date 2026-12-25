[Back to the README](../README.md) · Previous: [Power](power.md) · Next: [Lights](lights.md)

# Screen

- [Docked](#docked)
- [Picture](#picture)
- [Refresh rate and VRR](#refresh-rate-and-vrr)

## Docked

<img src="../images/docs/docked.jpg" width="280" align="top" alt="Settings for playing on a TV or monitor">

**Games follow the screen** is off by default. A running game then takes the resolution of your TV or monitor, and goes back when you unplug it. No restart needed.

1. Set the game to **borderless**.
2. Save your game. Not every game follows.
3. Plug in the dock. Wait about 20 seconds before you unplug it again.

| Setting | What it does |
|---|---|
| Highest resolution | 1080p, 1440p, 4K, or Native: the resolution Steam uses on that screen |
| Games with anti-cheat | See below |
| *(Game)* follows | Turn it off for one game, if the picture is wrong after docking |
| Power when docked | Another power mode while a TV or monitor is connected |

### Games with anti-cheat

The picture above shows the last choice. That is not the default.

| Choice | What it does |
|---|---|
| **Left alone** (default) | The game keeps the resolution it started with. Restart it after docking |
| Screen only | Changes only the screen around the game. Nothing runs inside it |
| On, at your own risk | Works as in other games, with a small program next to the game |

> [!WARNING]
> With the last choice, anti-cheat could react and **your account could be banned**. The plugin does not find every anti-cheat, so turn Docked off for your other online games.

## Picture

<img src="../images/docs/picture.jpg" width="280" align="top" alt="Picture presets">

Brightness, contrast, vibrancy and warmth for the whole screen. Choose **Standard**, **Vivid**, **Dark games**, **Evening** or **Your own**.

- Everything except Standard lowers the frame rate, by about 14 % in our test.
- HDR games are not changed, and screenshots don't show it.
- It can't be used together with Steam's own Color Filter.

## Refresh rate and VRR

<img src="../images/docs/refresh-rate.jpg" width="280" align="top" alt="The four VRR switches and the range in use">

- **VRR** is the same switch as Steam's, but it also works on a screen without VRR.
- **Off on screens without VRR** turns VRR off on such a TV or monitor, so the frame rate slider fits, and on again afterwards. On by default.
- **VRR from 28 Hz** lowers the range of the built-in screen from 48 Hz, for smoother games between 28 and 48 FPS. Bazzite only, and it needs a restart.
- **VRR through a dock (alpha)** is off by default.

> [!CAUTION]
> **VRR through a dock is not finished.** It changes the graphics driver while it runs, and the picture can go black. Save your game first. A restart takes it away.
>
> It only works on one Bazzite kernel (7.3.9-ogc1.1), through HDMI, and not with HDR on. So far it has been tried with one monitor, and there the picture went black every few seconds.

### If the screen stays black after turning on VRR from 28 Hz

VRR from 28 Hz adds startup options, and only shows up with the exact panel it was tested with (BOE NS080WUM-LX1). Choose the previous Bazzite entry in the boot menu, or run this over SSH:

```bash
sudo rpm-ostree kargs --delete-if-present=rd.driver.blacklist=xe --delete-if-present=firmware_class.path=/etc/firmware --delete-if-present=drm.edid_firmware=eDP-1:edid/atlas-28hz.bin
```
