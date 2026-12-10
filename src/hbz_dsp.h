// hbz_dsp.h - Hybridz building blocks: FFT, fast shapers, filters, envelopes, a seeded random source.
//
// SPDX-License-Identifier: MIT
//
// Everything here is plain and allocation-free once constructed. The FFT allocates in its constructor / init() only.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace hbz {

constexpr float kPi = 3.14159265358979f;
constexpr double kPiD = 3.14159265358979323846;

// ---------------------------------------------------------------------------------------------------------------
// Radix-2 complex FFT, in place, size a power of two. init() allocates; forward() / inverse() do not.
struct FFT
{
    int n = 0;
    std::vector<float> cosT, sinT;
    std::vector<int> rev;

    void init(int size)
    {
        n = size;
        cosT.assign((size_t)n / 2, 0.0f); sinT.assign((size_t)n / 2, 0.0f);
        for (int i = 0; i < n / 2; ++i) { cosT[(size_t)i] = (float)std::cos(2.0 * kPiD * i / n); sinT[(size_t)i] = (float)std::sin(2.0 * kPiD * i / n); }
        rev.assign((size_t)n, 0);
        int bits = 0; while ((1 << bits) < n) ++bits;
        for (int i = 0; i < n; ++i) { int r = 0; for (int b = 0; b < bits; ++b) if (i & (1 << b)) r |= 1 << (bits - 1 - b); rev[(size_t)i] = r; }
    }

    // sign -1 = forward, +1 = inverse (unscaled)
    void run(float* re, float* im, int sign) const
    {
        for (int i = 0; i < n; ++i) { const int r = rev[(size_t)i]; if (r > i) { std::swap(re[i], re[r]); std::swap(im[i], im[r]); } }
        for (int len = 2; len <= n; len <<= 1)
        {
            const int half = len >> 1, step = n / len;
            for (int i = 0; i < n; i += len)
                for (int j = 0; j < half; ++j)
                {
                    const float wr = cosT[(size_t)(j * step)], wi = sign * sinT[(size_t)(j * step)];
                    const int a = i + j, b = a + half;
                    const float xr = re[b] * wr - im[b] * wi, xi = re[b] * wi + im[b] * wr;
                    re[b] = re[a] - xr; im[b] = im[a] - xi;
                    re[a] += xr; im[a] += xi;
                }
        }
    }
};

// ---------------------------------------------------------------------------------------------------------------
inline float fastTanh(float x)
{
    x = std::clamp(x, -3.0f, 3.0f);
    const float x2 = x * x;
    return x * (27.0f + x2) / (27.0f + 9.0f * x2);
}
inline float hardClip(float x) { return std::clamp(x, -1.0f, 1.0f); }
inline float semisToRatio(float s) { return std::exp2(s * (1.0f / 12.0f)); }

// Seeded xorshift: uniform 0..1 and -1..1
struct Rng
{
    uint32_t s = 0x9E3779B9u;
    explicit Rng(uint32_t seed = 0x9E3779B9u) : s(seed ? seed : 1u) {}
    uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    float uni() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }
    float bi() { return uni() * 2.0f - 1.0f; }
};

// ---------------------------------------------------------------------------------------------------------------
// Topology-preserving state-variable filter (Zavalishin). set() once per control block.
struct Svf
{
    float g = 0.1f, k = 1.4f, a1 = 0, a2 = 0, a3 = 0, ic1 = 0, ic2 = 0;
    void set(float fc, float fs, float q)
    {
        fc = std::clamp(fc, 10.0f, 0.45f * fs);
        g = std::tan(kPi * fc / fs);
        k = 1.0f / std::max(q, 0.3f);
        a1 = 1.0f / (1.0f + g * (g + k)); a2 = g * a1; a3 = g * a2;
    }
    void reset() { ic1 = ic2 = 0.0f; }
    // returns low, writes band and high
    inline float tick(float v0, float& band, float& high)
    {
        const float v3 = v0 - ic2;
        const float v1 = a1 * ic1 + a2 * v3;
        const float v2 = ic2 + a2 * ic1 + a3 * v3;
        ic1 = 2.0f * v1 - ic1; ic2 = 2.0f * v2 - ic2;
        band = v1; high = v0 - k * v1 - v2;
        return v2;
    }
};

// One-pole TPT low / high pass
struct OnePole
{
    float g = 0.5f, s = 0.0f;
    void set(float fc, float fs) { fc = std::clamp(fc, 5.0f, 0.45f * fs); const float w = std::tan(kPi * fc / fs); g = w / (1.0f + w); }
    void reset() { s = 0.0f; }
    inline float lp(float x) { const float v = (x - s) * g; const float y = v + s; s = y + v; return y; }
    inline float hp(float x) { return x - lp(x); }
};

// Four-pole transistor-ladder style low-pass (one-sample feedback delay, tanh at the input), 12 or 24 dB tap.
struct Ladder
{
    float g = 0.3f, k = 0.0f, y[4] = {}, fbOut = 0.0f;
    void set(float fc, float fs, float res01)
    {
        fc = std::clamp(fc, 10.0f, 0.42f * fs);
        const float w = std::tan(kPi * fc / fs);
        g = w / (1.0f + w);
        k = 3.95f * res01;
    }
    void reset() { y[0] = y[1] = y[2] = y[3] = 0.0f; fbOut = 0.0f; }
    inline float tick(float x, bool pole24)
    {
        const float fb = pole24 ? y[3] : y[1];
        const float kk = pole24 ? k : k * 0.55f;
        float in = fastTanh(x * (1.0f + 0.5f * kk) - kk * fb);
        for (int i = 0; i < 4; ++i)
        {
            const float v = (in - y[i]) * g;
            const float o = v + y[i];
            y[i] = o + v;
            in = o;
            if (!pole24 && i == 1) break;
        }
        return pole24 ? y[3] : y[1];
    }
};

// ---------------------------------------------------------------------------------------------------------------
// ADSR with exponential-ish segments. Times in seconds, sustain 0..1.
struct Adsr
{
    enum Stage { kIdle, kAtk, kDcy, kSus, kRel };
    Stage st = kIdle;
    float v = 0.0f, aInc = 1.0f, dCoef = 0.0f, rCoef = 0.0f, sus = 1.0f;

    void set(float a, float d, float s, float r, float fs)
    {
        aInc = a <= 0.0005f ? 1.0f : 1.0f / (a * fs);
        dCoef = d <= 0.0005f ? 1.0f : 1.0f - std::exp(-4.6f / (d * fs));
        rCoef = r <= 0.0005f ? 1.0f : 1.0f - std::exp(-4.6f / (r * fs));
        sus = std::clamp(s, 0.0f, 1.0f);
    }
    void gateOn() { st = kAtk; }
    void gateOff() { if (st != kIdle) st = kRel; }
    void kill() { st = kIdle; v = 0.0f; }
    bool active() const { return st != kIdle; }
    inline float tick()
    {
        switch (st)
        {
            case kAtk: v += aInc; if (v >= 1.0f) { v = 1.0f; st = kDcy; } break;
            case kDcy: v += (sus - v) * dCoef; if (std::fabs(v - sus) < 1e-4f) { v = sus; st = kSus; } break;
            case kSus: v = sus; break;
            case kRel: v -= v * rCoef; if (v < 1e-5f) { v = 0.0f; st = kIdle; } break;
            default: break;
        }
        return v;
    }
    // advance n samples at once (control-rate envelopes)
    inline float tickN(int n)
    {
        for (int i = 0; i < n; ++i) tick();
        return v;
    }
};

}  // namespace hbz
