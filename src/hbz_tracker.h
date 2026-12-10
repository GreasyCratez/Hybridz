// hbz_tracker.h - Hybridz pitch tracker: what notes are sounding in the input, every 5 ms.
//
// SPDX-License-Identifier: MIT
//
// The pedal's maker describes its tracker as: sample the input every 5 ms, find several frequency peaks, estimate
// the fundamentals and the harmonics and treat them separately. Our reading of that, in three modes:
//
//   FULL RANGE  polyphonic. The input is low-passed and decimated to ~12 kHz; every 5 ms a 1024-point Hann-windowed
//               FFT (85 ms) gives magnitude peaks (parabolic interpolation). Each peak gets a score = its own level +
//               half the levels of the peaks that sit on its integer multiples; the best-scoring peaks that are not
//               themselves a multiple of an already chosen one become fundamentals (up to 6). The peaks on their
//               multiples are that note's harmonics.
//   GTR FAST    the same with a 512-point window (43 ms) and nothing under E2 (82 Hz): it answers faster.
//   MONO BASS   one note: a YIN pitch (cumulative mean normalised difference) on a ~6 kHz copy, E1..E3 (38..170 Hz).
//
// Output: a list of notes (frequency, level, harmonic number: 1 = fundamental) and an onset flag. Allocation-free after
// construction; analyse() runs on the audio thread once per hop.

#pragma once

#include "hbz_dsp.h"

#include <algorithm>
#include <cmath>

namespace hbz {

struct TNote
{
    float hz = 0.0f;
    float amp = 0.0f;
    int harm = 1;        // 1 = fundamental, 2.. = harmonic of note `parent`
    int parent = -1;
};

class Tracker
{
public:
    static constexpr int kMaxNotes = 16;
    static constexpr int kN = 1024;
    static constexpr int kRing = 4096;

    TNote notes[kMaxNotes];
    int numNotes = 0;
    bool onset = false;
    float inputLevel = 0.0f;      // amplitude of the last analysed window (0..1)

    Tracker()
    {
        fft_.init(kN);
        for (int i = 0; i < kN; ++i) win1024_[i] = 0.5f - 0.5f * std::cos(2.0f * kPi * (float)i / (float)(kN - 1));
        for (int i = 0; i < 512; ++i) win512_[i] = 0.5f - 0.5f * std::cos(2.0f * kPi * (float)i / 511.0f);
    }

    void prepare(float fs)
    {
        fs_ = fs;
        dec_ = std::max(1, (int)std::lround(fs / 12000.0f));
        fsd_ = fs / (float)dec_;
        // two biquad-equivalent SVF low-passes (4th order) before decimation
        aa1_.set(0.38f * fsd_, fs, 0.54f); aa2_.set(0.38f * fsd_, fs, 1.31f);
        dc_.set(30.0f, fs);
        bassLp_.set(900.0f, fsd_);
        reset();
    }

    void reset()
    {
        aa1_.reset(); aa2_.reset(); dc_.reset(); bassLp_.reset();
        for (float& v : ring_) v = 0.0f;
        for (float& v : ring2_) v = 0.0f;
        wr_ = wr2_ = 0; decCount_ = 0; dec2Toggle_ = false; hopCount_ = 0;
        numNotes = 0; onset = false; inputLevel = 0.0f; lastLevel_ = 0.0f;
    }

    // mode 0 FULL RANGE, 1 GTR FAST, 2 MONO BASS. hopScale > 1 slows the analysis (BENT Track Cap).
    // Feeds one input sample; returns true when a new analysis has been made (notes updated).
    inline bool push(float x, int mode, float sens01, float hopScale)
    {
        x = dc_.hp(x);
        float b, h;
        float y = aa1_.tick(x, b, h);
        y = aa2_.tick(y, b, h);
        if (++decCount_ < dec_) return false;
        decCount_ = 0;
        ring_[wr_] = y; wr_ = (wr_ + 1) & (kRing - 1);
        // ~6 kHz copy for MONO BASS
        const float yb = bassLp_.lp(y);
        dec2Toggle_ = !dec2Toggle_;
        if (dec2Toggle_) { ring2_[wr2_] = yb; wr2_ = (wr2_ + 1) & (kRing - 1); }
        const int hop = std::max(4, (int)std::lround(fsd_ * 0.005f * hopScale));
        if (++hopCount_ < hop) return false;
        hopCount_ = 0;
        if (mode == 2) analyseMono(sens01);
        else analysePoly(mode == 1, sens01);
        return true;
    }

    float decimatedRate() const { return fsd_; }

private:
    static float threshold(float sens01) { return std::pow(10.0f, (-20.0f - 52.0f * sens01) / 20.0f); }

    void levelAndOnset(float level, float thr)
    {
        inputLevel = level;
        onset = level > thr && level > lastLevel_ * 1.9f + 1e-5f;
        lastLevel_ = level;
    }

    void analysePoly(bool fast, float sens01)
    {
        const int W = fast ? 512 : kN;
        const float* win = fast ? win512_ : win1024_;
        float wsum = 0.0f;
        double sq = 0.0;
        for (int i = 0; i < kN; ++i) { re_[i] = 0.0f; im_[i] = 0.0f; }
        for (int i = 0; i < W; ++i)
        {
            const float s = ring_[(wr_ - W + i) & (kRing - 1)];
            re_[i] = s * win[i];
            wsum += win[i];
            sq += (double)s * s;
        }
        const float thr = threshold(sens01);
        const float rms = (float)std::sqrt(sq / W);
        levelAndOnset(rms * 1.4142f, thr);
        numNotes = 0;
        if (rms * 1.4142f < thr * 0.5f) return;
        fft_.run(re_, im_, -1);
        const float norm = 2.0f / wsum;
        const float binHz = fsd_ / (float)kN;
        for (int k = 0; k < kN / 2; ++k) mag_[k] = std::sqrt(re_[k] * re_[k] + im_[k] * im_[k]) * norm + 1e-9f;

        // ---- peaks
        const float fmin = fast ? 78.0f : 36.0f;
        const int k0 = std::max(2, (int)(fmin / binHz)), k1 = std::min(kN / 2 - 3, (int)(4200.0f / binHz));
        float maxA = 0.0f;
        for (int k = k0; k <= k1; ++k) maxA = std::max(maxA, mag_[k]);
        const float floorA = std::max(thr, maxA * 0.016f);   // -36 dB under the loudest
        int np = 0;
        for (int k = k0; k <= k1 && np < kMaxPeaks; ++k)
        {
            const float a = mag_[k];
            if (a < floorA || a < mag_[k - 1] || a < mag_[k + 1] || a < mag_[k - 2] || a < mag_[k + 2]) continue;
            const float la = std::log(mag_[k - 1]), lb = std::log(a), lc = std::log(mag_[k + 1]);
            const float den = la - 2.0f * lb + lc;
            const float d = std::fabs(den) > 1e-9f ? std::clamp(0.5f * (la - lc) / den, -0.5f, 0.5f) : 0.0f;
            pf_[np] = ((float)k + d) * binHz;
            pa_[np] = std::exp(lb - 0.25f * (la - lc) * d);
            ++np;
        }
        if (np == 0) return;

        // ---- harmonic support: score each peak by the peaks on its multiples
        for (int i = 0; i < np; ++i)
        {
            float sc = pa_[i];
            for (int j = i + 1; j < np; ++j)
            {
                const float r = pf_[j] / pf_[i];
                const int hh = (int)std::lround(r);
                if (hh >= 2 && hh <= 12 && std::fabs(r / (float)hh - 1.0f) < 0.022f) sc += 0.5f * pa_[j];
            }
            score_[i] = sc;
            used_[i] = 0;
            order_[i] = i;
        }
        std::sort(order_, order_ + np, [&](int a, int b) { return score_[a] > score_[b]; });

        // ---- greedy: best-scoring unexplained peaks become fundamentals
        int nf = 0;
        int fundIdx[6];
        for (int oi = 0; oi < np && nf < 6; ++oi)
        {
            const int i = order_[oi];
            if (used_[i]) continue;
            // a peak that is a multiple of a chosen fundamental is that note's harmonic, not a new note
            bool isHarm = false;
            for (int f = 0; f < nf && !isHarm; ++f)
            {
                const float r = pf_[i] / pf_[fundIdx[f]];
                const int hh = (int)std::lround(r);
                if (hh >= 2 && hh <= 16 && std::fabs(r / (float)hh - 1.0f) < 0.025f) isHarm = true;
            }
            if (isHarm) continue;
            if (pa_[i] < maxA * 0.05f && score_[i] < maxA * 0.4f) continue;   // too weak to be a note
            fundIdx[nf++] = i;
            used_[i] = 1;
        }
        // ---- notes: the fundamentals, then their harmonics
        for (int f = 0; f < nf; ++f)
        {
            TNote& n = notes[numNotes++];
            n.hz = pf_[fundIdx[f]]; n.amp = pa_[fundIdx[f]]; n.harm = 1; n.parent = -1;
        }
        for (int i = 0; i < np && numNotes < kMaxNotes; ++i)
        {
            if (used_[i]) continue;
            int best = -1, bh = 0; float berr = 0.025f;
            for (int f = 0; f < nf; ++f)
            {
                const float r = pf_[i] / pf_[fundIdx[f]];
                const int hh = (int)std::lround(r);
                if (hh < 2 || hh > 16) continue;
                const float e = std::fabs(r / (float)hh - 1.0f);
                if (e < berr) { berr = e; best = f; bh = hh; }
            }
            if (best < 0) continue;
            TNote& n = notes[numNotes++];
            n.hz = pf_[i]; n.amp = pa_[i]; n.harm = bh; n.parent = best;
        }
    }

    void analyseMono(float sens01)
    {
        constexpr int W = 330;
        const float fs2 = fsd_ * 0.5f;
        const int tmin = std::max(2, (int)(fs2 / 175.0f)), tmax = std::min(W / 2 - 2, (int)(fs2 / 37.0f));
        const int L = W - tmax;
        double sq = 0.0;
        for (int i = 0; i < W; ++i) { const float s = ring2_[(wr2_ - W + i) & (kRing - 1)]; buf_[i] = s; sq += (double)s * s; }
        const float thr = threshold(sens01);
        const float rms = (float)std::sqrt(sq / W);
        levelAndOnset(rms * 1.4142f, thr);
        numNotes = 0;
        if (rms * 1.4142f < thr) return;
        // difference function and its cumulative mean normalisation
        float run = 0.0f;
        int best = -1;
        for (int t = 1; t <= tmax; ++t)
        {
            float d = 0.0f;
            for (int j = 0; j < L; ++j) { const float e = buf_[j] - buf_[j + t]; d += e * e; }
            run += d;
            dn_[t] = run > 0.0f ? d * (float)t / run : 1.0f;
        }
        for (int t = tmin; t < tmax; ++t)
            if (dn_[t] < 0.16f) { while (t + 1 < tmax && dn_[t + 1] < dn_[t]) ++t; best = t; break; }
        if (best < 0)
        {
            float m = 1.0f;
            for (int t = tmin; t < tmax; ++t) if (dn_[t] < m) { m = dn_[t]; best = t; }
            if (m > 0.35f) best = -1;
        }
        if (best < 0) return;
        const float a = dn_[best - 1], b = dn_[best], c = dn_[best + 1];
        const float den = a - 2.0f * b + c;
        const float d = std::fabs(den) > 1e-9f ? std::clamp(0.5f * (a - c) / den, -0.5f, 0.5f) : 0.0f;
        TNote& n = notes[numNotes++];
        n.hz = fs2 / ((float)best + d); n.amp = rms * 1.4142f; n.harm = 1; n.parent = -1;
    }

    static constexpr int kMaxPeaks = 32;
    FFT fft_;
    float win1024_[kN], win512_[512];
    float re_[kN], im_[kN], mag_[kN / 2];
    float ring_[kRing] = {}, ring2_[kRing] = {};
    float buf_[400] = {}, dn_[400] = {};
    float pf_[kMaxPeaks] = {}, pa_[kMaxPeaks] = {}, score_[kMaxPeaks] = {};
    int order_[kMaxPeaks] = {};
    unsigned char used_[kMaxPeaks] = {};
    int wr_ = 0, wr2_ = 0, decCount_ = 0, hopCount_ = 0, dec_ = 4;
    bool dec2Toggle_ = false;
    float fs_ = 48000.0f, fsd_ = 12000.0f, lastLevel_ = 0.0f;
    Svf aa1_, aa2_;
    OnePole dc_, bassLp_;
};

}  // namespace hbz
