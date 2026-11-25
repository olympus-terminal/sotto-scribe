<p align="center">
  <img src="assets/banner.png" alt="Sotto Scribe" width="100%">
</p>

# Sotto Scribe

Local, GPU-accelerated voice dictation for Linux. Speak naturally and text appears wherever your cursor is. No cloud APIs required.

Uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) for on-device transcription with automatic voice activity detection (VAD) -- just talk and it types.

## Features

- **Hands-free operation** -- no hotkeys needed, VAD detects speech automatically
- **Local transcription** -- runs entirely on your machine via faster-whisper (CUDA GPU or CPU)
- **Silero VAD** -- detects speech; an optional energy detector calibrates to ambient noise
- **Voice commands** -- say "kimmy new line", "kimmy delete that", etc.
- **Pause/resume** -- click the tray or press Ctrl+Alt+Space; keeps Whisper loaded
- **System tray indicator** -- shows listening, recording, processing, finishing and paused states
- **Multiple output modes** -- type into focused window (xdotool), clipboard, or both
- **Homonym correction** -- optional context-aware fixing of their/there/they're, etc.

## Requirements

- Linux (X11 -- uses xdotool for typing)
- Python 3.10+
- NVIDIA GPU recommended (works on CPU but slower)
- `xdotool`, `xclip`, and PortAudio system packages

## Quick Start

```bash
# System dependencies
sudo apt install xdotool xclip portaudio19-dev python3-venv

git clone https://github.com/olympus-terminal/sotto-scribe.git
cd sotto-scribe

# Keep Python dependencies in a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Python dependencies
python -m pip install -r requirements.txt

# Run hands-free dictation
./dictate-handsfree.sh

# Optional shorthand, with this environment activated
alias speak="\"$PWD/dictate-handsfree.sh\""
```

On first run, the selected Whisper model is downloaded (default: large-v3-turbo).
Silero detects speech by default. The optional `--energy-vad` detector needs
1 second of quiet at startup to calibrate to your room noise.

## Usage

```bash
# Default (large-v3-turbo model, type into focused terminal)
./dictate-handsfree.sh

# Load Whisper with the microphone paused (also works as: speak --paused)
./dictate-handsfree.sh --paused

# Better accuracy with small model
./dictate-handsfree.sh -m small

# Specify microphone by name
./dictate-handsfree.sh -d "Blue Yeti"

# List available microphones
./dictate-handsfree.sh --list-devices

# Output to clipboard instead of typing
./dictate-handsfree.sh -c

# Both typing and clipboard
./dictate-handsfree.sh -b

# Test voice activity detection only (no transcription)
./dictate-handsfree.sh --test-vad

# Push-to-talk / toggle mode (alternative to hands-free)
./run.sh --local
```

## Pause, Resume and Quit

The `speak` alias still starts listening immediately. Use `speak --paused` to load
the model and leave the microphone off until you need it.

| Control | Action |
|---|---|
| Click the tray icon | Pause or resume |
| Ctrl+Alt+Space | Pause or resume from any window |
| Right-click the tray icon | Quit on the X11 backend; open the menu on backends with menu support |
| Ctrl+Alt+Q | Quit and release the model |
| Ctrl-C or close the dictation terminal | Quit |

Blue means listening, red means speech is being captured, and green means
transcribing. Pausing stops and closes the microphone stream immediately. An
amber crossed-out microphone means **finishing**: speech already captured is
still being transcribed or typed. A gray crossed-out microphone means **paused**:
no more text is pending. Let finishing complete before switching the destination
terminal, since text is still sent to the focused terminal.

Resume opens a fresh audio stream and resets voice detection, so sound from
before the pause cannot replay. Whisper stays loaded, including its GPU memory;
Quit releases it. Pausing never sends the message or presses Enter.

Customize shortcuts with pynput syntax, or disable them:

```bash
speak --toggle-hotkey '<ctrl>+<alt>+p' --quit-hotkey '<ctrl>+<alt>+q'
speak --no-hotkeys
```

With `speak --commands`, saying **"kimmy pause listening"** also pauses capture.
Use the tray or keyboard to resume: a paused microphone cannot hear commands.

## Voice Commands

Enable commands with `--commands`, then say **"kimmy"** followed by a command. The wake word prevents accidental triggers during normal dictation. You can change it by editing `WAKE_WORD` in `voice_commands.py`.

### Deletion

| Command | Action |
|---|---|
| kimmy delete all | Select all + delete |
| kimmy delete everything | Select all + delete |
| kimmy clear all | Select all + delete |
| kimmy erase all | Select all + delete |
| kimmy delete that | Delete current line |
| kimmy delete line | Delete current line |
| kimmy scratch that | Delete current line |
| kimmy delete word | Delete last word (ctrl+w) |
| kimmy undo | Undo (ctrl+shift+z) |
| kimmy undo that | Undo (ctrl+shift+z) |
| kimmy redo | Redo (ctrl+shift+y) |

### Navigation

| Command | Action |
|---|---|
| kimmy new line | Newline |
| kimmy next line | Newline |
| kimmy new paragraph | Double newline |
| kimmy press enter | Enter key |
| kimmy press tab | Tab key |

### Editing

| Command | Action |
|---|---|
| kimmy select all | Select all (ctrl+shift+a) |
| kimmy copy that | Copy (ctrl+shift+c) |
| kimmy paste | Paste (ctrl+shift+v) |
| kimmy cut that | Cut (ctrl+shift+x) |
| kimmy save file | Save (ctrl+s) |
| kimmy escape | Escape key |
| kimmy send message | Press Enter |
| kimmy send it | Press Enter |

### Mode Control

| Command | Action |
|---|---|
| kimmy stop listening | Stop dictation |
| kimmy pause listening | Pause dictation |
| kimmy caps on | ALL CAPS mode on |
| kimmy caps off | ALL CAPS mode off |

Commands can be mixed with text in the same utterance -- e.g. "kimmy scratch that I meant something else" will delete the line then type "I meant something else."

Voice commands are off by default for pure dictation.

## Architecture

| Module | Purpose |
|---|---|
| `hands_free.py` | Main entry point for hands-free mode |
| `dictate.py` | Push-to-talk / toggle mode entry point |
| `vad.py` | Voice activity detection with auto-calibration |
| `audio_capture.py` | Microphone input via sounddevice with auto-resampling |
| `transcriber_local.py` | Local transcription via faster-whisper |
| `transcriber.py` | Voxtral API transcription (optional cloud mode) |
| `text_output.py` | Text output via xdotool / xclip |
| `voice_commands.py` | Voice command parsing and execution |
| `homonym_fixer.py` | Context-aware homonym correction |
| `tray_icon.py` | System tray status indicator |
| `config.py` | Configuration defaults |

## Other Entry Points

`./run.sh --local` provides the original push-to-talk/toggle interface using
local Whisper. `./run.sh` selects the optional Voxtral API backend, which requires
`python -m pip install 'mistralai[realtime]'` and a `MISTRAL_API_KEY` environment
variable. Missing credentials or a missing client stop API startup; they never
silently enable placeholder output. `./run.sh --mock` is explicitly labeled
test mode and does not transcribe audio.

The alternative terminal and window-typing scripts are retained:

```bash
python -m pip install -r requirements-legacy.txt
python dictate_terminal.py --list-devices
python dictate_terminal.py --model small
python dictate_to_window.py --push-to-talk
python dictate_to_window.py --no-type
```

These scripts use PyAudio and have their own command-line options; run them
with `--help`. The tray pause/resume controls described above belong to
`hands_free.py` / `dictate-handsfree.sh`.

## Configuration and Privacy

The launcher uses the system's default microphone. Select another with
`--device "Microphone name"`, or set `SOTTO_AUDIO_DEVICE` in your own environment.
It does not impose a microphone model, Conda environment, or library preload
path. Any machine-specific `LD_PRELOAD` workaround belongs in your local shell.
For settings that should apply every time the launcher runs, create
`${XDG_CONFIG_HOME:-$HOME/.config}/sotto-scribe/env.sh`; the launcher sources this
optional shell file before starting Python. For example:

```bash
export SOTTO_AUDIO_DEVICE="Your microphone name"
```

Hands-free local transcription does not require an API key. The selected
Whisper model is downloaded on first use; speech is transcribed on your
machine. Transcribed text is printed to the console and sent to the selected
output destination. Temporary WAV files used by the local transcriber are
deleted after transcription.

Put private spelling hints in `vocabulary.local.txt`, which overrides the
generic `vocabulary.txt`. Local vocabulary, recordings, logs, model caches,
virtual environments and credential files are excluded by `.gitignore`.
API credentials are read from the environment; `.env` files are ignored and
are not automatically loaded.

Edit `config.py` to set your microphone device name and sample rate. Hands-free
shortcuts use `--toggle-hotkey` and `--quit-hotkey`; the hotkeys in `config.py`
apply to the alternative `dictate.py` mode.

To use a specific mic, set `device_name` in `AudioConfig`:

```python
device_name: Optional[str] = "Your Mic Name"
```

Run with `--test-vad` to verify your mic is detected and VAD is working before doing full dictation.

## Troubleshooting

**Stopping dictation / it keeps listening:**
Clicking the tray now pauses or resumes. To end the process, right-click the X11
tray icon (or choose Quit from the tray menu), press Ctrl+Alt+Q or Ctrl-C, close
its terminal, or use `pkill -f hands_free.py`. If shutdown has not finished
5 seconds after the request (or you quit a second time), the process is
force-ended. A background copy can be quit through the tray or global shortcut.

**Energy VAD stuck in "speaking" / never transcribes:**
With `--energy-vad`, the detector calibrates to ambient noise for 1 second at
startup and after resume. Stay quiet during that second. The default Silero
detector distinguishes speech from loudness and does not need this calibration.

**"No speech detected" on every utterance:**
Usually means the wrong microphone is selected. Run
`./dictate-handsfree.sh --list-devices` to see available mics, then pass
`--device "Your Mic Name"` or set `SOTTO_AUDIO_DEVICE` in your environment.

**Long pause before first transcription result:**
The whisper model is loaded eagerly at startup. If you still see a delay, check that you have GPU acceleration working -- CPU inference is significantly slower. Run `python -c "import torch; print(torch.cuda.is_available())"` to verify CUDA is available.

**"Audio status: input overflow" messages:**
This means audio chunks are arriving faster than they're being processed, usually during transcription. Occasional overflow messages are harmless -- the VAD will recover. Frequent overflow suggests the system is under heavy load. Using a smaller model (`-m tiny`) or closing GPU-intensive applications can help.

**Terminal hotkeys not working (copy, paste, undo):**
The voice commands use `ctrl+shift+c/v/x/z` for terminal compatibility. These work in most Linux terminal emulators (gnome-terminal, kitty, alacritty, etc.) but not in GUI applications where `ctrl+c/v` is standard. If you primarily dictate into GUI apps, edit the keybindings in `voice_commands.py`.

## License

MIT; see [LICENSE](LICENSE).
