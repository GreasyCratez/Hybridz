# Hybridz: design notes

Polyphonic tracking synth effect modelled on the Bananana Effects QUIMERA synthesizer pedal (2026, firmware 1.1).
Asked for by the user on 2026-12-09 ("try to be as accurate as you can ... checkout Tone3000 for any ir that may be
avail ... Can you create a recreation of the banana quimera pedal?"). Name **Hybridz** proposed by Claude (a chimera
is a hybrid beast; the synth is half your instrument, half oscillator), uid `Hbdz`, BENT REV GC-63 (pearl mask,
chimera head). Shell from Ghostz / MoodRing 0.1.3: no threads, no host calls, deferred prepare / reset, pedal-style
preset hold (a recalled program or an encoder holds a parameter until that parameter's own control is moved).

## Sources

- The user's straight-on photo (`briefs/Hybridz-ref/photo_front.jpg`), the face reference.
- The maker's online manual (banananaeffects.com, pages/manual_quimera) and product page, read 2026-12-09. Reference
  only; nothing copied. The CC map (docs/CC-MAP.md) is the manual's section 8-2.
- **Tone3000, checked 2026-12-09:** searches "quimera" and "bananana" found no NAM capture and no IR. None can exist
  in a useful form: a tracking synth makes new notes from what it hears, so it is neither static (an IR) nor a fixed
  input-to-output curve (a NAM capture). We voiced it from the manual.
- All DSP is original. All waves, tables and samples are synthesized by `tools/make_content.py` (numpy, MIT).

## Signal flow

```
in (L+R)/2 -> tracker (every 5 ms) -> notes (hz, level, harmonic no.) -> 8 voices
voice: OSC A (+ sync / morph / sample) + OSC B -> drive / clip -> filter (x Mix) -> amp ADSR
voices -> bus x 3.45 -> [clean route: dry joins at MIX / FTR / FX / TRU] -> Dist -> Mod -> Delay -> Reverb
-> Wet / Dry -> Level -> out (both channels)
```

## What the manual says, and what we did with it

| Pedal | Manual | Hybridz |
|---|---|---|
| Tracker | samples every 5 ms, finds several peaks, fundamentals and harmonics treated separately; 12.5 ms total latency measured by the maker | FULL RANGE: decimate to ~12 kHz, 1024-point Hann FFT every 5 ms, parabolic peaks, each peak scored by its own level + half of its multiples', up to 6 fundamentals chosen greedily, the rest attached as harmonics. GTR FAST: 512 points, nothing under 82 Hz (measured: a note voiced 10.7 ms after it starts). MONO BASS: YIN on a ~6 kHz copy, 37..175 Hz |
| SENS | input sensitivity | threshold 10^((-20 - 52 x sens01) / 20): -20 dBFS at 0, -72 dBFS at 127 |
| COMP | note compressor | a note's level becomes amp^(1 - 0.75c) x 0.25^(0.75c); also holds a released note 3 + 8c analysis frames |
| HNX | how much harmonic content plays | harmonic voices play at their tracked level x HNX; what is not voiced is folded into the fundamental, so HNX changes colour, not loudness |
| CHROM | 0-100 % in 25 % steps | how far a note is pulled to the nearest step of the chosen temperament |
| OCT, GLIDE | +-2 octaves; portamento | the same; glide 5 ms .. 2 s |
| OSC A WAVE 1-20 + SYNC 1-4 | hard-sync waves | 20 band-limited single cycles (FFT mip levels, 4x oversampled reads), slave at 1..4 x the note, polyBLEP at the reset |
| WAVE 21-50 + MORPH | 64-frame tables | 30 tables of ours, MORPH = frame 1..64, linear between frames |
| WAVE 51-80 + PLAY | samples, 10 play modes | 30 sample voices of ours at C4, Hermite reads, one shot / loop / ping-pong / reverse variants |
| WAVE 81-100 | user tables and samples | `Content/User Tables/TABLE<n>/`, `Content/User Samples/SAMPLE<n>/`, first WAV found, read at load |
| FILTER | 11 types; FREQ, RES, ADSR; CLIP, DRIVE, K.TRK, MIX | TPT state-variable LP / HP / BP, one-pole 6 dB, a 12 / 24 dB ladder, three formant banks; cutoff 20 Hz .. 20 kHz; ADSR and mod +-72 st |
| ADSR x 3 | AMP / FILTER / MOD | amp per sample; filter and mod every 32 samples; times 0 .. 10 s |
| LFO 1 / 2 | 7 waves, MIDI sync, start index | 0.05 .. 20 Hz or 9 note values from the MPC's tempo; start index = phase at song start |
| MOD matrix | 7 destinations x ADSR / LFO1 / LFO2 / ENV | bipolar amounts; pitch +-12 st, filter +-72 st, sync +-3, morph +-63 frames |
| FX | DIST soft / hard / bitcrush; MOD flanger / chorus / vibrato; DELAY digital / analog / reverse; REVERB warm / large / small / bright / tiny | the same types; delay 20 ms .. 2 s or 9 note values, reverse = 50 % overlapped grains; reverb = 8-line Householder FDN, RT60 0.3 .. 12 s |
| ENCODER ASSIGN | 4 encoders, each a destination with MIN / MAX | the same, in normalised parameter space |
| Footswitches, banks | L / C / R x 3 banks recall presets | the same, from 9 program slots |
| TUNING | A4, jitter, scale key, 9 temperaments | the same (table `kMicroCents`) |

Not modelled: SAMPLE REC and trimming, expression pedal, MIDI in / out, the scope's modes, ENV MIDI sensitivity.

## Level

Every program is level-matched to the dry signal with `briefs/level_check.exe` (plucked and sustained test notes):
-4.3 .. +3.7 dB across all 42, defaults -1.1 (pluck) / -0.1 dB (pad), peaks at most 0.87. Sample and formant
programs carry their own Wet trims.

## CPU

PC: 42x real time, 2.4 % of one core with all 8 voices sounding (the FFT costs little; the voices cost most).
Not measured on an MPC. Ways to cut it if the MPC struggles: fewer voices, control-rate filter coefficients for more
types, a cheaper reverb.

## The face

| Photo | Hybridz |
|---|---|
| banana logo, top left | our record crate, same small yellow mark |
| QUIMERA, squared blocky lettering | HYBRIDZ in Silkscreen (OFL) |
| BANANANA EFFECTS | GREASYCRATEZ |
| cross-stitch motifs (blue checker, yellow diamond, red diamond, red checker, green / blue x) | the same stitch: a blue record, a yellow crate, a red snake, a red chimera head, green / blue x |
| four encoders on a frosted cloud with red / yellow / green / blue rings | the same; they are the PEDAL page's first Q-Link bank |
| ten page buttons | drawn as decoration; the MPC's tabs switch pages |

## 3D face (0.2.0, 2026-12-18)

Skin only; DSP, parameters and Q-Links are 0.1.2's. The PEDAL page is a path-traced pedal on the butcher-block desk
(handbook `pedal-3d-process.md` + `desk-and-margins.md`), the control deck lying beside it as a sheet of the same
off-white. `tools/face_geom.py` (positions) -> `tools/face_paint.py` (print, cloud light, screen) and
`tools/desk_wood.py` (house wood) -> `tools/render_pedal.py` (Blender: `--desk`, the plate, `--pressed`) ->
`tools/chassis/`, checked in, so a build never needs Blender. 3D: the rounded die-cast box with its seam, the raised
frosted cloud, four knurled black encoders in emissive colour rings, ten black page buttons, the glossy screen,
chrome hex-nut footswitches, LED domes, and the DC and two 1/4" plugs standing out of the back. Live on top: encoder
pointer strips (from `anchors.json`), the four screen gauges, values, lamps, pressed footswitch patches, BYPASS.
The maker-name text on the face and page footers is now the Greasy.wtf mark. PEDAL touch keys are 48 px and its live
text 22 px (SDK 1.2 design rules). The other card pages keep their controls, now on a sheet on the desk. BENT is
unchanged except its three Track Cap segments, 50 px tall instead of 40 (the patch is in `tools/bent_spec.py`,
as on Prismz). Checked on the PC only.

