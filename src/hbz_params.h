// hbz_params.h - Hybridz parameter list: the pedal's own CC chart order, then its sub-pages, then ours, then BENT.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append, after BENT.
//
// Order: param 0 is our Level (the host nudges parameter 0 on every load). Then every control of the pedal's MIDI CC
// list, in CC order (15 SENS .. 102 FOOTSWITCH), so the CC chart in docs/CC-MAP.md reads straight down this file.
// Then the settings the pedal keeps on sub-pages (pressing an encoder: clean route, tracking mode, delay / LFO sync
// options, the ENV page, TUNING), the four face encoders with their ENCODER ASSIGN, the footswitch banks, and BENT.
//
// Values are the pedal's own ranges where its manual gives one (PITCH -24..+24, TUNE -50..+50 cents, SYNC 1..4,
// MRPH 1..64, MOD amounts -63..+64 / 0..127, OCT -2..+2, CHROM 0..100 % in 25 % steps); every other knob is 0..127.

#pragma once

namespace hbp {

enum P
{
    kLevel,                                                     // ours: output level (100 = unity)
    // LEVEL page (CC 15-18)
    kSens, kComp, kDry, kWet,
    // OSC A (CC 19-24): WAVE 1-100 (1-20 HARDSYNC, 21-50 MORPHING, 51-80 SAMPLE, 81-90 USER TABLE, 91-100 USER SAMPLE)
    kAWave, kAPitch, kAVol, kASync, kAMrph, kAPlay,
    // OSC B (CC 25-28): WAVE 1-20
    kBWave, kBPitch, kBTune, kBVol,
    // FILTER CONTROL + FILTER OPTION (CC 29-37; the pedal skips CC 32)
    kFType, kFFreq, kFRes, kFAdsr, kFClip, kFDrive, kFKtrk, kFMix,
    // LFO (CC 38-41)
    kL1Wave, kL1Rate, kL2Wave, kL2Rate,
    // ADSR AMP / FILTER / MOD (CC 42-53)
    kAmpA, kAmpD, kAmpS, kAmpR,
    kFltA, kFltD, kFltS, kFltR,
    kModA, kModD, kModS, kModR,
    // FX: DIST / MOD / DELAY / REVERB (CC 54-69)
    kDistType, kDistGain, kDistTone, kDistMix,
    kMfxType, kMfxRate, kMfxDepth, kMfxMix,
    kDlyType, kDlyTime, kDlyFb, kDlyMix,
    kRevType, kRevTime, kRevDamp, kRevMix,
    // MOD matrix (CC 70-97): 7 destinations x ADSR / LFO1 / LFO2 / ENV
    kMApAdsr, kMApL1, kMApL2, kMApEnv,                          // OSC A PITCH
    kMAvAdsr, kMAvL1, kMAvL2, kMAvEnv,                          // OSC A VOL
    kMAsAdsr, kMAsL1, kMAsL2, kMAsEnv,                          // OSC A SYNC
    kMAmAdsr, kMAmL1, kMAmL2, kMAmEnv,                          // OSC A MRPH
    kMBpAdsr, kMBpL1, kMBpL2, kMBpEnv,                          // OSC B PITCH
    kMBvAdsr, kMBvL1, kMBvL2, kMBvEnv,                          // OSC B VOL
    kMFfAdsr, kMFfL1, kMFfL2, kMFfEnv,                          // FILTER FREQ
    // TRACKER (CC 98-101)
    kOct, kChrom, kHnx, kGlide,
    // FOOTSWITCH (CC 102): 0 bypass, 1 / 2 / 3 = Left / Center / Right
    kFoot,
    // --- the pedal's sub-pages (no CC) -------------------------------------------------------------------------
    kRoute,                                                     // LEVEL > DRY press: clean route MIX / FTR / FX / TRU
    kTrkMode,                                                   // TRACKER > HNX press: FULL RANGE / GTR FAST / MONO BASS
    kEnvSens, kEnvAtk, kEnvRls,                                 // ENV page (its MIDI SENS needs MIDI: not here)
    kDlySync, kDlyMDepth, kDlyMRate,                            // DELAY > TIME press
    kL1Sync, kL1Idx, kL2Sync, kL2Idx,                           // LFO > RATE press
    kTuneA4, kJitter, kScaleKey, kMicro,                        // UTIL > TUNING
    kBypOut,                                                    // UTIL > GLOBAL: BYP WET OUT
    // --- the four face encoders (the Scope screen's ENCODER ASSIGN) ---------------------------------------------
    kEnc1, kEnc2, kEnc3, kEnc4,                                 // red, yellow, green, blue
    kE1Dest, kE1Min, kE1Max,
    kE2Dest, kE2Min, kE2Max,
    kE3Dest, kE3Min, kE3Max,
    kE4Dest, kE4Min, kE4Max,
    // --- footswitch banks: 3 banks x L / C / R, each a factory program ------------------------------------------
    kBank,
    kSlotAL, kSlotAC, kSlotAR, kSlotBL, kSlotBC, kSlotBR, kSlotCL, kSlotCC, kSlotCR,
    // --- BENT page: circuit bends on the tracker / synth board, all inert while Bend is down ---------------------
    kBSlip, kBClock, kBStuck, kBSpill, kBScan, kBCross, kBTCap, kBend,
    kNumParams
};

// Parameters an encoder can be assigned to: the pedal's CC list (SENS .. GLIDE, minus the footswitch) = 1 .. kGlide.
constexpr int kFirstAssignable = kSens;
constexpr int kLastAssignable = kGlide;

// MIDI CC per parameter on the real pedal (-1 = none). From the maker's online manual, 8-2 CC List.
inline int pedalCC(int p)
{
    if (p >= kSens && p <= kFRes) return 15 + (p - kSens);       // 15..31
    if (p >= kFAdsr && p <= kGlide) return 33 + (p - kFAdsr);    // 33..101 (CC 32 is skipped)
    if (p == kFoot) return 102;
    return -1;
}

// Mod-matrix helpers: destination d (0..6), source s (0 ADSR, 1 LFO1, 2 LFO2, 3 ENV)
enum ModDest { kDApitch, kDAvol, kDAsync, kDAmrph, kDBpitch, kDBvol, kDFilter, kNumDest };
inline int modParam(int d, int s) { return kMApAdsr + d * 4 + s; }

}  // namespace hbp
