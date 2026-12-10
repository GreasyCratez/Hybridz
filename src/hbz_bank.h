// hbz_bank.h - Hybridz wave bank: the 20 basic cycles, 30 + 10 morphing tables and 30 + 10 sample voices.
//
// SPDX-License-Identifier: MIT
//
// Loaded once per process (shared by every instance) from the plugin's Content/ folder, written by
// tools/make_content.py (our own synthesis). Cycles are turned into band-limited mip levels here, by FFT: level l
// keeps at most maxH(l) harmonics and is stored 4x oversampled, so a linear read is clean. A voice picks the level
// whose top harmonic stays under 0.45 x the sample rate.
//
// User slots (OSC A 81-90 tables, 91-100 samples): the first .wav inside Content/User Tables/TABLE<n>/ and
// Content/User Samples/SAMPLE<n>/. An empty slot stays silent. Read at load only: reload the plugin after adding one.
//
// NOT realtime: everything here runs in the constructor of the first instance. process() only reads.

#pragma once

#include "hbz_dsp.h"
#include "dsp/wav.h"
#include "mpc_resources.h"

#include <algorithm>
#include <cmath>
#include <string>
#include <vector>

#if defined(_WIN32)
  #ifndef WIN32_LEAN_AND_MEAN
    #define WIN32_LEAN_AND_MEAN
  #endif
  #ifndef NOMINMAX
    #define NOMINMAX
  #endif
  #include <windows.h>
#else
  #include <dirent.h>
#endif

namespace hbz {

constexpr int kMaxLevels = 9;

struct Cycle
{
    const float* lv[kMaxLevels] = {};
    int size[kMaxLevels] = {};
    int maxH[kMaxLevels] = {};
    int levels = 0;
    // pick the mip level for a fundamental of cyclesPerSample (f / fs)
    inline int levelFor(float cps) const
    {
        for (int l = 0; l < levels; ++l)
            if ((float)maxH[l] * cps <= 0.45f) return l;
        return levels - 1;
    }
    inline float read(int l, double phase) const
    {
        const int s = size[l];
        const float p = (float)(phase * s);
        int i = (int)p;
        const float f = p - (float)i;
        i &= s - 1;
        const float* d = lv[l];
        const float a = d[i], b = d[(i + 1) & (s - 1)];
        return a + f * (b - a);
    }
};

struct Table { Cycle frame[64]; bool valid = false; };

struct Sample
{
    std::vector<float> d;
    double rate = 48000.0;
    double rootHz = 261.6256;
    float gain = 1.0f;
    bool valid = false;
};

class WaveBank
{
public:
    Cycle basic[20];
    Table tables[40];       // 0..29 = waves 21..50, 30..39 = user tables (waves 81..90)
    Sample samples[40];     // 0..29 = waves 51..80, 30..39 = user samples (waves 91..100)
    bool loaded = false;
    int missing = 0;

    static const WaveBank& get()
    {
        static WaveBank b;   // thread-safe one-time construction (C++11)
        return b;
    }

private:
    std::vector<float> store_;          // every mip level, back to back (reserved up front: pointers stay valid)
    FFT fft_[13];                       // by log2 size

    WaveBank()
    {
        for (int b = 3; b <= 12; ++b) fft_[b].init(1 << b);
        store_.reserve((size_t)24 * 1024 * 1024 / sizeof(float));   // 24 MB ceiling, enough for everything below
        loaded = true;
        // the 20 basic cycles
        dsp::WavData w;
        if (dsp::loadWav(mpc::contentPath("Waves/basic.wav"), w) && w.numFrames() >= 20 * 64)
        {
            const size_t per = w.numFrames() / 20;
            for (int i = 0; i < 20; ++i) makeCycle(basic[i], &w.channels[0][(size_t)i * per], (int)per, 512);
        }
        else { ++missing; for (int i = 0; i < 20; ++i) makeSine(basic[i]); }
        // morphing tables 21..50
        for (int t = 0; t < 30; ++t)
        {
            char rel[64]; std::snprintf(rel, sizeof rel, "Tables/T%d.wav", 21 + t);
            if (!loadTable(tables[t], mpc::contentPath(rel))) { ++missing; fillSineTable(tables[t]); }
        }
        // samples 51..80
        for (int s = 0; s < 30; ++s)
        {
            char rel[64]; std::snprintf(rel, sizeof rel, "Samples/S%d.wav", 51 + s);
            if (!loadSample(samples[s], mpc::contentPath(rel))) ++missing;
        }
        // user slots (silent until a WAV is there)
        for (int u = 0; u < 10; ++u)
        {
            for (auto& f : tables[30 + u].frame) makeSilent(f);
            char rel[64];
            std::snprintf(rel, sizeof rel, "User Tables/TABLE%d", u + 1);
            const std::string tf = firstWav(mpc::contentPath(rel));
            if (!tf.empty()) loadTable(tables[30 + u], tf);
            std::snprintf(rel, sizeof rel, "User Samples/SAMPLE%d", u + 1);
            const std::string sf = firstWav(mpc::contentPath(rel));
            if (!sf.empty()) loadSample(samples[30 + u], sf, 7.6);
        }
    }

    float* alloc(size_t n)
    {
        if (store_.size() + n > store_.capacity()) return nullptr;   // never reallocate (pointers are kept)
        const size_t at = store_.size();
        store_.resize(at + n, 0.0f);
        return &store_[at];
    }

    // cycle -> band-limited mip levels. maxH0 = harmonics kept at level 0 (halved per level, down to 2).
    void makeCycle(Cycle& c, const float* src, int n, int maxH0)
    {
        int bits = 3; while ((1 << bits) < n && bits < 12) ++bits;
        const int N = 1 << bits;
        std::vector<float> re((size_t)N), im((size_t)N, 0.0f);
        for (int i = 0; i < N; ++i)        // resample the source to N points (linear) if it is not a power of two
        {
            const double p = (double)i * n / N;
            const int a = (int)p; const float f = (float)(p - a);
            re[(size_t)i] = src[a % n] + f * (src[(a + 1) % n] - src[a % n]);
        }
        fft_[bits].run(re.data(), im.data(), -1);
        const int nyqH = N / 2 - 1;
        int h = std::min(maxH0, nyqH);
        c.levels = 0;
        while (c.levels < kMaxLevels)
        {
            int sb = 4; while ((1 << sb) < 4 * h && sb < 12) ++sb;
            const int S = std::max(16, 1 << sb);
            int bitsS = 0; while ((1 << bitsS) < S) ++bitsS;
            std::vector<float> r((size_t)S, 0.0f), q((size_t)S, 0.0f);
            for (int k = 1; k <= h && k < S / 2; ++k)
            {
                r[(size_t)k] = re[(size_t)k]; q[(size_t)k] = im[(size_t)k];
                r[(size_t)(S - k)] = re[(size_t)k]; q[(size_t)(S - k)] = -im[(size_t)k];
            }
            fft_[bitsS].run(r.data(), q.data(), +1);
            float* dst = alloc((size_t)S);
            if (!dst) break;
            for (int i = 0; i < S; ++i) dst[i] = r[(size_t)i] / (float)N;
            c.lv[c.levels] = dst; c.size[c.levels] = S; c.maxH[c.levels] = h;
            ++c.levels;
            if (h <= 2) break;
            h /= 2;
        }
        if (c.levels == 0) makeSine(c);
    }

    void makeSine(Cycle& c)
    {
        static float sine[64];
        static bool init = false;
        if (!init) { for (int i = 0; i < 64; ++i) sine[i] = 0.42f * (float)std::sin(2.0 * kPiD * i / 64); init = true; }
        c.levels = 1; c.lv[0] = sine; c.size[0] = 64; c.maxH[0] = 1;
    }

    void makeSilent(Cycle& c)
    {
        static float zero[16] = {};
        c.levels = 1; c.lv[0] = zero; c.size[0] = 16; c.maxH[0] = 1;
    }

    void fillSineTable(Table& t) { for (auto& f : t.frame) makeSine(f); t.valid = false; }

    static float mono(const dsp::WavData& w, size_t i)
    {
        float s = 0.0f;
        for (int c = 0; c < w.numChannels(); ++c) s += w.channels[(size_t)c][i];
        return s / (float)std::max(1, w.numChannels());
    }

    bool loadTable(Table& t, const std::string& path)
    {
        dsp::WavData w;
        if (!dsp::loadWav(path, w) || w.numFrames() < 64 * 16) return false;
        const int per = (int)(w.numFrames() / 64);
        std::vector<float> cyc((size_t)per);
        for (int f = 0; f < 64; ++f)
        {
            for (int i = 0; i < per; ++i) cyc[(size_t)i] = mono(w, (size_t)f * per + i);
            makeCycle(t.frame[f], cyc.data(), per, 128);
        }
        t.valid = true;
        return true;
    }

    bool loadSample(Sample& s, const std::string& path, double maxSec = 30.0)
    {
        dsp::WavData w;
        if (!dsp::loadWav(path, w) || w.numFrames() < 16) return false;
        const size_t n = std::min(w.numFrames(), (size_t)(maxSec * w.sampleRate));
        s.d.assign(n + 4, 0.0f);
        double sq = 0.0;
        for (size_t i = 0; i < n; ++i) { s.d[i + 1] = mono(w, i); sq += (double)s.d[i + 1] * s.d[i + 1]; }   // 1 guard sample in front
        s.rate = w.sampleRate;
        // level the voice against the basic cycles (RMS 0.30): factory samples are -16 dBFS RMS (0.158)
        const double rms = std::sqrt(sq / (double)n);
        s.gain = rms > 1e-4 ? (float)std::clamp(0.24 / rms, 0.25, 4.0) : 1.0f;
        s.valid = true;
        return true;
    }

    static std::string firstWav(const std::string& dir)
    {
        std::vector<std::string> names;
#if defined(_WIN32)
        WIN32_FIND_DATAA fd;
        HANDLE h = FindFirstFileA((dir + "\\*").c_str(), &fd);
        if (h != INVALID_HANDLE_VALUE)
        {
            do { if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) names.push_back(fd.cFileName); } while (FindNextFileA(h, &fd));
            FindClose(h);
        }
#else
        if (DIR* d = opendir(dir.c_str()))
        {
            while (dirent* e = readdir(d)) names.push_back(e->d_name);
            closedir(d);
        }
#endif
        std::sort(names.begin(), names.end());
        for (const std::string& nm : names)
        {
            if (nm.size() < 5 || nm[0] == '.') continue;
            std::string ext = nm.substr(nm.size() - 4);
            for (char& ch : ext) ch = (char)std::tolower((unsigned char)ch);
            if (ext == ".wav") return dir + "/" + nm;
        }
        return std::string();
    }
};

}  // namespace hbz
