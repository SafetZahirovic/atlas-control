[Back to the README](../README.md) · Previous: [Screen](screen.md) · Next: [Controls](controls.md)

# Lights

<img src="../images/docs/light-effects.jpg" width="280" align="top" alt="The list of light effects">

Turn on **Custom lighting** to choose an effect, colours and brightness. Turn it off to get the original joystick lighting back.

| Effect | What it does |
|---|---|
| Solid | One steady colour |
| Breathing | Fades in and out |
| Flash | Blinks on and off |
| Colour cycle | Both rings go through all colours together |
| Wave | Colours move from the left ring to the right one |
| Rainbow | All colours turn around each ring |
| Two colours | Fades between two colours of your own |
| Chase | One light runs around each ring |
| Heartbeat | Two quick beats and a pause |
| Fire | Flickers like flames |
| Ambilight | The rings follow the screen |
| Lights off | Everything off |

- **Rings** and **Back** have their own colour and brightness. The back is the logo.
- **Each ring by itself** gives the left and right ring different colours.
- **Speed** is there for effects that move.
- The controller plays the effects by itself. The logo joins in where its light can, and otherwise stays steady.

## Ambilight

Each of the eight lights takes the colours of its own part of the screen. The left ring has the left half, and the right ring has the right half.

- The plugin reads a few hundred pixels 12 times a second, and stores none of them.
- It uses a little more power than the other effects.
- It pauses while another program records or streams the screen, and around sleep.
