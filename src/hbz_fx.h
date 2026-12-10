// hbz_fx.h - Hybridz effects: DIST, MOD (flanger / chorus / vibrato), DELAY (digital / analog / reverse), REVERB.
//
// SPDX-License-Identifier: MIT
//
// Mono in, mono out, like the pedal. Buffers are sized in the constructors for up to 96 kHz; prepare() only sets
// rates. Nothing allocates on the audio thread.

#pragma once

#include "hbz_dsp.h"

#include <algorithm>
#include <cmath>
#include <vector>

namespace hbz {

constexpr float kMaxFs = 96000.0f;

// ---------------------------------------------------------------------------------------------------------------
struct Dist
{
    OnePole tone;
    float fs = 48000.0f;
    void prepare(float f) { fs = f; tone.reset(); }
    void reset() { tone.reset(); }
    // type 0 soft clip, 1 hard clip, 2 bitcrush. gain01 / mix01 0..1, toneHz the post low-pass.
    inline void setTone(float hz) { tone.set(hz, fs); }
    inline float tick(float x, int type, float gain01, float mix01, int bits)
    {
        float y;
        if (type == 2)
        {
            const float q = (float)(1 << (bits - 1));
            y = std::floor(x * q + 0.5f) / q;
        }
        else
        {
            const float g = 1.0f + gain01 * gain01 * 60.0f;
            y = type == 0 ? fastTanh(x * g) : hardClip(x * g);
            y *= 0.75f / (0.75f + 0.25f * std::sqrt(g));      // level: soft at low gain, held back when it is all clip
        }
        y = tone.lp(y);
        return x + mix01 * (y - x);
    }
};

// ---------------------------------------------------------------------------------------------------------------
struct ModFx
{
    std::vector<float> buf;
    int mask = 0, wr = 0;
    float fs = 48000.0f, ph = 0.0f, fbState = 0.0f;
    ModFx() { int n = 1; while (n < (int)(0.06f * kMaxFs)) n <<= 1; buf.assign((size_t)n, 0.0f); mask = n - 1; }
    void prepare(float f) { fs = f; reset(); }
    void reset() { std::fill(buf.begin(), buf.end(), 0.0f); wr = 0; ph = 0.0f; fbState = 0.0f; }
    inline float read(float delaySamples) const
    {
        const float p = (float)wr - delaySamples;
        const int i = (int)std::floor(p);
        const float f = p - (float)i;
        const float a = buf[(size_t)(i & mask)], b = buf[(size_t)((i + 1) & mask)];
        return a + f * (b - a);
    }
    // type 0 flanger, 1 chorus, 2 vibrato
    inline float tick(float x, int type, float hz, float depth01, float mix01)
    {
        ph += hz / fs; if (ph >= 1.0f) ph -= 1.0f;
        const float s = std::sin(2.0f * kPi * ph);
        float wet;
        if (type == 0)
        {
            const float d = (0.6f + depth01 * 4.4f * (0.5f + 0.5f * s)) * 0.001f * fs;
            buf[(size_t)wr] = x + fbState * 0.62f;
            wet = read(std::max(1.0f, d));
            fbState = wet;
        }
        else if (type == 1)
        {
            buf[(size_t)wr] = x;
            const float s2 = std::sin(2.0f * kPi * (ph + 0.33f));
            const float d1 = (11.0f + depth01 * 6.0f * s) * 0.001f * fs, d2 = (17.0f + depth01 * 6.0f * s2) * 0.001f * fs;
            wet = 0.5f * (read(d1) + read(d2));
        }
        else
        {
            buf[(size_t)wr] = x;
            wet = read((5.0f + depth01 * 4.5f * s) * 0.001f * fs);
        }
        wr = (wr + 1) & mask;
        if (type == 2) return x + mix01 * (wet - x);
        return x * (1.0f - 0.5f * mix01) + wet * mix01 * (type == 0 ? 0.6f : 0.75f);
    }
};

// ---------------------------------------------------------------------------------------------------------------
struct Delay
{
    std::vector<float> buf;
    int size = 0, wr = 0;
    float fs = 48000.0f, timeSm = 0.3f, modPh = 0.0f, wowPh = 0.0f;
    OnePole loopLp, loopHp;
    // reverse grains
    float gAge[2] = { 0.0f, 0.5f }, gStart[2] = { 0.0f, 0.0f };
    Delay() { size = (int)(2.6f * kMaxFs) + 8; buf.assign((size_t)size, 0.0f); }
    void prepare(float f) { fs = f; loopLp.set(3400.0f, fs); loopHp.set(60.0f, fs); reset(); }
    void reset()
    {
        std::fill(buf.begin(), buf.end(), 0.0f); wr = 0; modPh = wowPh = 0.0f; timeSm = -1.0f;
        loopLp.reset(); loopHp.reset(); gAge[0] = 0.0f; gAge[1] = 0.5f; gStart[0] = gStart[1] = 0.0f;
    }
    inline float at(float pos) const
    {
        while (pos < 0.0f) pos += (float)size;
        int i = (int)pos; const float f = pos - (float)i;
        i %= size;
        const float a = buf[(size_t)i], b = buf[(size_t)((i + 1) % size)];
        return a + f * (b - a);
    }
    // type 0 digital, 1 analog, 2 reverse. timeSec, fb01, mix01; modDepth01 / modHz: delay-time modulation.
    inline float tick(float x, int type, float timeSec, float fb01, float mix01, float modDepth01, float modHz)
    {
        const float maxT = (float)(size - 8) / fs * 0.98f;
        timeSec = std::clamp(timeSec, 0.005f, type == 2 ? 1.2f : maxT);
        if (timeSm < 0.0f) timeSm = timeSec;
        timeSm += (timeSec - timeSm) * (type == 1 ? 0.00012f : 0.0006f);     // the analog one glides like a tape
        modPh += modHz / fs; if (modPh >= 1.0f) modPh -= 1.0f;
        float d = timeSm * fs + modDepth01 * 0.006f * fs * std::sin(2.0f * kPi * modPh);
        float wet;
        if (type == 2)
        {
            // two Hann grains, half a grain apart, each reading the last grain-length backwards
            const float T = timeSec * fs;
            wet = 0.0f;
            for (int g = 0; g < 2; ++g)
            {
                gAge[g] += 1.0f / T;
                if (gAge[g] >= 1.0f) { gAge[g] -= 1.0f; gStart[g] = (float)wr; }
                const float a = gAge[g] * T;
                const float w = std::sin(kPi * gAge[g]);
                wet += w * w * at(gStart[g] - a);
            }
        }
        else
        {
            if (type == 1)
            {
                wowPh += 0.45f / fs; if (wowPh >= 1.0f) wowPh -= 1.0f;
                d += 0.0004f * fs * std::sin(2.0f * kPi * wowPh);
            }
            wet = at((float)wr - std::max(2.0f, d));
        }
        float fbSig = wet * std::min(fb01 * 1.05f, 1.02f);
        if (type == 1) fbSig = fastTanh(loopHp.hp(loopLp.lp(fbSig)) * 1.2f) / 1.2f;
        else fbSig = std::clamp(fbSig, -1.6f, 1.6f);
        buf[(size_t)wr] = x + fbSig;
        wr = (wr + 1) % size;
        return x + mix01 * wet;
    }
};

// ---------------------------------------------------------------------------------------------------------------
// 8-line feedback delay network with a Householder matrix, input diffusion, damping per line.
struct Reverb
{
    static constexpr int kLines = 8;
    std::vector<float> line[kLines];
    int len[kLines] = {}, pos[kLines] = {};
    float g[kLines] = {}, lp[kLines] = {};
    float lpCoef = 0.3f;
    std::vector<float> ap[3];
    int apLen[3] = {}, apPos[3] = {};
    std::vector<float> pre;
    int preLen = 1, prePos = 0;
    float fs = 48000.0f;
    int lastType = -1;
    float lastTime = -1.0f, lastDamp = -1.0f;

    Reverb()
    {
        for (auto& l : line) l.assign((size_t)(0.2f * kMaxFs), 0.0f);
        for (auto& a : ap) a.assign((size_t)(0.01f * kMaxFs), 0.0f);
        pre.assign((size_t)(0.06f * kMaxFs), 0.0f);
    }
    void prepare(float f) { fs = f; lastType = -1; reset(); }
    void reset()
    {
        for (auto& l : line) std::fill(l.begin(), l.end(), 0.0f);
        for (auto& a : ap) std::fill(a.begin(), a.end(), 0.0f);
        std::fill(pre.begin(), pre.end(), 0.0f);
        for (int i = 0; i < kLines; ++i) { pos[i] = 0; lp[i] = 0.0f; }
        for (int i = 0; i < 3; ++i) apPos[i] = 0;
        prePos = 0;
    }
    // type 0 warm, 1 large, 2 small, 3 bright, 4 tiny
    void set(int type, float rt60, float damp01)
    {
        if (type == lastType && std::fabs(rt60 - lastTime) < 1e-4f && std::fabs(damp01 - lastDamp) < 1e-4f) return;
        static const float kSize[5] = { 1.0f, 1.7f, 0.62f, 1.0f, 0.3f };
        static const float kRt[5] = { 1.0f, 1.4f, 0.7f, 1.0f, 0.4f };
        static const float kDampBias[5] = { 0.55f, 1.0f, 1.0f, 1.9f, 1.3f };
        static const float kPre[5] = { 0.010f, 0.026f, 0.005f, 0.012f, 0.002f };
        static const float kBase[kLines] = { 29.7f, 37.1f, 41.1f, 43.7f, 47.9f, 53.3f, 59.1f, 67.3f };
        if (type != lastType)
        {
            for (int i = 0; i < kLines; ++i)
            {
                len[i] = std::clamp((int)(kBase[i] * 0.001f * kSize[type] * fs), 16, (int)line[i].size() - 1);
                pos[i] %= len[i];
            }
            static const float kAp[3] = { 4.7f, 3.6f, 1.3f };
            for (int i = 0; i < 3; ++i) { apLen[i] = std::clamp((int)(kAp[i] * 0.001f * fs), 8, (int)ap[i].size() - 1); apPos[i] %= apLen[i]; }
            preLen = std::clamp((int)(kPre[type] * fs), 1, (int)pre.size() - 1); prePos %= preLen;
        }
        const float rt = std::max(0.1f, rt60 * kRt[type]);
        for (int i = 0; i < kLines; ++i) g[i] = std::pow(10.0f, -3.0f * (float)len[i] / (rt * fs));
        const float fc = std::clamp(16000.0f * std::pow(0.0625f, damp01) * kDampBias[type], 600.0f, 0.45f * fs);
        lpCoef = 1.0f - std::exp(-2.0f * kPi * fc / fs);
        lastType = type; lastTime = rt60; lastDamp = damp01;
    }
    inline float tick(float x, float mix01)
    {
        // pre-delay
        const float pd = pre[(size_t)prePos]; pre[(size_t)prePos] = x; prePos = (prePos + 1) % preLen;
        // diffusion
        float d = pd;
        for (int i = 0; i < 3; ++i)
        {
            float& z = ap[i][(size_t)apPos[i]];
            const float y = z - 0.6f * d;
            z = d + 0.6f * y;
            d = y;
            apPos[i] = (apPos[i] + 1) % apLen[i];
        }
        float y[kLines], sum = 0.0f;
        for (int i = 0; i < kLines; ++i)
        {
            float v = line[i][(size_t)pos[i]];
            lp[i] += (v - lp[i]) * lpCoef;
            y[i] = lp[i] * g[i];
            sum += y[i];
        }
        const float h = sum * (2.0f / kLines);
        float out = 0.0f;
        for (int i = 0; i < kLines; ++i)
        {
            const float in = (i & 1) ? -d : d;
            line[i][(size_t)pos[i]] = y[i] - h + in * 0.5f;
            pos[i] = (pos[i] + 1) % len[i];
            out += (i & 2) ? -y[i] : y[i];
        }
        return x * (1.0f - 0.6f * mix01) + out * 0.42f * mix01;
    }
};

}  // namespace hbz
