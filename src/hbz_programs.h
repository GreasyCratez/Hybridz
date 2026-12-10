// hbz_programs.h - Hybridz factory programs: our own sounds and names, one family per corner of the pedal (bass,
// lead, pad, game, formant, sample, texture, sequence, noise) and five "Bent: ..." programs. The pedal's own 128
// presets are not copied.
//
// SPDX-License-Identifier: MIT
//
// Values are plain parameter values: knobs 0..127, choices by index (A Wave n = index n - 1), MOD amounts in the
// pedal's ranges. Program 0 "Init" = the parameter defaults: an engaged saw lead with a little reverb (the MPC Sample
// plays it with six knobs, footswitch already on Left).

#pragma once

#include "hbz_params.h"

#include <initializer_list>
#include <vector>

namespace hbz {

struct KV { int p; float v; };
struct ProgramDef { const char* name; std::initializer_list<KV> kv; };

using namespace hbp;

// A Wave indices (wave number - 1)
enum W
{
    wSaw = 0, wSquare = 1, wTri = 2, wSine = 3, wGame1 = 6, wGame2 = 7, wGame3 = 8, wGame4 = 9, wOrgan1 = 11, wOrgan3 = 13,
    wBitNoise = 19,
    tBasic = 20, tFeedback = 27, tAcid = 31, tMetalic = 37, tDidge = 41, tThroat = 42, tGameArp2 = 45, tNoiseSh = 48,
    sEPiano = 51, sKalimba = 52, sSitar = 53, sChime = 54, sBowedVibra = 60, sTapeStrings = 66, sTapeChoir = 69,
    sKick = 72, sRandomMallet = 77, sWaterChime = 79,
};

static const ProgramDef kPrograms[] = {
    { "Init", {} },
    // ---- bass (play it on guitar: an octave down)
    { "Butter Sub", { { kOct, -1 }, { kBVol, 70 }, { kGlide, 40 }, { kFFreq, 60 }, { kFRes, 20 }, { kFAdsr, 30 }, { kFltD, 50 },
                      { kFltS, 30 }, { kHnx, 0 }, { kRevMix, 0 } } },
    { "Rubber Funk", { { kAWave, wSquare }, { kOct, -1 }, { kFType, 6 }, { kFFreq, 40 }, { kFRes, 70 }, { kFAdsr, 50 }, { kFltA, 0 },
                       { kFltD, 35 }, { kFltS, 10 }, { kAmpR, 10 }, { kHnx, 0 }, { kRevMix, 0 }, { kComp, 70 } } },
    { "Acid Crate", { { kAWave, tAcid }, { kOct, -1 }, { kMAmAdsr, 50 }, { kModD, 55 }, { kModS, 10 }, { kFFreq, 50 }, { kFRes, 95 },
                      { kFAdsr, 40 }, { kDistGain, 50 }, { kDistMix, 60 }, { kGlide, 25 }, { kHnx, 0 }, { kRevMix, 0 }, { kWet, 85 } } },
    { "Kick Drum Bass", { { kAWave, sKick }, { kAPlay, 0 }, { kOct, -1 }, { kFType, 0 }, { kAmpR, 30 }, { kHnx, 0 }, { kRevMix, 0 }, { kWet, 85 } } },
    { "Fuzz Floor", { { kTrkMode, 2 }, { kOct, -1 }, { kBVol, 80 }, { kDistType, 1 }, { kDistGain, 70 }, { kDistMix, 70 },
                      { kFFreq, 70 }, { kRevMix, 0 }, { kWet, 100 } } },
    // ---- lead
    { "Cartoon Lead", { { kAWave, wTri }, { kBVol, 40 }, { kBPitch, 0 }, { kBTune, 7 }, { kFType, 2 }, { kFFreq, 90 }, { kFRes, 40 },
                        { kFAdsr, 25 }, { kMfxMix, 40 }, { kDlyMix, 25 }, { kDlyTime, 55 }, { kDlyFb, 35 }, { kRevMix, 30 },
                        { kGlide, 15 }, { kHnx, 30 } } },
    { "Razor Sync", { { kASync, 2.5f }, { kMAsAdsr, 50 }, { kModA, 0 }, { kModD, 70 }, { kModS, 30 }, { kDistGain, 40 },
                      { kDistMix, 40 }, { kFFreq, 100 }, { kFRes, 25 }, { kRevMix, 20 }, { kWet, 88 } } },
    { "Glass Triangle", { { kAWave, wTri }, { kBWave, wTri }, { kBPitch, 7 }, { kBVol, 60 }, { kFType, 1 }, { kFFreq, 100 },
                          { kRevMix, 40 }, { kRevTime, 70 }, { kMfxMix, 30 }, { kHnx, 50 } , { kWet, 92 } } },
    { "Fifth Edge", { { kBWave, wSaw }, { kBPitch, 7 }, { kBVol, 80 }, { kDistGain, 60 }, { kDistMix, 50 }, { kFFreq, 75 }, { kFRes, 60 },
                      { kFAdsr, 30 }, { kDlyMix, 30 }, { kWet, 85 } } },
    { "Organ Loft", { { kAWave, wOrgan1 }, { kBWave, wOrgan3 }, { kBPitch, 12 }, { kBVol, 50 }, { kFType, 0 }, { kMfxType, 2 },
                      { kMfxRate, 50 }, { kMfxDepth, 40 }, { kMfxMix, 100 }, { kRevType, 1 }, { kRevMix, 40 }, { kAmpA, 5 },
                      { kAmpR, 40 }, { kChrom, 4 }, { kHnx, 0 } } },
    { "Bit Grinder", { { kAWave, wGame3 }, { kDistType, 2 }, { kDistGain, 90 }, { kDistMix, 80 }, { kFType, 0 }, { kHnx, 60 } } },
    { "Didge Howl", { { kAWave, tDidge }, { kAMrph, 20 }, { kMAmL1, 60 }, { kL1Rate, 30 }, { kDistGain, 60 }, { kDistMix, 50 },
                      { kFFreq, 70 }, { kFRes, 50 }, { kOct, -1 }, { kHnx, 0 }, { kWet, 90 } } },
    // ---- pad
    { "Mellow Haze", { { kBWave, wSaw }, { kBPitch, 0 }, { kBTune, 8 }, { kBVol, 90 }, { kAmpA, 70 }, { kAmpR, 75 }, { kFFreq, 70 },
                       { kFRes, 10 }, { kMfxMix, 60 }, { kRevType, 1 }, { kRevMix, 55 }, { kRevTime, 85 }, { kHnx, 40 }, { kComp, 90 } } },
    { "Breathing Swell", { { kAWave, tBasic }, { kAMrph, 24 }, { kMAmL1, 50 }, { kL1Rate, 20 }, { kAmpA, 85 }, { kAmpR, 80 },
                           { kFType, 2 }, { kFFreq, 80 }, { kMFfL1, 20 }, { kRevType, 0 }, { kRevMix, 60 }, { kRevTime, 90 } , { kWet, 88 } } },
    { "Fifth Drift", { { kAWave, wTri }, { kBWave, wSine }, { kBPitch, 7 }, { kBVol, 80 }, { kAmpA, 60 }, { kAmpR, 70 }, { kMfxMix, 70 },
                       { kRevType, 1 }, { kRevMix, 50 }, { kJitter, 40 }, { kHnx, 60 } } },
    { "Tape Dream", { { kAWave, sTapeStrings }, { kAmpA, 40 }, { kAmpR, 60 }, { kFType, 1 }, { kFFreq, 85 }, { kMfxType, 2 },
                      { kMfxDepth, 20 }, { kMfxRate, 25 }, { kMfxMix, 100 }, { kRevType, 0 }, { kRevMix, 45 }, { kWet, 127 } } },
    { "Metal Mist", { { kAWave, tMetalic }, { kAMrph, 16 }, { kMAmL1, 70 }, { kL1Wave, 3 }, { kL1Rate, 25 }, { kAmpA, 50 },
                      { kAmpR, 70 }, { kRevType, 1 }, { kRevMix, 60 }, { kDlyType, 1 }, { kDlyMix, 35 } } },
    // ---- game
    { "Pixel Bass", { { kAWave, wGame1 }, { kBWave, wGame4 }, { kBPitch, -12 }, { kBVol, 80 }, { kOct, -1 }, { kFType, 0 },
                      { kChrom, 4 }, { kRevMix, 0 }, { kHnx, 0 } , { kWet, 80 } } },
    { "Coin Pickup", { { kAWave, wGame2 }, { kMApAdsr, 12 }, { kModA, 0 }, { kModD, 20 }, { kModS, 0 }, { kFType, 0 }, { kChrom, 4 },
                       { kDlyMix, 30 }, { kDlyFb, 30 }, { kDlyTime, 40 }, { kHnx, 0 } } },
    { "Chip Harmony", { { kAWave, tGameArp2 }, { kAMrph, 32 }, { kMAmL1, 127 }, { kL1Wave, 1 }, { kL1Rate, 75 }, { kFType, 0 },
                        { kChrom, 4 }, { kRevMix, 30 }, { kHnx, 0 } , { kWet, 80 } } },
    // ---- formant
    { "Talking Box", { { kFType, 9 }, { kFFreq, 64 }, { kFRes, 60 }, { kFAdsr, 0 }, { kMFfEnv, 35 }, { kEnvSens, 70 }, { kHnx, 20 }, { kWet, 90 } } },
    { "Ghost Choir", { { kAWave, 16 }, { kBWave, 17 }, { kBVol, 60 }, { kBTune, 9 }, { kBPitch, 0 }, { kFType, 8 }, { kFFreq, 70 }, { kFAdsr, 0 },
                       { kAmpA, 40 }, { kAmpR, 70 }, { kMfxMix, 70 }, { kRevType, 1 }, { kRevMix, 70 }, { kHnx, 30 } } },
    { "Meow Lead", { { kAWave, wSaw }, { kFType, 10 }, { kFFreq, 50 }, { kFRes, 50 }, { kFAdsr, 40 }, { kFltA, 22 }, { kFltD, 45 },
                     { kFltS, 20 }, { kRevMix, 20 }, { kHnx, 0 }, { kWet, 105 } } },
    { "Throat Drone", { { kAWave, tThroat }, { kAMrph, 20 }, { kMAmL1, 40 }, { kL1Rate, 18 }, { kFType, 8 }, { kFFreq, 50 },
                        { kFAdsr, 0 }, { kOct, -1 }, { kRevType, 0 }, { kRevMix, 50 } } },
    // ---- sample
    { "Rose Keys", { { kAWave, sEPiano }, { kAPlay, 4 }, { kAmpR, 50 }, { kMfxMix, 40 }, { kMfxRate, 20 }, { kRevMix, 35 }, { kHnx, 0 },
                     { kFType, 0 }, { kWet, 95 } } },
    { "Reel Strings", { { kAWave, sTapeStrings }, { kAmpA, 30 }, { kAmpR, 60 }, { kRevMix, 40 }, { kFType, 1 }, { kFFreq, 95 } } },
    { "Mirror Sitar", { { kAWave, sSitar }, { kAPlay, 4 }, { kBWave, wTri }, { kBVol, 127 }, { kBPitch, -12 }, { kRevMix, 50 }, { kDlyMix, 20 }, { kFType, 0 }, { kHnx, 0 }, { kWet, 72 }, { kRevType, 1 } } },
    { "Kalimba Drops", { { kAWave, sKalimba }, { kAPlay, 0 }, { kDlyTime, 50 }, { kDlyFb, 50 }, { kDlyMix, 35 }, { kRevMix, 40 },
                         { kFType, 0 }, { kHnx, 0 }, { kWet, 88 } } },
    { "Bowed Ice", { { kAWave, sBowedVibra }, { kBWave, wSine }, { kBVol, 70 }, { kBPitch, 12 }, { kAmpA, 20 }, { kAmpR, 70 },
                     { kRevType, 1 }, { kRevMix, 55 }, { kMfxMix, 30 }, { kFType, 0 }, { kWet, 115 } } },
    // ---- texture
    { "Reverse Chimes", { { kAWave, sWaterChime }, { kAPlay, 3 }, { kDlyType, 2 }, { kDlyTime, 70 }, { kDlyFb, 40 }, { kDlyMix, 50 },
                          { kRevType, 1 }, { kRevMix, 60 }, { kFType, 0 }, { kHnx, 0 } } },
    { "Random Mallets", { { kAWave, sRandomMallet }, { kAPlay, 8 }, { kDlyType, 1 }, { kDlyMix, 40 }, { kRevMix, 50 }, { kFType, 0 },
                          { kHnx, 0 } } },
    { "Galaxy Dust", { { kAWave, sChime }, { kAPlay, 9 }, { kBWave, wSine }, { kBVol, 40 }, { kBPitch, 12 }, { kRevType, 1 },
                       { kRevTime, 120 }, { kRevMix, 75 }, { kDlyMix, 40 }, { kFType, 0 }, { kHnx, 20 }, { kWet, 80 } } },
    // ---- sequence-like (sample & hold)
    { "S&H Robot", { { kAWave, wSquare }, { kFFreq, 60 }, { kFRes, 80 }, { kFAdsr, 0 }, { kMFfL2, 70 }, { kL2Rate, 75 }, { kChrom, 4 },
                     { kDlyMix, 30 }, { kHnx, 0 } } },
    { "Acid Echo Seq", { { kAWave, tAcid }, { kMAmL2, 60 }, { kL2Rate, 70 }, { kFFreq, 55 }, { kFRes, 100 }, { kMFfL2, 60 },
                         { kDlyFb, 60 }, { kDlyMix, 40 }, { kDistGain, 40 }, { kDistMix, 40 }, { kHnx, 0 }, { kWet, 90 } } },
    // ---- noise
    { "Static Storm", { { kAWave, tNoiseSh }, { kAMrph, 32 }, { kMAmL1, 90 }, { kL1Wave, 6 }, { kL1Rate, 60 }, { kDistType, 2 },
                        { kDistGain, 100 }, { kDistMix, 60 }, { kRevType, 1 }, { kRevMix, 60 }, { kHnx, 80 } } },
    { "Feedback Ghost", { { kAWave, tFeedback }, { kMAmEnv, 60 }, { kDistGain, 90 }, { kDistMix, 60 }, { kDlyType, 1 }, { kDlyFb, 100 },
                          { kDlyMix, 40 }, { kRevMix, 50 }, { kWet, 80 } } },
    // ---- the BENT page
    { "Bent: Octave Slips", { { kBend, 1 }, { kBSlip, 80 }, { kDlyMix, 30 }, { kRevMix, 30 } } },
    { "Bent: Starved Clock", { { kBend, 1 }, { kBClock, 90 }, { kAWave, wSquare }, { kFType, 2 }, { kFFreq, 110 } } },
    { "Bent: Stuck Drone", { { kBend, 1 }, { kBStuck, 90 }, { kAmpA, 40 }, { kAmpR, 80 }, { kRevType, 1 }, { kRevMix, 60 }, { kWet, 115 } } },
    { "Bent: Wave Scanner", { { kBend, 1 }, { kBScan, 100 }, { kBCross, 50 }, { kAWave, tBasic }, { kAMrph, 30 }, { kBVol, 50 } } },
    { "Bent: Jumpy Tracker", { { kBend, 1 }, { kBTCap, 2 }, { kBSpill, 90 }, { kHnx, 100 }, { kRevMix, 40 } } },
};

constexpr int kNumPrograms = (int)(sizeof(kPrograms) / sizeof(kPrograms[0]));
// footswitch slots A-L .. C-R (program indices)
static const int kDefaultSlot[9] = { 6, 1, 13, 7, 21, 26, 18, 30, 35 };

inline const char* programName(int i) { return kPrograms[i].name; }
inline void applyProgram(int i, std::vector<float>& v)
{
    for (const KV& x : kPrograms[i].kv) v[(size_t)x.p] = x.v;
}

}  // namespace hbz
