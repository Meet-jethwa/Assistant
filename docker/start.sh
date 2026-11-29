#!/bin/bash
# start.sh — boots the entire fake computer inside the container.
# WHY a single script: Docker runs one CMD. This script starts everything
# in the right order so each service is ready before the next one starts.

set -e   # stop immediately if any command fails

# Clean stale X11 & D-Bus lock/socket files from any previous container crash
rm -f /tmp/.X1-lock /tmp/.X11-unix/X1 /tmp/dbus-session-1 || true

echo "=== Starting virtual screen (Xvfb) ==="
# Xvfb creates a fake monitor. :1 is the display number. We always use :1.
# -screen 0 sets resolution. depth 24 = full colour.
Xvfb :1 -screen 0 ${SCREEN_WIDTH}x${SCREEN_HEIGHT}x${SCREEN_DEPTH} &
XVFB_PID=$!
sleep 1   # give Xvfb a moment to be ready

echo "=== Starting D-Bus & AT-SPI accessibility bus ==="
export DISPLAY=:1
export DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/dbus-session-1
export GTK_MODULES=gail:atk-bridge
export QT_ACCESSIBILITY=1
dbus-daemon --session --address="$DBUS_SESSION_BUS_ADDRESS" --nofork --nopidfile &
sleep 0.5
/usr/libexec/at-spi-bus-launcher --launch-immediately &
sleep 0.5

echo "=== Starting XFCE desktop ==="
# startxfce4 starts the desktop on display :1 using the shared D-Bus session.
DISPLAY=:1 startxfce4 &
XFCE_PID=$!
sleep 3   # XFCE needs a few seconds to draw the desktop

echo "=== Starting x11vnc ==="
# x11vnc reads the virtual screen and serves it as a VNC stream.
# -display :1   = read from our virtual screen
# -nopw         = no password (safe for local Docker dev only)
# -listen 0.0.0.0 = accept connections from outside the container
# -forever      = keep running even after a client disconnects
# -shared       = allow more than one viewer at once
x11vnc -display :1 -nopw -listen 0.0.0.0 -forever -shared &
VNC_PID=$!
sleep 1

echo "=== Starting noVNC web viewer ==="
# In Ubuntu 22.04, novnc installs files to /usr/share/novnc and websockify connects it to port 5900
websockify --web /usr/share/novnc 6080 localhost:5900 &
NOVNC_PID=$!

echo ""
echo "======================================================"
echo "  Fake computer is running!"
echo "  Open this in your browser:"
echo "  http://localhost:6080/vnc.html"
echo "======================================================"
echo ""

# Wait forever so the container does not exit.
# WHY wait: if this script ends, Docker stops the container.
wait $XVFB_PID
