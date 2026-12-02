# Headless readers, run as: CR_TRACE=<utrace> CR_OUT=<csv> CR_MODE=anim|cvd UnrealEditor-Cmd <uproject> -run=pythonscript -script=<this file> -nullrhi
import os, unreal
t, o, m = os.environ["CR_TRACE"], os.environ["CR_OUT"], os.environ.get("CR_MODE", "anim")
r = unreal.CRTraceRead.read_anim(t, o) if m == "anim" else unreal.CRTraceRead.read_cvd(t, o)
unreal.log("CR_READ " + r)
