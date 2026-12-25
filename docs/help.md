[Back to the README](../README.md) · Previous: [System](system.md) · Next: [Compatibility](compatibility.md)

# Help

- [Something doesn't work](#something-doesnt-work)
- [Report a problem](#report-a-problem)
- [The plugin doesn't open](#the-plugin-doesnt-open)

## Something doesn't work

| Problem | Try this |
|---|---|
| A setting is missing or grey | The panel says why. Also open **System check** at the bottom of the Power tab |
| Power, fans or lights change by themselves | Use only one program for them. Turn them off in SimpleDeckyTDP, PowerControl, HueSync and similar plugins |
| Your own fan curve is not running | Turn Secure Boot off. On SteamOS, there may be no driver for your kernel yet |
| A game doesn't start with OptiScaler | See [If the game doesn't start](optiscaler.md#if-the-game-doesnt-start) |
| 3x or 4x frame generation stays at 2x | Install the XeSS XMX driver, press **Update or repair**, and restart the game |
| Black bars or a wrong picture on a TV | Set the game to borderless, or turn off [Docked](screen.md#docked) for this game |
| The screen stays black after a VRR change | See [If the screen stays black](screen.md#if-the-screen-stays-black-after-turning-on-vrr-from-28-hz) |

## Report a problem

1. Make it happen again, and don't restart yet.
2. Choose **Send feedback** at the bottom of the System tab, and answer a few questions.
3. Look through what will be sent. Everybody can read it on GitHub.
4. Choose **Send to GitHub**, and enter the code on your phone. You need a GitHub account. Without one, choose **Save as a file**.

The report holds the system check, your settings, hardware details and the latest logs. User and device names, addresses and keys are taken out. The plugin sends nothing by itself, and forgets your GitHub sign-in as soon as the issue is made. That sign-in can only be used for issues in this repository.

## The plugin doesn't open

Run this in a terminal, and attach the file it makes to a [new issue](https://github.com/SafetZahirovic/atlas-control/issues/new/choose):

```bash
bash -c '{ head -4 /etc/os-release; uname -r; cd ~/homebrew/logs/"Atlas Control" && { cat system-check.txt; ls -t *.log | head -4 | while read -r f; do echo "== $f"; tail -n 60 "$f"; done; }; echo "== Decky"; journalctl -u plugin_loader -b -o cat --no-pager | grep -v -e inotify -e wsrouter | tail -n 200; } 2>&1 | sed "s/$USER/USER/g" > ~/atlas-report.txt; echo "Saved: ~/atlas-report.txt"'
```
