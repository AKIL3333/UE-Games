# Walkthrough: a set of UI and sci-fi sounds, and a film that passes the checks

## A. Making sounds

1. **List what you need,** one line per sound, with its job and length: UI select (80 ms), power-up (1.5 s), zap (0.3 s),
   drone (6 s loop), alarm (1.5 s).
2. **Shortlist patches by measurement.** Edit the patch list and the note in `scripts/pick.py`, then run it. It renders
   each candidate with one note and prints its crackle bursts, peak and RMS. Listen only to the two or three cleanest.

   Good starting categories:

   | Sound | Category to look in |
   |---|---|
   | UI blips | Plucks, short Keys |
   | Power-ups, zaps, whooshes, alarms | FX |
   | Drones and hums | Pads, with long low notes |
   | Impacts | Percussion |

3. **Render the set.** Fill `JOBS` in `scripts/surge_render.py` with `(name, patch, [(note, velocity, start, length)],
   seconds)`, then run it.
   - UI sounds: high notes (MIDI 80-90), very short.
   - Drones: low notes (MIDI 30-40), several seconds.
   - Variants: change the note, the velocity and the length slightly, so repeats do not sound identical.
4. **Check every render:** `crackle.py out/*.wav` must give 0 bursts. Drop or replace any patch that crackles.
5. **Master** with `scripts/master.py out/*.wav -o mastered`. It:
   - removes any DC offset, trims the silent lead-in and fades the tail (0.12 s);
   - with `--loop` (loops and beds) it does neither, so the seam stays seamless;
   - measures the loudness and applies one linear gain to -18 LUFS for effects, capped so the peak stays at or under
     -1 dBFS (`LIMITED` in its output means it hit the cap);
   - levels sounds under ~0.4 s by peak, since they cannot be loudness-measured.

   Do not use a dynamic normaliser (ffmpeg `loudnorm` in its default mode): it adds clicks.

   Match each new sound to the one it replaces **by loudness**.
6. **Record it:** keep each WAV with a JSON of its patch, notes and mastering. Note in the asset ledger that it was made
   with Surge XT (GPL-3.0) and that the output is yours.

## B. Ambience beds that do not crackle

- Build loops long (40 s or more) and smooth. A few seconds looped with noise "drips" packed in plays as a steady crackle.
- To stretch a short recording, re-grain it: overlapping Hann-windowed grains taken from random places, crossfaded.
- Low-pass anything heard through glass or walls. Use a zero-phase filter (`scipy.signal.sosfiltfilt`).
- Run `crackle.py` on the bed itself before using it, and level it with `master.py --loop`.

## C. A calm score with no dings

1. Pick one key and a short progression (for example Dmaj7 Bm7 Gmaj7 A), and a slow tempo (60-80 bpm).
2. Render each layer separately from Init templates or soft pad patches: pad chords (slow attack, long release),
   strings on the upper notes, a sine bass on the roots, and soft noise drums (a sine-sweep kick, filtered noise
   brushes). Keep the bass and drums low in the mix, so the pads lead.
3. Add a long reverb and fold the reverb tail onto the start of the loop, so it loops with no gap.
4. For an adaptive score, render the layers at the same length and tempo and fade them in with the game state.
5. Check every cue with `ping.py`: 0 high dings. Plucks, bells and short sine notes are the usual cause; replace the
   note's patch with a pad, or drop the top note and low-pass the layer.
6. Check with `crackle.py`, then level with `master.py --loop --lufs -21` (music usually sits a few dB under the
   effects; `--loop` keeps the seam intact).

## D. Checking a gameplay film's sound

1. `ping.py film.mp4 --times`: the dings and when they happen. Repeating dings while the player moves are the sound
   players describe as a bell ringing throughout.
2. `crackle.py film.mp4 --sec`: the bursts per second. Bursts that line up with footsteps, impacts or speech are
   expected. A steady rate under everything is a crackly source.
3. `clicks.py film.mp4`:
   - clicks per second, which should line up with real hard sounds;
   - dropouts, which must be 0: they mean the recording ran under load;
   - clipped samples, which must be 0.
4. Find the source of any unexplained burst: run `crackle.py` on each looping source WAV, and on the film's sound
   around the worst seconds.
5. Fix, re-render, and run the checks again on the final file.
