#!/bin/bash
# run_demo.sh — Runs demo_hello.py inside the container with proper environment
set -e

cd /app

# Ensure DISPLAY points to virtual monitor :1
export DISPLAY=:1

echo "=== Running Phase 1: dev/demo_hello.py ==="
python3 dev/demo_hello.py
