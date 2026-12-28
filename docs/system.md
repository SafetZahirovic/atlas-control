[Back to the README](../README.md) · Previous: [OptiScaler](optiscaler.md) · Next: [Help](help.md)

# System

- [Updates](#updates)
- [Sleep](#sleep)
- [Hibernate after sleep](#hibernate-after-sleep)
- [Feedback](#feedback)

The XeSS XMX driver is also in this tab. It is explained under [OptiScaler and XeSS](optiscaler.md#xess-xmx-driver).

## Updates

<img src="../images/docs/updates.jpg" width="280" align="top" alt="Version, check for updates and update automatically">

The plugin looks for a new version on GitHub once a day, and one press installs it. **Update automatically**, off by default, does it by itself when no game is open and the menu is closed. The old version comes back if a new one does not start.

## Sleep

<img src="../images/docs/sleep.jpg" width="280" align="top" alt="Wake with a controller, clock, hibernation and last sleep">

- **Wake with Bluetooth controller**, off by default: turn on a paired controller to wake the Atlas. Bluetooth controllers are then turned off when it goes to sleep, or they would wake it right away. Tried with an Xbox controller. Not for controllers with a cable or a USB receiver.
- **Power light off**, off by default: the light at the power button goes off during sleep, as in Windows. Linux asks the firmware for this in a way it does not understand, so the plugin does it. Only for the firmware it knows, and not together with hibernation.
- **Volume buttons don't wake**, off by default: only the power button wakes the Atlas.
- **Deeper sleep**, off by default: turns off the USB-C driver `ucsi_acpi`, which gets endless events and keeps disturbing sleep. On one Atlas deep sleep went from 34 % to 97 % of the time. Charging and a monitor over USB-C still worked. If a dock or adapter doesn't, turn it off again.
- **Correct the clock after sleep:** the clock can be an hour ahead after sleep, and that makes the sound crackle. This sets it right as soon as there is internet. An online game that is still open could disconnect.
- **Last sleep** shows how long the Atlas slept, how much of it was deep sleep, and the battery it used.
- The plugin also protects the sound service while the Atlas wakes up. There is no switch for that.

## Hibernate after sleep

Off by default, Bazzite only. The Atlas saves its memory to the SSD and switches off, so it uses no battery. The power button brings you back to where you were, in about half a minute.

| Choice | What happens when the Atlas goes to sleep |
|---|---|
| Off | Only sleeps |
| Immediately | Hibernates instead of sleeping, with the power button and from Steam's menu |
| 30 min to 8 hours | Sleeps first, and hibernates after this time |

**Hibernate now** does it once, when you have chosen a time.

> [!WARNING]
> **Don't start Windows while the Atlas is hibernated.** That can damage files.

- It needs a file of 24 GB, which is deleted when you turn it off. Secure Boot has to be off.
- With a TV or monitor connected, or a Bazzite update waiting for a restart, the Atlas only sleeps. With the charger too, unless you chose **Immediately**.
- Saving takes longer with a big game open. Don't press the power button again until the Atlas is off, or it may only sleep.
- With **Immediately**, the Atlas goes to sleep the normal way if its memory can't be saved.
- A Bluetooth controller can't wake the Atlas from hibernation.
- *Hibernate now* and **Immediately** have worked on one Atlas, also with a game open. Going from sleep to hibernation by itself has not been tried yet.

## Feedback

<img src="../images/docs/feedback.jpg" width="280" align="top" alt="Send feedback">

Report a problem or share an idea. See [Help](help.md#report-a-problem) for what is sent.
