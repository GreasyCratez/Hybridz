// Hybridz.cpp - Hybridz: a polyphonic tracking synthesizer effect for standalone MPCs, modelled on the Bananana
// Effects QUIMERA pedal. Play a guitar, a bass, a voice or a sampled loop into it and it re-synthesizes what it hears.
//
// SPDX-License-Identifier: MIT
//
// Signal flow (src/hbz_engine.h does the work):
//
//   in L+R -> mono -> TRACKER (every 5 ms: FFT peaks -> fundamentals + harmonics, or a YIN pitch for MONO BASS)
//                         | notes (pitch, level, fundamental / harmonic)
//                         v
//              up to 8 VOICES: OSC A (HARDSYNC / MORPHING TABLE / SAMPLE) + OSC B -> drive / clip -> FILTER
//                         x AMP ADSR x the note's own level (note compressor: COMP)     (FILTER / MOD ADSR, LFO 1 / 2,
//                         |                                                              ENV follower -> MOD matrix)
//              clean route: MIX (at the end), FTR (into the filter), FX (into the FX), TRU (untouched)
//                         v
//              FX: DIST -> MOD -> DELAY -> REVERB  -> WET  (+ DRY)  x LEVEL  -> out L / R (mono, like the pedal)
//
// Threads: built the MoodRing 0.1.3 / Ghostz way. Hybridz never calls the host, never writes its own parameters and
// starts no threads. prepare()/reset() only raise a flag; the engine is reset at the start of the next block.
// The footswitch banks and the face encoders work like the pedal's: a recalled program, or an encoder's assigned
// target, plays until that control itself is moved (the "effective value" layer below, audio thread only).
//
// MIDI: the MPC gives effects no MIDI and drops plugin MIDI output (SDK host contract): no MIDI in, no MIDI out.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "hbz_engine.h"
#include "hbz_names.h"
#include "hbz_params.h"
#include "hbz_programs.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

using namespace hbp;

namespace {

std::vector<std::string> waveChoices(int n)
{
    std::vector<std::string> v;
    for (int i = 0; i < n; ++i) { char b[40]; std::snprintf(b, sizeof b, "%d %s", i + 1, hbn::kWaveNames[i]); v.push_back(b); }
    return v;
}

}  // namespace

class Hybridz : public mpc::Plugin
{
public:
    Hybridz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, 0.0f, 127.0f, def, "", 0)); };
        auto bip = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, -63.0f, 64.0f, def, "", 0)); };
        auto ch = [&](const char* id, const char* name, std::vector<std::string> c, int def) { addParam(choiceParam(id, name, std::move(c), def)); };
        const std::vector<std::string> lfoW = { "Sine", "Ramp Up", "Ramp Down", "Triangle", "Square", "S&H", "Random" };

        knob("level", "Level", 100);                 // ours: output level, square law, 100 = unity, 127 = +4.2 dB
        // LEVEL
        knob("sens", "Sens", 80);                    // tracker input sensitivity (how quiet a note it still hears)
        knob("comp", "Comp", 40);                    // note-level compressor: evens the notes, lengthens sustain
        knob("dry", "Dry", 0);                       // the clean input in the mix
        knob("wet", "Wet", 100);                     // the synth in the mix
        // OSC A
        ch("a_wave", "A Wave", waveChoices(100), 0); // 1 SAWTOOTH
        addParam(intParam("a_pitch", "A Pitch", -24, 24, 0));
        knob("a_vol", "A Vol", 110);
        addParam(floatParam("a_sync", "A Sync", 1.0f, 4.0f, 1.0f, "", 2));   // HARDSYNC: cycles per note period
        addParam(intParam("a_mrph", "A Morph", 1, 64, 1));                  // MORPHING TABLE: frame 1..64
        ch("a_play", "A Play", { "Fwd Loop", "Fwd Once", "Rev Loop", "Rev Once", "F>R Loop", "F>R Once", "R>F Loop",
                                 "R>F Once", "Rnd Loop", "Rnd Once" }, 0);  // SAMPLE play mode
        // OSC B
        ch("b_wave", "B Wave", waveChoices(20), 1);  // 2 SQUARE
        addParam(intParam("b_pitch", "B Pitch", -24, 24, -12));
        addParam(intParam("b_tune", "B Tune", -50, 50, 0));
        knob("b_vol", "B Vol", 0);
        // FILTER
        ch("f_type", "Flt Type", { "No Filter", "LPF 6dB", "LPF 12dB", "HPF 6dB", "HPF 12dB", "BPF 12dB", "M.LPF 12dB",
                                   "M.LPF 24dB", "Frmt Low", "Frmt Mid", "Frmt High" }, 7);
        knob("f_freq", "Freq", 84);
        knob("f_res", "Reso", 30);
        bip("f_adsr", "Flt ADSR", 20);
        ch("f_clip", "Clip", { "Soft", "Hard" }, 0);
        knob("f_drive", "Drive", 10);
        knob("f_ktrk", "Key Trk", 64);
        knob("f_mix", "Flt Mix", 127);
        // LFO
        ch("l1_wave", "LFO1 Wave", lfoW, 0);
        knob("l1_rate", "LFO1 Rate", 40);
        ch("l2_wave", "LFO2 Wave", lfoW, 5);
        knob("l2_rate", "LFO2 Rate", 60);
        // ADSR AMP / FILTER / MOD
        knob("amp_a", "Amp Atk", 0);   knob("amp_d", "Amp Dcy", 40);  knob("amp_s", "Amp Sus", 127); knob("amp_r", "Amp Rls", 24);
        knob("flt_a", "Flt Atk", 2);   knob("flt_d", "Flt Dcy", 50);  knob("flt_s", "Flt Sus", 40);  knob("flt_r", "Flt Rls", 30);
        knob("mod_a", "Mod Atk", 10);  knob("mod_d", "Mod Dcy", 60);  knob("mod_s", "Mod Sus", 60);  knob("mod_r", "Mod Rls", 30);
        // FX
        ch("dist_type", "Dist Type", { "Soft Clip", "Hard Clip", "Bitcrush" }, 0);
        knob("dist_gain", "Dist Gain", 30); knob("dist_tone", "Dist Tone", 64); knob("dist_mix", "Dist Mix", 0);
        ch("mfx_type", "Mod Type", { "Flanger", "Chorus", "Vibrato" }, 1);
        knob("mfx_rate", "Mod Rate", 30); knob("mfx_depth", "Mod Depth", 50); knob("mfx_mix", "Mod Mix", 0);
        ch("dly_type", "Dly Type", { "Digital", "Analog", "Reverse" }, 0);
        knob("dly_time", "Dly Time", 60); knob("dly_fb", "Dly FB", 40); knob("dly_mix", "Dly Mix", 0);
        ch("rev_type", "Rev Type", { "Warm", "Large", "Small", "Bright", "Tiny" }, 2);
        knob("rev_time", "Rev Time", 50); knob("rev_damp", "Rev Damp", 50); knob("rev_mix", "Rev Mix", 24);
        // MOD matrix: ADSR and ENV are bipolar (-63..+64), the LFOs 0..127 (the pedal's ranges)
        static const char* const kDst[7] = { "APitch", "AVol", "ASync", "AMorph", "BPitch", "BVol", "Filter" };
        static const char* const kDstId[7] = { "ap", "av", "as", "am", "bp", "bv", "ff" };
        static const char* const kSrc[4] = { "ADSR", "LFO1", "LFO2", "ENV" };
        static const char* const kSrcId[4] = { "adsr", "l1", "l2", "env" };
        static std::string mIds[28], mNames[28];
        for (int d = 0; d < 7; ++d)
            for (int s = 0; s < 4; ++s)
            {
                const int k = d * 4 + s;
                mIds[k] = std::string("m_") + kDstId[d] + "_" + kSrcId[s];
                mNames[k] = std::string(kDst[d]) + ":" + kSrc[s];
                if (s == 1 || s == 2) knob(mIds[k].c_str(), mNames[k].c_str(), 0);
                else bip(mIds[k].c_str(), mNames[k].c_str(), 0);
            }
        // TRACKER
        addParam(intParam("oct", "Octave", -2, 2, 0));
        ch("chrom", "Chrom", { "0%", "25%", "50%", "75%", "100%" }, 2);   // pitch quantize
        knob("hnx", "HNX", 24);                       // harmonic content: 0 cuts the harmonic voices
        knob("glide", "Glide", 0);
        // FOOTSWITCH
        ch("foot", "Footswitch", { "Bypass", "Left", "Center", "Right" }, 1);
        // sub-pages
        ch("route", "Clean Route", { "MIX", "FTR", "FX", "TRU" }, 0);
        ch("trkmode", "Track Mode", { "Full Range", "Gtr Fast", "Mono Bass" }, 0);
        knob("env_sens", "Env Sens", 64); knob("env_atk", "Env Atk", 10); knob("env_rls", "Env Rls", 40);
        addParam(boolParam("dly_sync", "Dly Sync", false));
        knob("dly_mdepth", "Dly Mod Dep", 0); knob("dly_mrate", "Dly Mod Rate", 30);
        addParam(boolParam("l1_sync", "LFO1 Sync", false)); knob("l1_idx", "LFO1 Idx", 0);
        addParam(boolParam("l2_sync", "LFO2 Sync", false)); knob("l2_idx", "LFO2 Idx", 0);
        addParam(intParam("tune_a4", "Tuning", 430, 450, 440, "Hz"));
        knob("jitter", "Jitter", 0);
        ch("scale_key", "Scale Key", { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" }, 0);
        ch("micro", "Micro Tuning", { "Equal", "P Maj", "P Min", "Pyth", "Werck", "Kirn", "Vallotti", "Mean", "Well" }, 0);
        ch("byp_out", "Byp Out", { "Thru", "Mute" }, 0);
        // the four face encoders and ENCODER ASSIGN
        knob("enc1", "Enc Red", 64); knob("enc2", "Enc Yellow", 64); knob("enc3", "Enc Green", 64); knob("enc4", "Enc Blue", 64);
        std::vector<std::string> dests = { "None" };
        for (int p = kFirstAssignable; p <= kLastAssignable; ++p) dests.push_back(param(p).name);
        const int defDest[4] = { kFFreq, kFRes, kHnx, kRevMix };
        const float defMin[4] = { 20, 0, 0, 0 }, defMax[4] = { 127, 110, 127, 127 };
        static const char* const kEid[4][3] = { { "e1_dest", "e1_min", "e1_max" }, { "e2_dest", "e2_min", "e2_max" },
                                                { "e3_dest", "e3_min", "e3_max" }, { "e4_dest", "e4_min", "e4_max" } };
        static const char* const kEnm[4][3] = { { "Red Dest", "Red Min", "Red Max" }, { "Yel Dest", "Yel Min", "Yel Max" },
                                                { "Grn Dest", "Grn Min", "Grn Max" }, { "Blu Dest", "Blu Min", "Blu Max" } };
        for (int e = 0; e < 4; ++e)
        {
            ch(kEid[e][0], kEnm[e][0], dests, defDest[e] - kFirstAssignable + 1);
            knob(kEid[e][1], kEnm[e][1], defMin[e]);
            knob(kEid[e][2], kEnm[e][2], defMax[e]);
        }
        // footswitch banks
        ch("bank", "Bank", { "A", "B", "C" }, 0);
        std::vector<std::string> progs;
        for (int i = 0; i < hbz::kNumPrograms; ++i) progs.push_back(hbz::programName(i));
        static const char* const kSlotId[9] = { "slot_al", "slot_ac", "slot_ar", "slot_bl", "slot_bc", "slot_br", "slot_cl", "slot_cc", "slot_cr" };
        static const char* const kSlotNm[9] = { "Slot A-L", "Slot A-C", "Slot A-R", "Slot B-L", "Slot B-C", "Slot B-R", "Slot C-L", "Slot C-C", "Slot C-R" };
        for (int s = 0; s < 9; ++s) ch(kSlotId[s], kSlotNm[s], progs, hbz::kDefaultSlot[s]);
        // BENT
        knob("b_slip", "Slip", 0);      // the tracker's peak picker slips octaves now and then
        knob("b_clock", "Clock", 0);    // the synth DAC's clock starved: the voices alias and grind
        knob("b_stuck", "Stuck", 0);    // the voice gates stick: notes ring on and pile up
        knob("b_spill", "Spill", 0);    // harmonic voices spill off their partials: stretched, bell-like
        knob("b_scan", "Scan", 0);      // the wave index slips: every note reads a neighbouring wave
        knob("b_cross", "Cross", 0);    // OSC B bleeds into OSC A's phase: FM cross-talk
        ch("b_tcap", "Track Cap", { "Stock", "Slow", "Jumpy" }, 0);   // the tracker's timing cap
        addParam(boolParam("b_bend", "Bend", false));                 // master: down = the stock pedal
        if (numParams() != kNumParams) mpc::log("Hybridz: parameter count mismatch");

        addPrograms();
        for (int i = 0; i < kNumParams; ++i) { eff_[i] = getNormalised(i); seen_[i] = eff_[i]; }
    }

    void prepare(double sampleRate, int maxBlockSize) override
    {
        (void)maxBlockSize;
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(true); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) audioReset();
        updateEffective();

        hbz::Settings s;
        fillSettings(s, ctx.transport);
        engine_.set(s);
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, ctx.numFrames);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[48];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        auto sec = [&](double t) {
            if (t < 0.001) std::snprintf(buf, sizeof buf, "0 ms");
            else if (t < 1.0) std::snprintf(buf, sizeof buf, "%d ms", (int)std::lround(t * 1000.0));
            else std::snprintf(buf, sizeof buf, "%.2f s", t);
            return std::string(buf);
        };
        switch (index)
        {
            case kLevel:
            {
                const float g = hbz::levelGain(v);
                if (g <= 0.0f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%+.1f dB", 20.0 * std::log10((double)g)); out = buf; return true;
            }
            case kAPitch: case kBPitch: std::snprintf(buf, sizeof buf, "%+d st", iv); out = buf; return true;
            case kBTune: std::snprintf(buf, sizeof buf, "%+d ct", iv); out = buf; return true;
            case kASync: std::snprintf(buf, sizeof buf, "x %.2f", (double)v); out = buf; return true;
            case kAMrph: std::snprintf(buf, sizeof buf, "%d / 64", iv); out = buf; return true;
            case kFFreq: case kDistTone:
            {
                const double hz = index == kFFreq ? hbz::cutoffHz(v) : hbz::toneHz(v);
                if (hz >= 1000.0) std::snprintf(buf, sizeof buf, "%.1f kHz", hz / 1000.0);
                else std::snprintf(buf, sizeof buf, "%d Hz", (int)std::lround(hz));
                out = buf; return true;
            }
            case kL1Rate: case kL2Rate:
            {
                const int si = index == kL1Rate ? kL1Sync : kL2Sync;
                if (getBool(si)) { out = hbz::kDivNames[hbz::divIndex(v)]; return true; }
                const double hz = hbz::lfoHz(v);
                std::snprintf(buf, sizeof buf, hz < 1.0 ? "%.2f Hz" : "%.1f Hz", hz); out = buf; return true;
            }
            case kAmpA: case kAmpD: case kAmpR: case kFltA: case kFltD: case kFltR: case kModA: case kModD: case kModR:
                out = sec(hbz::envSec(v)); return true;
            case kEnvAtk: case kEnvRls: out = sec(hbz::followSec(v)); return true;
            case kGlide: out = iv <= 0 ? "Off" : sec(hbz::glideSec(v)); return true;
            case kDlyTime:
                if (getBool(kDlySync) && getInt(kDlyType) != 2) { out = hbz::kDlyDivNames[hbz::divIndex(v)]; return true; }
                out = sec(hbz::delaySec(v)); return true;
            case kRevTime: out = sec(hbz::reverbSec(v)); return true;
            case kDlyMRate: case kMfxRate:
            {
                const double hz = hbz::modRateHz(v);
                std::snprintf(buf, sizeof buf, hz < 1.0 ? "%.2f Hz" : "%.1f Hz", hz); out = buf; return true;
            }
            case kOct: std::snprintf(buf, sizeof buf, "%+d oct", iv); out = buf; return true;
            case kDistGain:
                if (getInt(kDistType) == 2) { std::snprintf(buf, sizeof buf, "%d bit", hbz::crushBits(v)); out = buf; return true; }
                out = pct(v); return true;
            case kL1Idx: case kL2Idx: std::snprintf(buf, sizeof buf, "%d deg", (int)std::lround(v / 127.0f * 360.0f)); out = buf; return true;
            default: break;
        }
        if (index >= kMApAdsr && index <= kMFfEnv) { std::snprintf(buf, sizeof buf, "%+d", iv); out = buf; return true; }
        if (index == kFAdsr) { std::snprintf(buf, sizeof buf, "%+d", iv); out = buf; return true; }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Hybridz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('H', 'b', 'd', 'z');   // == "uid" in plugin.json
        i.version = 1020;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;   // the MPC drops plugin MIDI output and gives effects no MIDI (host contract)
        i.wantsMidi = false;
        i.tailSamples = 48000 * 4;   // releases, delay and reverb ring on
        return i;
    }

    // ----- effective values ------------------------------------------------------------------------------------
    // eff_ = what the engine plays. A control's own value, unless something took it over since that control last
    // moved: a footswitch recall (a whole program) or a face encoder (its assigned target). Moving the control itself
    // takes it back. Audio thread only.
    float eff(int i) const { return param(i).toPlain(eff_[i]); }
    int effInt(int i) const { return (int)std::lround(eff(i)); }
    bool effBool(int i) const { return eff(i) >= 0.5f; }

    static bool inProgram(int i)
    {
        // what a footswitch recall changes: the sound, not the footswitch, the banks, the encoders or their assigns
        return i != kFoot && i != kBank && !(i >= kSlotAL && i <= kSlotCR) && !(i >= kEnc1 && i <= kE4Max)
               && i != kBypOut && i != kLevel;
    }

    void updateEffective()
    {
        // 1) controls that moved take their own value back
        for (int i = 0; i < kNumParams; ++i)
        {
            const float cur = getNormalised(i);
            if (cur != seen_[i]) { seen_[i] = cur; eff_[i] = cur; }
        }
        // 2) the footswitch: a press (any change to L / C / R) recalls the program in that bank's slot
        const int foot = getInt(kFoot);
        if (foot != lastFoot_)
        {
            lastFoot_ = foot;
            if (foot >= 1 && foot <= 3)
            {
                const int slot = std::clamp(getInt(kBank), 0, 2) * 3 + (foot - 1);
                const int prog = std::clamp(getInt(kSlotAL + slot), 0, hbz::kNumPrograms - 1);
                recallProgram(prog);
            }
        }
        // 3) the face encoders: a turned encoder writes its target, from MIN to MAX
        for (int e = 0; e < 4; ++e)
        {
            const float en = getNormalised(kEnc1 + e);
            if (en == lastEnc_[e]) continue;
            lastEnc_[e] = en;
            const int dest = getInt(kE1Dest + e * 3);
            if (dest <= 0) continue;
            const int p = kFirstAssignable + dest - 1;
            if (p > kLastAssignable) continue;
            const float lo = get(kE1Min + e * 3) / 127.0f, hi = get(kE1Max + e * 3) / 127.0f;
            eff_[p] = std::clamp(lo + (hi - lo) * en, 0.0f, 1.0f);
        }
    }

    void recallProgram(int prog)
    {
        const std::vector<float>& v = programValues_[(size_t)prog];
        for (int i = 0; i < kNumParams; ++i)
            if (inProgram(i)) eff_[i] = param(i).toNormalised(v[(size_t)i]);
    }

    void audioReset()
    {
        engine_.reset();
        for (int i = 0; i < kNumParams; ++i) { eff_[i] = getNormalised(i); seen_[i] = eff_[i]; }
        lastFoot_ = getInt(kFoot);                       // a loaded footswitch position recalls nothing by itself
        for (int e = 0; e < 4; ++e) lastEnc_[e] = getNormalised(kEnc1 + e);
    }

    void fillSettings(hbz::Settings& s, const mpc::Transport& tr)
    {
        s.level = eff(kLevel);
        s.sens = eff(kSens); s.comp = eff(kComp); s.dry = eff(kDry); s.wet = eff(kWet);
        s.aWave = std::clamp(effInt(kAWave), 0, 99); s.aPitch = eff(kAPitch); s.aVol = eff(kAVol);
        s.aSync = eff(kASync); s.aMrph = eff(kAMrph); s.aPlay = std::clamp(effInt(kAPlay), 0, 9);
        s.bWave = std::clamp(effInt(kBWave), 0, 19); s.bPitch = eff(kBPitch); s.bTune = eff(kBTune); s.bVol = eff(kBVol);
        s.fType = std::clamp(effInt(kFType), 0, 10); s.fFreq = eff(kFFreq); s.fRes = eff(kFRes); s.fAdsr = eff(kFAdsr);
        s.fHard = effInt(kFClip) == 1; s.fDrive = eff(kFDrive); s.fKtrk = eff(kFKtrk); s.fMix = eff(kFMix);
        for (int k = 0; k < 2; ++k)
        {
            s.lfoWave[k] = std::clamp(effInt(k ? kL2Wave : kL1Wave), 0, 6);
            s.lfoRate[k] = eff(k ? kL2Rate : kL1Rate);
            s.lfoSync[k] = effBool(k ? kL2Sync : kL1Sync);
            s.lfoIdx[k] = eff(k ? kL2Idx : kL1Idx);
        }
        for (int e = 0; e < 3; ++e)
            for (int j = 0; j < 4; ++j) s.adsr[e][j] = eff(kAmpA + e * 4 + j);
        s.distType = effInt(kDistType); s.distGain = eff(kDistGain); s.distTone = eff(kDistTone); s.distMix = eff(kDistMix);
        s.mfxType = effInt(kMfxType); s.mfxRate = eff(kMfxRate); s.mfxDepth = eff(kMfxDepth); s.mfxMix = eff(kMfxMix);
        s.dlyType = effInt(kDlyType); s.dlyTime = eff(kDlyTime); s.dlyFb = eff(kDlyFb); s.dlyMix = eff(kDlyMix);
        s.dlySync = effBool(kDlySync); s.dlyMDepth = eff(kDlyMDepth); s.dlyMRate = eff(kDlyMRate);
        s.revType = effInt(kRevType); s.revTime = eff(kRevTime); s.revDamp = eff(kRevDamp); s.revMix = eff(kRevMix);
        for (int d = 0; d < kNumDest; ++d)
            for (int k = 0; k < 4; ++k) s.mod[d][k] = eff(modParam(d, k));
        s.oct = effInt(kOct); s.chrom = effInt(kChrom); s.hnx = eff(kHnx); s.glide = eff(kGlide);
        s.engage = getInt(kFoot) != 0;
        s.route = effInt(kRoute); s.trkMode = effInt(kTrkMode);
        s.envSens = eff(kEnvSens); s.envAtk = eff(kEnvAtk); s.envRls = eff(kEnvRls);
        s.a4 = eff(kTuneA4); s.jitter = eff(kJitter); s.scaleKey = effInt(kScaleKey); s.micro = effInt(kMicro);
        s.bypMute = getInt(kBypOut) == 1;
        s.bend = effBool(kBend);
        s.bSlip = eff(kBSlip); s.bClock = eff(kBClock); s.bStuck = eff(kBStuck); s.bSpill = eff(kBSpill);
        s.bScan = eff(kBScan); s.bCross = eff(kBCross); s.bTCap = effInt(kBTCap);
        s.bpm = (tr.valid && tr.tempoValid && tr.bpm > 20.0 && tr.bpm < 1000.0) ? tr.bpm : 0.0;
        s.ppq = (s.bpm > 0.0 && tr.playing && tr.ppqValid) ? tr.ppqPos : -1.0;
    }

    void addPrograms()
    {
        std::vector<float> def((size_t)numParams());
        for (int i = 0; i < numParams(); ++i) def[(size_t)i] = param(i).def;
        programValues_.clear();
        for (int p = 0; p < hbz::kNumPrograms; ++p)
        {
            std::vector<float> v = def;
            hbz::applyProgram(p, v);
            programValues_.push_back(v);
            addProgram(hbz::programName(p), v);
        }
    }

    hbz::Engine engine_;
    double fs_ = 48000.0;
    std::vector<std::vector<float>> programValues_;
    float eff_[kNumParams] = {};
    float seen_[kNumParams] = {};
    float lastEnc_[4] = {};
    int lastFoot_ = 1;
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Hybridz)
