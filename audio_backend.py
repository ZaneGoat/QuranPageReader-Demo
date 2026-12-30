"""
audio_backend.py - MPV Player Backend with IPC Socket
Provides seamless gapless Quran recitation playback, infinite page looping,
ayah repetition, live position tracking, speed control, and volume control.
"""

import os
import sys
import time
import json
import socket
import atexit
import threading
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable

from data_service import download_audio_file, get_cached_audio_path


class QuranAudioBackend:
    def __init__(self, on_ayah_change: Optional[Callable[[int, int], None]] = None,
                 on_state_change: Optional[Callable[[bool, bool], None]] = None):
        self.on_ayah_change = on_ayah_change
        self.on_state_change = on_state_change

        self.proc: Optional[subprocess.Popen] = None
        self.sock_path = f"/tmp/quran_mpv_{os.getpid()}.sock"
        self.sock: Optional[socket.socket] = None
        self.lock = threading.Lock()

        self.is_playing = False
        self.is_paused = False
        self.current_ayah_index = 0
        self.repeat_cycle = 1

        self.ayah_list: List[Dict[str, Any]] = []
        self.playlist_map: List[int] = [] # maps playlist_pos to ayah_index
        self.repeat_ayah_count = 1
        self.repeat_page_count = 0 # 0 means infinite

        self._stop_monitor = False
        self._monitor_thread: Optional[threading.Thread] = None

        self._start_mpv()
        atexit.register(self.shutdown)

    def _start_mpv(self):
        if os.path.exists(self.sock_path):
            try:
                os.remove(self.sock_path)
            except Exception:
                pass

        cmd = [
            "mpv",
            "--no-video",
            "--idle=yes",
            f"--input-ipc-server={self.sock_path}",
            "--audio-display=no",
            "--keep-open=yes",
            "--gapless-audio=yes"
        ]
        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        # Connect socket
        for _ in range(30):
            if os.path.exists(self.sock_path):
                try:
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.connect(self.sock_path)
                    self.sock = s
                    break
                except Exception:
                    pass
            time.sleep(0.1)

        # Start monitoring thread
        self._stop_monitor = False
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()

    def _send_cmd(self, command: List[Any]) -> Optional[Dict[str, Any]]:
        with self.lock:
            if not self.sock:
                return None
            try:
                req = json.dumps({"command": command}) + "\n"
                self.sock.sendall(req.encode("utf-8"))
            except Exception as e:
                # If broken pipe, re-init
                return None
        return None

    def _get_property(self, prop: str) -> Any:
        with self.lock:
            if not self.sock:
                return None
            try:
                req = json.dumps({"command": ["get_property", prop], "request_id": 999}) + "\n"
                self.sock.sendall(req.encode("utf-8"))
                # Read response
                self.sock.settimeout(0.3)
                buf = ""
                while "\n" not in buf:
                    data = self.sock.recv(2048).decode("utf-8", errors="ignore")
                    if not data:
                        break
                    buf += data
                self.sock.settimeout(None)
                for line in buf.strip().split("\n"):
                    if line.strip():
                        try:
                            msg = json.loads(line)
                            if msg.get("request_id") == 999:
                                return msg.get("data")
                        except Exception:
                            pass
            except Exception:
                pass
        return None

    def play_page(self, ayahs: List[Dict[str, Any]], reciter_id: str,
                  repeat_page_count: int = 0, repeat_ayah_count: int = 1, speed: float = 1.0):
        """
        Loads and starts playing the given list of ayahs.
        repeat_page_count: 0 for infinite, or 1, 2, 3...
        repeat_ayah_count: 1 for normal, or 2, 3, 5...
        """
        if not ayahs:
            return

        self.ayah_list = ayahs
        self.repeat_ayah_count = max(1, repeat_ayah_count)
        self.repeat_page_count = repeat_page_count
        self.current_ayah_index = 0
        self.repeat_cycle = 1

        # Build playlist items & map
        playlist_items = []
        self.playlist_map = []

        for idx, ayah in enumerate(ayahs):
            audio_url = ayah.get("audio")
            if not audio_url:
                continue

            # Check if local cache exists
            cached_path = get_cached_audio_path(reciter_id, ayah["number"])
            target = str(cached_path) if (cached_path.exists() and cached_path.stat().st_size > 1024) else audio_url

            for _ in range(self.repeat_ayah_count):
                playlist_items.append(target)
                self.playlist_map.append(idx)

        if not playlist_items:
            return

        # Configure loop
        loop_val = "inf" if repeat_page_count <= 0 else str(repeat_page_count)
        self._send_cmd(["set_property", "loop-playlist", loop_val])
        self._send_cmd(["set_property", "speed", speed])

        # Load files into mpv
        self._send_cmd(["loadfile", playlist_items[0], "replace"])
        for item in playlist_items[1:]:
            self._send_cmd(["loadfile", item, "append"])

        self._send_cmd(["set_property", "pause", False])
        self.is_playing = True
        self.is_paused = False

        if self.on_state_change:
            self.on_state_change(True, False)

        if self.on_ayah_change and len(ayahs) > 0:
            self.on_ayah_change(0, self.repeat_cycle)

        # Trigger background caching of remaining ayahs for offline & gapless repeat
        threading.Thread(
            target=self._background_cache_page,
            args=(ayahs, reciter_id),
            daemon=True
        ).start()

    def _background_cache_page(self, ayahs: List[Dict[str, Any]], reciter_id: str):
        for ayah in ayahs:
            url = ayah.get("audio")
            num = ayah.get("number")
            if url and num:
                download_audio_file(url, reciter_id, num)

    def _monitor_loop(self):
        last_ayah = -1
        while not self._stop_monitor:
            if self.is_playing and not self.is_paused and self.playlist_map:
                pos = self._get_property("playlist-playing-pos")
                if pos is not None and isinstance(pos, int) and 0 <= pos < len(self.playlist_map):
                    current_ayah = self.playlist_map[pos]
                    if current_ayah != last_ayah:
                        last_ayah = current_ayah
                        self.current_ayah_index = current_ayah
                        if self.on_ayah_change:
                            self.on_ayah_change(current_ayah, self.repeat_cycle)

                # Check if idle/stopped
                idle = self._get_property("idle-active")
                if idle is True and self.is_playing:
                    self.is_playing = False
                    self.is_paused = False
                    if self.on_state_change:
                        self.on_state_change(False, False)

            time.sleep(0.35)

    def pause(self):
        self._send_cmd(["set_property", "pause", True])
        self.is_paused = True
        if self.on_state_change:
            self.on_state_change(self.is_playing, True)

    def resume(self):
        self._send_cmd(["set_property", "pause", False])
        self.is_paused = False
        if self.on_state_change:
            self.on_state_change(self.is_playing, False)

    def toggle_pause(self):
        if self.is_paused:
            self.resume()
        else:
            self.pause()

    def stop(self):
        self._send_cmd(["stop"])
        self.is_playing = False
        self.is_paused = False
        if self.on_state_change:
            self.on_state_change(False, False)

    def jump_to_ayah(self, ayah_index: int):
        """Jumps directly to the start of a specific ayah on the page."""
        if not self.playlist_map or ayah_index < 0:
            return
        # Find first playlist position for this ayah
        target_pos = None
        for pos, idx in enumerate(self.playlist_map):
            if idx == ayah_index:
                target_pos = pos
                break
        if target_pos is not None:
            self._send_cmd(["playlist-play-index", target_pos])
            self._send_cmd(["set_property", "pause", False])
            self.is_paused = False
            self.current_ayah_index = ayah_index
            if self.on_ayah_change:
                self.on_ayah_change(ayah_index, self.repeat_cycle)

    def next_ayah(self):
        if self.current_ayah_index + 1 < len(self.ayah_list):
            self.jump_to_ayah(self.current_ayah_index + 1)

    def prev_ayah(self):
        if self.current_ayah_index > 0:
            self.jump_to_ayah(self.current_ayah_index - 1)

    def set_speed(self, speed: float):
        speed = max(0.5, min(2.0, speed))
        self._send_cmd(["set_property", "speed", speed])

    def set_volume(self, volume: int):
        vol = max(0, min(100, volume))
        self._send_cmd(["set_property", "volume", vol])

    def shutdown(self):
        self._stop_monitor = True
        if self.sock:
            try:
                self._send_cmd(["quit"])
                self.sock.close()
            except Exception:
                pass
            self.sock = None
        if self.proc:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=1)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
            self.proc = None
        if os.path.exists(self.sock_path):
            try:
                os.remove(self.sock_path)
            except Exception:
                pass
