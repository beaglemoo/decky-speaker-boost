# Speaker Boost (Decky plugin)

A [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) plugin that makes the
speakers **louder than 100%** on the **Lenovo Legion Go 2**, whose built-in speakers are
quiet even at full volume.

It gives you a Game Mode slider from **100% to 200% in 25% steps** (100 / 125 / 150 / 175 /
200) that sets a real audio gain. Your volume rocker keeps working completely normally on
top of it.

## How it works

On these handhelds the hardware mixer is already pinned at 0 dB (Master, Speaker and PCM all
at 100%), so there is no analogue headroom left - the only way to get louder is digital
make-up gain.

The naive approach (just turning the PipeWire volume above 100%) fights Steam: Steam's
volume bar and the hardware buttons are a fixed 0-100% control, so pushing past 100% pins
the bar at the top and breaks the buttons.

Instead, this plugin creates a small **gain stage that sits *after* Steam's volume control**:

- It adds a virtual sink, "Speakers (Boosted)", built from a PipeWire `module-filter-chain`
  with a single `bq_highshelf` node (a flat broadband gain).
- Steam plays into that sink and controls it **0-100% exactly like normal** - so the volume
  bar and buttons behave perfectly.
- The fixed boost (the slider value) is applied *downstream*, in the filter, on the way to
  the real speaker hardware. Steam never sees it, so there is nothing to fight.

The slider maps percent to gain as a linear amplitude multiplier
(`dB = 20 * log10(pct / 100)`), set live via `pw-cli set-param` with no audio restart:

| Slider | Gain    | Amplitude |
|--------|---------|-----------|
| 100%   | 0.00 dB | 1.00x (off) |
| 125%   | 1.94 dB | 1.25x |
| 150%   | 3.52 dB | 1.50x |
| 175%   | 4.86 dB | 1.75x |
| 200%   | 6.02 dB | 2.00x |

## Install / uninstall

The plugin is self-contained:

- **On first load** it detects your real speaker sink, writes a PipeWire config
  (`~/.config/pipewire/pipewire.conf.d/99-speaker-boost.conf`) that creates the boosted
  sink targeting it, makes it the default output, and applies your saved level. This all
  survives reboots.
- **On uninstall** it removes that config, restarts the audio stack, and restores your
  normal speakers as the default - leaving the system exactly as it was.

### Install the prebuilt release (no build needed)

1. Download `Speaker-Boost.zip` from the
   [latest release](https://github.com/beaglemoo/decky-speaker-boost/releases/latest).
2. Either install it through Decky (Settings -> Developer -> enable, then
   "Install Plugin from ZIP"), or extract the `Speaker Boost` folder into
   `~/homebrew/plugins/` and restart Decky:
   ```
   sudo systemctl restart plugin_loader
   ```

(Each tagged release is built automatically by CI and the zip is attached to it.)

## Caveats

- This is digital gain. At 200% on loud or bassy content you may hear some clipping; if so,
  drop to 150-175%.
- The boost lifts the whole volume range by a fixed amount - it does not change the fact
  that 50% on the rocker is still half volume. The benefit is mostly near the top.
- It boosts whatever sink it is built on (the speakers). Headphones/Bluetooth are
  unaffected.

## Build

Requires Node.js and npm (or pnpm).

```bash
npm install
npm run build      # outputs dist/index.js
```

The build output is plain JavaScript and platform independent; the Linux/musl rollup binary
used by Decky's CI is an optional dependency, so `npm install` works on macOS, Linux and
Windows.

## Tested on

- **Lenovo Legion Go 2**, **SteamOS 3.9 (Holo)**, Decky Loader, PipeWire 1.6.

This is the **only** hardware and SteamOS version it has been tested on. It has not been
tested on the original Legion Go, the Steam Deck, or any other handheld or SteamOS build.
It should work on similar PipeWire-based SteamOS systems since it relies on standard
PipeWire/`wpctl`/`pw-cli`, but there are no guarantees - use on other hardware at your own
risk.

## Credits

Built from the [decky-plugin-template](https://github.com/SteamDeckHomebrew/decky-plugin-template).
Uses PipeWire's `module-filter-chain` and `pw-cli` / `wpctl`.

## License

BSD-3-Clause. See [LICENSE](LICENSE).
