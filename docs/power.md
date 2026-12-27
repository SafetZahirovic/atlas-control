[Back to the README](../README.md) · Next: [Screen](screen.md)

# Power

- [Own settings for a game](#own-settings-for-a-game)
- [Power modes](#power-modes)
- [Fans](#fans)
- [CPU boost](#cpu-boost)
- [Lowest graphics clock](#lowest-graphics-clock)
- [In the main menu](#in-the-main-menu)
- [Battery charge limit](#battery-charge-limit)
- [Download with screen off](#download-with-screen-off)
- [Status and watts in the overlay](#status-and-watts-in-the-overlay)

## Own settings for a game

<img src="../images/docs/own-settings.jpg" width="280" align="top" alt="The switch for own settings, with a game running">

1. Start the game and open the panel.
2. Turn on **Own settings for ...** at the top. It is there on every tab.
3. Change the power mode, fans, CPU boost, lowest graphics clock, picture or buttons.

What you change now only counts for this game. Everything else follows your normal settings, and those are back when you close the game. Turning the switch off keeps the game's settings for later.

- The fan curve itself is shared by all games.
- With a TV or monitor connected, the mode under [Power when docked](screen.md#docked) goes before the game's own mode.
- If Steam also has a power limit (TDP) saved for the game, turn that off, so only one of them sets the limit.

## Power modes

<img src="../images/docs/power-mode.jpg" width="280" align="top" alt="Power mode, fans, Keep this mode and CPU boost"> <img src="../images/docs/custom-mode.jpg" width="280" align="top" alt="Custom mode with P1, P2 and processor speed">

| Mode | Power limit |
|---|---|
| Ultra quiet | 12 W |
| Quiet | 15 W |
| Balanced | 20 W |
| Performance | 25 W |
| Turbo | 30 W, or 40 W while charging |
| Custom | Your own |

**Custom** has three sliders: **P1** is the steady limit (8 to 40 W), **P2** is for short bursts (up to 65 W), and **Processor speed** is low, balanced or high.

**Keep this mode** uses the same mode again after a restart.

## Fans

<img src="../images/docs/fan-curve.jpg" width="280" align="top" alt="Your own fan curve">

| Choice | What it does |
|---|---|
| Automatic | Quiet in every mode except Turbo, which uses Balance |
| Quiet | Quiet in every mode |
| Balance | The fastest, in every mode |
| Your own curve | You choose the speed for every 10 degrees from 10 to 90 °C, in steps of 1 %. Experimental |

The curve needs a small driver, because Linux has none for the fans of the Atlas 8. The plugin builds it on your device. SteamOS can't build drivers, so ready-made ones for some of its kernels are included. **Secure Boot has to be off.** If the curve can't work on your system, the panel says why.

Between two temperatures the speed changes evenly. The processor is rarely below 30 °C, so the first points matter little. After real heat the fans slow down gently, so for some seconds they can be faster than the temperature you see asks for. **Now** then says "slowing down".

It protects the device by itself:

- The fans never go below 15 %, and the least speed rises from 70 °C on.
- At 95 °C the fans always run at full speed, whatever you choose.
- The fans go back to automatic within 10 seconds if the plugin stops, and also before sleep.
- If one fan stops turning, the other one runs faster and the panel tells you which one stopped. If both stop, the fans go back to automatic. This has not been tried with a fan that really stops.

## CPU boost

| Choice | Speed | Good to know |
|---|---|---|
| On | Up to 4.7 GHz | Normal. Short moments can cause heat peaks |
| Capped | Up to 3.1 GHz | Cooler. Games that need a lot of the processor can run slower |
| Off | 1.5 to 1.9 GHz | Coolest, but many games run slower |

## Lowest graphics clock

Automatic by default. For games whose frame rate dips every few seconds although there is power to spare.

Intel's driver can let the graphics fall to about 1200 MHz for some seconds, and then they can't keep up. In Hogwarts Legacy at 18 W this happened in 17 of 45 seconds. With 2000 MHz as the lowest clock it did not happen in 45 seconds, and the power use was the same (13.8 W instead of 13.7 W). Tried with one game on one Atlas.

- Use it with the game's [own settings](#own-settings-for-a-game), so light games can still save power.
- The power limit and the heat protection still come first, so the clock can be lower than this.
- It rests while *Ultra quiet* is used in the main menu, and while the screen is off during a download.

## In the main menu

<img src="../images/docs/main-menu.jpg" width="280" align="top" alt="Ultra quiet and Freeze the game">

Both are off by default, and both stop as soon as you return to the game.

- **Ultra quiet:** 12 W while you are in Steam's menus, also with a game in the background.
- **Freeze the game:** the game stands still until you return. **Not for online games**, as they lose the connection.

## Battery charge limit

<img src="../images/docs/battery.jpg" width="280" align="top" alt="Stop charging at 95 %">

Stops charging at 60 to 95 %, or not at all. Charging starts again 5 % below your limit.

## Download with screen off

<img src="../images/docs/downloads.jpg" width="280" align="top" alt="The switch for downloads with the screen off">

While Steam downloads, the power button turns the screen off instead of putting the Atlas to sleep. It then:

- uses at most 8 W
- turns the joystick lights off, and the back light too if you use custom lighting
- goes to sleep when the downloads are done, or when the battery drops below 20 %

Press the power button again to see the progress. Press any other button four times to go back to Steam.

<img src="../images/features/download-mode.png" width="480" alt="The game, its progress, the time left and the queue">

*Preview with an example game.*

## Status and watts in the overlay

<img src="../images/docs/status.jpg" width="280" align="top" alt="Fan speeds, temperature, power and graphics">

Open **Status** to see the fans, temperature, power use, power limits, and the load and clock of the graphics. **Held back by** says what is slowing the graphics down.

**Watts in the overlay** shows the power of the CPU and GPU in Steam's performance overlay, from level 2.
