[Back to the README](../README.md) · Previous: [Controls](controls.md) · Next: [System](system.md)

# OptiScaler and XeSS

[OptiScaler](https://github.com/optiscaler/OptiScaler) lets a game with DLSS, FSR 2 or newer, or XeSS use another upscaler, and can add frame generation.

> [!WARNING]
> OptiScaler changes game files. **Do not use it in online games with anti-cheat.** The plugin refuses games where it finds anti-cheat, but it can't find every one.

- [Add it to a game](#add-it-to-a-game)
- [Which upscaler?](#which-upscaler)
- [Frame generation](#frame-generation)
- [Image](#image)
- [Change settings while you play](#change-settings-while-you-play)
- [If DLSS is missing in the game](#if-dlss-is-missing-in-the-game)
- [If the game doesn't start](#if-the-game-doesnt-start)
- [Nightly builds](#nightly-builds)
- [XeSS badge and collection](#xess-badge-and-collection)
- [XeSS XMX driver](#xess-xmx-driver)

## Add it to a game

<img src="../images/docs/optiscaler.jpg" width="280" align="top" alt="OptiScaler added to a game">

1. For the best XeSS, install the [XeSS XMX driver](#xess-xmx-driver) first.
2. Close the game.
3. Choose the **Game**. If the panel says that it already supports XeSS, look in the game's graphics settings first. You may not need OptiScaler.
4. Choose an **Upscaler** and press **Add to this game**.
5. Start the game, and turn on DLSS, FSR or XeSS in its graphics settings.

**Update or repair** gets the files again. Use it after a plugin update, or if a game update broke something. **Remove from this game**, under Setup, takes OptiScaler out.

**Non-Steam games:** Windows games that you added to Steam yourself work too, if Steam starts the game's own .exe file. Games started by Heroic, Lutris or another launcher don't work yet.

*The pictures on this page show a game with a [nightly build](#nightly-builds).*

## Which upscaler?

| Upscaler | Needs | Good to know |
|---|---|---|
| **XeSS** | Nothing extra | The best start. Uses the XMX cores with the XeSS XMX driver |
| **FSR 4.1.2** | DirectX 12, and extra files | The full model |
| **FSR 4.1.2 Lite** | DirectX 12, and extra files | A lighter model |

The FSR files are **not part of this plugin**. It looks for them in `~/fsr4-xmx`, and also uses a file from the [ClawDeck](https://github.com/IHulkSmashI/ClawDeck) plugin. Without them, the panel says what is missing. The first start with FSR takes longer.

OptiScaler's own menu calls these models **4.1.2X** and **4.1.2X Lite**. Before version 0.40.0 the plugin chose the "Skip" variants by mistake. Press **Update or repair** once to correct a game from before that.

## Frame generation

<img src="../images/docs/frame-generation.jpg" width="280" align="top" alt="Multiplier and source">

- **Multiplier:** 2x, 3x or 4x. 3x and 4x need the XeSS XMX driver.
- **Source:** the game's own DLSS or FSR frame generation, which you also turn on in the game's settings. **OptiScaler's own** is for games without frame generation, but text and menus can flicker.

Restart the game after you turn it on. If you use a frame rate limit, set it before you start the game: Witchfire crashed once when it was changed at 3x.

## Image

<img src="../images/docs/image.jpg" width="280" align="top" alt="Render resolution, sharpness and FPS">

- **Render resolution:** the game's own setting, or from Native (best image) to Ultra Performance (fastest).
- **Own sharpness:** your own value instead of the game's.
- **Show OptiScaler's FPS** on the screen.

## Change settings while you play

<img src="../images/docs/while-you-play.jpg" width="280" align="top" alt="Buttons to use while a game runs">

With the normal version many settings apply right away, and the panel says when a game needs a restart. **Open OptiScaler's menu** is for everything that is not in the panel.

## If DLSS is missing in the game

Look under **Compatibility**, and try them in this order:

1. **OptiPatcher** lets [games it knows](https://github.com/optiscaler/OptiPatcher) offer DLSS and frame generation without showing them an NVIDIA GPU. It changes the running game, so don't use it online.
2. **Show an NVIDIA GPU** works in more games, but XeSS then can't use the XMX cores.

## If the game doesn't start

<img src="../images/docs/setup.jpg" width="280" align="top" alt="Version, folder and file name">

1. Under **Setup**, try another file name in **Load as**.
2. If the game has more than one **Folder**, try another one.
3. Choose **Remove from this game**, and check that the game starts without OptiScaler.

## Nightly builds

Under **Setup**, **Version** you can choose the nightly builds of OptiScaler 10 for one game. They are not finished and can crash, so this is for testers.

- **Update or repair** gets the newest one.
- OptiPatcher and changing settings from the panel while you play need the normal version.
- Choose **Normal** to go back at any time.

## XeSS badge and collection

<img src="../images/docs/xess-badge.jpg" width="640" alt="The XeSS badge on a game's page in Steam">

<img src="../images/docs/library.jpg" width="280" align="top" alt="The switches for the badge and the collection">

The **XeSS badge** is on covers in your library, on a game's page and in Steam's search, for games known to support XeSS.

- The [list](../xess-games.json) is made once a week from [PCGamingWiki](https://www.pcgamingwiki.com), with their permission, and [our own additions](../xess-games-own.json). **It is not complete:** no badge does not mean no XeSS.
- Installed games with XeSS files of their own get the badge too.
- The plugin downloads the list from GitHub once a week while the badge or the collection is on. It sends nothing about your library.
- Is a game missing or wrong? [Suggest it](https://github.com/SafetZahirovic/atlas-control/issues/new?template=xess-game.yml).

The **XeSS collection**, off by default, is a Steam collection with the XeSS games in your library.

- It is saved to your Steam account, so your other computers show it too. Your other collections are never changed.
- Games you take out stay out.
- Turning it off deletes the collection, not the games. Do that before you uninstall the plugin, if you don't want to keep it.

## XeSS XMX driver

You find it in the **System** tab. It installs, updates and removes [xess-xmx-linux](https://github.com/HHHHanasak1/xess-xmx-linux), which lets XeSS use the XMX cores of the Intel graphics. Close your game first.
