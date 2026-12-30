#!/usr/bin/env python3
"""
quran_player.py - Quran Page Memorizer Desktop App & Runner
Allows mothers and students of Quran to hear any page (1-604) repeated in the
background with their favorite reciter, infinite page looping, and verse repetition.
Includes customizable crystal-clear Quran fonts, font size scaling, and script types.
"""

import sys
import os
import argparse
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox
from typing import List, Dict, Any, Optional

from data_service import RECITERS, fetch_page_data, get_reciter_by_id
from audio_backend import QuranAudioBackend
import web_server

# Theme colors
COLOR_BG = "#0d1b1e"
COLOR_CARD = "#142528"
COLOR_CARD_BORDER = "#1f3b41"
COLOR_GOLD = "#d4af37"
COLOR_GOLD_LIGHT = "#f7ebc3"
COLOR_TEXT = "#f0f6fc"
COLOR_TEXT_MUTED = "#8b949e"
COLOR_GREEN = "#2ea043"
COLOR_GREEN_ACTIVE = "#3fb950"
COLOR_HIGHLIGHT_BG = "#544312"
COLOR_HIGHLIGHT_FG = "#ffffff"


class QuranPagePlayerGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("مُكَرِّرُ صَفَحَاتِ القُرْآنِ الكَرِيمِ لِلْحِفْظِ - Quran Page Memorizer")
        self.root.geometry("1040x820")
        self.root.minsize(820, 640)
        self.root.configure(bg=COLOR_BG)

        # Audio backend
        self.backend = QuranAudioBackend(
            on_ayah_change=self._on_ayah_change,
            on_state_change=self._on_state_change
        )

        # State
        self.current_page = 1
        self.page_data: Optional[Dict[str, Any]] = None
        self.active_ayah_idx = -1
        self.web_server_thread: Optional[threading.Thread] = None

        # Font & Display settings (Amiri Quran is the gold standard)
        self.font_family = "Amiri Quran"
        self.font_size = 26
        self.script_type = "simple"  # "simple" (crystal clear) or "uthmani"

        self._init_ui()
        self.load_page(1)

    def _init_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground="#0b1517", background="#1a3237",
                        foreground="#ffffff", selectbackground=COLOR_GOLD, selectforeground="#000000")

        # Header Frame
        header_frame = tk.Frame(self.root, bg="#102124", pady=8, padx=16,
                                highlightbackground=COLOR_CARD_BORDER, highlightthickness=1)
        header_frame.pack(fill="x")

        title_lbl = tk.Label(header_frame, text="📖 مُكَرِّرُ صَفَحَاتِ القُرْآنِ الكَرِيمِ لِلْحِفْظِ وَالتَّثْبِيتِ",
                             font=("Amiri", 18, "bold"), bg="#102124", fg=COLOR_GOLD)
        title_lbl.pack(side="right")

        btn_web = tk.Button(header_frame, text="📱 فتح على الهاتف (Wi-Fi)",
                            font=("Noto Kufi Arabic", 10, "bold"), bg="#1b4931", fg="#ffffff",
                            activebackground=COLOR_GREEN, activeforeground="#ffffff",
                            relief="flat", padx=12, pady=6, cursor="hand2", command=self.open_on_phone)
        btn_web.pack(side="left")

        # Controls Card
        ctrl_frame = tk.Frame(self.root, bg=COLOR_CARD, padx=14, pady=10,
                              highlightbackground=COLOR_CARD_BORDER, highlightthickness=1)
        ctrl_frame.pack(fill="x", padx=14, pady=6)

        # Row 1: Page Stepper & Reciter Selection
        row1 = tk.Frame(ctrl_frame, bg=COLOR_CARD)
        row1.pack(fill="x", pady=2)

        # Reciter dropdown (Right aligned for Arabic)
        reciter_box = tk.Frame(row1, bg=COLOR_CARD)
        reciter_box.pack(side="right", padx=8)
        tk.Label(reciter_box, text="القارئ (الشيخ):", font=("Noto Kufi Arabic", 9, "bold"),
                 bg=COLOR_CARD, fg=COLOR_GOLD_LIGHT).pack(anchor="e")
        
        self.reciter_titles = [f"{r['name']} - {r['subname']}" for r in RECITERS]
        self.reciter_cb = ttk.Combobox(reciter_box, values=self.reciter_titles, state="readonly", width=36)
        self.reciter_cb.current(0)  # Default: Al-Husary
        self.reciter_cb.bind("<<ComboboxSelected>>", lambda e: self.load_page(self.current_page))
        self.reciter_cb.pack(pady=2)

        # Page selector
        page_box = tk.Frame(row1, bg=COLOR_CARD)
        page_box.pack(side="right", padx=12)
        tk.Label(page_box, text="رقم الصفحة (1 - 604):", font=("Noto Kufi Arabic", 9, "bold"),
                 bg=COLOR_CARD, fg=COLOR_GOLD_LIGHT).pack(anchor="e")

        stepper = tk.Frame(page_box, bg=COLOR_CARD)
        stepper.pack(pady=2)

        btn_prev_page = tk.Button(stepper, text="◀ السابقة", font=("Noto Kufi Arabic", 9, "bold"),
                                  bg="#1a3237", fg=COLOR_GOLD, relief="flat", padx=8, pady=2,
                                  cursor="hand2", command=lambda: self.change_page(-1))
        btn_prev_page.pack(side="left", padx=2)

        self.page_var = tk.StringVar(value="1")
        page_entry = tk.Entry(stepper, textvariable=self.page_var, font=("Noto Kufi Arabic", 12, "bold"),
                              width=5, justify="center", bg="#0b1517", fg=COLOR_GOLD,
                              insertbackground="#fff", relief="flat")
        page_entry.bind("<Return>", lambda e: self._on_page_entry_submit())
        page_entry.pack(side="left", padx=4)

        btn_next_page = tk.Button(stepper, text="التالية ▶", font=("Noto Kufi Arabic", 9, "bold"),
                                  bg="#1a3237", fg=COLOR_GOLD, relief="flat", padx=8, pady=2,
                                  cursor="hand2", command=lambda: self.change_page(1))
        btn_next_page.pack(side="left", padx=2)

        # Repetition Settings
        rep_box = tk.Frame(row1, bg=COLOR_CARD)
        rep_box.pack(side="left", padx=8)

        # Repeat Ayah
        tk.Label(rep_box, text="تكرار الآية:", font=("Noto Kufi Arabic", 8, "bold"),
                 bg=COLOR_CARD, fg=COLOR_TEXT_MUTED).grid(row=0, column=0, sticky="w", padx=2)
        self.repeat_ayah_cb = ttk.Combobox(rep_box,
                                           values=["مرة (1x)", "مرتان (2x)", "3 مرات", "5 مرات"],
                                           state="readonly", width=10)
        self.repeat_ayah_cb.current(0)
        self.repeat_ayah_cb.grid(row=1, column=0, padx=2)

        # Repeat Page
        tk.Label(rep_box, text="تكرار الصفحة:", font=("Noto Kufi Arabic", 8, "bold"),
                 bg=COLOR_CARD, fg=COLOR_GOLD).grid(row=0, column=1, sticky="w", padx=4)
        self.repeat_page_cb = ttk.Combobox(rep_box,
                                           values=["مستمر (∞)", "1 مرة", "3 مرات", "5 مرات", "10 مرات"],
                                           state="readonly", width=12)
        self.repeat_page_cb.current(0)
        self.repeat_page_cb.grid(row=1, column=1, padx=4)

        # Speed
        tk.Label(rep_box, text="السرعة:", font=("Noto Kufi Arabic", 8),
                 bg=COLOR_CARD, fg=COLOR_TEXT_MUTED).grid(row=0, column=2, sticky="w", padx=2)
        self.speed_cb = ttk.Combobox(rep_box, values=["0.85x", "0.9x", "1.0x", "1.15x"],
                                     state="readonly", width=7)
        self.speed_cb.current(2)
        self.speed_cb.bind("<<ComboboxSelected>>", self._on_speed_change)
        self.speed_cb.grid(row=1, column=2, padx=2)

        # Row 2: Font Controls Bar (New & Dedicated for Mom's readability!)
        font_bar = tk.Frame(ctrl_frame, bg="#0e1a1c", padx=10, pady=5,
                            highlightbackground=COLOR_CARD_BORDER, highlightthickness=1)
        font_bar.pack(fill="x", pady=6)

        # Font Family selection
        font_family_box = tk.Frame(font_bar, bg="#0e1a1c")
        font_family_box.pack(side="right", padx=6)
        tk.Label(font_family_box, text="نوع الخط:", font=("Noto Kufi Arabic", 9, "bold"),
                 bg="#0e1a1c", fg=COLOR_GOLD_LIGHT).pack(side="right", padx=4)

        self.font_family_cb = ttk.Combobox(
            font_family_box,
            values=["Amiri Quran (خط المصحف الأصيل)", "Amiri (خط الأميري الواضح)", "Noto Naskh Arabic (خط النسخ)", "Noto Sans Arabic (خط سانز)"],
            state="readonly",
            width=24
        )
        self.font_family_cb.current(0)
        self.font_family_cb.bind("<<ComboboxSelected>>", self._on_font_family_change)
        self.font_family_cb.pack(side="right", padx=4)

        # Script Type (Simple vs Uthmani)
        script_box = tk.Frame(font_bar, bg="#0e1a1c")
        script_box.pack(side="right", padx=12)
        tk.Label(script_box, text="رسم الآيات:", font=("Noto Kufi Arabic", 9, "bold"),
                 bg="#0e1a1c", fg=COLOR_GOLD_LIGHT).pack(side="right", padx=4)

        self.script_cb = ttk.Combobox(
            script_box,
            values=["رسم مبسط مشكول (واضح وسهل)", "رسم عثماني (المصحف)"],
            state="readonly",
            width=20
        )
        self.script_cb.current(0)
        self.script_cb.bind("<<ComboboxSelected>>", self._on_script_type_change)
        self.script_cb.pack(side="right", padx=4)

        # Font Size Stepper (+ / -)
        size_box = tk.Frame(font_bar, bg="#0e1a1c")
        size_box.pack(side="left", padx=6)

        btn_size_up = tk.Button(size_box, text="🔍 A+ تكبير الخط", font=("Noto Kufi Arabic", 9, "bold"),
                                bg="#23454b", fg="#ffffff", activebackground=COLOR_GOLD, activeforeground="#000",
                                relief="flat", padx=8, pady=2, cursor="hand2", command=lambda: self.change_font_size(2))
        btn_size_up.pack(side="left", padx=3)

        self.size_lbl = tk.Label(size_box, text=f"الحجم: {self.font_size}", font=("Noto Kufi Arabic", 9, "bold"),
                                 bg="#0e1a1c", fg=COLOR_GOLD, width=9)
        self.size_lbl.pack(side="left", padx=3)

        btn_size_down = tk.Button(size_box, text="A- تصغير", font=("Noto Kufi Arabic", 9),
                                  bg="#1a3237", fg="#ffffff", relief="flat", padx=8, pady=2,
                                  cursor="hand2", command=lambda: self.change_font_size(-2))
        btn_size_down.pack(side="left", padx=3)

        # Row 3: Action Buttons (Play / Pause / Stop)
        act_frame = tk.Frame(ctrl_frame, bg=COLOR_CARD)
        act_frame.pack(fill="x", pady=4)

        self.btn_play = tk.Button(act_frame, text="▶  تشغيل وتكرار الصفحة في الخلفية",
                                  font=("Noto Kufi Arabic", 11, "bold"), bg=COLOR_GREEN, fg="#ffffff",
                                  activebackground=COLOR_GREEN_ACTIVE, activeforeground="#ffffff",
                                  relief="flat", padx=18, pady=6, cursor="hand2", command=self.play_page)
        self.btn_play.pack(side="right", padx=6)

        self.btn_pause = tk.Button(act_frame, text="⏸ إيقاف مؤقت",
                                   font=("Noto Kufi Arabic", 10), bg="#1f3b41", fg="#ffffff",
                                   relief="flat", padx=12, pady=6, cursor="hand2", command=self.toggle_pause)
        self.btn_pause.pack(side="right", padx=4)

        self.btn_stop = tk.Button(act_frame, text="⏹ إيقاف",
                                  font=("Noto Kufi Arabic", 10), bg="#441a1a", fg="#ffffff",
                                  relief="flat", padx=12, pady=6, cursor="hand2", command=self.stop_playback)
        self.btn_stop.pack(side="right", padx=4)

        btn_prev_ayah = tk.Button(act_frame, text="⏮ الآية السابقة",
                                  font=("Noto Kufi Arabic", 9), bg="#1a3237", fg="#ffffff",
                                  relief="flat", padx=10, pady=6, cursor="hand2", command=self.backend.prev_ayah)
        btn_prev_ayah.pack(side="left", padx=4)

        btn_next_ayah = tk.Button(act_frame, text="⏭ الآية التالية",
                                  font=("Noto Kufi Arabic", 9), bg="#1a3237", fg="#ffffff",
                                  relief="flat", padx=10, pady=6, cursor="hand2", command=self.backend.next_ayah)
        btn_next_ayah.pack(side="left", padx=4)

        # Surah Banner
        self.banner_lbl = tk.Label(self.root, text="جارٍ التحميل...",
                                   font=("Amiri", 14, "bold"), bg="#15262a", fg=COLOR_GOLD,
                                   pady=6, highlightbackground=COLOR_CARD_BORDER, highlightthickness=1)
        self.banner_lbl.pack(fill="x", padx=14, pady=3)

        # Quran Verses Text Box
        text_frame = tk.Frame(self.root, bg=COLOR_BG)
        text_frame.pack(fill="both", expand=True, padx=14, pady=4)

        scrollbar = tk.Scrollbar(text_frame)
        scrollbar.pack(side="left", fill="y")

        self.text_box = tk.Text(
            text_frame, wrap="word", bg="#0a1416", fg=COLOR_TEXT,
            font=(self.font_family, self.font_size),
            padx=24, pady=18,
            spacing1=12, spacing2=14, spacing3=12,  # Prevents Tashkeel from colliding
            yscrollcommand=scrollbar.set, relief="flat", cursor="arrow"
        )
        self.text_box.pack(side="right", fill="both", expand=True)
        scrollbar.config(command=self.text_box.yview)

        # Configure Text tags
        self._update_text_tags()

        # Status Bar
        self.status_bar = tk.Label(self.root, text="جاهز للتشغيل", font=("Noto Kufi Arabic", 10),
                                   bg="#0b1517", fg=COLOR_TEXT_MUTED, anchor="e", padx=16, pady=6)
        self.status_bar.pack(fill="x", side="bottom")

    def _update_text_tags(self):
        self.text_box.tag_configure("center", justify="center")
        self.text_box.tag_configure(
            "highlight",
            background=COLOR_HIGHLIGHT_BG,
            foreground=COLOR_HIGHLIGHT_FG,
            font=(self.font_family, self.font_size + 2, "bold")
        )
        self.text_box.tag_configure(
            "ayah_num",
            foreground=COLOR_GOLD,
            font=(self.font_family, max(14, self.font_size - 6))
        )
        self.text_box.tag_configure(
            "surah_head",
            font=("Amiri", max(16, self.font_size - 4), "bold"),
            foreground=COLOR_GOLD_LIGHT,
            justify="center"
        )

    def change_font_size(self, delta: int):
        new_size = max(16, min(42, self.font_size + delta))
        if new_size != self.font_size:
            self.font_size = new_size
            self.size_lbl.config(text=f"الحجم: {self.font_size}")
            self.text_box.config(font=(self.font_family, self.font_size))
            self._update_text_tags()
            if self.page_data:
                self._render_verses()

    def _on_font_family_change(self, event=None):
        idx = self.font_family_cb.current()
        families = ["Amiri Quran", "Amiri", "Noto Naskh Arabic", "Noto Sans Arabic"]
        self.font_family = families[idx] if idx < len(families) else "Amiri Quran"
        self.text_box.config(font=(self.font_family, self.font_size))
        self._update_text_tags()
        if self.page_data:
            self._render_verses()

    def _on_script_type_change(self, event=None):
        idx = self.script_cb.current()
        self.script_type = "simple" if idx == 0 else "uthmani"
        if self.page_data:
            self._render_verses()

    def _get_selected_reciter_id(self) -> str:
        idx = self.reciter_cb.current()
        if 0 <= idx < len(RECITERS):
            return RECITERS[idx]["id"]
        return "ar.husary"

    def _get_repeat_page_count(self) -> int:
        idx = self.repeat_page_cb.current()
        mapping = [0, 1, 3, 5, 10]
        return mapping[idx] if idx < len(mapping) else 0

    def _get_repeat_ayah_count(self) -> int:
        idx = self.repeat_ayah_cb.current()
        mapping = [1, 2, 3, 5]
        return mapping[idx] if idx < len(mapping) else 1

    def _get_speed(self) -> float:
        idx = self.speed_cb.current()
        mapping = [0.85, 0.9, 1.0, 1.15]
        return mapping[idx] if idx < len(mapping) else 1.0

    def _on_speed_change(self, event=None):
        self.backend.set_speed(self._get_speed())

    def change_page(self, delta: int):
        new_page = self.current_page + delta
        if 1 <= new_page <= 604:
            self.page_var.set(str(new_page))
            self.load_page(new_page)

    def _on_page_entry_submit(self):
        try:
            val = int(self.page_var.get().strip())
            if 1 <= val <= 604:
                self.load_page(val)
            else:
                self.page_var.set(str(self.current_page))
        except ValueError:
            self.page_var.set(str(self.current_page))

    def load_page(self, page_num: int):
        self.current_page = page_num
        reciter_id = self._get_selected_reciter_id()
        self.status_bar.config(text=f"جارٍ تحميل الصفحة {page_num}...")
        self.banner_lbl.config(text=f"صفحة {page_num}")

        self.backend.stop()

        def fetch():
            data = fetch_page_data(page_num, reciter_id)
            self.root.after(0, lambda: self._on_page_loaded(data))

        threading.Thread(target=fetch, daemon=True).start()

    def _on_page_loaded(self, data: Optional[Dict[str, Any]]):
        if not data:
            self.status_bar.config(text="تعذر تحميل الصفحة، تحقق من الاتصال بالإنترنت")
            return

        self.page_data = data
        surah_names = " • ".join(s["name"] for s in data.get("surahs", []))
        total_ayahs = len(data.get("ayahs", []))
        self.banner_lbl.config(text=f"{surah_names} (صفحة {self.current_page} • {total_ayahs} آيات)")

        self._render_verses()
        self.status_bar.config(text=f"جاهز للتشغيل • صفحة {self.current_page} ({total_ayahs} آيات)")

    def _render_verses(self):
        if not self.page_data or not self.page_data.get("ayahs"):
            return

        self.text_box.config(state="normal")
        self.text_box.delete("1.0", "end")

        current_surah = None
        for idx, ayah in enumerate(self.page_data.get("ayahs", [])):
            s_name = ayah["surah"]["name"]
            if s_name != current_surah:
                current_surah = s_name
                self.text_box.insert("end", f"\n{s_name}\n\n", "surah_head")

            # Pick text version
            if self.script_type == "uthmani":
                raw_text = ayah.get("text_uthmani") or ayah.get("text", "")
            else:
                raw_text = ayah.get("text_simple") or ayah.get("text", "")

            clean_text = raw_text.lstrip("\ufeff").strip()
            arabic_num = self._arabic_indic(ayah["numberInSurah"])
            ayah_full = f"{clean_text}  ﴿{arabic_num}﴾  "

            self.text_box.insert("end", ayah_full, f"ayah_{idx}")
            self.text_box.tag_bind(f"ayah_{idx}", "<Button-1>", lambda e, i=idx: self.backend.jump_to_ayah(i))

        self.text_box.tag_add("center", "1.0", "end")
        self.text_box.config(state="disabled")

        if self.active_ayah_idx >= 0:
            self._update_highlight(self.active_ayah_idx, 1)

    def _arabic_indic(self, num: int) -> str:
        indic = "٠١٢٣٤٥٦٧٨٩"
        return "".join(indic[int(d)] for d in str(num))

    def play_page(self):
        if not self.page_data or not self.page_data.get("ayahs"):
            return

        ayahs = self.page_data["ayahs"]
        reciter_id = self._get_selected_reciter_id()
        repeat_page = self._get_repeat_page_count()
        repeat_ayah = self._get_repeat_ayah_count()
        speed = self._get_speed()

        self.backend.play_page(ayahs, reciter_id, repeat_page, repeat_ayah, speed)
        reciter_name = self.reciter_cb.get().split(" - ")[0]
        loop_txt = "مستمر ∞" if repeat_page == 0 else f"{repeat_page} مرات"
        self.status_bar.config(text=f"▶ يتلو الآن: {reciter_name} • تكرار الصفحة: {loop_txt}")

    def toggle_pause(self):
        self.backend.toggle_pause()

    def stop_playback(self):
        self.backend.stop()
        self._clear_highlights()
        self.status_bar.config(text="تم إيقاف التلاوة")

    def _clear_highlights(self):
        self.text_box.config(state="normal")
        self.text_box.tag_remove("highlight", "1.0", "end")
        self.text_box.config(state="disabled")

    def _on_ayah_change(self, ayah_index: int, repeat_cycle: int):
        self.root.after(0, lambda: self._update_highlight(ayah_index, repeat_cycle))

    def _update_highlight(self, ayah_index: int, repeat_cycle: int):
        if not self.page_data or not self.page_data.get("ayahs"):
            return

        ayahs = self.page_data["ayahs"]
        if 0 <= ayah_index < len(ayahs):
            self.active_ayah_idx = ayah_index
            self.text_box.config(state="normal")
            self.text_box.tag_remove("highlight", "1.0", "end")
            self.text_box.tag_add("highlight", f"ayah_{ayah_index}.first", f"ayah_{ayah_index}.last")
            self.text_box.see(f"ayah_{ayah_index}.first")
            self.text_box.config(state="disabled")

            ayah = ayahs[ayah_index]
            self.status_bar.config(
                text=f"▶ يتلو: {ayah['surah']['name']} - آية {ayah['numberInSurah']} (صفحة {self.current_page}) • يعمل في الخلفية"
            )

    def _on_state_change(self, is_playing: bool, is_paused: bool):
        self.root.after(0, lambda: self._update_buttons(is_playing, is_paused))

    def _update_buttons(self, is_playing: bool, is_paused: bool):
        if is_playing and not is_paused:
            self.btn_play.config(text="▶ جـارٍ التـشـغـيـل...", bg="#1f5f2a")
            self.btn_pause.config(text="⏸ إيقاف مؤقت", bg="#8a5300")
        elif is_paused:
            self.btn_play.config(text="▶ استئناف التلاوة", bg=COLOR_GREEN)
            self.btn_pause.config(text="▶ استئناف", bg=COLOR_GREEN)
        else:
            self.btn_play.config(text="▶ تشغيل وتكرار الصفحة في الخلفية", bg=COLOR_GREEN)
            self.btn_pause.config(text="⏸ إيقاف مؤقت", bg="#1f3b41")

    def open_on_phone(self):
        local_ip = web_server.get_local_ip()
        port = 5050
        url = f"http://{local_ip}:{port}"

        if self.web_server_thread is None:
            self.web_server_thread = threading.Thread(
                target=lambda: web_server.app.run(host="0.0.0.0", port=port, debug=False, threaded=True),
                daemon=True
            )
            self.web_server_thread.start()

        msg = (
            f"تم تشغيل خادم التكرار على الشبكة المنزلية بنجاح!\n\n"
            f"📱 يمكن للوالدة فتح الرابط التالي مباشرة على هاتفها أو جهازها اللوحي:\n\n"
            f"👉  {url}  👈\n\n"
            f"ملاحظة: يجب أن يكون الهاتف متصلاً بنفس شبكة الواي فاي (Wi-Fi)."
        )
        messagebox.showinfo("مشاركة على الهاتف", msg)


def main():
    parser = argparse.ArgumentParser(description="Quran Page Memorizer & Looper")
    parser.add_argument("--web", action="store_true", help="Start the mobile-friendly web server mode directly")
    parser.add_argument("--port", type=int, default=5050, help="Web server port (default: 5050)")
    parser.add_argument("--page", type=int, default=None, help="Page number to play (1-604)")
    parser.add_argument("--reciter", type=str, default="ar.husary", help="Reciter identifier (e.g. ar.husary, ar.minshawi)")
    parser.add_argument("--repeat-ayah", type=int, default=1, help="Repetitions per ayah")
    parser.add_argument("--repeat-page", type=int, default=0, help="Page repetition count (0 for infinite loop)")
    args = parser.parse_args()

    if args.web:
        web_server.run_server(port=args.port)
        return

    if args.page is not None:
        print(f"Loading Page {args.page} with reciter {args.reciter}...")
        data = fetch_page_data(args.page, args.reciter)
        if not data or not data.get("ayahs"):
            print("Failed to load page data.")
            sys.exit(1)
        backend = QuranAudioBackend()
        backend.play_page(data["ayahs"], args.reciter, args.repeat_page, args.repeat_ayah)
        print("Playing in background. Press Ctrl+C to stop.")
        try:
            while True:
                pass
        except KeyboardInterrupt:
            backend.shutdown()
            print("\nStopped.")
        return

    root = tk.Tk()
    app = QuranPagePlayerGUI(root)
    root.protocol("WM_DELETE_WINDOW", lambda: (app.backend.shutdown(), root.destroy()))
    root.mainloop()


if __name__ == "__main__":
    main()
