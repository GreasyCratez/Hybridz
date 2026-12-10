// hbz_engine.h - Hybridz engine: tracker -> voices -> clean route -> FX -> out. Shared by the plugin and the tests.
//
// SPDX-License-Identifier: MIT
//
// Every number marked "our reading" is ours: the pedal's manual names the controls and some ranges, not the curves.
// docs/DESIGN.md lists them. Realtime: no allocation, locks or I/O in process(); buffers are sized in constructors.

#pragma once

#include "hbz_bank.h"
#include "hbz_dsp.h"
#include "hbz_fx.h"
#include "hbz_names.h"
#include "hbz_tracker.h"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace hbz {

// ---------------------------------------------------------------------------------------------------------------
// Value curves (our reading). Knobs are the pedal's 0..127.
inline float levelGain(float v) { const float x = v / 100.0f; return x * x; }               // 100 = unity, 127 = +4.2 dB
inline double cutoffHz(float v) { return 20.0 * std::pow(1000.0, v / 127.0); }               // 20 Hz .. 20 kHz
inline double toneHz(float v) { return 500.0 * std::pow(30.0, v / 127.0); }                  // 500 Hz .. 15 kHz
inline double lfoHz(float v) { return 0.05 * std::pow(400.0, v / 127.0); }                   // 0.05 .. 20 Hz
inline double envSec(float v) { return 0.001 * std::pow(10000.0, v / 127.0) - 0.001; }       // 0 .. 10 s
inline double followSec(float v) { return 0.001 * std::pow(1000.0, v / 127.0); }             // 1 ms .. 1 s
inline double glideSec(float v) { return 0.005 * std::pow(400.0, v / 127.0); }               // 5 ms .. 2 s
inline double delaySec(float v) { return 0.02 * std::pow(100.0, v / 127.0); }                // 20 ms .. 2 s
inline double reverbSec(float v) { return 0.3 * std::pow(40.0, v / 127.0); }                 // RT60 0.3 .. 12 s
inline double modRateHz(float v) { return 0.05 * std::pow(300.0, v / 127.0); }               // 0.05 .. 15 Hz
inline int crushBits(float v) { return std::clamp(16 - (int)std::lround(v / 127.0f * 14.0f), 2, 16); }
// synced LFO / delay: 9 note values
static const char* const kDivNames[9] = { "4 Bars", "2 Bars", "1 Bar", "1/2", "1/4", "1/4 T", "1/8", "1/8 T", "1/16" };
static const double kDivBeats[9] = { 16.0, 8.0, 4.0, 2.0, 1.0, 2.0 / 3.0, 0.5, 1.0 / 3.0, 0.25 };
static const char* const kDlyDivNames[9] = { "1/16", "1/8 T", "1/8", "1/8 D", "1/4 T", "1/4", "1/4 D", "1/2", "1 Bar" };
static const double kDlyDivBeats[9] = { 0.25, 1.0 / 3.0, 0.5, 0.75, 2.0 / 3.0, 1.0, 1.5, 2.0, 4.0 };
inline int divIndex(float v) { return std::clamp((int)(v / 127.0f * 8.999f), 0, 8); }

// Temperaments: cents from equal temperament for each degree above the scale key (our reading of the usual tables).
static const float kMicroCents[9][12] = {
    { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 },                                                       // Equal
    { 0, 11.7f, 3.9f, 15.6f, -13.7f, -2.0f, -9.8f, 2.0f, 13.7f, -15.6f, -3.9f, -11.7f },           // Pure major
    { 0, 11.7f, 3.9f, 15.6f, -13.7f, -2.0f, -9.8f, 2.0f, 13.7f, -15.6f, 17.6f, -11.7f },           // Pure minor
    { 0, -9.8f, 3.9f, -5.9f, 7.8f, -2.0f, 11.7f, 2.0f, -7.8f, 5.9f, -3.9f, 9.8f },                 // Pythagorean
    { 0, -9.8f, -7.8f, -5.9f, -9.8f, -2.0f, -11.7f, -3.9f, -7.8f, -11.7f, -3.9f, -7.8f },          // Werckmeister
    { 0, -9.8f, -6.8f, -5.9f, -13.7f, -2.0f, -9.8f, -3.4f, -7.8f, -10.3f, -3.9f, -11.7f },         // Kirnberger III
    { 0, -5.9f, -3.9f, -2.0f, -7.8f, 2.0f, -7.8f, -2.0f, -3.9f, -5.9f, 0.0f, -9.8f },              // Vallotti & Young
    { 0, -24.0f, -6.8f, 10.3f, -13.7f, 3.4f, -20.5f, -3.4f, -27.4f, -10.3f, 6.8f, -17.1f },        // 1/4-comma meantone
    { 0, -9.8f, -3.9f, -5.9f, -7.8f, -2.0f, -11.7f, -2.0f, -7.8f, -5.9f, -3.9f, -9.8f },           // Well-tempered
};

// ---------------------------------------------------------------------------------------------------------------
struct Settings
{
    float level = 100, sens = 80, comp = 40, dry = 0, wet = 100;
    int aWave = 0; float aPitch = 0, aVol = 110, aSync = 1, aMrph = 1; int aPlay = 0;
    int bWave = 1; float bPitch = -12, bTune = 0, bVol = 0;
    int fType = 7; float fFreq = 84, fRes = 30, fAdsr = 20; bool fHard = false; float fDrive = 10, fKtrk = 64, fMix = 127;
    int lfoWave[2] = { 0, 5 }; float lfoRate[2] = { 40, 60 }; bool lfoSync[2] = { false, false }; float lfoIdx[2] = { 0, 0 };
    float adsr[3][4] = { { 0, 40, 127, 24 }, { 2, 50, 40, 30 }, { 10, 60, 60, 30 } };
    int distType = 0; float distGain = 30, distTone = 64, distMix = 0;
    int mfxType = 1; float mfxRate = 30, mfxDepth = 50, mfxMix = 0;
    int dlyType = 0; float dlyTime = 60, dlyFb = 40, dlyMix = 0; bool dlySync = false; float dlyMDepth = 0, dlyMRate = 30;
    int revType = 2; float revTime = 50, revDamp = 50, revMix = 24;
    float mod[7][4] = {};
    int oct = 0, chrom = 2; float hnx = 24, glide = 0;
    bool engage = true;
    int route = 0, trkMode = 0;
    float envSens = 64, envAtk = 10, envRls = 40;
    float a4 = 440, jitter = 0; int scaleKey = 0, micro = 0;
    bool bypMute = false;
    bool bend = false; float bSlip = 0, bClock = 0, bStuck = 0, bSpill = 0, bScan = 0, bCross = 0; int bTCap = 0;
    double bpm = 0.0, ppq = -1.0;
};

constexpr int kVoices = 8;
constexpr int kCtl = 32;                 // control block (samples)
constexpr float kVoiceGain = 3.45f;       // tracked amplitude -> voice level (level-matched against the input)

// ---------------------------------------------------------------------------------------------------------------
struct Voice
{
    bool on = false, held = false, matched = false;
    int harm = 1, miss = 0, age = 0;
    float rawSemi = 60.0f, curSemi = 60.0f, slip = 0.0f, spill = 0.0f;
    int scan = 0;
    float ampTarget = 0.0f, ampSm = 0.0f, lastAmp = 0.0f;
    float jitPh = 0.0f, jitHz = 0.3f;
    // oscillators
    double pm = 0.0, ps = 0.0, pb = 0.0, spos = 1.0;
    int sdir = 1, sleg = 0; bool sdone = false;
    float prevA = 0.0f;       // 1-sample delay for the sync BLEP
    // per control block
    float dA = 0.0f, dS = 0.0f, dB = 0.0f, gA = 0.0f, gB = 0.0f, sampStep = 0.0f, frame = 0.0f;
    int lvA = 0, lvB = 0, wave = 0;
    // filter
    Svf svf, fmt[3];
    Ladder lad;
    OnePole op;
    float fmtGain = 1.0f;
    Adsr amp, flt, mod;
    Rng rng;
};

class Engine
{
public:
    Engine() : bank_(WaveBank::get()) {}

    void prepare(float fs)
    {
        fs_ = fs;
        trk_.prepare(fs);
        dist_.prepare(fs); mfx_.prepare(fs); dly_.prepare(fs); rev_.prepare(fs);
        envLp_.set(8000.0f, fs);
        reset();
    }

    void reset()
    {
        trk_.reset();
        for (Voice& v : voices_)
        {
            v = Voice();
            v.rng = Rng(0x1234567u + (uint32_t)(&v - voices_) * 7919u);
        }
        dist_.reset(); mfx_.reset(); dly_.reset(); rev_.reset();
        dryFlt_ = Voice();
        for (int k = 0; k < 2; ++k) { lfoPh_[k] = 0.0f; lfoHold_[k] = 0.0f; lfoA_[k] = 0.0f; lfoB_[k] = rng_.bi(); lfoVal_[k] = 0.0f; }
        env_ = 0.0f; envLp_.reset();
        engageGain_ = set_.engage ? 1.0f : 0.0f;
        dryG_ = wetG_ = levG_ = -1.0f;
        clockHold_ = 0.0f; clockCnt_ = 0;
        lastSemi_ = 60.0f;
        activeBefore_ = false;
    }

    void set(const Settings& s) { set_ = s; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        const Settings& s = set_;
        // block-rate gains, ramped across the block
        const float dryT = s.route == 3 ? 1.0f : levelGain(s.dry), wetT = levelGain(s.wet), levT = levelGain(s.level);
        if (dryG_ < 0.0f) { dryG_ = dryT; wetG_ = wetT; levG_ = levT; }
        const float engT = s.engage ? 1.0f : 0.0f;
        const float sens01 = s.sens / 127.0f;
        const float hopScale = s.bend ? (s.bTCap == 1 ? 8.0f : s.bTCap == 2 ? 0.5f : 1.0f) : 1.0f;
        // effects that change per block
        dist_.setTone((float)toneHz(s.distTone));
        rev_.set(std::clamp(s.revType, 0, 4), (float)reverbSec(s.revTime), s.revDamp / 127.0f);
        float dTime = (float)delaySec(s.dlyTime);
        if (s.dlySync && s.dlyType != 2 && s.bpm > 0.0) dTime = (float)(kDlyDivBeats[divIndex(s.dlyTime)] * 60.0 / s.bpm);
        const float envA = 1.0f - std::exp(-1.0f / ((float)followSec(s.envAtk) * fs_));
        const float envR = 1.0f - std::exp(-1.0f / ((float)followSec(s.envRls) * fs_));
        const float envGain = 4.0f * std::pow(10.0f, (s.envSens - 64.0f) / 64.0f);

        int done = 0;
        while (done < n)
        {
            const int m = std::min(kCtl, n - done);
            // ---- 1. tracker + envelope follower
            bool analysed = false;
            for (int i = 0; i < m; ++i)
            {
                const float x = 0.5f * (inL[done + i] + inR[done + i]);
                if (trk_.push(x, s.trkMode, sens01, hopScale)) analysed = true;
                const float r = std::fabs(envLp_.lp(x));
                env_ += (r - env_) * (r > env_ ? envA : envR);
            }
            if (analysed) assignNotes();
            envOut_ = std::clamp(env_ * envGain, 0.0f, 1.0f);
            // ---- 2. LFOs
            for (int k = 0; k < 2; ++k) lfoVal_[k] = advanceLfo(k, m);
            // ---- 3. voices
            for (int i = 0; i < m; ++i) bus_[i] = 0.0f;
            bool any = false;
            for (Voice& v : voices_)
            {
                if (!v.on) continue;
                any = true;
                controlVoice(v, m);
                renderVoice(v, bus_, m);
                if (!v.amp.active()) v.on = false;
            }
            activeBefore_ = any;
            // ---- 4. clean route, BENT clock, FX, mix
            const float dS = (dryT - dryG_) / (float)m, wS = (wetT - wetG_) / (float)m, lS = (levT - levG_) / (float)m;
            const float eS = (engT - engageGain_) / std::max(1.0f, 0.01f * fs_);
            const float g01 = s.distGain / 127.0f;
            const int bits = crushBits(s.distGain);
            const float mfxHz = (float)modRateHz(s.mfxRate), dlyModHz = (float)modRateHz(s.dlyMRate);
            for (int i = 0; i < m; ++i)
            {
                const int j = done + i;
                dryG_ += dS; wetG_ += wS; levG_ += lS;
                const float xl = inL[j], xr = inR[j], xm = 0.5f * (xl + xr);
                float y = bus_[i] * kVoiceGain;
                if (s.bend && s.bClock > 0.0f)
                {
                    const int hold = 1 + (int)(s.bClock / 127.0f * s.bClock / 127.0f * 23.0f);
                    if (++clockCnt_ >= hold) { clockCnt_ = 0; clockHold_ = y; }
                    y = clockHold_;
                    if (s.bClock > 64.0f) { const float q = 8.0f + 120.0f * (1.0f - s.bClock / 127.0f); y = std::floor(y * q + 0.5f) / q; }
                }
                if (s.route == 1) y += filterDry(xm * dryG_);                 // FTR: the clean signal into the filter
                else if (s.route == 2) y += xm * dryG_;                       // FX: into the effects
                y = dist_.tick(y, s.distType, g01, s.distMix / 127.0f, bits);
                y = mfx_.tick(y, s.mfxType, mfxHz, s.mfxDepth / 127.0f, s.mfxMix / 127.0f);
                y = dly_.tick(y, s.dlyType, dTime, s.dlyFb / 127.0f, s.dlyMix / 127.0f, s.dlyMDepth / 127.0f, dlyModHz);
                y = rev_.tick(y, s.revMix / 127.0f);
                y *= wetG_;
                float ol = y, orr = y;
                if (s.route == 0) { ol += xl * dryG_; orr += xr * dryG_; }   // MIX: at the end, in stereo
                else if (s.route == 3) { ol += xl; orr += xr; }              // TRU: untouched
                ol *= levG_; orr *= levG_;
                engageGain_ = std::clamp(engageGain_ + eS, 0.0f, 1.0f);
                const float byL = s.bypMute ? 0.0f : xl, byR = s.bypMute ? 0.0f : xr;
                outL[j] = byL + engageGain_ * (ol - byL);
                outR[j] = byR + engageGain_ * (orr - byR);
            }
            dryG_ = dryT; wetG_ = wetT; levG_ = levT;
            done += m;
        }
    }

    // test hooks
    int activeVoices() const { int c = 0; for (const Voice& v : voices_) c += v.on ? 1 : 0; return c; }
    const Tracker& tracker() const { return trk_; }
    float voiceHz(int i) const { return voices_[i].on ? 440.0f * semisToRatio(voices_[i].curSemi - 69.0f) : 0.0f; }
    bool voiceOn(int i) const { return voices_[i].on; }
    int voiceHarm(int i) const { return voices_[i].harm; }

private:
    // ---- notes ------------------------------------------------------------------------------------------------
    float quantize(float semi) const
    {
        const Settings& s = set_;
        const float q = std::clamp(s.chrom, 0, 4) * 0.25f;
        if (q <= 0.0f) return semi;
        const float refOff = 12.0f * std::log2(std::max(400.0f, s.a4) / 440.0f);
        const int micro = std::clamp(s.micro, 0, 8);
        const int n0 = (int)std::lround(semi - refOff);
        float best = semi, bestErr = 1e9f;
        for (int n = n0 - 1; n <= n0 + 1; ++n)
        {
            const int deg = ((n - s.scaleKey) % 12 + 12) % 12;
            const float g = (float)n + refOff + kMicroCents[micro][deg] * 0.01f;
            const float e = std::fabs(g - semi);
            if (e < bestErr) { bestErr = e; best = g; }
        }
        return semi + q * (best - semi);
    }

    void assignNotes()
    {
        const Settings& s = set_;
        const Tracker& t = trk_;
        const float hnx01 = s.hnx / 127.0f;
        const float c01 = s.comp / 127.0f;
        // desired notes: fundamentals (with the harmonic energy HNX does not voice folded in), then harmonics
        struct D { float semi, amp; int harm; };
        D want[kVoices];
        int nw = 0;
        const bool mono = s.trkMode == 2;
        for (int i = 0; i < t.numNotes && nw < kVoices; ++i)
        {
            const TNote& tn = t.notes[i];
            if (tn.harm != 1) continue;
            float e = tn.amp * tn.amp;
            for (int j = 0; j < t.numNotes; ++j)
                if (t.notes[j].harm > 1 && t.notes[j].parent == i) e += (1.0f - hnx01) * t.notes[j].amp * t.notes[j].amp;
            want[nw++] = { 69.0f + 12.0f * std::log2(tn.hz / 440.0f), std::sqrt(e), 1 };
            if (mono) break;
        }
        const int nFund = nw;
        if (!mono && hnx01 > 0.0f)
        {
            // the loudest harmonics take the voices that are left
            for (int pass = 0; pass < Tracker::kMaxNotes && nw < kVoices; ++pass)
            {
                int bi = -1; float ba = 0.0f;
                for (int j = 0; j < t.numNotes; ++j)
                {
                    const TNote& tn = t.notes[j];
                    if (tn.harm <= 1 || tn.amp <= ba) continue;
                    bool taken = false;
                    for (int k = nFund; k < nw; ++k)
                        if (std::fabs(want[k].semi - (69.0f + 12.0f * std::log2(tn.hz / 440.0f))) < 0.01f) taken = true;
                    if (!taken) { ba = tn.amp; bi = j; }
                }
                if (bi < 0) break;
                want[nw++] = { 69.0f + 12.0f * std::log2(t.notes[bi].hz / 440.0f), t.notes[bi].amp * hnx01, t.notes[bi].harm };
            }
        }
        // the note compressor: levels pulled towards -12 dBFS, the more the higher COMP
        const float cexp = 1.0f - 0.75f * c01, cref = std::pow(0.25f, 0.75f * c01);
        for (int k = 0; k < nw; ++k) want[k].amp = std::pow(std::max(want[k].amp, 1e-6f), cexp) * cref;

        for (Voice& v : voices_) v.matched = false;
        for (int k = 0; k < nw; ++k)
        {
            const D& d = want[k];
            const bool fund = d.harm == 1;
            const float tol = mono ? 30.0f : fund ? 0.8f : 0.6f;
            Voice* best = nullptr; float be = tol;
            for (Voice& v : voices_)
            {
                if (!v.on || !v.held || v.matched || (v.harm == 1) != fund) continue;
                const float e = std::fabs(v.rawSemi - d.semi);
                if (e < be) { be = e; best = &v; }
            }
            if (best)
            {
                best->rawSemi = d.semi; best->ampTarget = d.amp; best->miss = 0; best->matched = true; best->harm = d.harm;
                if (t.onset && d.amp > best->lastAmp * 1.8f) { best->amp.gateOn(); best->flt.gateOn(); best->mod.gateOn(); }
                best->lastAmp = d.amp;
                continue;
            }
            Voice* v = allocVoice(fund);
            if (!v) continue;
            startVoice(*v, d.semi, d.amp, d.harm);
        }
        // notes that went away: released after a few silent frames (longer with COMP; much longer when Stuck)
        float holdFrames = 3.0f + c01 * 8.0f;
        if (s.bend) holdFrames += s.bStuck / 127.0f * 120.0f;
        for (Voice& v : voices_)
        {
            if (!v.on || !v.held || v.matched) continue;
            v.ampTarget *= 0.88f;
            if (++v.miss >= (int)holdFrames) { v.held = false; v.amp.gateOff(); v.flt.gateOff(); v.mod.gateOff(); }
        }
    }

    Voice* allocVoice(bool fund)
    {
        Voice* pick = nullptr;
        for (Voice& v : voices_) if (!v.on) return &v;
        float lo = 1e9f;
        for (Voice& v : voices_) if (!v.held && v.amp.v < lo) { lo = v.amp.v; pick = &v; }   // quietest release
        if (pick) return pick;
        if (!fund) return nullptr;
        lo = 1e9f;
        for (Voice& v : voices_) if (v.harm > 1 && v.ampTarget < lo) { lo = v.ampTarget; pick = &v; }   // a harmonic voice
        return pick;
    }

    void startVoice(Voice& v, float semi, float amp, int harm)
    {
        const Settings& s = set_;
        const bool fromIdle = !v.on;
        if (!activeBefore_ && activeVoices() == 0)
            for (int k = 0; k < 2; ++k) if (!s.lfoSync[k] || s.bpm <= 0.0) lfoPh_[k] = s.lfoIdx[k] / 127.0f;   // LFO start index
        v.on = true; v.held = true; v.matched = true; v.miss = 0; v.harm = harm; v.age = 0;
        v.rawSemi = semi;
        v.curSemi = (s.glide > 0.0f) ? lastSemi_ : semi;
        v.ampTarget = amp; v.ampSm = amp; v.lastAmp = amp;
        v.slip = 0.0f; v.spill = 0.0f; v.scan = 0;
        if (s.bend)
        {
            if (v.rng.uni() < s.bSlip / 127.0f * 0.45f) v.slip = v.rng.uni() < 0.5f ? -12.0f : 12.0f;
            if (harm > 1) v.spill = s.bSpill / 127.0f * 1.2f * (float)(harm - 1);
            if (s.bScan > 0.0f) v.scan = (int)std::lround(v.rng.bi() * (1.0f + s.bScan / 127.0f * 9.0f));
        }
        v.jitHz = 0.15f + 0.4f * v.rng.uni(); v.jitPh = v.rng.uni();
        v.pm = 0.0; v.ps = 0.0; v.pb = 0.0; v.prevA = 0.0f;
        v.sdone = false; v.sleg = 0;
        const int play = std::clamp(s.aPlay, 0, 9);
        bool rev = play == 2 || play == 3 || play == 6 || play == 7;
        if (play >= 8) rev = v.rng.uni() < 0.5f;
        v.sdir = rev ? -1 : 1;
        v.spos = -1.0;   // set on the first control block, when the sample is known
        if (fromIdle) { v.svf.reset(); v.lad.reset(); v.op.reset(); for (auto& f : v.fmt) f.reset(); }
        v.amp.gateOn(); v.flt.gateOn(); v.mod.gateOn();
        if (fromIdle) { v.amp.v = 0.0f; v.flt.v = 0.0f; v.mod.v = 0.0f; }
        lastSemi_ = semi;
    }

    // ---- modulation ---------------------------------------------------------------------------------------------
    float advanceLfo(int k, int m)
    {
        const Settings& s = set_;
        const int w = std::clamp(s.lfoWave[k], 0, 6);
        double hz = lfoHz(s.lfoRate[k]);
        const bool sync = s.lfoSync[k] && s.bpm > 0.0 && w != 6;
        float prev = lfoPh_[k];
        if (sync)
        {
            const double beats = kDivBeats[divIndex(s.lfoRate[k])];
            hz = s.bpm / 60.0 / beats;
            if (s.ppq >= 0.0)
            {
                double p = s.ppq / beats + s.lfoIdx[k] / 127.0;
                lfoPh_[k] = (float)(p - std::floor(p));
            }
            else lfoPh_[k] += (float)(hz * m / fs_);
        }
        else lfoPh_[k] += (float)(hz * m / fs_);
        bool wrapped = false;
        if (lfoPh_[k] >= 1.0f) { lfoPh_[k] -= std::floor(lfoPh_[k]); wrapped = true; }
        if (sync && lfoPh_[k] < prev) wrapped = true;
        const float p = lfoPh_[k];
        if (wrapped) { lfoHold_[k] = rng_.bi(); lfoA_[k] = lfoB_[k]; lfoB_[k] = rng_.bi(); }
        switch (w)
        {
            case 0: return std::sin(2.0f * kPi * p);
            case 1: return 2.0f * p - 1.0f;
            case 2: return 1.0f - 2.0f * p;
            case 3: return p < 0.5f ? 4.0f * p - 1.0f : 3.0f - 4.0f * p;
            case 4: return p < 0.5f ? 1.0f : -1.0f;
            case 5: return lfoHold_[k];
            default: { const float c = 0.5f - 0.5f * std::cos(kPi * p); return lfoA_[k] + c * (lfoB_[k] - lfoA_[k]); }
        }
    }

    // amount of mod destination d for a voice whose MOD ADSR is at madsr. ADSR / ENV: -63..+64, LFO: 0..127.
    inline float modSum(int d, float madsr) const
    {
        const float* a = set_.mod[d];
        return a[0] / 64.0f * madsr + a[1] / 127.0f * lfoVal_[0] + a[2] / 127.0f * lfoVal_[1] + a[3] / 64.0f * envOut_;
    }

    // ---- one voice ----------------------------------------------------------------------------------------------
    void controlVoice(Voice& v, int m)
    {
        const Settings& s = set_;
        // envelopes (AMP runs per sample in render; FILTER and MOD at control rate)
        v.amp.set((float)envSec(s.adsr[0][0]), (float)envSec(s.adsr[0][1]), s.adsr[0][2] / 127.0f, (float)envSec(s.adsr[0][3]) * stuckRel(), fs_);
        v.flt.set((float)envSec(s.adsr[1][0]), (float)envSec(s.adsr[1][1]), s.adsr[1][2] / 127.0f, (float)envSec(s.adsr[1][3]), fs_);
        v.mod.set((float)envSec(s.adsr[2][0]), (float)envSec(s.adsr[2][1]), s.adsr[2][2] / 127.0f, (float)envSec(s.adsr[2][3]), fs_);
        const float fenv = v.flt.tickN(m), menv = v.mod.tickN(m);
        // pitch: tracked (quantized, octave, slip) with glide; jitter wobble
        const float target = quantize(v.rawSemi) + 12.0f * (float)std::clamp(s.oct, -2, 2) + v.slip;
        float gt = s.glide > 0.0f ? (float)glideSec(s.glide) : 0.004f;
        if (s.bend && s.bTCap == 1) gt = std::max(gt, 0.08f);
        v.curSemi += (target - v.curSemi) * (1.0f - std::exp(-(float)m / (gt * fs_)));
        float semi = v.curSemi;
        if (s.jitter > 0.0f)
        {
            v.jitPh += v.jitHz * (float)m / fs_; if (v.jitPh >= 1.0f) v.jitPh -= 1.0f;
            semi += s.jitter / 127.0f * 0.35f * std::sin(2.0f * kPi * v.jitPh);
        }
        if (s.bend && s.bTCap == 2) semi += v.rng.bi() * 0.25f;
        const float spillRatio = v.spill > 0.0f ? 1.0f + v.spill * 0.05f : 1.0f;
        // amp smoothing towards the tracked level
        v.ampSm += (v.ampTarget - v.ampSm) * (1.0f - std::exp(-(float)m / (0.006f * fs_)));
        // OSC A
        int wave = std::clamp(s.aWave, 0, 99);
        if (v.scan != 0)
        {
            const int grp = hbn::waveGroup(wave);
            static const int lo[5] = { 0, 20, 50, 80, 90 }, hi[5] = { 19, 49, 79, 89, 99 };
            wave = std::clamp(wave + v.scan, lo[grp], hi[grp]);
        }
        v.wave = wave;
        const float pitchA = semi + s.aPitch + modSum(0, menv) * 12.0f;
        const float fA = 440.0f * semisToRatio(pitchA - 69.0f) * spillRatio;
        v.dA = std::clamp(fA / fs_, 0.0f, 0.45f);
        v.gA = s.aVol / 127.0f * std::clamp(1.0f + modSum(1, menv), 0.0f, 2.0f);
        const int grp = hbn::waveGroup(wave);
        if (grp == hbn::kGBasic)
        {
            const float sync = std::clamp(s.aSync + modSum(2, menv) * 3.0f, 1.0f, 4.0f);
            v.dS = v.dA * sync;
            v.lvA = bank_.basic[wave].levelFor(v.dS);
        }
        else if (grp == hbn::kGTable || grp == hbn::kGUserTable)
        {
            const Table& tb = bank_.tables[grp == hbn::kGTable ? wave - 20 : 30 + wave - 80];
            v.frame = std::clamp(s.aMrph - 1.0f + modSum(3, menv) * 63.0f, 0.0f, 63.0f);
            v.lvA = tb.frame[0].levelFor(v.dA);
        }
        else
        {
            const Sample& sm = bank_.samples[grp == hbn::kGSample ? wave - 50 : 30 + wave - 90];
            if (sm.valid)
            {
                v.sampStep = (float)(fA / sm.rootHz * sm.rate / fs_);
                const double end = (double)(sm.d.size() - 3);
                if (v.spos < 0.0) v.spos = v.sdir > 0 ? 1.0 : end;
            }
        }
        // OSC B
        const int bw = std::clamp(s.bWave, 0, 19);
        const float pitchB = semi + s.bPitch + s.bTune * 0.01f + modSum(4, menv) * 12.0f;
        v.dB = std::clamp(440.0f * semisToRatio(pitchB - 69.0f) * spillRatio / fs_, 0.0f, 0.45f);
        v.lvB = bank_.basic[bw].levelFor(v.dB);
        v.gB = s.bVol / 127.0f * std::clamp(1.0f + modSum(5, menv), 0.0f, 2.0f);
        // FILTER: FREQ + key track + FILTER ADSR + mod, in semitones
        const float noteHz = 440.0f * semisToRatio(semi - 69.0f);
        float fsemi = 12.0f * std::log2((float)cutoffHz(s.fFreq))
                    + s.fKtrk / 127.0f * 12.0f * std::log2(noteHz / 261.63f)
                    + s.fAdsr / 64.0f * fenv * 72.0f + modSum(6, menv) * 72.0f;
        setFilter(v, fsemi);
    }

    float stuckRel() const { return set_.bend ? 1.0f + set_.bStuck / 127.0f * 30.0f : 1.0f; }

    void setFilter(Voice& v, float fsemi)
    {
        const Settings& s = set_;
        const float fc = std::clamp(std::exp2(fsemi / 12.0f), 16.0f, 0.45f * fs_);
        const float res01 = s.fRes / 127.0f;
        switch (s.fType)
        {
            case 1: case 3: v.op.set(fc, fs_); break;
            case 2: case 4: case 5: v.svf.set(fc, fs_, 0.5f + res01 * res01 * 18.0f); break;
            case 6: case 7: v.lad.set(fc, fs_, res01); break;
            case 8: case 9: case 10:
            {
                // formant: FREQ walks the vowels U O A E I; LOW / MID / HIGH = voice size (our reading)
                static const float F[5][3] = { { 300, 870, 2240 }, { 500, 900, 2400 }, { 730, 1090, 2440 }, { 530, 1840, 2480 }, { 270, 2290, 3010 } };
                static const float kScale[3] = { 1.0f, 1.17f, 1.38f };
                const float pos = std::clamp((fsemi - 12.0f * std::log2(20.0f)) / 120.0f, 0.0f, 1.0f) * 4.0f;
                const int a = std::min(3, (int)pos); const float t = pos - (float)a;
                const float q = 4.0f + res01 * 16.0f;
                for (int k = 0; k < 3; ++k)
                {
                    const float f = (F[a][k] + t * (F[a + 1][k] - F[a][k])) * kScale[s.fType - 8];
                    v.fmt[k].set(f, fs_, q * (k == 0 ? 0.7f : 1.0f));
                }
                v.fmtGain = 1.2f + 0.15f * q;
                break;
            }
            default: break;
        }
    }

    inline float runFilter(Voice& v, float x) const
    {
        float b, h;
        switch (set_.fType)
        {
            case 1: return v.op.lp(x);
            case 2: return v.svf.tick(x, b, h);
            case 3: return v.op.hp(x);
            case 4: v.svf.tick(x, b, h); return h;
            case 5: v.svf.tick(x, b, h); return b * v.svf.k;
            case 6: return v.lad.tick(x, false);
            case 7: return v.lad.tick(x, true);
            case 8: case 9: case 10:
            {
                float s = 0.0f;
                static const float kW[3] = { 1.0f, 0.7f, 0.45f };
                for (int k = 0; k < 3; ++k) { v.fmt[k].tick(x, b, h); s += b * v.fmt[k].k * kW[k]; }
                return s * v.fmtGain * 1.2f;
            }
            default: return x;
        }
    }

    inline float readSample(const Sample& sm, double pos) const
    {
        const int n = (int)sm.d.size();
        int i = (int)pos;
        const float f = (float)(pos - i);
        i = std::clamp(i, 1, n - 3);
        const float y0 = sm.d[(size_t)(i - 1)], y1 = sm.d[(size_t)i], y2 = sm.d[(size_t)(i + 1)], y3 = sm.d[(size_t)(i + 2)];
        const float c1 = 0.5f * (y2 - y0), c2 = y0 - 2.5f * y1 + 2.0f * y2 - 0.5f * y3, c3 = 0.5f * (y3 - y0) + 1.5f * (y1 - y2);
        return ((c3 * f + c2) * f + c1) * f + y1;
    }

    void renderVoice(Voice& v, float* bus, int m)
    {
        const Settings& s = set_;
        const int grp = hbn::waveGroup(v.wave);
        const Cycle& cb = bank_.basic[std::clamp(s.bWave, 0, 19)];
        const float drive = 1.0f + (s.fDrive / 127.0f) * (s.fDrive / 127.0f) * 14.0f;
        const float driveComp = 1.0f / (0.8f + 0.2f * std::sqrt(drive));
        const float fmix = s.fMix / 127.0f;
        const float cross = s.bend ? s.bCross / 127.0f * 0.35f : 0.0f;
        const float a0 = v.ampSm;
        const Sample* sm = nullptr;
        const Table* tb = nullptr;
        if (grp == hbn::kGSample || grp == hbn::kGUserSample)
        {
            sm = &bank_.samples[grp == hbn::kGSample ? v.wave - 50 : 30 + v.wave - 90];
            if (!sm->valid) sm = nullptr;
        }
        else if (grp != hbn::kGBasic) tb = &bank_.tables[grp == hbn::kGTable ? v.wave - 20 : 30 + v.wave - 80];
        const int f0 = (int)v.frame, f1 = std::min(63, f0 + 1);
        const float ft = v.frame - (float)f0;
        const int play = std::clamp(s.aPlay, 0, 9);
        const bool once = (play & 1) != 0;
        for (int i = 0; i < m; ++i)
        {
            // OSC B first (it can cross-modulate A)
            v.pb += v.dB; if (v.pb >= 1.0) v.pb -= 1.0;
            const float ob = cb.read(v.lvB, v.pb);
            float oa = 0.0f;
            if (grp == hbn::kGBasic)
            {
                const Cycle& ca = bank_.basic[v.wave];
                v.pm += v.dA;
                v.ps += v.dS;
                float outPrev = v.prevA;
                if (v.pm >= 1.0)
                {
                    v.pm -= 1.0;
                    const double t = v.dA > 0.0f ? v.pm / v.dA : 0.0;          // samples since the master wrapped
                    const double psAt = v.ps - t * v.dS;                         // slave phase at the reset
                    const double psNew = t * v.dS;
                    const float jump = ca.read(v.lvA, psNew - std::floor(psNew)) - ca.read(v.lvA, psAt - std::floor(psAt));
                    v.ps = psNew;
                    const float d = (float)t;                                    // 0..1
                    outPrev += 0.5f * (1.0f - d) * (1.0f - d) * jump;            // polyBLEP, sample before
                    v.prevA = ca.read(v.lvA, v.ps - std::floor(v.ps) + cross * ob) - 0.5f * d * d * jump;   // sample after
                }
                else
                {
                    if (v.ps >= 1.0) v.ps -= std::floor(v.ps);
                    double ph = v.ps + cross * ob; ph -= std::floor(ph);
                    v.prevA = ca.read(v.lvA, ph);
                }
                oa = outPrev;
            }
            else if (tb)
            {
                v.pm += v.dA; if (v.pm >= 1.0) v.pm -= 1.0;
                double ph = v.pm + cross * ob; ph -= std::floor(ph);
                const float x0 = tb->frame[f0].read(v.lvA, ph), x1 = tb->frame[f1].read(v.lvA, ph);
                oa = x0 + ft * (x1 - x0);
            }
            else if (sm && !v.sdone)
            {
                oa = readSample(*sm, v.spos) * sm->gain;
                v.spos += v.sdir * (double)v.sampStep;
                const double end = (double)(sm->d.size() - 3);
                if (v.spos >= end || v.spos < 1.0)
                {
                    const bool atEnd = v.spos >= end;
                    if (play <= 1 || (play <= 3))
                    {
                        // one direction: loop wraps, once stops
                        if (once) v.sdone = true;
                        else v.spos = atEnd ? 1.0 : end - 0.001;
                    }
                    else if (play <= 7)
                    {
                        // ping-pong: loop forever, once = there and back
                        ++v.sleg;
                        if (once && v.sleg >= 2) v.sdone = true;
                        v.sdir = -v.sdir;
                        v.spos = atEnd ? end - 0.001 : 1.0;
                    }
                    else
                    {
                        if (once) v.sdone = true;
                        v.sdir = v.rng.uni() < 0.5f ? -1 : 1;
                        v.spos = v.sdir > 0 ? 1.0 : end - 0.001;
                    }
                }
            }
            float x = oa * v.gA + ob * v.gB;
            // FILTER OPTION: drive into the clipper, then the filter, then MIX (post-filter / unfiltered)
            const float xd = (s.fHard ? hardClip(x * drive) : fastTanh(x * drive)) * driveComp;
            const float y = runFilter(v, xd);
            const float out = xd + fmix * (y - xd);
            const float ampEnv = v.amp.tick();
            bus[i] += out * ampEnv * (a0 + (v.ampSm - a0) * (float)i / (float)m);
        }
        ++v.age;
    }

    // FTR clean route: the clean signal through a filter set like the voices' (no key track, no FILTER ADSR)
    float filterDry(float x)
    {
        if (++dryCtl_ >= kCtl)
        {
            dryCtl_ = 0;
            setFilter(dryFlt_, 12.0f * std::log2((float)cutoffHz(set_.fFreq)) + modSum(6, 0.0f) * 72.0f);
        }
        const float drive = 1.0f + (set_.fDrive / 127.0f) * (set_.fDrive / 127.0f) * 14.0f;
        const float xd = (set_.fHard ? hardClip(x * drive) : fastTanh(x * drive)) / (0.8f + 0.2f * std::sqrt(drive));
        return xd + set_.fMix / 127.0f * (runFilter(dryFlt_, xd) - xd);
    }

    const WaveBank& bank_;
    Settings set_;
    Tracker trk_;
    Voice voices_[kVoices];
    Voice dryFlt_;
    int dryCtl_ = kCtl;
    Dist dist_;
    ModFx mfx_;
    Delay dly_;
    Reverb rev_;
    OnePole envLp_;
    Rng rng_{ 0xC0FFEEu };
    float fs_ = 48000.0f;
    float bus_[kCtl] = {};
    float lfoPh_[2] = {}, lfoHold_[2] = {}, lfoA_[2] = {}, lfoB_[2] = {}, lfoVal_[2] = {};
    float env_ = 0.0f, envOut_ = 0.0f;
    float engageGain_ = 1.0f, dryG_ = -1.0f, wetG_ = -1.0f, levG_ = -1.0f;
    float clockHold_ = 0.0f; int clockCnt_ = 0;
    float lastSemi_ = 60.0f;
    bool activeBefore_ = false;
};

}  // namespace hbz
