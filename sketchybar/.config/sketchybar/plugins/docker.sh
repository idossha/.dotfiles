#!/bin/bash
# Docker Desktop: running container count.
source "$CONFIG_DIR/colors.sh"

DOCKER_BIN="$(command -v docker || echo /usr/local/bin/docker)"
# Every call has a time limit: a Docker that does not answer would otherwise leave
# stuck processes behind each update, until macOS can start no more.
TIMEOUT_BIN="$(command -v timeout || echo /opt/homebrew/bin/timeout)"

if ! pgrep -qx "Docker Desktop" && ! pgrep -qf "com.docker.backend"; then
  sketchybar --set "$NAME" icon.color=$MUTED label="" label.drawing=off
  exit 0
fi

if ! IDS="$("$TIMEOUT_BIN" -k 1 5 "$DOCKER_BIN" ps -q 2>/dev/null)"; then
  sketchybar --set "$NAME" icon.color=$YELLOW label="…" label.drawing=on
  exit 0
fi
COUNT="$(printf '%s' "$IDS" | grep -c .)"

if [ "$COUNT" -gt 0 ]; then
  sketchybar --set "$NAME" icon.color=$ACCENT label="$COUNT" label.drawing=on
else
  sketchybar --set "$NAME" icon.color=$TEXT_DIM label="0" label.drawing=on
fi
