#!/usr/bin/env python3
"""The final video from a filmed take: every frame in order (no trimming), an optional soundtrack, a short fade in and
out, two-pass x264 at the bitrate that fills a size cap.

    python3 make_video.py <frames_dir> <out.mp4> [--audio soundtrack.wav] [--fps 30] [--maxmb 92] [--maxsec 119] [--preset medium]

  --maxmb   target size in MiB (default 92; set it a little under your delivery limit). Two-pass x264 at the bitrate that
            fills it measured SSIM 0.989 at 1280x720 against a 129 MB CRF 17 encode.
  --maxsec  refuse (exit 1) a take longer than this, never trim it: cutting the run drops the ending and the result screen.
            Make the run itself shorter (time each phase from the take, cut repeated non-play phases).
  --preset  x264 preset: medium for review takes (about twice as fast), slow for the final video. Check the stream's settings
            string afterwards (subme=8 is slow, subme=7 medium): a launcher that drops the variable encodes the wrong preset.
  --audio   a WAV the length of the take (shorter is padded with silence, longer cut). Build it from the game's own sound
            event log (the game logs every one-shot, loop start, fade and stop with its time, because a muted test run has no
            live audio), so a film made under -nosound still gets its soundtrack.
If frames.csv sits beside the frames, its row count must equal the frame count (a frame the writer dropped fails here).
Needs numpy, soundfile and ffmpeg (on PATH, or set FFMPEG).
"""
import argparse, glob, os, shutil, subprocess, sys, tempfile

import numpy as np


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("frames_dir"); ap.add_argument("out"); ap.add_argument("--audio"); ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--maxmb", type=float, default=92.0); ap.add_argument("--maxsec", type=float, default=119.0); ap.add_argument("--preset", default="medium")
    a = ap.parse_args()
    ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
    frames = sorted(glob.glob(os.path.join(a.frames_dir, "f_*.png")) + glob.glob(os.path.join(a.frames_dir, "f_*.jpg")))
    n = len(frames)
    if n < 2: raise SystemExit(f"no frames in {a.frames_dir}")
    csv = os.path.join(a.frames_dir, "frames.csv")
    if os.path.exists(csv):
        rows = sum(1 for l in open(csv) if l.strip()) - 1
        if rows != n: raise SystemExit(f"REFUSED: {n} frames but frames.csv lists {rows}: a frame was dropped or a write failed")
    dur = n / a.fps
    if dur > a.maxsec: raise SystemExit(f"REFUSED: the take is {dur:.1f} s, over --maxsec {a.maxsec:.0f} s; cutting it would drop the ending")
    ext = os.path.splitext(frames[0])[1]
    with tempfile.TemporaryDirectory() as tmp:
        for k, f in enumerate(frames): os.symlink(os.path.abspath(f), os.path.join(tmp, "c_%06d%s" % (k, ext)))
        wav = os.path.join(tmp, "cut.wav")
        import soundfile as sf
        if a.audio:
            snd, sr = sf.read(a.audio, dtype="float32", always_2d=True); want = int(dur * sr); snd = snd[:want]
            if len(snd) < want: snd = np.concatenate([snd, np.zeros((want - len(snd), snd.shape[1]), np.float32)])
            fo = int(1.0 * sr); snd[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None]
        else:
            sr = 48000; snd = np.zeros((int(dur * sr), 2), np.float32)
        sf.write(wav, snd, sr)
        ak = 192; vk = int(a.maxmb * 8388.608 * 0.98 / dur - ak)
        print(f"{n} frames, {dur:.1f} s; target {a.maxmb:.0f} MiB -> video {vk} kbit/s, audio {ak} kbit/s, preset {a.preset}")
        vf = f"fade=t=in:st=0:d=0.6,fade=t=out:st={max(0.0, dur - 1.0):.3f}:d=1.0"; plog = os.path.join(tmp, "x264pass")
        src = ["-framerate", str(a.fps), "-i", os.path.join(tmp, "c_%06d" + ext)]
        enc = ["-c:v", "libx264", "-preset", a.preset, "-b:v", f"{vk}k", "-passlogfile", plog, "-pix_fmt", "yuv420p", "-vf", vf]
        subprocess.run([ff, "-y", "-loglevel", "error", *src, *enc, "-pass", "1", "-an", "-f", "mp4", os.devnull], check=True)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        subprocess.run([ff, "-y", "-loglevel", "error", *src, "-i", wav, *enc, "-pass", "2", "-c:a", "aac", "-b:a", f"{ak}k",
                        "-af", "afade=t=in:st=0:d=0.6", "-shortest", "-movflags", "+faststart", a.out], check=True)
    size = os.path.getsize(a.out)
    print(f"wrote {a.out}  {dur:.1f} s  {size / 1e6:.1f} MB")
    if size >= 100e6: print(f"OVER_LIMIT the video is {size / 1e6:.1f} MB"); sys.exit(1)


if __name__ == "__main__":
    main()
