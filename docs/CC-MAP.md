# Hybridz CC map

From the maker's online manual (section 8-2, CC list), read 2026-12-09: the pedal's parameters run in panel order on
CC 15-31 and 33-101 (CC 32 is skipped), and CC 102 is the footswitch. Every Hybridz parameter below keeps the pedal's
0..127 position, so the value you see is the value you would send to a real pedal from an MPC MIDI track.

The MPC gives effects no MIDI: inside the MPC these numbers are only labels; automate the parameters instead.

| CC | Hybridz parameter (index) |
|---|---|
| 15 | Sens (1) |
| 16 | Comp (2) |
| 17 | Dry (3) |
| 18 | Wet (4) |
| 19 | A Wave (5) |
| 20 | A Pitch (6) |
| 21 | A Vol (7) |
| 22 | A Sync (8) |
| 23 | A Morph (9) |
| 24 | A Play (10) |
| 25 | B Wave (11) |
| 26 | B Pitch (12) |
| 27 | B Tune (13) |
| 28 | B Vol (14) |
| 29 | Flt Type (15) |
| 30 | Freq (16) |
| 31 | Reso (17) |
| 33 | Flt ADSR (18) |
| 34 | Clip (19) |
| 35 | Drive (20) |
| 36 | Key Trk (21) |
| 37 | Flt Mix (22) |
| 38 | LFO1 Wave (23) |
| 39 | LFO1 Rate (24) |
| 40 | LFO2 Wave (25) |
| 41 | LFO2 Rate (26) |
| 42 | Amp Atk (27) |
| 43 | Amp Dcy (28) |
| 44 | Amp Sus (29) |
| 45 | Amp Rls (30) |
| 46 | Flt Atk (31) |
| 47 | Flt Dcy (32) |
| 48 | Flt Sus (33) |
| 49 | Flt Rls (34) |
| 50 | Mod Atk (35) |
| 51 | Mod Dcy (36) |
| 52 | Mod Sus (37) |
| 53 | Mod Rls (38) |
| 54 | Dist Type (39) |
| 55 | Dist Gain (40) |
| 56 | Dist Tone (41) |
| 57 | Dist Mix (42) |
| 58 | Mod Type (43) |
| 59 | Mod Rate (44) |
| 60 | Mod Depth (45) |
| 61 | Mod Mix (46) |
| 62 | Dly Type (47) |
| 63 | Dly Time (48) |
| 64 | Dly FB (49) |
| 65 | Dly Mix (50) |
| 66 | Rev Type (51) |
| 67 | Rev Time (52) |
| 68 | Rev Damp (53) |
| 69 | Rev Mix (54) |
| 70 | APitch:ADSR (55) |
| 71 | APitch:LFO1 (56) |
| 72 | APitch:LFO2 (57) |
| 73 | APitch:ENV (58) |
| 74 | AVol:ADSR (59) |
| 75 | AVol:LFO1 (60) |
| 76 | AVol:LFO2 (61) |
| 77 | AVol:ENV (62) |
| 78 | ASync:ADSR (63) |
| 79 | ASync:LFO1 (64) |
| 80 | ASync:LFO2 (65) |
| 81 | ASync:ENV (66) |
| 82 | AMorph:ADSR (67) |
| 83 | AMorph:LFO1 (68) |
| 84 | AMorph:LFO2 (69) |
| 85 | AMorph:ENV (70) |
| 86 | BPitch:ADSR (71) |
| 87 | BPitch:LFO1 (72) |
| 88 | BPitch:LFO2 (73) |
| 89 | BPitch:ENV (74) |
| 90 | BVol:ADSR (75) |
| 91 | BVol:LFO1 (76) |
| 92 | BVol:LFO2 (77) |
| 93 | BVol:ENV (78) |
| 94 | Filter:ADSR (79) |
| 95 | Filter:LFO1 (80) |
| 96 | Filter:LFO2 (81) |
| 97 | Filter:ENV (82) |
| 98 | Octave (83) |
| 99 | Chrom (84) |
| 100 | HNX (85) |
| 101 | Glide (86) |
| 102 | Footswitch (87) |

Not on a CC (ours or screen-only settings): Level (0), Clean Route, Track Mode, the ENV settings, delay and LFO
options, tuning, Byp Out, the encoders and their assigns, the banks and slots, and the BENT page.
