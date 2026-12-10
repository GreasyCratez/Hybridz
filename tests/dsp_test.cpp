// dsp_test.cpp - Hybridz engine tests: the tracker finds the notes, the synth plays them, nothing blows up.
//
// SPDX-License-Identifier: MIT
//
// Built and run by tools/run_tests.py (native, from build/; the wave bank is read from the project's Content/).

#include "hbz_engine.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace hbz;

static int g_fail = 0;
#define CHECK(cond, ...) do { if (!(cond)) { std::printf("FAIL: "); std::printf(__VA_ARGS__); std::printf("\n"); ++g_fail; } \
                              else { std::printf("ok:   "); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float kFs = 48000.0f;

// a plucked, harmonic-rich tone (like a guitar string): partials 1/n, decaying
static void addTone(std::vector<float>& x, float hz, float amp, int harmonics = 6, float decay = 0.0f, size_t start = 0)
{
    for (size_t i = start; i < x.size(); ++i)
    {
        const float t = (float)(i - start) / kFs;
        const float env = decay > 0.0f ? std::exp(-t / decay) : 1.0f;
        float s = 0.0f;
        for (int h = 1; h <= harmonics; ++h) s += std::sin(2.0f * kPi * hz * h * t) / (float)h;
        x[i] += amp * env * s * 0.6f;
    }
}

static void run(Engine& e, const std::vector<float>& in, std::vector<float>& outL, std::vector<float>& outR, int block = 256)
{
    outL.assign(in.size(), 0.0f); outR.assign(in.size(), 0.0f);
    for (size_t i = 0; i < in.size(); i += (size_t)block)
    {
        const int n = (int)std::min((size_t)block, in.size() - i);
        e.process(&in[i], &in[i], &outL[i], &outR[i], n);
    }
}

static float rms(const std::vector<float>& x, size_t a, size_t b)
{
    double s = 0.0; for (size_t i = a; i < b; ++i) s += (double)x[i] * x[i];
    return (float)std::sqrt(s / (double)(b - a));
}

static float centsOff(float hz, float ref) { return 1200.0f * std::log2(hz / ref); }

// the fundamentals the engine is playing (voices with harm == 1)
static int fundVoices(const Engine& e, float* hz, int max)
{
    int n = 0;
    for (int i = 0; i < kVoices && n < max; ++i) if (e.voiceOn(i) && e.voiceHarm(i) == 1) hz[n++] = e.voiceHz(i);
    return n;
}

int main()
{
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    const WaveBank& bank = WaveBank::get();
    CHECK(bank.missing == 0, "wave bank: every factory wave / table / sample loaded (%d missing)", bank.missing);

    Engine e;
    e.prepare(kFs);
    std::vector<float> L, R;

    // ---- 1. one note: tracked and played in tune (CHROM 0 %: the raw pitch)
    {
        Settings s; s.chrom = 0; s.hnx = 0; s.revMix = 0;
        e.set(s); e.reset();
        std::vector<float> in((size_t)(0.6f * kFs), 0.0f);
        addTone(in, 220.0f, 0.3f);
        run(e, in, L, R);
        float hz[8]; const int n = fundVoices(e, hz, 8);
        CHECK(n == 1, "single note: one fundamental voice (%d)", n);
        if (n >= 1) CHECK(std::fabs(centsOff(hz[0], 220.0f)) < 12.0f, "single note: 220 Hz played at %.2f Hz (%+.1f ct)", hz[0], centsOff(hz[0], 220.0f));
        const float ri = rms(in, in.size() / 2, in.size()), ro = rms(L, L.size() / 2, L.size());
        const float db = 20.0f * std::log10(ro / ri);
        CHECK(db > -3.0f && db < 3.0f, "single note: level %.1f dB against the input", db);
    }
    // ---- 2. a triad: three fundamentals
    {
        Settings s; s.chrom = 4; s.hnx = 0; s.revMix = 0;
        e.set(s); e.reset();
        std::vector<float> in((size_t)(0.6f * kFs), 0.0f);
        const float notes[3] = { 130.81f, 164.81f, 196.00f };
        for (float f : notes) addTone(in, f, 0.15f);
        run(e, in, L, R);
        float hz[8]; const int n = fundVoices(e, hz, 8);
        int found = 0;
        for (float f : notes) for (int k = 0; k < n; ++k) if (std::fabs(centsOff(hz[k], f)) < 30.0f) { ++found; break; }
        CHECK(found == 3 && n <= 4, "triad C3 E3 G3: %d of 3 found among %d fundamentals", found, n);
    }
    // ---- 3. HNX: harmonic voices appear
    {
        Settings s; s.hnx = 127; s.revMix = 0;
        e.set(s); e.reset();
        std::vector<float> in((size_t)(0.5f * kFs), 0.0f);
        addTone(in, 146.83f, 0.3f);
        run(e, in, L, R);
        CHECK(e.activeVoices() >= 3, "HNX 127: %d voices for one rich note (fundamental + harmonics)", e.activeVoices());
    }
    // ---- 4. MONO BASS: E1
    {
        Settings s; s.trkMode = 2; s.chrom = 0; s.revMix = 0;
        e.set(s); e.reset();
        std::vector<float> in((size_t)(0.6f * kFs), 0.0f);
        addTone(in, 41.2f, 0.4f, 8);
        run(e, in, L, R);
        float hz[8]; const int n = fundVoices(e, hz, 8);
        CHECK(n == 1 && std::fabs(centsOff(hz[0], 41.2f)) < 20.0f, "mono bass: E1 41.2 Hz played at %.2f Hz", n ? hz[0] : 0.0f);
    }
    // ---- 5. GTR FAST answers within 40 ms
    {
        Settings s; s.trkMode = 1; s.revMix = 0;
        e.set(s); e.reset();
        std::vector<float> in((size_t)(0.3f * kFs), 0.0f);
        addTone(in, 329.63f, 0.3f, 6, 0.0f, (size_t)(0.1f * kFs));

        {
            std::vector<float> o((size_t)in.size()), o2((size_t)in.size());
            size_t first = 0;
            for (size_t i = 0; i < in.size(); i += 64)
            {
                e.process(&in[i], &in[i], &o[i], &o2[i], 64);
                if (!first && e.activeVoices() > 0) first = i + 64;
            }
            const float ms = first ? ((float)first / kFs - 0.1f) * 1000.0f : 999.0f;
            CHECK(ms < 40.0f, "gtr fast: a note is voiced %.1f ms after it starts", ms);
        }
    }
    // ---- 6. silence in, silence out
    {
        Settings s; e.set(s); e.reset();
        std::vector<float> in((size_t)(1.0f * kFs), 0.0f);
        run(e, in, L, R);
        CHECK(e.activeVoices() == 0 && rms(L, 0, L.size()) < 1e-6f, "silence: no voices, no output");
    }
    // ---- 7. every wave, every filter, every play mode, every FX type: finite and audible
    {
        std::vector<float> in((size_t)(0.35f * kFs), 0.0f);
        addTone(in, 196.0f, 0.3f);
        int bad = 0, quiet = 0;
        for (int w = 0; w < 100; ++w)
        {
            Settings s; s.aWave = w; s.revMix = 0; s.aPlay = w % 10; s.fType = w % 11; s.aMrph = 1 + (w * 7) % 64; s.aSync = 1.0f + (w % 4);
            e.set(s); e.reset(); run(e, in, L, R);
            const float r = rms(L, L.size() / 2, L.size());
            if (!std::isfinite(r) || r > 2.0f) ++bad;
            if (r < 1e-4f && w < 80 && (s.aPlay & 1) == 0) { ++quiet; std::printf("  quiet: wave %d filter %d play %d rms %.6f\n", w + 1, s.fType, s.aPlay, r); }
        }
        CHECK(bad == 0, "100 waves x filters: all finite (%d bad)", bad);
        CHECK(quiet == 0, "factory waves 1-80: all audible (%d quiet)", quiet);
        for (int t = 0; t < 5; ++t)
        {
            Settings s; s.distType = t % 3; s.distMix = 127; s.distGain = 90; s.mfxType = t % 3; s.mfxMix = 100;
            s.dlyType = t % 3; s.dlyMix = 80; s.dlyFb = 120; s.revType = t; s.revMix = 127; s.revTime = 127;
            e.set(s); e.reset(); run(e, in, L, R);
            const float r = rms(L, 0, L.size());
            CHECK(std::isfinite(r) && r < 2.0f && r > 1e-4f, "FX set %d: finite and audible (rms %.3f)", t, r);
        }
    }
    // ---- 8. bypass is the input, exactly (after the 10 ms fade)
    {
        Settings s; s.engage = false; e.set(s); e.reset();
        std::vector<float> in((size_t)(0.2f * kFs), 0.0f);
        addTone(in, 300.0f, 0.3f);
        run(e, in, L, R);
        float md = 0.0f; for (size_t i = 0; i < in.size(); ++i) md = std::max(md, std::fabs(L[i] - in[i]));
        CHECK(md == 0.0f, "bypass: output == input (max diff %g)", md);
    }
    // ---- 9. Bend down: the bends do nothing, bit for bit
    {
        std::vector<float> in((size_t)(0.5f * kFs), 0.0f);
        addTone(in, 220.0f, 0.3f); addTone(in, 330.0f, 0.2f);
        Settings a; a.hnx = 80;
        Settings b = a; b.bSlip = 127; b.bClock = 127; b.bStuck = 127; b.bSpill = 127; b.bScan = 127; b.bCross = 127; b.bTCap = 2;
        e.set(a); e.reset(); run(e, in, L, R); std::vector<float> A = L;
        e.set(b); e.reset(); run(e, in, L, R);
        float md = 0.0f; for (size_t i = 0; i < in.size(); ++i) md = std::max(md, std::fabs(L[i] - A[i]));
        CHECK(md == 0.0f, "Bend off: bit-identical with every bend at max (max diff %g)", md);
        b.bend = true; e.set(b); e.reset(); run(e, in, L, R);
        md = 0.0f; for (size_t i = 0; i < in.size(); ++i) md = std::max(md, std::fabs(L[i] - A[i]));
        CHECK(md > 1e-3f && std::isfinite(rms(L, 0, L.size())), "Bend on: the bends change the sound (max diff %.3f)", md);
    }
    // ---- 10. stress: random settings every block, a busy input
    {
        Rng r(77);
        std::vector<float> in((size_t)(20.0f * kFs), 0.0f);
        for (int k = 0; k < 40; ++k) addTone(in, 60.0f + 900.0f * r.uni(), 0.2f, 5, 0.4f, (size_t)(r.uni() * (float)(in.size() - 48000)));
        float peak = 0.0f; bool fin = true;
        std::vector<float> o(512), o2(512);
        for (size_t i = 0; i + 512 <= in.size(); i += 512)
        {
            Settings s;
            s.aWave = (int)(r.uni() * 100); s.bWave = (int)(r.uni() * 20); s.bVol = r.uni() * 127; s.fType = (int)(r.uni() * 11);
            s.fFreq = r.uni() * 127; s.fRes = r.uni() * 127; s.fAdsr = r.bi() * 63; s.fDrive = r.uni() * 127; s.fHard = r.uni() < 0.5f;
            s.aSync = 1.0f + 3.0f * r.uni(); s.aMrph = 1 + 63 * r.uni(); s.aPlay = (int)(r.uni() * 10); s.hnx = r.uni() * 127;
            for (auto& d : s.mod) for (float& a : d) a = r.bi() * 63;
            s.distType = (int)(r.uni() * 3); s.distMix = r.uni() * 127; s.mfxType = (int)(r.uni() * 3); s.mfxMix = r.uni() * 127;
            s.dlyType = (int)(r.uni() * 3); s.dlyMix = r.uni() * 127; s.dlyFb = r.uni() * 127; s.dlyTime = r.uni() * 127;
            s.revType = (int)(r.uni() * 5); s.revMix = r.uni() * 127; s.trkMode = (int)(r.uni() * 3); s.route = (int)(r.uni() * 4);
            s.dry = r.uni() * 127; s.glide = r.uni() * 127; s.chrom = (int)(r.uni() * 5); s.micro = (int)(r.uni() * 9);
            s.bend = r.uni() < 0.5f; s.bSlip = r.uni() * 127; s.bClock = r.uni() * 127; s.bStuck = r.uni() * 127; s.bScan = r.uni() * 127;
            s.bCross = r.uni() * 127; s.bTCap = (int)(r.uni() * 3); s.bpm = 120.0; s.lfoSync[0] = true; s.dlySync = true;
            e.set(s);
            e.process(&in[i], &in[i], o.data(), o2.data(), 512);
            for (float v : o) { if (!std::isfinite(v)) fin = false; peak = std::max(peak, std::fabs(v)); }
        }
        CHECK(fin && peak < 8.0f, "stress 20 s random settings: finite, peak %.2f", peak);
    }
    // ---- 11. CPU: a six-note chord with harmonics (all 8 voices), reverb + delay + chorus on
    {
        Settings s; s.hnx = 127; s.revMix = 60; s.dlyMix = 40; s.mfxMix = 50; s.fType = 7;
        e.set(s); e.reset();
        std::vector<float> in((size_t)(10.0f * kFs), 0.0f);
        const float ch[6] = { 82.4f, 110.0f, 146.8f, 196.0f, 246.9f, 329.6f };
        for (float f : ch) addTone(in, f, 0.1f);
        const auto t0 = std::chrono::steady_clock::now();
        run(e, in, L, R, 256);
        const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("info: CPU %.1fx real time on this PC (%.2f %% of a core), %d voices\n", 10.0 / sec, sec / 10.0 * 100.0, e.activeVoices());
    }
    std::printf(g_fail ? "\n%d FAILED\n" : "\nall passed\n", g_fail);
    return g_fail ? 1 : 0;
}
