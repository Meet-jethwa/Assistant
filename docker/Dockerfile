# WHY Ubuntu 24.04 (pinned digest): LTS with native Python 3.12+ and matching system python3-pyatspi bindings.
FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

# Prevent apt from asking interactive questions during install.
ENV DEBIAN_FRONTEND=noninteractive

# ── System packages (stable Noble GUI/AT-SPI versions pinned; full snapshot in docs/REPRODUCE.md) ─
# Xvfb        = virtual framebuffer (the fake monitor, no real screen needed)
# XFCE4       = lightweight desktop environment the robot will operate
# x11vnc      = VNC server that reads from the virtual framebuffer
# noVNC       = converts VNC to a web page so we can watch in a browser
# websockify  = the bridge noVNC needs to talk VNC over a websocket
# xdotool     = lets us click, type, move the mouse via shell commands
# scrot       = takes screenshots from the command line
# gedit       = text editor the robot will open and edit files in
# mousepad    = lighter backup text editor (XFCE native)
# firefox     = web browser stub (see docs/KNOWN_ISSUES.md)
# thunar      = XFCE file manager for file-management tasks
# python3+pip = the robot's runtime language (Python 3.12+)
RUN apt-get update && apt-get install -y \
    xvfb \
    xfce4=4.18 \
    xfce4-terminal=1.1.3-1build1 \
    x11vnc=0.9.16-10 \
    novnc=1:1.3.0-2 \
    websockify=0.10.0+dfsg1-5build2 \
    xdotool=1:3.20160805.1-5build1 \
    scrot=1.10-1build2 \
    gedit=46.2-2 \
    mousepad=0.6.1-1build2 \
    firefox=1:1snap1-0ubuntu5 \
    thunar=4.18.8-1build3 \
    wmctrl=1.07-7ubuntu3 \
    zenity=4.0.1-1build3 \
    tesseract-ocr=5.3.4-1build5 \
    python3-pyatspi=2.46.1-1 \
    build-essential=12.10ubuntu1 \
    python3-dev \
    python3 \
    python3-pip \
    python3-venv \
    git \
    wget \
    curl \
    net-tools \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && ln -sf /usr/share/novnc/vnc.html /usr/share/novnc/index.html \
    && git config --global --add safe.directory /app

# Install pinned python dependencies for the agent
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --break-system-packages --ignore-installed --no-cache-dir -r /tmp/requirements.txt \
    && python3 -m playwright install --with-deps chromium

# Ensure D-Bus X11 + AT-SPI accessibility bus tools are installed
RUN apt-get update && apt-get install -y --no-install-recommends \
    dbus-x11 \
    at-spi2-core=2.52.0-1build1 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

ENV DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/dbus-session-1
ENV GTK_MODULES=gail:atk-bridge
ENV QT_ACCESSIBILITY=1

# ── Screen settings ──────────────────────────────────────────────────────────
# WHY fixed size: click coordinates like (640, 400) must mean the same thing
# every single run. A changing resolution would break the robot's aim.
ENV DISPLAY=:1
ENV SCREEN_WIDTH=1280
ENV SCREEN_HEIGHT=800
ENV SCREEN_DEPTH=24

# ── VNC password (empty = no password, fine for local dev) ───────────────────
RUN mkdir -p /root/.vnc \
    && x11vnc -storepasswd "" /root/.vnc/passwd 2>/dev/null || true

# ── Copy the start script into the image ─────────────────────────────────────
COPY start.sh /start.sh
RUN chmod +x /start.sh

# ── Expose ports ─────────────────────────────────────────────────────────────
# 5900 = VNC (raw)   6080 = noVNC web viewer
EXPOSE 5900 6080

# Default command: start everything
CMD ["/start.sh"]
