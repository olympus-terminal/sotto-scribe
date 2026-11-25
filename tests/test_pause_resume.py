"""Pause boundaries and worker ordering, without a microphone, GPU or typed output."""
import asyncio
import sys
import threading
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

# Importing sounddevice initializes PortAudio, which can require a running sound
# server even when no microphone is opened. These tests must never touch it.
_sounddevice = ModuleType("sounddevice")
_sounddevice.InputStream = Mock(side_effect=AssertionError("Tests must not open a microphone"))
_previous_sounddevice = sys.modules.get("sounddevice")
sys.modules["sounddevice"] = _sounddevice
try:
    import hands_free
    from audio_capture import AudioCapture
finally:
    if _previous_sounddevice is None:
        sys.modules.pop("sounddevice", None)
    else:
        sys.modules["sounddevice"] = _previous_sounddevice

import tray_icon
from tray_icon import TrayStatus


class FakeAudio:
    def __init__(self):
        self.recording = False
        self.pending = []
        self.starts = 0
        self.reads = 0

    def start(self):
        self.pending.clear()
        self.recording = True
        self.starts += 1

    def stop(self):
        self.recording = False

    close = stop

    def drain_pending(self):
        chunks, self.pending = self.pending, []
        return chunks

    def read_chunk(self):
        assert self.recording, "The microphone was read while paused"
        self.reads += 1
        return None


class FakeVAD:
    def __init__(self):
        self.is_speaking = False
        self.resets = 0

    def set_callbacks(self, **callbacks):
        self.callbacks = callbacks

    def process_chunk(self, chunk):
        return self.is_speaking

    def reset(self):
        self.is_speaking = False
        self.resets += 1


class PauseResumeTests(unittest.TestCase):
    def make_app(self, **kwargs):
        audio, vad = FakeAudio(), FakeVAD()
        transcriber, output, indicator = Mock(), Mock(), Mock()
        transcriber.transcribe_audio.return_value = "last words"
        config = SimpleNamespace(audio=SimpleNamespace(
            device_name=None, sample_rate=16000, channels=1, chunk_duration_ms=100,
        ))
        with (
            patch.object(hands_free, "get_config", return_value=config),
            patch.object(hands_free, "AudioCapture", return_value=audio),
            patch.object(hands_free, "SileroVAD", return_value=vad),
            patch.object(hands_free, "create_local_transcriber", return_value=transcriber),
            patch.object(hands_free, "TextOutput", return_value=output),
            patch.object(hands_free, "create_indicator", return_value=indicator),
        ):
            kwargs.setdefault("toggle_hotkey", None)
            app = hands_free.HandsFreeDictation(**kwargs)
        self.addCleanup(app._worker.shutdown, wait=True, cancel_futures=True)
        return app

    def finish_workers(self, app):
        for future in list(app._pending_transcriptions):
            future.result(timeout=3)
        app._handle_control_requests()

    def test_tray_requests_are_applied_by_audio_loop(self):
        app = self.make_app()
        app.audio.start()
        app.request_toggle()
        self.assertTrue(app.audio.recording)
        app._handle_control_requests()
        self.assertFalse(app.audio.recording)
        self.assertEqual(app._display_status, TrayStatus.PAUSED)

    def test_pause_preserves_buffer_and_already_captured_tail_in_order(self):
        app = self.make_app()
        app.audio.start()
        app.vad.is_speaking = True
        prefix, tail = b"\x01\x00" * 3000, b"\x02\x00" * 1600
        app._audio_buffer.extend(prefix)
        app.audio.pending.append(tail)
        app.request_toggle()
        app._handle_control_requests()
        self.finish_workers(app)
        app.transcriber.transcribe_audio.assert_called_once_with(prefix + tail)
        app.output.output.assert_called_once_with("Last words ")
        self.assertFalse(app.audio.recording)
        self.assertFalse(app._audio_buffer)
        self.assertEqual(app._display_status, TrayStatus.PAUSED)

    def test_pause_keeps_a_short_final_word(self):
        app = self.make_app()
        app._audio_buffer.extend(b"\x01\x00" * 1000)
        app.request_toggle()
        app._handle_control_requests()
        self.finish_workers(app)
        app.transcriber.transcribe_audio.assert_called_once()

    def test_finishing_lasts_until_all_text_has_been_output(self):
        app = self.make_app()
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)

        def slow_output(text):
            entered.set()
            if not release.wait(3):
                raise TimeoutError("Test did not release text output")

        app.output.output.side_effect = slow_output
        app._audio_buffer.extend(b"\x01\x00" * 5000)
        app._on_speech_end()
        self.assertTrue(entered.wait(3))
        app.request_toggle()
        app._handle_control_requests()
        self.assertEqual(app._display_status, TrayStatus.FINISHING)
        self.assertFalse(app.audio.recording)
        release.set()
        self.finish_workers(app)
        self.assertEqual(app._display_status, TrayStatus.PAUSED)
        count = app.output.output.call_count
        app._handle_control_requests()
        self.assertEqual(app.output.output.call_count, count)

    def test_resume_clears_stale_audio_and_keeps_loaded_model(self):
        app = self.make_app(start_paused=True)
        model = app.transcriber
        app.audio.pending.append(b"stale audio")
        app._audio_buffer.extend(b"stale buffer")
        app.request_toggle()
        app._handle_control_requests()
        self.assertFalse(app._paused)
        self.assertTrue(app.audio.recording)
        self.assertEqual(app.audio.pending, [])
        self.assertFalse(app._audio_buffer)
        self.assertEqual(app._display_status, TrayStatus.LISTENING)
        self.assertIs(app.transcriber, model)
        model._load_model.assert_called_once()

    def test_resume_failure_stays_paused_and_can_be_retried(self):
        app = self.make_app(start_paused=True)
        start = app.audio.start
        app.audio.start = Mock(side_effect=RuntimeError("microphone unplugged"))
        app.request_toggle()
        app._handle_control_requests()
        self.assertTrue(app._paused)
        self.assertEqual(app._display_status, TrayStatus.PAUSED)
        app.audio.start = start
        app.request_toggle()
        app._handle_control_requests()
        self.assertTrue(app.audio.recording)

    def test_voice_pause_preserves_other_words(self):
        app = self.make_app(enable_commands=True)
        app.audio.start()
        app.transcriber.transcribe_audio.return_value = "the last sentence kimmy pause listening"
        app._transcribe_and_output(b"audio")
        app._handle_control_requests()
        self.assertTrue(app._paused)
        self.assertFalse(app.audio.recording)
        app.output.output.assert_called_once_with("The last sentence ")

    def test_rapid_toggles_do_not_load_another_model(self):
        app = self.make_app(start_paused=True)
        for _ in range(10):
            app.request_toggle()
        app._handle_control_requests()
        self.assertTrue(app._paused)
        self.assertFalse(app.audio.recording)
        app.transcriber._load_model.assert_called_once()

    def test_default_shortcuts_parse_and_trigger_the_correct_actions(self):
        from pynput import keyboard

        app = self.make_app(start_paused=True, toggle_hotkey=hands_free.DEFAULT_TOGGLE_HOTKEY)
        with (
            patch.object(keyboard.Listener, "start"),
            patch.object(keyboard.Listener, "wait"),
            patch.object(app, "request_stop") as stop,
        ):
            app._start_hotkeys()
            listener = app._keyboard_listener
            self.assertIsNotNone(listener)
            for key, action in [(keyboard.Key.space, "toggle"),
                                (keyboard.KeyCode.from_char("q"), "quit")]:
                keys = [keyboard.Key.ctrl_l, keyboard.Key.alt_l, key]
                for item in keys:
                    listener.on_press(item)
                for item in reversed(keys):
                    listener.on_release(item)
                if action == "toggle":
                    app._handle_control_requests()
                    self.assertTrue(app.audio.recording)
                    stop.assert_not_called()
                else:
                    stop.assert_called_once_with("quit shortcut")
            listener.stop()

    def test_run_loop_never_reads_microphone_while_paused(self):
        app = self.make_app(start_paused=True)

        async def scenario():
            task = asyncio.create_task(app.run())
            try:
                await asyncio.sleep(0.08)
                self.assertEqual(app.audio.starts, 0)
                self.assertEqual(app.audio.reads, 0)
                app.request_toggle()
                await asyncio.sleep(0.08)
                self.assertGreater(app.audio.reads, 0)
                app.request_toggle()
                await asyncio.sleep(0.08)
                reads = app.audio.reads
                self.assertTrue(app._paused)
                await asyncio.sleep(0.08)
                self.assertEqual(app.audio.reads, reads)
            finally:
                app._is_running = False
                await task

        with patch.object(hands_free.signal, "signal"):
            asyncio.run(scenario())
        app.indicator.stop.assert_called_once()

    def test_stopped_capture_can_drain_queued_audio(self):
        capture = AudioCapture()
        capture._audio_queue.put(b"first")
        capture._audio_queue.put(b"last")
        self.assertEqual(capture.drain_pending(), [b"first", b"last"])
        self.assertEqual(capture.drain_pending(), [])
        self.assertIsNone(capture.read_chunk())


@unittest.skipUnless(tray_icon.TRAY_AVAILABLE, "pystray not installed")
class TrayControlsTests(unittest.TestCase):
    def test_x11_default_action_toggles_instead_of_quitting(self):
        toggle, quit_callback = Mock(), Mock()
        indicator = tray_icon.TrayIcon(on_toggle=toggle, on_quit=quit_callback)
        with patch.object(tray_icon.pystray.Icon, "HAS_MENU", False):
            action = list(indicator._create_menu())[0]
            self.assertTrue(action.default)
            action(None)
        toggle.assert_called_once()
        quit_callback.assert_not_called()
        indicator.set_status(TrayStatus.PAUSED)
        self.assertEqual(indicator._toggle_label(None), "Resume dictation")

    @unittest.skipUnless(hasattr(tray_icon, "_X11ControlIcon"), "X11 backend required")
    def test_x11_right_click_quits(self):
        quit_callback = Mock()
        icon = SimpleNamespace(_on_right_click=quit_callback)
        tray_icon._X11ControlIcon._on_button_press(icon, SimpleNamespace(detail=3))
        quit_callback.assert_called_once_with(icon, None)

    def test_old_callers_without_toggle_keep_click_to_quit(self):
        quit_callback = Mock()
        indicator = tray_icon.TrayIcon(on_quit=quit_callback)
        with patch.object(tray_icon.pystray.Icon, "HAS_MENU", False):
            list(indicator._create_menu())[0](None)
        quit_callback.assert_called_once()


if __name__ == "__main__":
    unittest.main()
