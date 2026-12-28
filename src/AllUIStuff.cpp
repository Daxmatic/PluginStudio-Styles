// AllUIStuff - a reference instrument for the MPC by NULL.
//
// SPDX-License-Identifier: MIT
//
// Purpose: every parameter is linked to a control on the touch screen AND to the sound, so each knob, fader and
// switch type can be tried on a real MPC. It is a plain 8-voice subtractive synth, nothing fancy.
//
// Parameter kinds on purpose:
//   bool                   -> switch         (Hard Sync, Filter On, LFO Sync, Dly Sync, Ping-Pong)
//   choice, 2 entries      -> switch         (Voice Mode: Poly / Mono; labels of at most 4 characters)
//   choice, 3-4 entries    -> switch         (oscillator wave: Sin Tri Saw Sqr; labels of at most 3 characters)
//   choice, long names     -> knob + menu    (Filter Mode, LFO Shape, LFO Div, Dist Type)
//   signed values          -> bipolar knob   (Detune, Semi, Octave, Env Amount, Pan, ...)
//   plain values           -> knob           (Cutoff, Resonance, Glide, ...)
//   levels and envelopes   -> fader          (levels, the two ADSRs, Volume, Dly Mix)
//   dependent controls     -> visibleWhen    (Pulse Width, LFO Rate / Div, Dly Time / Div)
//
// Signal flow:
//   per voice:  osc1 + osc2 (+ hard sync) + sub + noise -> SVF filter (cutoff, env, LFO, key track, velocity,
//               mod wheel, pressure) -> amp ADSR * velocity -> sum of voices
//   global:     LFO tremolo + pan  ->  distortion  ->  stereo delay (optional ping-pong, tone, tempo sync)
//               -> master Volume (parameter 0).
//
// Parameter order is permanent. Parameter 0 (Volume) is the master volume: the MPC nudges it on every load, so it must
// have no side effects.

#include "mpc_plugin.h"
#include "dsp/math.h"
#include "dsp/oscillator.h"
#include "dsp/svf.h"
#include "dsp/adsr.h"
#include "dsp/lfo.h"
#include "dsp/smoother.h"
#include "dsp/voice.h"
#include "dsp/tempo.h"
#include "dsp/noise.h"
#include "dsp/delay_line.h"
#include "dsp/midi_cc.h"

#include <utility>

using namespace mpc::dsp;

class AllUIStuff : public mpc::Plugin
{
public:
    // One entry per parameter, in the order they are added in the constructor. Never reorder after release.
    enum Params
    {
        kVolume = 0,
        // OSC page
        kOsc1Wave, kOsc1Oct, kOsc1Level, kPulseWidth,
        kOsc2Wave, kOsc2Oct, kOsc2Level, kOsc2Detune,
        kOsc2Semi, kSubLevel, kNoiseLevel, kGlide,
        kHardSync, kBendRange, kMasterTune,
        // FILTER page
        kCutoff, kResonance, kFilterMode, kDrive,
        kKeyTrack, kEnvAmount, kVelFilter, kFilterOn,
        kFAttack, kFDecay, kFSustain, kFRelease,
        // AMP page
        kAttack, kDecay, kSustain, kRelease,
        kPan, kVelocity, kVoiceMode,
        // LFO page
        kLfoShape, kLfoSync, kLfoRate, kLfoDiv,
        kLfoPitch, kLfoFilter, kLfoAmp, kLfoPan,
        kWheelVib, kWheelFilter, kPressFilter,
        // FX page
        kDlySync, kDlyTime, kDlyDiv, kDlyFeedback,
        kDlyMix, kDlyTone, kDlyPing,
        kDistType, kDistAmount, kDistMix,
        kNumParams
    };

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "AllUIStuff";
        i.vendor = "NULL";                           // must match plugin.json "manufacturer"
        i.uniqueId = MPC_FOURCC('N', 'l', '3', 'b'); // must match "uid" in plugin.json
        i.version = 1000;
        i.isInstrument = true;
        i.numInputs = 0;
        i.numOutputs = 2;
        i.tailSamples = 0;
        return i;
    }

    AllUIStuff() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        // Labels of a choice shown as switch segments: at most 3 characters (more than 2 entries), 4 (two entries).
        const std::vector<std::string> waves = {"Sin", "Tri", "Saw", "Sqr"};   // == dsp::Wave order

        addParam(floatParam ("volume",   "Volume",      -40.0f, 6.0f, -8.0f, "dB", 1));            // parameter 0: harmless
        // OSC page
        addParam(choiceParam("osc1wave", "Osc1 Wave",   waves, 2));
        addParam(intParam   ("osc1oct",  "Osc1 Oct", -2, 2, 0, "oct"));
        addParam(floatParam ("osc1lvl",  "Osc1 Lvl",  0.0f, 100.0f, 100.0f, "%", 0));
        addParam(floatParam ("pw",       "PW", 5.0f, 95.0f, 50.0f, "%", 0));
        addParam(choiceParam("osc2wave", "Osc2 Wave",   waves, 2));
        addParam(intParam   ("osc2oct",  "Osc2 Oct", -2, 2, 0, "oct"));
        addParam(floatParam ("osc2lvl",  "Osc2 Lvl",  0.0f, 100.0f, 50.0f, "%", 0));
        addParam(floatParam ("osc2det",  "Detune", -50.0f, 50.0f, 7.0f, "ct", 0));
        addParam(intParam   ("osc2semi", "Semi",   -12, 12, 0, "st"));
        addParam(floatParam ("sublvl",   "Sub Lvl",   0.0f, 100.0f, 0.0f, "%", 0));
        addParam(floatParam ("noiselvl", "Noise", 0.0f, 100.0f, 0.0f, "%", 0));
        addParam(floatParam ("glide",    "Glide",       0.0f, 1000.0f, 0.0f, "ms", 0, 0.5f));
        addParam(boolParam  ("hardsync", "Sync",   false));
        addParam(intParam   ("bend",     "Bend",  0, 24, 2, "st"));
        addParam(floatParam ("tune",     "Tune", -100.0f, 100.0f, 0.0f, "ct", 0));
        // FILTER page
        addParam(logParam   ("cutoff",   "Cutoff",      20.0f, 18000.0f, 3500.0f, "Hz", 0));
        addParam(floatParam ("reso",     "Reso",   0.0f, 100.0f, 20.0f, "%", 0));
        addParam(choiceParam("fmode",    "Mode", {"LP", "BP", "HP", "Notch", "Peak"}, 0));
        addParam(floatParam ("fdrive",   "Drive",       0.0f, 100.0f, 0.0f, "%", 0));
        addParam(floatParam ("keytrk",   "KeyTrk",   0.0f, 100.0f, 40.0f, "%", 0));
        addParam(floatParam ("envamt",   "Env Amt",  -100.0f, 100.0f, 35.0f, "%", 0));
        addParam(floatParam ("velfilt",  "Vel>Filt",  0.0f, 100.0f, 25.0f, "%", 0));
        addParam(boolParam  ("filteron", "Filt On",   true));
        addParam(logParam   ("fatk",     "F Attack", 1.0f, 5000.0f, 5.0f, "ms", 0));
        addParam(logParam   ("fdec",     "F Decay",  1.0f, 5000.0f, 350.0f, "ms", 0));
        addParam(floatParam ("fsus",     "F Sustain", 0.0f, 100.0f, 25.0f, "%", 0));
        addParam(logParam   ("frel",     "F Release", 1.0f, 5000.0f, 300.0f, "ms", 0));
        // AMP page
        addParam(logParam   ("atk",      "A Attack",  1.0f, 5000.0f, 4.0f, "ms", 0));
        addParam(logParam   ("dec",      "A Decay",   1.0f, 5000.0f, 250.0f, "ms", 0));
        addParam(floatParam ("sus",      "A Sustain", 0.0f, 100.0f, 75.0f, "%", 0));
        addParam(logParam   ("rel",      "A Release", 1.0f, 5000.0f, 250.0f, "ms", 0));
        addParam(floatParam ("pan",      "Pan",         -100.0f, 100.0f, 0.0f, "%", 0));
        addParam(floatParam ("velsens",  "Velocity",    0.0f, 100.0f, 60.0f, "%", 0));
        addParam(choiceParam("voicemode","Voices",  {"Poly", "Mono"}, 0));
        // LFO page
        addParam(choiceParam("lfoshape", "LFO Wave",   LFO::shapeNames(), 0));
        addParam(boolParam  ("lfosync",  "LFO Sync",    false));
        addParam(logParam   ("lforate",  "LFO Rate",    0.05f, 30.0f, 5.0f, "Hz", 2));
        addParam(choiceParam("lfodiv",   "LFO Div",     divisionNames(), kDivisionQuarter));
        addParam(floatParam ("lfopitch", "LFO>Pit",   0.0f, 12.0f, 0.0f, "st", 2, 0.5f));
        addParam(floatParam ("lfofilt",  "LFO>Filt",  -100.0f, 100.0f, 0.0f, "%", 0));
        addParam(floatParam ("lfoamp",   "LFO>Amp",     0.0f, 100.0f, 0.0f, "%", 0));
        addParam(floatParam ("lfopan",   "LFO>Pan",     -100.0f, 100.0f, 0.0f, "%", 0));
        addParam(floatParam ("wheelvib", "Wheel Vib",   0.0f, 12.0f, 0.5f, "st", 2, 0.5f));
        addParam(floatParam ("wheelflt", "Wheel>Flt", 0.0f, 100.0f, 0.0f, "%", 0));
        addParam(floatParam ("pressflt", "Press>Flt", 0.0f, 100.0f, 0.0f, "%", 0));
        // FX page
        addParam(boolParam  ("dlysync",  "Dly Sync",    false));
        addParam(logParam   ("dlytime",  "Dly Time",    1.0f, 1000.0f, 300.0f, "ms", 0));
        addParam(choiceParam("dlydiv",   "Dly Div",     divisionNames(), kDivisionEighth));
        addParam(floatParam ("dlyfb",    "Dly Fbk", 0.0f, 95.0f, 35.0f, "%", 0));
        addParam(floatParam ("dlymix",   "Dly Mix",     0.0f, 100.0f, 0.0f, "%", 0));
        addParam(logParam   ("dlytone",  "Dly Tone",    200.0f, 16000.0f, 5000.0f, "Hz", 0));
        addParam(boolParam  ("dlyping",  "Ping",   false));
        addParam(choiceParam("disttype", "Dist Type",   {"Sat", "Clp", "Fld"}, 0));
        addParam(floatParam ("distamt",  "Dist Amt", 0.0f, 100.0f, 30.0f, "%", 0));
        addParam(floatParam ("distmix",  "Dist Mix",    0.0f, 100.0f, 0.0f, "%", 0));

        if (numParams() != kNumParams) mpc::log("AllUIStuff: parameter count mismatch (%d vs %d)", numParams(), (int)kNumParams);

        // Built-in presets: start from the defaults, change a few values by index.
        using Change = std::pair<int, float>;
        auto preset = [this](const char* name, std::initializer_list<Change> changes) {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const Change& c : changes) v[(size_t)c.first] = c.second;
            addProgram(name, v);
        };
        preset("Init", {});
        preset("Fat Saw Lead", {{kOsc2Detune, 12.0f}, {kOsc2Level, 80.0f}, {kCutoff, 2200.0f}, {kResonance, 35.0f},
                                {kDlyMix, 25.0f}, {kDlyFeedback, 40.0f}, {kLfoPitch, 0.1f}});
        preset("Sub Bass", {{kOsc1Wave, 3.0f}, {kOsc1Oct, -1.0f}, {kSubLevel, 80.0f}, {kOsc2Level, 0.0f}, {kCutoff, 700.0f},
                            {kEnvAmount, 30.0f}, {kVoiceMode, 1.0f}, {kGlide, 60.0f}});
        preset("Soft Pad", {{kOsc1Wave, 1.0f}, {kOsc2Wave, 2.0f}, {kOsc2Detune, 10.0f}, {kCutoff, 1500.0f},
                            {kAttack, 700.0f}, {kRelease, 1200.0f}, {kFAttack, 600.0f}, {kDlyMix, 30.0f}, {kDlyPing, 1.0f},
                            {kLfoShape, 1.0f}, {kLfoRate, 0.3f}, {kLfoFilter, 20.0f}});
        preset("Pluck", {{kOsc1Wave, 2.0f}, {kAttack, 1.0f}, {kDecay, 180.0f}, {kSustain, 0.0f}, {kRelease, 200.0f},
                         {kCutoff, 900.0f}, {kEnvAmount, 70.0f}, {kFDecay, 160.0f}, {kFSustain, 0.0f}, {kDlyMix, 20.0f}});
        preset("Wobble", {{kOsc1Wave, 2.0f}, {kOsc2Level, 0.0f}, {kSubLevel, 50.0f}, {kCutoff, 500.0f}, {kResonance, 55.0f},
                          {kLfoSync, 1.0f}, {kLfoDiv, (float)kDivisionEighth}, {kLfoFilter, 80.0f}, {kDistMix, 40.0f}});
        preset("Noise Hit", {{kOsc1Level, 0.0f}, {kOsc2Level, 0.0f}, {kNoiseLevel, 100.0f}, {kFilterMode, 1.0f},
                             {kCutoff, 3000.0f}, {kResonance, 50.0f}, {kSustain, 0.0f}, {kDecay, 150.0f}, {kRelease, 120.0f}});
    }

    // ----- lifecycle --------------------------------------------------------
    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        sampleRate_ = sampleRate;
        for (auto& v : voices_)
        {
            v.osc1.setSampleRate(sampleRate); v.osc2.setSampleRate(sampleRate); v.sub.setSampleRate(sampleRate);
            v.filter.setSampleRate(sampleRate);
            v.ampEnv.setSampleRate(sampleRate); v.filtEnv.setSampleRate(sampleRate);
        }
        lfo_.setSampleRate(sampleRate);
        controllers_.prepare(sampleRate, 10.0f);
        volume_.setTime(10.0f, sampleRate);
        delayTime_.setTime(40.0f, sampleRate);
        // Allocating is fine here (never in process()): two seconds of delay per side.
        const int maxDelay = (int)(2.0 * sampleRate) + 16;
        delayL_.prepare(maxDelay); delayR_.prepare(maxDelay);
        reset();
    }

    void reset() override
    {
        for (auto& v : voices_) { v.ampEnv.reset(); v.filtEnv.reset(); v.filter.reset(); v.note = -1; }
        alloc_.reset();
        lfo_.reset();
        controllers_.reset();
        noise_.reseed(0x1234ABCDu);
        delayL_.reset(); delayR_.reset();
        fbToneL_ = fbToneR_ = 0.0f;
        volume_.snap(dbToGain(get(kVolume)));
        delayTime_.snap((float)(0.3 * sampleRate_));
    }

    // ----- audio ------------------------------------------------------------
    void process(mpc::ProcessContext& ctx) override
    {
        updateBlockSettings(ctx);

        // Sample-accurate MIDI: render up to each event's offset, then handle it.
        int pos = 0;
        for (int e = 0; e < ctx.numMidiEvents; ++e)
        {
            const mpc::MidiEvent& ev = ctx.midi[e];
            if (ev.sampleOffset > pos) { render(ctx, pos, ev.sampleOffset); pos = ev.sampleOffset; }
            handleMidi(ev);
        }
        render(ctx, pos, ctx.numFrames);
    }

private:
    static constexpr int kNumVoices = 8;
    static constexpr int kChunk = 64;         // samples rendered per inner loop (fixed scratch size, no allocation)
    static constexpr int kCtrlInterval = 16;  // samples between pitch / filter coefficient updates

    struct Voice
    {
        PolyBlepOsc osc1, osc2, sub;
        SVF filter;
        ADSR ampEnv, filtEnv;
        Smoother glide;          // smooths the MIDI note number, so glide is linear in pitch
        int note = -1;
        float velocity = 1.0f;   // 0..1 raw
        float velGain = 1.0f;
        float prevPhase1 = 0.0f; // for hard sync: osc2 restarts when osc1 wraps
        int ctrl = 0;
    };

    // Per-block snapshot of the parameters (they are atomics that the UI thread writes).
    struct Settings
    {
        int oct1 = 0, oct2 = 0, semi2 = 0, mode = 0, voiceMode = 0, distType = 0;
        float lvl1 = 1, lvl2 = 0, subLvl = 0, noiseLvl = 0, detune2 = 0, pw = 0.5f, glideMs = 0, tuneCents = 0;
        float cutoff = 4000, reso = 0, drive = 0, keyTrack = 0, envAmt = 0, velFilt = 0;
        bool hardSync = false, filterOn = true;
        float velSens = 0, pan = 0, lfoPitch = 0, lfoFilter = 0, lfoAmp = 0, lfoPan = 0, wheelVib = 0, wheelFilter = 0, pressFilter = 0;
        float distGain = 1, distMix = 0, dlyFeedback = 0, dlyMix = 0, dlyToneCoef = 0.5f;
        bool dlySync = false, dlyPing = false;
        float dlyTimeMs = 300; int dlyDiv = 0;
    } s_;

    // Delay time in samples for the current settings and tempo.
    float delaySamples(double bpm) const
    {
        const double samples = s_.dlySync ? (double)beatsToSamples(divisionBeats(s_.dlyDiv), bpm, sampleRate_)
                                          : (double)s_.dlyTimeMs * 0.001 * sampleRate_;
        return (float)samples;
    }

    void updateBlockSettings(mpc::ProcessContext& ctx)
    {
        s_.oct1 = getInt(kOsc1Oct); s_.oct2 = getInt(kOsc2Oct); s_.semi2 = getInt(kOsc2Semi);
        s_.mode = getInt(kFilterMode); s_.voiceMode = getInt(kVoiceMode); s_.distType = getInt(kDistType);
        s_.lvl1 = get(kOsc1Level) * 0.01f; s_.lvl2 = get(kOsc2Level) * 0.01f;
        s_.subLvl = get(kSubLevel) * 0.01f; s_.noiseLvl = get(kNoiseLevel) * 0.01f;
        s_.detune2 = get(kOsc2Detune); s_.pw = get(kPulseWidth) * 0.01f; s_.glideMs = get(kGlide);
        s_.tuneCents = get(kMasterTune);
        s_.hardSync = getBool(kHardSync);
        s_.cutoff = get(kCutoff); s_.reso = get(kResonance) * 0.01f; s_.drive = get(kDrive) * 0.01f;
        s_.keyTrack = get(kKeyTrack) * 0.01f; s_.envAmt = get(kEnvAmount) * 0.01f; s_.velFilt = get(kVelFilter) * 0.01f;
        s_.filterOn = getBool(kFilterOn);
        s_.velSens = get(kVelocity) * 0.01f; s_.pan = get(kPan) * 0.01f;
        s_.lfoPitch = get(kLfoPitch); s_.lfoFilter = get(kLfoFilter) * 0.01f;
        s_.lfoAmp = get(kLfoAmp) * 0.01f; s_.lfoPan = get(kLfoPan) * 0.01f;
        s_.wheelVib = get(kWheelVib); s_.wheelFilter = get(kWheelFilter) * 0.01f; s_.pressFilter = get(kPressFilter) * 0.01f;
        s_.distGain = 1.0f + get(kDistAmount) * 0.01f * 19.0f;
        s_.distMix = get(kDistMix) * 0.01f;
        s_.dlyFeedback = get(kDlyFeedback) * 0.01f; s_.dlyMix = get(kDlyMix) * 0.01f;
        s_.dlyPing = getBool(kDlyPing); s_.dlySync = getBool(kDlySync);
        s_.dlyTimeMs = get(kDlyTime); s_.dlyDiv = getInt(kDlyDiv);
        const double bpm = safeBpm(ctx.transport.tempoValid ? ctx.transport.bpm : 120.0);
        // One-pole lowpass inside the delay feedback loop.
        s_.dlyToneCoef = 1.0f - std::exp(-kTwoPi * clamp(get(kDlyTone), 50.0f, 0.45f * (float)sampleRate_) / (float)sampleRate_);

        alloc_.setBendRange((float)getInt(kBendRange));
        volume_.setTarget(dbToGain(get(kVolume)));
        delayTime_.setTarget(delaySamples(bpm));

        // LFO: free running in Hz, or locked to the song position when synced and playing.
        lfo_.setShape(getInt(kLfoShape));
        if (getBool(kLfoSync))
        {
            lfo_.setTempoSync(bpm, divisionBeats(getInt(kLfoDiv)));
            if (ctx.transport.playing && ctx.transport.ppqValid) lfo_.syncToPpq(ctx.transport.ppqPos);
        }
        else lfo_.setFrequency(get(kLfoRate));

        const float fa = get(kFAttack), fd = get(kFDecay), fs = get(kFSustain) * 0.01f, fr = get(kFRelease);
        const float aa = get(kAttack),  ad = get(kDecay),  as = get(kSustain) * 0.01f,  ar = get(kRelease);
        for (auto& v : voices_)
        {
            v.ampEnv.set(aa, ad, as, ar);
            v.filtEnv.set(fa, fd, fs, fr);
            v.glide.setTime(s_.glideMs, ctx.sampleRate);
            v.osc1.setWave(getInt(kOsc1Wave)); v.osc2.setWave(getInt(kOsc2Wave)); v.sub.setWave(Wave::Sine);
            v.osc1.setPulseWidth(s_.pw); v.osc2.setPulseWidth(s_.pw);
            v.filter.setDrive(1.0f + s_.drive * 9.0f);
        }
    }

    void handleMidi(const mpc::MidiEvent& ev)
    {
        if (ev.isNoteOn())
        {
            // Mono: every older note is released first; the new note takes a fresh voice.
            if (s_.voiceMode == 1) alloc_.allNotesOff([this](int vi) { releaseVoice(vi); });
            const int lastNote = alloc_.lastNote();
            const int vi = alloc_.noteOn(ev.note(), ev.velocity(), nullptr, ev.channel());
            Voice& v = voices_[vi];
            const bool wasSounding = v.ampEnv.isActive();
            v.note = ev.note();
            v.velocity = ev.velocity() / 127.0f;
            v.velGain = lerp(1.0f, v.velocity, s_.velSens);
            if (s_.glideMs > 0.0f && lastNote >= 0) { if (!wasSounding) v.glide.snap((float)lastNote); v.glide.setTarget((float)ev.note()); }
            else v.glide.snap((float)ev.note());
            if (!wasSounding) { v.osc1.resetPhase(); v.osc2.resetPhase(0.25f); v.sub.resetPhase(); v.filter.reset(); }
            v.prevPhase1 = 0.0f;
            v.ampEnv.noteOn(); v.filtEnv.noteOn();
            v.ctrl = 0;   // force a coefficient update on the first sample
        }
        else if (ev.isNoteOff())
        {
            const int vi = alloc_.noteOff(ev.note());
            if (vi >= 0) releaseVoice(vi);
        }
        else if (ev.isAllNotesOff())
        {
            alloc_.allNotesOff([this](int vi) { releaseVoice(vi); });
        }
        else if (ev.isController() && ev.controller() == cc::Sustain)
        {
            controllers_.handle(ev);
            alloc_.setSustain(ev.controllerValue() >= 64, [this](int vi) { releaseVoice(vi); });
        }
        else if (ev.isPitchBend()) alloc_.setPitchBend(ev.pitchBend());
        else controllers_.handle(ev);   // mod wheel, channel pressure, other CCs
    }

    void releaseVoice(int vi) { voices_[vi].ampEnv.noteOff(); voices_[vi].filtEnv.noteOff(); }

    // Render [from, to) of the block: voices into a mono bus, then the global effects into both outputs.
    void render(mpc::ProcessContext& ctx, int from, int to)
    {
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : nullptr;
        while (from < to)
        {
            const int n = (to - from) < kChunk ? (to - from) : kChunk;
            for (int i = 0; i < n; ++i) { controllers_.tick(); lfoBuf_[i] = lfo_.process(); bus_[i] = 0.0f; }
            const float vib = s_.lfoPitch + s_.wheelVib * controllers_.modWheel();   // semitones of pitch LFO

            for (int vi = 0; vi < kNumVoices; ++vi)
            {
                Voice& v = voices_[vi];
                if (!v.ampEnv.isActive()) continue;
                renderVoice(v, bus_, n, vib);
                if (!v.ampEnv.isActive()) alloc_.voiceFinished(vi);   // release finished: free the slot
            }
            for (int i = 0; i < n; ++i)
            {
                float l, r;
                effects(bus_[i], lfoBuf_[i], l, r);
                outL[from + i] = l;
                if (outR) outR[from + i] = r;
            }
            from += n;
        }
    }

    void renderVoice(Voice& v, float* out, int n, float vibSemitones)
    {
        for (int i = 0; i < n; ++i)
        {
            const float fenv = v.filtEnv.process();
            const float aenv = v.ampEnv.process();

            // Control rate: pitch, cutoff and filter coefficients every kCtrlInterval samples.
            if ((v.ctrl++ % kCtrlInterval) == 0)
            {
                const float note = v.glide.value();
                const float lfo = lfoBuf_[i];
                const float hz = alloc_.noteToHz(note) * semitonesToRatio(lfo * vibSemitones) * centsToRatio(s_.tuneCents);
                v.osc1.setFrequency(hz * semitonesToRatio(12.0f * (float)s_.oct1));
                v.osc2.setFrequency(hz * semitonesToRatio(12.0f * (float)s_.oct2 + (float)s_.semi2) * centsToRatio(s_.detune2));
                v.sub.setFrequency(hz * 0.5f);

                const float octaves = s_.envAmt * fenv * 8.0f                                // envelope: up to +-8 octaves
                                    + s_.lfoFilter * lfo * 4.0f                              // LFO: up to +-4 octaves
                                    + s_.keyTrack * (note - 60.0f) / 12.0f                   // key tracking around middle C
                                    + s_.velFilt * (v.velocity - 0.5f) * 4.0f                // velocity
                                    + s_.wheelFilter * controllers_.modWheel() * 3.0f        // mod wheel opens the filter
                                    + s_.pressFilter * controllers_.aftertouch() * 3.0f;     // channel pressure opens it too
                v.filter.set(s_.cutoff * std::pow(2.0f, clamp(octaves, -10.0f, 10.0f)), s_.reso);
            }
            v.glide.process();   // per sample, so short glides stay accurate

            const float o1 = v.osc1.process();
            // Hard sync: restart osc2 each time osc1 wraps around.
            if (s_.hardSync && v.osc1.phase() < v.prevPhase1) v.osc2.resetPhase(0.0f);
            v.prevPhase1 = v.osc1.phase();
            const float mix = o1 * s_.lvl1 + v.osc2.process() * s_.lvl2 + v.sub.process() * s_.subLvl
                            + noise_.process() * s_.noiseLvl;
            const float filtered = s_.filterOn ? v.filter.process(mix, s_.mode) : mix;
            out[i] += filtered * aenv * v.velGain * 0.5f;
        }
    }

    // Global part of the chain for one sample: tremolo + pan, distortion, delay, master volume.
    void effects(float mono, float lfo, float& outL, float& outR)
    {
        const float trem = 1.0f - s_.lfoAmp * 0.5f * (1.0f + lfo);
        float gl, gr;
        equalPowerPan(s_.pan + s_.lfoPan * lfo, gl, gr);
        float l = mono * trem * gl * 1.4142f, r = mono * trem * gr * 1.4142f;   // centre is 0 dB

        if (s_.distMix > 0.0f)
        {
            l = lerp(l, distort(l), s_.distMix);
            r = lerp(r, distort(r), s_.distMix);
        }

        // Stereo delay. Ping-pong feeds the input to the left line only and crosses the feedback.
        const float d = delayTime_.process();
        const float dl = delayL_.readLinear(d), dr = delayR_.readLinear(d);
        fbToneL_ += s_.dlyToneCoef * (dl - fbToneL_);
        fbToneR_ += s_.dlyToneCoef * (dr - fbToneR_);
        fbToneL_ = flushDenormal(fbToneL_); fbToneR_ = flushDenormal(fbToneR_);
        const float fbL = fbToneL_ * s_.dlyFeedback, fbR = fbToneR_ * s_.dlyFeedback;
        if (s_.dlyPing) { delayL_.write(l + fbR); delayR_.write(fbL); }
        else            { delayL_.write(l + fbL); delayR_.write(r + fbR); }
        l += dl * s_.dlyMix; r += dr * s_.dlyMix;

        const float g = volume_.process();
        outL = sanitize(l * g);
        outR = sanitize(r * g);
    }

    float distort(float x) const
    {
        const float y = x * s_.distGain;
        switch (s_.distType)
        {
            case 0:  return fastTanh(y);                                                   // soft clip
            case 1:  return clamp(y, -1.0f, 1.0f);                                         // hard clip
            default: return std::fabs(std::fabs(std::fmod(y - 1.0f, 4.0f)) - 2.0f) - 1.0f; // triangle fold
        }
    }

    double sampleRate_ = 44100.0;
    Voice voices_[kNumVoices];
    VoiceAllocator<kNumVoices> alloc_;
    LFO lfo_;
    MidiControllers controllers_;
    Smoother volume_, delayTime_;
    WhiteNoise noise_;
    DelayLine delayL_, delayR_;
    float fbToneL_ = 0.0f, fbToneR_ = 0.0f;
    float lfoBuf_[kChunk] = {0};
    float bus_[kChunk] = {0};
};

MPC_PLUGIN_ENTRY(AllUIStuff)
