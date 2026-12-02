#!/usr/bin/env python3
"""exact.py: a frame-exact 60 fps film from a screen recording of the game run with  -cap=N -UseFixedTimeStep -FPS=60
(the game-side cap and corner marker: frame_cap.cpp).

The game then advances 1/60 s a frame however slowly it really renders, and marks each frame in the bottom-left corner with one of
three greys in turn. This reads the recording, takes each game frame once (the middle sample of each run of one grey), checks that
the greys go 0,1,2,0,1,2 with none skipped, blacks the marker out and writes the frames at 60 fps (x264), with the sound of a
real-time take laid under it (shifted so both films leave the title at the same moment).

    python3 exact.py <recording.mp4 | 'frames/f_%06d.png'> <out.mp4> [--audio <realtime take.mp4>] [--bitrate 6900k] [--holds 2160,2460]
--holds: recording frames (PNG slots) where the game deliberately repeats the next frame (a writer that drops the frame drawn
on a camera cut and fills its slot with the next): that marker jump is reported as a hold, not a skip, and both slots are kept,
so the output keeps one frame per slot and the timeline's length.
Prints EXACT ok/WARNING with the frames kept and any skipped markers."""
import subprocess, sys, json

src, out = sys.argv[1], sys.argv[2]
audio = sys.argv[sys.argv.index("--audio") + 1] if "--audio" in sys.argv else None
bitrate = sys.argv[sys.argv.index("--bitrate") + 1] if "--bitrate" in sys.argv else "6900k"
holds = {int(x) for x in sys.argv[sys.argv.index("--holds") + 1].split(",") if x} if "--holds" in sys.argv else set()


def probe(p):
    j = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", p]))
    s = j["streams"][0]; return int(s["width"]), int(s["height"])


W, H = probe(src)
# pass 1: the marker's grey in every recorded frame (a 4x4 patch inside the 8 px square)
raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", src, "-vf", "crop=4:4:2:%d" % (H - 6), "-pix_fmt", "gray", "-f", "rawvideo", "-"])
vals = [sum(raw[i:i + 16]) / 16.0 for i in range(0, len(raw), 16)]
# three greys, whatever the recorder's levels: cluster the values (1-D k-means from the low, middle and high of the range)
sv = sorted(vals); cen = [sv[len(sv) // 50], sv[len(sv) // 2], sv[-len(sv) // 50 - 1]]
for _ in range(12):
    g = [[], [], []]
    for v in vals: g[min(range(3), key=lambda k: abs(v - cen[k]))].append(v)
    cen = [sum(x) / len(x) if x else cen[k] for k, x in enumerate(g)]
order = sorted(range(3), key=lambda k: cen[k])
lev = [order.index(min(range(3), key=lambda k: abs(v - cen[k]))) for v in vals]
print("EXACT marker greys %s" % [round(cen[k]) for k in order])
# runs of one level -> one game frame each; keep the middle sample of each run
runs = []; s0 = 0
for i in range(1, len(lev) + 1):
    if i == len(lev) or lev[i] != lev[s0]:
        runs.append((lev[s0], s0, i - 1)); s0 = i
# the game's own frames start when the marker starts cycling: drop a leading run longer than 2 s (loading) and anything before it
skips = 0; keep = []; nhold = 0
prev = None
for L, a, b in runs:
    if prev is not None and L != (prev + 1) % 3:
        if a in holds and b == a + 1: nhold += 1; print("EXACT hold at recording frame %d (listed cut, kept twice)" % a); keep += [a, b]; prev = L; continue
        skips += 1; print("EXACT skip before game frame %d (%.3f s of game frames, recording frame %d)" % (len(keep), len(keep) / 60.0, a))
    prev = L; keep.append((a + b) // 2)
print("EXACT recording %d frames, %d game frames, marker skips %d, run lengths min %d max %d" % (len(lev), len(keep), skips, min(b - a + 1 for _, a, b in runs), max(b - a + 1 for _, a, b in runs)))
keepset = set(keep)
# pass 2: decode, keep, black the marker out, encode at 60 fps
dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, bufsize=1 << 24)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "%dx%d" % (W, H), "-r", "60", "-i", "-",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", out + ".video.mp4"], stdin=subprocess.PIPE, bufsize=1 << 24)
fs = W * H * 3 // 2; n = 0; black = bytes([16]) * 10
while True:
    buf = dec.stdout.read(fs)
    if len(buf) < fs: break
    if n in keepset:
        b = bytearray(buf)
        for y in range(H - 10, H): b[y * W:y * W + 10] = black
        enc.stdin.write(b)
    n += 1
enc.stdin.close(); enc.wait(); dec.wait()


def first_cut(p):
    """the time the film leaves the title: the first big scene change"""
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", p, "-t", "60", "-vf", "select='gt(scene,0.25)',showinfo", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    for line in r.splitlines():
        if "pts_time:" in line:
            return float(line.split("pts_time:")[1].split()[0])
    return None


if audio:
    ta, tb = first_cut(audio), first_cut(out + ".video.mp4")
    off = (ta - tb) if ta is not None and tb is not None else 0.0
    print("EXACT title ends at %.3f s in the sound take, %.3f s in the exact film: %s trimmed by %.3f s" % (ta or -1, tb or -1, "sound" if off >= 0 else "picture", abs(off)))
    # the film that starts earlier is trimmed at its head, so both start together
    cmd = ["ffmpeg", "-v", "error", "-y"] + (["-i", out + ".video.mp4", "-ss", "%.3f" % off, "-i", audio] if off >= 0 else ["-ss", "%.3f" % (-off), "-i", out + ".video.mp4", "-i", audio])
    cmd += ["-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-preset", "slow", "-b:v", bitrate, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out]
    subprocess.check_call(cmd)
else:
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", out + ".video.mp4", "-c:v", "libx264", "-preset", "slow", "-b:v", bitrate, "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", out])
print("EXACT %s %s frames=%d seconds=%.1f skips=%d holds=%d" % ("ok" if skips == 0 else "WARNING", out, len(keep), len(keep) / 60.0, skips, nhold))
