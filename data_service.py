"""
data_service.py - Quran Data & Audio Service
Fetches Mushaf pages (1-604), Surah metadata, Arabic text (both Uthmani and Simple clear script),
and reciter audio. Supports local JSON and MP3 caching for fast gapless and offline playback.
"""

import os
import json
import requests
from pathlib import Path
from typing import Dict, List, Any, Optional

CACHE_DIR = Path.home() / ".cache" / "quran_page_player"
PAGES_CACHE_DIR = CACHE_DIR / "pages"
AUDIO_CACHE_DIR = CACHE_DIR / "audio"

PAGES_CACHE_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)

RECITERS = [
    {
        "id": "ar.husary",
        "name": "الشيخ محمود خليل الحصري (مرتل)",
        "subname": "الأفضل للتحفيظ والضبط المتقن",
        "english": "Mahmoud Khalil Al-Husary (Murattal)"
    },
    {
        "id": "ar.minshawi",
        "name": "الشيخ محمد صديق المنشاوي (مرتل)",
        "subname": "خشوع وتلاوة بطيئة واضحة",
        "english": "Mohamed Siddiq Al-Minshawi (Murattal)"
    },
    {
        "id": "ar.alafasy",
        "name": "الشيخ مشاري راشد العفاسي",
        "subname": "صوت عذب ندي ومحبوب",
        "english": "Mishary Rashid Alafasy"
    },
    {
        "id": "ar.abdulbasitmurattal",
        "name": "الشيخ عبدالباسط عبدالصمد (مرتل)",
        "subname": "تلاوة هادئة ومرتلة واضحة",
        "english": "Abdul Basit Abdul Samad (Murattal)"
    },
    {
        "id": "ar.hudhaify",
        "name": "الشيخ علي بن عبدالرحمن الحذيفي",
        "subname": "مخارج حروف دقيقة وتلاوة متأنية",
        "english": "Ali Al-Hudhaify"
    },
    {
        "id": "ar.mahermuaiqly",
        "name": "الشيخ ماهر المعيقلي",
        "subname": "إمام الحرم المكي الشريف",
        "english": "Maher Al-Muaiqly"
    },
    {
        "id": "ar.abdurrahmaansudais",
        "name": "الشيخ عبدالرحمن السديس",
        "subname": "إمام وخطيب المسجد الحرام",
        "english": "Abdurrahman As-Sudais"
    },
    {
        "id": "ar.saoodshuraym",
        "name": "الشيخ سعود الشريم",
        "subname": "إمام المسجد الحرام السابق",
        "english": "Saood Ash-Shuraym"
    },
    {
        "id": "ar.aymanswoaid",
        "name": "الشيخ د. أيمن سويد",
        "subname": "شيخ القراء وعالم التجويد",
        "english": "Dr. Ayman Sowaid"
    },
    {
        "id": "ar.husarymujawwad",
        "name": "الشيخ محمود خليل الحصري (المجود)",
        "subname": "تجويد متقن بأحكام التلاوة",
        "english": "Husary (Mujawwad)"
    },
    {
        "id": "ar.minshawimujawwad",
        "name": "الشيخ محمد صديق المنشاوي (المجود)",
        "subname": "تجويد خاشع ومؤثر",
        "english": "Minshawi (Mujawwad)"
    },
    {
        "id": "ar.ahmedajamy",
        "name": "الشيخ أحمد بن علي العجمي",
        "subname": "تلاوة حماسية خاشعة",
        "english": "Ahmed Al-Ajamy"
    },
    {
        "id": "ar.abdullahbasfar",
        "name": "الشيخ عبدالله بصفر",
        "subname": "تلاوة تعليمية هادئة",
        "english": "Abdullah Basfar"
    },
    {
        "id": "ar.muhammadayyoub",
        "name": "الشيخ محمد أيوب",
        "subname": "إمام المسجد النبوي الشريف رحمه الله",
        "english": "Muhammad Ayyoub"
    },
    {
        "id": "ar.shaatree",
        "name": "الشيخ أبو بكر الشاطري",
        "subname": "تلاوة نجدية مميزة",
        "english": "Abu Bakr Ash-Shaatree"
    },
    {
        "id": "ar.muhammadjibreel",
        "name": "الشيخ محمد جبريل",
        "subname": "تلاوة مصرية خاشعة",
        "english": "Muhammad Jibreel"
    }
]


def get_reciter_by_id(reciter_id: str) -> Dict[str, Any]:
    for r in RECITERS:
        if r["id"] == reciter_id:
            return r
    return RECITERS[0]


def fetch_page_data(page_number: int, reciter_id: str = "ar.husary") -> Optional[Dict[str, Any]]:
    """
    Fetches the verses and reciter audio for the given Madani Mushaf page (1 to 604).
    Stores both text_uthmani and text_simple for maximum readability.
    Uses local disk cache if available.
    """
    if not (1 <= page_number <= 604):
        raise ValueError(f"Page number must be between 1 and 604, got {page_number}")

    cache_file = PAGES_CACHE_DIR / f"page_{page_number}_{reciter_id}.json"
    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    # Fetch from API (Audio + Uthmani)
    url_audio = f"https://api.alquran.cloud/v1/page/{page_number}/{reciter_id}"
    url_simple = f"https://api.alquran.cloud/v1/page/{page_number}/quran-simple"

    try:
        resp_audio = requests.get(url_audio, timeout=12)
        if resp_audio.status_code == 200:
            payload = resp_audio.json()
            if payload.get("code") == 200 and "data" in payload:
                data = payload["data"]

                # Fetch simple clear text
                simple_map = {}
                try:
                    resp_sim = requests.get(url_simple, timeout=8)
                    if resp_sim.status_code == 200:
                        sim_data = resp_sim.json().get("data", {})
                        for a in sim_data.get("ayahs", []):
                            clean_text = a.get("text", "").lstrip("\ufeff").strip()
                            simple_map[a["number"]] = clean_text
                except Exception as e:
                    print(f"[QuranService] Notice: Could not fetch simple text: {e}")

                # Format into structured page info
                surahs_on_page = []
                seen_surahs = set()
                processed_ayahs = []

                for ayah in data.get("ayahs", []):
                    s_num = ayah["surah"]["number"]
                    if s_num not in seen_surahs:
                        seen_surahs.add(s_num)
                        surahs_on_page.append({
                            "number": s_num,
                            "name": ayah["surah"]["name"],
                            "englishName": ayah["surah"]["englishName"]
                        })

                    # Clean Uthmani text
                    uthmani_clean = ayah.get("text", "").lstrip("\ufeff").strip()
                    simple_clean = simple_map.get(ayah["number"], uthmani_clean)

                    ayah_entry = dict(ayah)
                    ayah_entry["text_uthmani"] = uthmani_clean
                    ayah_entry["text_simple"] = simple_clean
                    # Default text is simplified for high readability
                    ayah_entry["text"] = simple_clean

                    processed_ayahs.append(ayah_entry)

                page_info = {
                    "page_number": page_number,
                    "reciter_id": reciter_id,
                    "surahs": surahs_on_page,
                    "ayahs": processed_ayahs
                }

                # Save cache
                try:
                    with open(cache_file, "w", encoding="utf-8") as f:
                        json.dump(page_info, f, ensure_ascii=False, indent=2)
                except Exception:
                    pass

                return page_info
    except Exception as e:
        print(f"[QuranService] Error fetching page {page_number}: {e}")

    return None


def get_cached_audio_path(reciter_id: str, ayah_global_number: int) -> Path:
    reciter_dir = AUDIO_CACHE_DIR / reciter_id
    reciter_dir.mkdir(parents=True, exist_ok=True)
    return reciter_dir / f"{ayah_global_number}.mp3"


def download_audio_file(audio_url: str, reciter_id: str, ayah_global_number: int) -> Optional[str]:
    """
    Downloads and caches audio locally. Returns path to file or original URL if download fails.
    """
    cached_path = get_cached_audio_path(reciter_id, ayah_global_number)
    if cached_path.exists() and cached_path.stat().st_size > 1024:
        return str(cached_path)

    try:
        resp = requests.get(audio_url, timeout=15)
        if resp.status_code == 200 and len(resp.content) > 1024:
            with open(cached_path, "wb") as f:
                f.write(resp.content)
            return str(cached_path)
    except Exception as e:
        print(f"[QuranService] Audio download error {ayah_global_number}: {e}")

    return audio_url
