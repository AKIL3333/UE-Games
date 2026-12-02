#!/usr/bin/env python3
"""aud_master.py <in dir> <out dir>: Audacity 3.7 (GPL) driven through mod-script-pipe on a private virtual display (:93).
Each WAV is imported, DC-offset removed, loudness-normalised to -18 LUFS, its silent lead-in trimmed, a 0.15 s fade put on its
tail, and exported. First-run dialogs (the update/privacy notice) are dismissed with xdotool; a command that gets no reply in
25 s is reported with a screenshot of the display (a modal dialog), and the run stops. Prints AUD lines."""
import os, sys, time, glob, subprocess, select, re, json

IN, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
os.makedirs(OUT, exist_ok=True)
TD = os.environ.get("TOOLS_DIR", os.path.expanduser("~/ue-tools"))
HOME = TD + "/home/aud"      # a private HOME, so Audacity's settings stay out of yours
APP = os.environ.get("AUDACITY_APP", TD + "/tools/audacity/squashfs-root/AppRun")
DPY = ":93"
uid = os.getuid()
TO, FROM = "/tmp/audacity_script_pipe.to.%d" % uid, "/tmp/audacity_script_pipe.from.%d" % uid
cfg = os.path.join(HOME, ".audacity-data", "audacity.cfg")
if os.path.exists(cfg):
    t = re.sub(r"(?m)^mod-script-pipe=\d+$", "mod-script-pipe=1", open(cfg).read())
    open(cfg, "w").write(t)
xv = subprocess.Popen(["Xvfb", DPY, "-screen", "0", "1600x900x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(2)
env = dict(os.environ, HOME=HOME, DISPLAY=DPY)
au = subprocess.Popen([APP], env=env, stdout=open(os.path.join(OUT, "audacity.log"), "w"), stderr=subprocess.STDOUT, start_new_session=True)


def shot(tag):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-video_size", "1600x900", "-i", DPY, "-frames:v", "1",
                    os.path.join(OUT, "screen_%s.png" % tag)], env=env)


def dismiss():
    """press the default button of any first-run notice (App updates: 'Accept & continue' is reached with Tab x2 + Return)"""
    r = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "App updates"], env=env, capture_output=True, text=True)
    for w in r.stdout.split():
        subprocess.run(["xdotool", "windowactivate", "--sync", w], env=env)
        subprocess.run(["xdotool", "key", "--window", w, "Return"], env=env)
        print("AUD dismissed 'App updates'", flush=True)
        return True
    return False


def stop():
    for p in (au, xv):
        try:
            os.killpg(p.pid, 15) if p is au else p.terminate()
        except Exception:
            pass


for i in range(90):
    dismiss()
    if os.path.exists(TO) and os.path.exists(FROM) and i > 5:
        break
    time.sleep(1)
else:
    shot("nopipe"); print("AUD no script pipe after 90 s"); stop(); sys.exit(1)
time.sleep(2); dismiss()
to = open(TO, "w")
fd = os.open(FROM, os.O_RDONLY | os.O_NONBLOCK)
buf = b""


def cmd(c, timeout=25.0):
    global buf
    to.write(c + "\n"); to.flush()
    t0 = time.time()
    while b"\n\n" not in buf:
        if time.time() - t0 > timeout:
            shot("stuck"); print("AUD STUCK on", c, "(screenshot screen_stuck.png)", flush=True); stop(); sys.exit(3)
        r, _, _ = select.select([fd], [], [], 0.5)
        if r:
            try:
                buf += os.read(fd, 65536)
            except BlockingIOError:
                pass
    reply, buf = buf.split(b"\n\n", 1)
    reply = reply.decode("utf-8", "replace")
    ok = "BatchCommand finished: OK" in reply
    print("AUD", "ok " if ok else "BAD", c[:80], "" if ok else reply[-240:].replace("\n", " | "), flush=True)
    return ok, reply


def master(f):
    name = os.path.basename(f)
    cmd('Import2: Filename="%s"' % f)
    cmd("SelectAll:")
    cmd('TruncateSilence: Threshold=-80 Minimum=0.25 Truncate=0 Action="Truncate Detected Silence" Independent=0')
    cmd("SelectAll:")
    cmd("Normalize: PeakLevel=-1 ApplyGain=1 RemoveDcOffset=1 StereoIndependent=0")
    cmd("LoudnessNormalization: StereoIndependent=0 LUFSLevel=-18 RMSLevel=-20 DualMono=1 NormalizeTo=0")
    # loudness matching can push a quiet-but-peaky sound over full scale: when the predicted peak (raw peak + the loudness gain,
    # measured here with pyloudnorm) is above -1 dBFS, pull it back down to -1 dBFS (only ever down)
    import numpy as np, soundfile as sf, pyloudnorm as pl
    a, sr = sf.read(f)
    peak = float(np.abs(a).max()) if a.size else 0.0
    secs = len(a) / sr
    if peak == 0.0:
        print("AUD %s is silent: no loudness to match" % name, flush=True)
    elif secs < 0.4:
        # pyloudnorm needs one 0.4 s block (shorter raises ValueError): level a click or tick by its peak, as master.py does
        cmd("SelectAll:")
        cmd("Normalize: PeakLevel=-1 ApplyGain=1 RemoveDcOffset=0 StereoIndependent=0")
        print("AUD %s is %.2f s, too short to measure loudness: levelled by peak (-1 dBFS)" % (name, secs), flush=True)
    else:
        pk = -1.0                                                                   # after the first normalize the peak is -1 dBFS
        gain = -18.0 - pl.Meter(sr).integrated_loudness(a / peak * 10 ** (-1 / 20))
        if pk + gain > -1.0:
            cmd("SelectAll:")
            cmd("Normalize: PeakLevel=-1 ApplyGain=1 RemoveDcOffset=0 StereoIndependent=0")
            print("AUD peak guard on %s (predicted %+.1f dBFS)" % (name, pk + gain), flush=True)
    ok, info = cmd("GetInfo: Type=Clips Format=JSON")
    end = None
    try:
        js = json.loads(info[info.index("["):info.rindex("]") + 1])
        end = max(c["end"] for c in js)
    except Exception as ex:
        print("AUD clip info unreadable:", str(ex)[:80])
    if end:
        cmd("Select: Start=%.4f End=%.4f Track=0 TrackCount=1 Mode=Set" % (max(0.0, end - 0.15), end))
        cmd("FadeOut:")
    cmd("SelectAll:")
    cmd('Export2: Filename="%s" NumChannels=2' % os.path.join(OUT, name), timeout=60)
    cmd("SelectAll:")
    cmd("RemoveTracks:")


# whatever happens to one file, Xvfb on :93 and Audacity are stopped, or the next run finds the display and the pipes taken
try:
    for f in sorted(glob.glob(os.path.join(IN, "*.wav"))):
        master(f)
    shot("end")
    try:
        to.write("Exit:\n"); to.flush()
    except Exception:
        pass
    time.sleep(3)
finally:
    stop()
print("AUD done", len(glob.glob(os.path.join(OUT, "*.wav"))), "files")
