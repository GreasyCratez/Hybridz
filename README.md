# Hybridz

Hybridz is a polyphonic tracking synthesizer insert effect for standalone Akai MPCs, in the style of a synth pedal
with a colour screen. Play a guitar, bass, voice, keys or a loop into it: it hears every note (fundamentals and their
harmonics separately, every 5 ms) and plays each one again on its own synth voice, with two oscillators, a filter,
three envelopes, two LFOs, an envelope follower, a mod matrix and four effects.

![Hybridz, PEDAL page](docs/skin-preview/Hybridz%20-%20PEDAL%20(clean).png)

The first screen is split in two. The left half is the pedal in 3D: the four coloured encoders on their frosted cloud
(red, yellow, green, blue), the three footswitches and the screen. The right half holds the three pages you reach for
while playing: LEVEL, TRACKER and FILTER. The other tabs follow the pedal's own pages, each drawn as a screen card
with its four controls in the pedal's four colours, top to bottom.

Not affiliated with or endorsed by the makers of the original hardware.

**Status:** 0.2.0 (2026-12-18): skin only: the pedal is now a 3D object on a wooden desk, the deck beside it; bigger touch keys and value text on the first page. Built and tested offline; tested on the MPC Key 61 (MPC OS 3.11.0.12), 2026-12-19. 0.1.2 (2026-12-12): preset-pick fix only (the knobs follow a preset picked in the PRESET menu); built and tested offline, not yet tried on an MPC. 0.1.1 (2026-12-10): skin only: the status LEDs glow when on and stay dark when off, so a footswitch's state reads at a glance (`tools/led_glow.py`). Built and tested offline 2026-12-10 (validator 0 errors / 0 warnings, host_sim PASS, Q-Links unchanged); tested on the MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-10.

**Earlier status: 0.1.0, built and tested on the computer (2026-12-09).** Installed on an MPC Key 61 on 2026-12-10. Not tried on an MPC Sample or a 64-bit MPC.

## Requirements

* An MPC with MPC OS 3.10.1 or later.
* On the MPC, set **Preferences > Enhancements (Beta) > Enable Enhancements** and **External Plugin Support**.

## Install

1. Copy the folder `GreasyCratez - VST - Hybridz` into the folder `VST2 Plugins` at the root of an MPC drive.
2. Restart the MPC.
3. Add Hybridz as an insert effect: **External VST Plugins > GreasyCratez > Hybridz**.

To remove Hybridz, delete the folder.

## MPC Sample (Knob FX)

Hybridz also runs on the MPC Sample as a Knob FX. You need firmware 1.4.0 or later. Set **MIDI Config > Dev
Enhancements (Beta) > Custom Plug-In Support**. Install Hybridz through the microSD card in SD Card Access mode. The
MPC Sample shows no plugin pages. The other controls keep the values of the loaded program.

| Knob | Without Shift | With Shift |
|---|---|---|
| 1 | Freq (filter) | Octave |
| 2 | Wave (OSC A, 1-100) | Reso |
| 3 | Dry | Reverb (mix) |

## How to play it

* Feed it one instrument at a time, clean and dry (a drive or reverb before it confuses the tracker; put those after).
* **Track Mode**: FULL RANGE (default, polyphonic, 1024-point analysis), GTR FAST (polyphonic, half the window,
  quicker, loses some low end) or MONO BASS (one note, 37-175 Hz, steadiest for bass lines).
* **SENS** sets how quiet a note may be and still play. Turn it up for a soft source, down if noise plays notes.
* **HNX** sets how much of each note's harmonic content gets its own voice: 0 = only the fundamentals (cleanest,
  most synth-like), 127 = up to 8 voices on one rich note.
* **COMP** evens out the notes' levels and holds released notes a little longer.
* **DRY / WET** mix your instrument with the synth. **Clean Route** decides where the dry signal joins: MIX (at the
  end), FTR (through the filter), FX (through the effects) or TRU (true bypass of the synth path).

## The controls

| Page | Controls |
|---|---|
| LEVEL | Sens, Comp, Dry, Wet |
| TRACKER | Octave (-2..+2), Chrom (0-100 % in 25 % steps: how hard notes snap to the scale), HNX, Glide |
| OSC A | Wave 1-100: 1-20 basic waves with hard sync (SYNC 1-4 cycles), 21-50 morphing tables (MORPH picks the frame), 51-80 sample voices (PLAY: one shot, loop, ping-pong, reverse and more), 81-90 your tables, 91-100 your samples; Pitch, Vol |
| OSC B | Wave 1-20, Pitch, Tune (+-50 cents), Vol |
| FILTER | Type (none, LP6, LP12, HP6, HP12, BP12, ladder 12 / 24, formant low / mid / high), Freq, Reso, ADSR amount; options Clip (soft / hard), Drive, Key Track, Mix |
| ADSR | Amp, Filter and Mod envelopes; the envelope follower (Sens, Attack, Release) |
| MOD | LFO 1 and 2 (7 waves each, rate, tempo sync, start point); the matrix: A Pitch, A Vol, A Sync, A Morph, B Pitch, B Vol and Filter, each from ADSR, LFO 1, LFO 2 and ENV |
| FX | Dist (soft / hard / bitcrush + tone), Mod (flanger / chorus / vibrato), Delay (digital / analog / reverse, tempo sync, modulation), Reverb (warm / large / small / bright / tiny) |
| UTIL, OPTIONS, BANKS | Encoder assigns (each of the four face encoders drives any parameter between a Min and a Max), tuning (A4, jitter, scale key, 9 temperaments), the three banks of footswitch slots |
| ours | Level (output, 0 dB = unity), Byp Out |

**Encoders.** The four face encoders on the PEDAL page start on Freq, Reso, HNX and Reverb Mix (the UTIL page
changes that). Turning one moves its parameter; the parameter's own control takes over again as soon as you move it.

**Footswitches.** L, C and R recall the program in the current bank's slot (3 banks x 3 slots, set on the BANKS page);
the small BYPASS chip turns the synth off. A recalled program holds until you move a control.

**Your own waves.** Drop a WAV into `Content/User Tables/TABLE1` .. `TABLE10` (64 frames of a single cycle, like the
pedal's own format) or `Content/User Samples/SAMPLE1` .. `SAMPLE10` (pitched at C4) inside the plugin folder; it
becomes OSC A wave 81-90 / 91-100 the next time the plugin loads.

42 programs: Init, basses, leads, sync and chip sounds, pads and drones, talking and formant voices, sample voices
(keys, strings, sitar drone, kalimba, bowed ice), sequenced and random modulation, and five Bent programs. Every
program is level-matched to the dry signal (-4.3 to +3.7 dB).

## Pages and Q-Links

Touch a control to put its Q-Link bank on the four Q-Link knobs. Each bank is one column of the screen, top to
bottom, in the pedal's colours: red, yellow, green, blue.

| Page | Bank 1 | Bank 2 | Bank 3 | Bank 4 |
|---|---|---|---|---|
| PEDAL | the four face encoders | LEVEL | TRACKER | FILTER |
| SOUND | OSC A | A shape (Sync, Morph, Play) | OSC B | Filter options |
| ADSR | Amp | Filter | Mod | ENV follower |
| MOD | LFOs | A Pitch | A Vol | A Sync |
| MOD 2 | A Morph | B Pitch | B Vol | Filter |
| FX | Dist | Mod | Delay | Reverb |
| UTIL | red encoder | yellow | green | blue (Dest, Min, Max each) |
| OPTIONS | Tuning | Delay options | LFO options | Global |
| BANKS | Bank A (L, C, R) | Bank B | Bank C | Bank + footswitch |
| BENT | Slip, Clock, Stuck, Spill | Scan, Cross, Track Cap, Bend | | |

## BENT (GC-63)

Seven circuit bends on our own board, all off until you turn Bend on (with Bend off the sound is bit-identical):
**Slip** (notes slip by an octave now and then), **Clock** (a starved sample clock: grit and aliasing), **Stuck**
(released notes hang on as a drone), **Spill** (the tracker hears its own output), **Scan** (OSC A's morph sweeps by
itself), **Cross** (the two oscillators leak into each other's pitch) and **Track Cap** (Stock, Slow or Jumpy: the
tracker's analysis cap swapped).

## What works, what does not

* Works (tested on the computer): polyphonic tracking (a 220 Hz note played back at -1.4 cents; a C major triad
  found note for note), harmonic voices with HNX, MONO BASS (E1 at 41.20 Hz), GTR FAST (a note voiced 10.7 ms after
  it starts), all 100 waves through every filter and play mode, every effect, the mod matrix, encoders, footswitch
  banks, tempo sync, the bends; bit-exact bypass; no runaway level in a 20 s random-settings stress test.
* Tracking is a guess at what the pedal's firmware does: the maker publishes what it measures (every 5 ms, 12.5 ms
  total latency), not how. Fast chords, heavy distortion and dense mixes confuse any tracker; ours too.
* Not implemented: recording a sample on the device (SAMPLE REC), trimming samples, the expression pedal input, MIDI
  in and out (an MPC effect gets no MIDI), the scope's display modes, and the ENV's MIDI sensitivity. User tables and
  samples are read only when the plugin loads.
* The CC map is the maker's ([docs/CC-MAP.md](docs/CC-MAP.md)); inside the MPC it is only for copying settings to a
  real pedal.
* CPU: about 2.4 % of one desktop core with all 8 voices playing. It has been tried on an MPC Key 61, but its load there **has not been measured**; an MPC's ARM core is several times
  slower than a desktop one, so check it on your MPC before you build a set around it.

## Build from source

Put this folder in `plugins/Hybridz` of [Akai's MPC Plugin SDK](https://github.com/inmusic-software/mpc-plugin-builder-sdk).
Run `python tools/build_all.py` (Python with Pillow and numpy). `python tools/make_content.py` rebuilds the waves,
tables and samples in `Content/` from code.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT, see [LICENSE](LICENSE). All DSP is original. Every wave, table and sample in `Content/` is synthesized by our own
code (`tools/make_content.py`, MIT); nothing is sampled from anywhere. The skin uses SIL Open Font License fonts
([tools/fonts/](tools/fonts/)). Engineering notes: [docs/DESIGN.md](docs/DESIGN.md).

## Changes

* **0.2.0** (2026-12-18): Skin only: the PEDAL page is a rendered 3D pedal (frosted cloud, four encoders lit in their colours, chrome footswitches, glossy screen) on a butcher-block desk with the control deck beside it; the other card pages lie on the same desk. Bigger touch keys and value text on the PEDAL page, the Greasy.wtf mark in place of the maker-name text. Sound, parameters and Q-Links unchanged.
* **0.1.2** (2026-12-12): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.1** (2026-12-10): First release. Tested on the MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-10.
* **0.1.0** (2026-12-09): First build: polyphonic tracker (FULL RANGE, GTR FAST, MONO BASS) with separate harmonics,
  OSC A (100 waves: sync, morphing tables, samples, user slots) + OSC B, 11 filters, three ADSRs, two LFOs, envelope
  follower, 28-way mod matrix, four effects, tuning and temperaments, face encoders with assigns, three footswitch
  banks, BENT page, 42 programs.
