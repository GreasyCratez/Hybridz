// hbz_names.h - Hybridz choice lists and display names, shared by the plugin, the programs and the tests.
//
// SPDX-License-Identifier: MIT
//
// Wave names follow the pedal's wave list (manual 6-1), except where a name is the maker's own word (41 is ours,
// "CRATEZ"). The sounds behind them are ours, drawn by tools/make_content.py; none comes from the pedal.

#pragma once

namespace hbn {

// OSC A WAVE 1..100 (index 0 = wave 1). OSC B uses 1..20.
static const char* const kWaveNames[100] = {
    // 1-20 HARDSYNC / OSC B
    "SAWTOOTH", "SQUARE", "TRIANGLE", "SINE", "PULSE 25%", "PULSE 12.5%", "GAME1", "GAME2", "GAME3", "GAME4",
    "GAME5", "ORGAN1", "ORGAN2", "ORGAN3", "E.PIANO", "DULL SQUARE", "AH", "EH", "FRACTAL", "BIT NOISE",
    // 21-50 MORPHING TABLE
    "BASIC", "PWM", "FM", "QUANTIZE", "SAW 5TH", "BEAT SAW", "BEAT PULSE", "FEEDBACK", "FOLDING", "FILTER",
    "DIST FILTER", "ACID", "EVIL FILTER", "MAJOR", "CHORDS", "ORGAN", "BIT HARM", "METALIC", "AI", "CRATEZ",
    "JAW HARP", "DIDGERIDOO", "THROAT", "ROBO", "GAME ARP1", "GAME ARP2", "CRUSH", "NOISE ZOOM", "NOISE SH", "NOISE MIX",
    // 51-80 SAMPLE
    "PIANO", "E.PIANO R", "KALIMBA", "SITAR", "CHIME", "TUBULAR BELLS", "PIZZ STR", "TREM STR", "ANGKLUNG", "GLASS FRICTION",
    "BOWED VIBRA", "OCARINA", "BASSOON", "DIDGERIDOO", "TAPE VIOLIN", "TAPE CELLO", "TAPE STRINGS", "TAPE FLUTE", "TAPE WINDS", "TAPE CHOIR",
    "MELLOW", "VOX FA", "KICK 808", "RES NOISE", "DELAY OSC", "CHORD Q", "BOUND", "RANDOM MALLET", "PHRASE", "WATER CHIME",
    // 81-90 USER TABLE, 91-100 USER SAMPLE
    "USER TABLE 1", "USER TABLE 2", "USER TABLE 3", "USER TABLE 4", "USER TABLE 5",
    "USER TABLE 6", "USER TABLE 7", "USER TABLE 8", "USER TABLE 9", "USER TABLE 10",
    "USER SAMPLE 1", "USER SAMPLE 2", "USER SAMPLE 3", "USER SAMPLE 4", "USER SAMPLE 5",
    "USER SAMPLE 6", "USER SAMPLE 7", "USER SAMPLE 8", "USER SAMPLE 9", "USER SAMPLE 10",
};

// Wave groups (0-based wave index)
enum WaveGroup { kGBasic, kGTable, kGSample, kGUserTable, kGUserSample };
inline int waveGroup(int w)
{
    if (w < 20) return kGBasic;
    if (w < 50) return kGTable;
    if (w < 80) return kGSample;
    if (w < 90) return kGUserTable;
    return kGUserSample;
}

}  // namespace hbn
