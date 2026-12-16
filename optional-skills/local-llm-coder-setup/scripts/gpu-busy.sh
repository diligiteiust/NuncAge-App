#!/usr/bin/env bash
# gpu-busy.sh [self-pid]: is the Mac GPU taken by another heavy job? Prints the reason and exits 0 if busy, 1 if free.
# Checks: gpu.lock held by another live job, AssetFurnace chains (/api/chains "running"), 3D forge processes
# (TRELLIS/Pixal3D/Hunyuan children), AssetFurnace CPU as a fallback, and LM Studio actively generating.
AGENT_DIR="$HOME/local-dev-agent"; LOCK="$AGENT_DIR/gpu.lock"; SELF_PID="${1:-}"
if [ -f "$LOCK" ]; then
  LPID=$(sed -n 's/^PID=//p' "$LOCK"); LREASON=$(sed -n 's/^REASON=//p' "$LOCK")
  if [ -n "$LPID" ] && [ "$LPID" != "$SELF_PID" ] && kill -0 "$LPID" 2>/dev/null && [ "$LREASON" != "shared-coder" ]; then
    echo "gpu.lock held by PID $LPID ($LREASON)"; exit 0; fi
fi
CH=$(curl -s -m 3 -H 'X-AssetFurnace-Request: 1' http://127.0.0.1:8777/api/chains 2>/dev/null)
if [ -n "$CH" ] && printf '%s' "$CH" | python3 -c 'import json,sys
try: d=json.load(sys.stdin)
except Exception: sys.exit(1)
r=d.get("running")
sys.exit(0 if r else 1)' 2>/dev/null; then
  echo "AssetFurnace is generating (a chain is running)"; exit 0
fi
if pgrep -f 'trellis-cli|pixal3d|hunyuan_mlx|run_mlx|mflux' >/dev/null; then echo "3D forge process (TRELLIS/Pixal3D/Hunyuan/image model) running"; exit 0; fi
AF=$(pgrep -f 'viewer/serve.py' | head -1)
if [ -n "$AF" ] && [ -z "$CH" ]; then
  C=$(ps -o %cpu= -p "$AF" 2>/dev/null | tr -d ' ')
  if awk -v c="${C:-0}" 'BEGIN{exit !(c>=60)}'; then echo "AssetFurnace busy (serve.py CPU ${C}%, status API unavailable)"; exit 0; fi
fi
LOGF=$(ls -t "$HOME"/.lmstudio/server-logs/*/*.log 2>/dev/null | head -1)
if [ -n "$LOGF" ] && [ $(( $(date +%s) - $(stat -f %m "$LOGF") )) -lt 20 ] && tail -n 5 "$LOGF" | grep -qE 'Prompt processing|Streaming response|Generated'; then
  echo "LM Studio is generating"; exit 0; fi
exit 1
