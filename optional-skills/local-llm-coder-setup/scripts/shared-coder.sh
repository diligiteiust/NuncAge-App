#!/usr/bin/env bash
# shared-coder.sh start|stop|status|restart : control the always-on shared coder proxy (0.0.0.0:1235).
# The proxy starts llama-server on demand (127.0.0.1:1236) and stops it after 15 idle minutes.
LABEL=com.example.shared-coder; PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
case "\${1:-status}" in
  start) launchctl bootstrap gui/$(id -u) "$PLIST" 2>/dev/null || launchctl kickstart gui/$(id -u)/$LABEL; sleep 1 ;;
  stop)  launchctl bootout gui/$(id -u)/$LABEL 2>/dev/null; "$HOME/local-dev-agent/stop-coding-server.sh" >/dev/null ;;
  restart) "$0" stop; sleep 1; "$0" start ;;
esac
echo "proxy: $(launchctl print gui/$(id -u)/$LABEL >/dev/null 2>&1 && echo loaded || echo not-loaded)"
curl -s -m 3 http://127.0.0.1:1235/health || echo "proxy not answering on :1235"
echo
if [ -f "$HOME/local-dev-agent/gpu.lock" ]; then echo "gpu.lock:"; cat "$HOME/local-dev-agent/gpu.lock"; else echo "gpu.lock: free"; fi
