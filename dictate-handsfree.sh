#!/bin/bash
# Hands-free voice dictation
# Automatically detects speech - no keyboard needed
#
# Usage:
#   ./dictate-handsfree.sh                    # Use large-v3-turbo with default mic
#   ./dictate-handsfree.sh --paused           # Load model with microphone paused
#   Tray click or Ctrl+Alt+Space pauses/resumes; right-click or Ctrl+Alt+Q quits
#   ./dictate-handsfree.sh -m small           # Use small model (more accurate)
#   ./dictate-handsfree.sh -d "Blue Yeti"     # Specify microphone by name
#   ./dictate-handsfree.sh -c                 # Output to clipboard only
#   ./dictate-handsfree.sh --list-devices     # Show available microphones
#   ./dictate-handsfree.sh --test-vad         # Test voice detection only

set -euo pipefail
cd "$(dirname "$0")"

# Optional per-user shell settings stay outside the checkout.
local_config="${XDG_CONFIG_HOME:-$HOME/.config}/sotto-scribe/env.sh"
if [[ -f "$local_config" ]]; then
    source "$local_config"
fi

device_args=()
if [[ -n "${SOTTO_AUDIO_DEVICE:-}" ]]; then
    device_args=(--device "$SOTTO_AUDIO_DEVICE")
fi

exec python3 hands_free.py "${device_args[@]}" "$@"
