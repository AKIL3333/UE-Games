---
name: ue-tool-surge-xt
description: >-
  Synthesised game sounds rendered offline with the Surge XT synthesizer (GPL-3.0; the rendered audio is yours) through
  Python's pedalboard, plus the crackle and click checks every sound and every gameplay film should pass, mastering to a
  loudness target, and Audacity for editing by ear. Covers loading factory patches into the plugin state, rendering
  MIDI notes to WAV, building sounds from an Init template by parameter name, choosing patches by measurement, levelling
  without clicks, a ding (bell) check, composing calm score cues, and making ambience that does not crackle. Setup, a
  walkthrough, traps and scripts included. Use it for UI blips, power-ups, zaps, drones, hums, radios, alarms and sci-fi machinery
  no recording gives, for pads and calm score cues, and whenever someone says the audio crackles, pops, clicks, cuts
  out, sounds samey, or has a bell ringing all the time.
---

# Surge XT sounds, and the crackle and click checks

## What it fixes

Synthetic sounds (UI, sci-fi, drones, alarms) assembled from the same free recordings in every game sound samey, and
some needed sounds have no recording at all. Surge XT is a full synthesizer with hundreds of factory patches. Rendered
offline from Python, it gives fresh sounds on a server with no audio device or display.

The checks matter just as much. Crackle (short bursts in the 2-8 kHz band), clicks, dropouts and clipping get into games
from crackly patches, from short noise-filled ambience loops, and from recordings made under load. A listener hears them
as broken sound.

**Targets:** 0 crackle bursts on a synthetic render after its attack (`crackle.py` counts a percussive one-shot's own
hard onset as one burst: a hit or a slam reads 1, and that one is the sound, not a fault); loudness -18 LUFS ±0.5 for effects, set by one linear gain; peak
at or under -1 dBFS; 0 dropouts and 0 clipped samples; 0 unwanted dings in music and in sounds that repeat while the
player moves; on a whole film, every remaining burst explained (a footstep, an impact).

## Use it, skip it

| Use | Skip |
|---|---|
| UI blips and selects, power-ups, zaps, lasers, drones, hums, radio static, alarms, machinery | Natural sounds: steps, water, wood, cloth, voices (recordings win) |
| Sounds no recording gives | Music that needs real instruments or a vocal |
| Calm score cues composed note by note: pads, strings, a sine bass, soft noise drums, all in one key | |
| **The checks: on every render, every looping bed, every film** | Never skip the checks |

## Quick start

```bash
export SURGE_VST="$TOOLS_DIR/tools/surge/usr/lib/vst3/Surge XT.vst3"
export SURGE_PATCHES="$TOOLS_DIR/tools/surge/usr/share/surge-xt/patches_factory"
$TOOLS_DIR/venv/py311/bin/python scripts/pick.py              # candidate patches: crackle bursts, peak, RMS for each
$TOOLS_DIR/venv/py311/bin/python scripts/surge_render.py      # edit JOBS: (name, patch, notes, seconds) -> out/<name>.wav
$TOOLS_DIR/venv/py311/bin/python scripts/surge_params.py      # or: from an Init template, parameters set by name
$TOOLS_DIR/venv/py311/bin/python scripts/crackle.py out/*.wav
$TOOLS_DIR/venv/py311/bin/python scripts/master.py out/*.wav -o mastered    # one linear gain to -18 LUFS
$TOOLS_DIR/venv/py311/bin/python scripts/ping.py mastered/*.wav            # bell-like dings
$TOOLS_DIR/venv/py311/bin/python scripts/clicks.py final_film.mp4
```
Setup: [references/setup.md](references/setup.md). Step by step: [references/walkthrough.md](references/walkthrough.md).

## How a patch is loaded (the non-obvious part)

1. A factory `.fxp` file is a 60-byte header followed by Surge's own patch chunk, which starts with `sub3`.
2. The plugin's state (`plugin.raw_state` in pedalboard) is XML whose `<IComponent>` element holds that same chunk, in
   JUCE's own base64: `<size>.<6-bit little-endian groups>`, not standard base64.
3. Put `juce_b64(fxp[60:])` into `<IComponent>` and write the state back.
4. **Render ~1 s of silence first.** Surge swaps a new patch in on its audio thread, so notes played at once are lost or
   use the old patch.
5. Play MIDI notes `(note, velocity, start s, length s)` and write 48 kHz, 24-bit WAV.

## Building from an Init template (no finished patches)

When a project allows no factory or third-party patches, or a sound must be tuned exactly (one tone per note of a
chord), start from `Templates/Init Sine` or `Init Saw` and set parameters by name (`scripts/surge_params.py`):

- About 600 parameters; scene A is `a_...`: `a_osc_1_type`, `a_osc_1_unison_voices`, `a_filter_1_type`,
  `a_filter_1_cutoff`, `a_amp_eg_attack`, `a_amp_eg_release`, `a_noise_mute`. List them with `--list <regex>`.
- Many parameters only take listed strings (`'LP 12 dB'`, `'3 voices'`, `'902.5 ms'`, `'1.59 s'`). `set_param()` takes
  the exact string, or a number in ms or Hz and picks the nearest listed value. A wrong name or value stops with the
  allowed ones.
- Load the template, render ~1 s of silence, then set the parameters, then play the notes.
- The JSON beside each WAV records the template and every value as set, so the sound can be remade.

## Done when

- Crackle: 0 bursts on each synthetic render after its attack; the real gate is the mixed film, where every burst is
  matched to the onset of a sound that was logged on that frame.
- Loudness -18 LUFS ±0.5 for effects, from one linear gain (`master.py`); peak at or under -1 dBFS. Sounds under
  ~0.4 s levelled by peak.
- Dings (`ping.py`): 0 "high" dings in calm music and in any sound that repeats while the player moves, unless the
  design asks for chimes.
- Clicks: 0 dropouts, 0 clipped samples.
- Heard in the game's mix, at the level of the sounds around it.
- For a film: crackle and clicks run on the final file, and every remaining spike explained.

## Traps

- Patch names say little about quality. Some patches crackle in every render: measure, then listen.
- **The crackle that remains usually comes from a patch's noise oscillator.** Mute it (`a_noise_mute`), lower it, or
  low-pass the render with a zero-phase filter (forward and backward, e.g. `scipy.signal.sosfiltfilt`), which does not
  smear the attack.
- **Never level with a dynamic loudness filter** (ffmpeg `loudnorm` in its default mode). It changes the gain inside
  the sound and adds clicks. Measure the loudness and apply one linear gain (`master.py`). ffmpeg's two-pass
  `loudnorm` with the measured values and `linear=true` is also one gain, but only if its second pass reports
  `"normalization_type": "linear"`. It falls back to dynamic when the peak target cannot be met.
- **There is no wind patch.** Take a noise patch (Radio Noise), run it through two low-pass filters and crossfade them
  by a slow gust curve (`fc_audio.py` in `ue-game-tools/scripts/reference/environment/`).
- **Filter the whole signal, then crossfade.** Filtering in short slices clicks at every join.
- **Very short sounds cannot be loudness-measured** (under ~0.4 s they read -inf LUFS). Level them by peak.
- **Dings make a score unpleasant.** Plucks, bells, sine blips and the output of generative music models ring after
  each onset; under gameplay players hear "a bell ringing all the time". For calm cues use soft-attack pads and
  strings and check with `ping.py`.
- Match a new sound to the one it replaces **by loudness, not peak**.
- Short ambience loops with sparse noise drips sound like a crackling record under a quiet mix. Build beds long (40 s+)
  and smooth: re-grain short recordings with overlapping Hann windows from random places, and low-pass anything heard
  through glass.
- Dropouts in a film's sound mean it was recorded under load. Re-record it, or use a clean take of the same run.
- Never ship Surge, pedalboard or Audacity (all GPL) inside a game or its library. Ship the WAVs, with the patch and
  notes in a JSON beside each.

## Scripts

| Script | What it does |
|---|---|
| `scripts/surge_render.py` | Renders a list of jobs (patch, notes, length) to WAV; prints the peak and RMS of each |
| `scripts/pick.py` | Renders candidate patches with one note and prints crackle bursts, peak and RMS, so only clean ones are listened to |
| `scripts/surge_params.py` | Builds sounds from an Init template with parameters set by name (numbers mapped to the nearest allowed value); `--list` shows them; writes each WAV with a JSON of every value set |
| `scripts/master.py` | DC, lead-in trim, tail fade (`--loop` skips both), then one linear gain to a LUFS target (peak target for short sounds), capped at the peak ceiling; never reshapes the wave |
| `scripts/ping.py` | Bell-like dings: onsets followed by a narrow ringing peak, per minute, and those at 900 Hz+ (`--times` lists them); runs on WAVs and films |
| `scripts/crackle.py` | Bursts per second in the 2-8 kHz band (`--sec` for every second) |
| `scripts/clicks.py` | Sample-jump clicks, dropouts (flat runs ≥ 2 ms inside sound) and clipped samples, per second |
| `scripts/aud_master.py` | Audacity driven through mod-script-pipe on a virtual display (DC, -18 LUFS, trim, fade). It works but is brittle, and needs `xdotool`: a pattern for hand use. `master.py` does the same job without it |
