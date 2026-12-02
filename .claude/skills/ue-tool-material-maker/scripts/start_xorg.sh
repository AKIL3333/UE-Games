#!/bin/bash
# start_xorg.sh <display> <gpu index> : a private X display on one NVIDIA GPU for Material Maker on a headless server
# (Xvfb crashes Material Maker; a real X server on the GPU works). Needs sudo, or an Xwrapper.config allowing users.
# Writes a config from xorg_gpu.conf.example with that GPU's PCI BusID. Stop it afterwards by its exact PID:
#   ps -eo pid,cmd | grep "[X]org :7 "     then   sudo kill <that PID>
# (never "pgrep -f Xorg" inside a shell command: it also matches the shell running it)
[ $# -ge 2 ] || { echo "usage: start_xorg.sh <display> <gpu index>  (name the GPU: shared servers reserve cards)"; exit 2; }
DSP=$1; GPU=$2; HERE=$(dirname "$(readlink -f "$0")"); CONF=${XDG_RUNTIME_DIR:-/tmp}/xorg_mm_$DSP.conf
[ -e /tmp/.X11-unix/X$DSP ] && { echo "display :$DSP already up"; exit 0; }
BUS=$(nvidia-smi -i "$GPU" --query-gpu=pci.bus_id --format=csv,noheader | python3 -c "
import sys; b=sys.stdin.read().strip().split(':'); bus=int(b[1],16); dev,fn=b[2].split('.'); print('PCI:%d:%d:%d'%(bus,int(dev,16),int(fn)))")
sed "s/BusID .*/BusID \"$BUS\"/" "$HERE/xorg_gpu.conf.example" > "$CONF"
sudo -n setsid nohup Xorg :$DSP -config "$CONF" -noreset -nolisten tcp -logfile /tmp/xorg_mm_$DSP.log >/dev/null 2>&1 < /dev/null &
for i in $(seq 1 10); do [ -e /tmp/.X11-unix/X$DSP ] && break; sleep 1; done
[ -e /tmp/.X11-unix/X$DSP ] && echo "DISPLAY=:$DSP up on GPU $GPU ($BUS)" || { echo "Xorg did not start: see /tmp/xorg_mm_$DSP.log"; exit 1; }
