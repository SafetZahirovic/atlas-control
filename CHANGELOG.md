# Changelog

Each version's section is shown as "What's new" on its GitHub release.

## 0.42.1

- **Fixed: fans that are loud although your curve asks for little.** If the fans had been left on manual before the plugin started, for example by another program, the panel showed your curve but the fans never got it. The firmware then added an old speed on top of its own, about 3650 RPM instead of 1100 on the Atlas this was tried on. Now the driver takes the fans over properly, and also puts such leftovers back to automatic. This was the real reason for enoripl's report. The slower cooling down that 0.42.0 blames was not.
- *Your own curve* now goes down to **15 %** instead of 20 % (from 10 to 60 °C). At 10 % one fan kept speeding up and down, so that is not offered.
- The ready-made fan drivers for SteamOS are built again with the same fix. They are still not tried on SteamOS.

## 0.42.0

- **Finer fan curve:** *Your own curve* now has nine temperatures instead of four, one for every 10 degrees from 10 to 90 °C, and you set each one in steps of 1 %. A curve you already have is carried over and stays almost the same.
- **Fans get quiet sooner:** after heat, the fans could stay loud for up to 40 seconds, even when the processor was already cool. Now they slow down more than twice as fast once it stays at 55 °C or below. While that happens, **Now** says "slowing down". The new curve was tried on one Atlas with Bazzite, but not yet after a really hot game, so tell us how it sounds. Reported by enoripl.
- If the fans turn much faster than your curve asks for, the report from *System check* now says so.

## 0.41.0

- **Hibernate instead of sleep:** *Hibernate after sleep* in the System tab has a new choice, **Immediately**. The power button and Steam's own sleep then save the memory to the SSD and switch the Atlas off, so it uses no battery. This also happens with the charger connected. With a TV or monitor connected, or a Bazzite update waiting for a restart, it only sleeps, as before. If the memory can't be saved, the Atlas goes to sleep the normal way instead of staying on. Saving takes longer with a big game open, so don't press the power button again until the Atlas is off: Linux can then stop, and it only sleeps. Waking takes about half a minute, with the power button only. Don't start Windows while the Atlas is hibernated. Tried on one Atlas, also with a game open, but new, so save your game first. Only on Bazzite.

## 0.40.0

- New in OptiScaler, under Setup: **Version**. For each game you can choose the **nightly** builds of OptiScaler 10 instead of the normal 0.9.5. They are not finished and can crash, so this is off by default. "Update or repair" gets the newest one, and you can go back at any time. Every download is compared with GitHub's checksum, and a nightly the plugin doesn't know is refused before anything in the game changes. XeSS, FSR 4.1.2 and FSR 4.1.2 Lite can all be chosen, and FSR uses the same files for the XMX cores as with the normal version. OptiPatcher and changing settings while you play still need the normal version. So far tried with one game, on Bazzite: it started and loaded FSR for the XMX cores. Testers are welcome, especially on SteamOS. Asked for by Silverplayerx.
- **FSR 4.1.2 and FSR 4.1.2 Lite used the wrong model.** The plugin chose the "Skip" variant of both, a faster one that skips part of the work. Now it chooses the full FSR 4.1.2 and Lite. For games that already have it, press "Update or repair" once, or choose the upscaler again. OptiScaler's menu then shows "4.1.2X" or "4.1.2X Lite", without "Skip".

## 0.39.0

- New in Controls: turn the **built-in controller** off, for example to play with another one on a TV. Steam and games then see it as unplugged, so your other controller can be the first one. It comes back by itself when the other controller disconnects, when you restart, and when the plugin stops. Without another controller only the touch screen works, so it comes back after 15 seconds unless you choose *Keep it off*. It needs InputPlumber, which Bazzite has. New and not yet tried on a real device, so save your game first and tell us how it went.
- Your own fan curve: if **one fan stops**, the curve no longer switches off. The other fan keeps running, faster than your curve asks for, and the panel says which fan is not turning. If both stop, the fans go back to automatic as before. Not yet tried with a fan that really stops. Thanks to Silverplayerx for the report.

## 0.38.6

- New in System, under Sleep: **Hibernate after sleep**, off by default. After 30 minutes to 8 hours asleep, the Atlas saves its memory to the SSD and switches off, so it uses no battery. The power button brings you back to where you were, in about half a minute. **Hibernate now** does it at once. It needs a file of 24 GB, which is deleted when you turn it off. It only sleeps, as before, with the charger, a TV or a monitor connected, or when a Bazzite update is waiting for a restart. Don't start Windows while the Atlas is hibernated: that can damage files. New and needs testers: "Hibernate now" worked, also with a game open. Going on to hibernation by itself after sleep has not been tried yet. Only on Bazzite.
- Steam's VRR switch stayed on, and greyed out, on a TV or monitor without VRR. The frame rate slider then behaved as if the screen had it. New in Screen: **Off on screens without VRR** turns the switch off there, and on again when you are back on a screen that has it. It is on by default. The **VRR** switch next to it is Steam's own, but also works on a screen without VRR.
- Sound after sleep: Linux could stop the sound service PipeWire on waking. Games then have no sound, and new sound can crackle. The plugin already protected it, but only with Ambilight on. Now it always does, and gives the sound services their priority back if they were restarted. Not confirmed with a long sleep yet.
- Ambilight could still crash Gamescope while the device went to sleep. That closes your game, and it looks like a restart when you wake the device. The mistake is in Gamescope, and it happens when the plugin stops reading the screen while Gamescope is drawing. The plugin now makes Gamescope stop drawing first. In a test that copies the crash, Gamescope survived 510 stops in a row.
- **Alpha, at your own risk, off by default: VRR through a dock.** It is not finished. On Linux, Intel's graphics driver has no VRR through a dock with HDMI. This changes the driver while it runs, for the one screen it looked at. You have to unplug the dock once. The picture can go black, so save your game first. A restart takes it away, and if the Atlas stops while it is new, it stays off. It does not work with HDR on. Only on the Bazzite kernel it was made for (7.3.9-ogc1.1), and the dock's chip has to support it. So far tried with one monitor, and there the picture went black every few seconds. TVs are not tried yet.

## 0.36.1

- **3x and 4x frame generation stayed at 2x.** Intel's library only allows more when the XeSS XMX driver is told so in the game's launch options, and the plugin never did that. It now adds what is needed when you choose 3x or 4x, and takes it out again with 2x or Off. If you had already chosen 3x or 4x, press "Update or repair" once. Then restart the game. Thanks to mparry96 for finding the launch options. Good to know: Witchfire crashed once at 3x, at the moment the frame rate limit was changed. It did not happen again in later tries. To be safe, set the limit before you start the game.
- **OptiScaler for non-Steam games:** Windows games that you added to Steam yourself are now in the list too, with XeSS, FSR and frame generation. It works when Steam starts the game's own .exe file with Proton. Games that Heroic, Lutris or another launcher starts are listed, but only say why it is not possible yet. New: not yet tried with a real non-Steam game.
- **Your own fan curve on SteamOS** (experimental, off by default): SteamOS has nothing to build the small fan driver with, so drivers for its kernels 7.2.15 (3.9.3), 7.3.5, 7.3.8 and 7.3.9 now come with the plugin. For other SteamOS kernels the panel says that there is none yet. New and not yet tried on SteamOS, so testers are very welcome.

## 0.36.0

- New: **own settings for a game**. Start the game, open the panel and turn on "Own settings for ..." at the top. What you then change in power mode, fans, CPU boost, picture and buttons only counts for that game. Everything else follows your normal settings, and those are back when you close the game. Turning the switch off keeps the game's settings for later. New and needs testers.
- The fan curve itself is shared by all games. With a TV or monitor connected, the power mode chosen under Docked goes before the game's own. If Steam also has a power limit (TDP) saved for the game, turn that off, so only one of them sets the limit.

## 0.35.1

- Crackling sound after sleep: the Atlas can wake up with a clock that is an hour ahead. Linux then slows the clock down for hours, and the sound skips. The plugin now sets the clock right at once, as soon as there is internet. The clock jumps back when that happens, so an online game that is still open could disconnect. You can turn it off in System, under Sleep. We don't know yet if this also helps when the sound is completely gone.
- New in System: **Last sleep** shows how long the Atlas slept, how much of it was deep sleep and how much battery it used, or that it could not go to sleep. It is also part of the report you can send us.
- Sound after sleep with Ambilight on: since 0.33.0 the sound service PipeWire no longer went before other programs after sleep, so the sound could skip in heavy games. The plugin caused this, and now gives it back.

## 0.34.7

- New in Screen: **Docked**. A running game can follow the screen when you plug in a TV or monitor, and go back when you unplug it, without a restart. You choose the highest resolution (1080p, 1440p, 4K, or Native: the one Steam uses on that screen), and can turn it off per game. Off by default. New and needs testers: tried with a 1440p monitor in a few games in borderless (Witchfire, No Rest for the Wicked, ARC Raiders), not with a TV or in 4K. Not every game follows, so save first, and wait about 20 seconds between docking and undocking.
- **Power when docked:** another power mode while a TV or monitor is connected. Your own mode is back in handheld.
- Games with anti-cheat are left alone if the plugin finds it. You can choose *Screen only* instead, which runs nothing inside the game, or turn it on completely **at your own risk**: anti-cheat could react, and your account could be banned. It does not find every anti-cheat, so turn Docked off yourself for other online games.
- Ambilight lets go of the screen more carefully. Gamescope crashed once while Ambilight stopped, and that closes the game. The mistake is in Gamescope, so this makes it less likely, not impossible.
- When you update, restart or remove the plugin, it now puts back what it changed. A mistake in Decky stopped it from doing that, and it was closed by force after 5 seconds.

## 0.33.0

- New in Power: **CPU boost**, with three choices. *On* is as before, up to 4.7 GHz. *Capped* stops the fastest cores at 3.1 GHz: in a short test at 12 W with two busy cores it peaked at 70 °C, against 87 °C at 3.4 GHz, and did about 8 % less work. *Off* is the same as turning boost off in Linux: 1.5 to 1.9 GHz, coolest, but many games run slower. Not measured in games yet.
- Cooler: after Turbo had been used, the processor stayed on its fastest setting in all other modes. Now Ultra quiet, Quiet, Balanced and Performance go back to the balanced setting.
- Ambilight after a long sleep: games stay open now, but the rings could stay on one colour, because Linux stopped the sound service PipeWire on waking. The plugin now gives PipeWire more time around sleep. This is not confirmed with a long sleep yet. If the rings stay on one colour, restart the device.

## 0.31.1

- New for games with OptiScaler: **OptiPatcher**. It lets about 200 games offer DLSS and frame generation without pretending to have an NVIDIA GPU, so XeSS can use the XMX cores. Find it in the OptiScaler tab under Compatibility. It only works in games OptiPatcher knows, and is off by default. The panel says so when a game is not on its list. Requested in issue 2.
- Ambilight: waking the Atlas after a longer sleep could restart the screen and close your game. The plugin now stops reading the screen before sleep and starts again a few seconds after waking. Until then the rings show their normal colour. This has not been tried with a long sleep yet, so save your game first and tell us if it still happens.
- If the system stops sharing the screen, the panel now says why Ambilight is not working.

## 0.30.1

- Your own fan curve: a short heat peak no longer sends the fans to almost full speed for half a minute. From 90 °C the heat has to last about three seconds. From 95 °C they still react at once, but are quiet again sooner if it was only a peak.

## 0.30.0

- New in Power, under Fans: **Your own curve** (experimental). Choose the fan speed at 50, 65, 80 and 90 °C. Linux has no driver for the fans of the Atlas 8, so the plugin builds a small one on your device and loads it. Off by default.
- It keeps itself safe: at 95 °C the fans always run at full speed, they go back to automatic within 10 seconds if the plugin stops, and also before sleep. If the device stops while the driver is new, the curve is off after the restart.
- It needs Secure Boot to be off and has only been tried on Bazzite. Where it cannot work, the panel says why.

## 0.29.1

- Fans: the Turbo power mode now gets the fastest fans. The Atlas's own Turbo setting turned them no faster than Quiet, while Balance is about 25 % faster. So Automatic uses Balance in Turbo, and the Turbo choice for the fans is gone. If you had chosen it, you now have Balance.
- The plugin asks the fan chip again if another program was talking to it at the same moment, instead of showing an error.

## 0.29.0

- New in Power: **Ultra quiet** in the main menu. 12 W while you are in Steam's menus, also with a game in the background. Your own mode is back as soon as you return to the game. Off by default.
- New in Power: **Freeze the game** while you are in the main menu. It goes on when you return. Not for online games, as they lose the connection. Off by default.

## 0.28.7

- Watts in the overlay: on level 3 and 4 the numbers are in line again, no longer cut off or on top of others. The graphics temperature is gone there, as it always said 0.

## 0.28.6

- The plugin can be updated while Steam downloads. Before, it said "busy with a download with the screen off", even with the screen on.

## 0.28.5

- *Send feedback* moved to the System tab.

## 0.28.4

- *Updates* moved to the System tab.
- Automatic updates now wait until the menu is closed on every tab. Before, that only worked on the first one.

## 0.28.3

- The light effect "Follows the screen" is now called "Ambilight".

## 0.28.2

- New light effects for the joystick rings: flash, colour cycle, wave, rainbow, two colours, chase, heartbeat and fire. The logo on the back joins in where its light can.
- The joystick rings can follow the colours on the screen. Each of the eight lights has its own part of it. It pauses while another program records the screen; this is not tried yet with Steam's own recording and Remote Play.
- The speed can be set for every moving effect.

## 0.26.3

- The XeSS badge also shows in Steam's search, for your own games and for games in the store. DLC has no badge.

## 0.26.1

- Wake the Atlas by turning on a Bluetooth controller. It is off by default, in the new System tab. While it is on, Bluetooth controllers are turned off when the Atlas goes to sleep, because a controller that is still on would wake it right away. Tried with an Xbox controller so far.
- The Driver tab is now called System.
- The list of XeSS games is now made with data from PCGamingWiki, with their permission. It still updates itself once a week.

## 0.25.4

- New Screen tab, with the VRR range and new picture settings: brightness, contrast, vibrancy and warmth, with a few presets and your own. They work for the whole screen, in every game without HDR. Everything except Standard costs some frame rate: about 14 % in our test, because Gamescope then has to draw every frame itself.
- The tabs scroll sideways now, and fade out where there are more.
- The picture settings stay away while Steam's own Color Filter for colour blindness is on, because both use the same part of the system.

## 0.24.3

- A small release to test updating from inside the plugin.
- Fixed: the message after a failed update pointed to a button that no longer exists.

## 0.24.2

- Update from inside the plugin: it looks for a new version once a day, and one press installs it. You can also let it update by itself, which is off by default. If a new version does not start, the old one comes back.
- Send feedback from inside the plugin: describe a problem or an idea, see exactly what will be sent, and it becomes an issue on GitHub. You sign in with a code on your phone, and the plugin forgets it afterwards. You can also save it as a file.
- Problem reports hold the system check, your settings, hardware details and the latest logs. User and device names, addresses and keys are taken out.

## 0.22.0

- Games known to support XeSS get an XeSS badge on their cover in the library and on their page in Steam, installed or not. You can turn it off in the OptiScaler tab.
- The list of XeSS games is our own and starts with 66 games. It updates itself once a week, and you can suggest games on GitHub.
- New XeSS collection: turn it on in the OptiScaler tab to get a Steam collection with the XeSS games in your library. It is off by default.
- Installed games with XeSS files of their own get the badge even if they are not on the list.
- The OptiScaler tab tells you when the selected game already supports XeSS, so OptiScaler may not be needed.
- XeSS files that came from OptiScaler are not mistaken for the game's own.
- Fixed: in download mode the dark screen could start flashing after about a minute on battery, when Steam wanted to dim it.
- Fixed: the device did not go to sleep after the last download in download mode.
- Fixed: the system check always said NO for downloads with the screen off.

## 0.18.4

- New download mode: turn it on in the Power tab, and the power button lets downloads finish with the screen off instead of going to sleep.
- A splash screen shows for 5 seconds before the screen goes dark. Press the power button again to see the progress, or any button 4 times to leave.
- The ring and back lights are off and power is limited to 8 W while it downloads.
- With a game open, the power button puts the device to sleep as usual.
- New logo.

## 0.17.1

- First public release: power modes and fans, lighting, controller buttons and vibration, charge limit, OptiScaler and the XeSS XMX driver.
- Status and System check are folded away in the Power tab until you open them.
