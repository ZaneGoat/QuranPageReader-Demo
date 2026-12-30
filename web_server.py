"""
web_server.py - Mobile-Friendly Quran Page Memorizer Web App
Allows mom or anyone on the local Wi-Fi to load any Quran page (1-604),
pick a reciter, repeat the page infinitely, repeat each ayah, and listen
on their phone or computer with live verse highlighting and crystal-clear fonts.
"""

import socket
from flask import Flask, jsonify, request, render_template_string
from data_service import RECITERS, fetch_page_data, get_reciter_by_id

app = Flask(__name__)

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>تكرار صفحات القرآن الكريم للتحفيظ</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Amiri+Quran&family=Amiri:ital,wght@0,400;0,700;1,400&family=Tajawal:wght@400;500;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-color: #0d1b1e;
            --card-bg: #15262a;
            --card-border: #1f3b41;
            --primary: #2ea043;
            --primary-hover: #3fb950;
            --gold: #d4af37;
            --gold-light: #f3e5ab;
            --text-main: #f0f6fc;
            --text-muted: #8b949e;
            --highlight: rgba(212, 175, 55, 0.25);
            --highlight-border: #d4af37;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: 'Tajawal', sans-serif;
            background-color: var(--bg-color);
            color: var(--text-main);
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            padding-bottom: 120px;
        }
        header {
            background: linear-gradient(180deg, #102124 0%, #0d1b1e 100%);
            padding: 16px;
            text-align: center;
            border-bottom: 1px solid var(--card-border);
            position: sticky;
            top: 0;
            z-index: 50;
        }
        header h1 {
            font-family: 'Amiri', serif;
            color: var(--gold);
            font-size: 1.55rem;
            margin-bottom: 4px;
        }
        header p {
            color: var(--text-muted);
            font-size: 0.85rem;
        }
        .container {
            max-width: 840px;
            margin: 0 auto;
            width: 100%;
            padding: 14px;
        }
        .card {
            background-color: var(--card-bg);
            border: 1px solid var(--card-border);
            border-radius: 14px;
            padding: 16px;
            margin-bottom: 14px;
            box-shadow: 0 4px 16px rgba(0,0,0,0.3);
        }
        .control-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 12px;
            gap: 10px;
            flex-wrap: wrap;
        }
        label {
            font-weight: 500;
            color: var(--gold-light);
            font-size: 0.92rem;
        }
        select, input[type="number"] {
            background-color: #0b1517;
            border: 1px solid var(--card-border);
            color: #fff;
            padding: 8px 12px;
            border-radius: 8px;
            font-family: 'Tajawal', sans-serif;
            font-size: 0.95rem;
            outline: none;
            transition: border-color 0.2s;
        }
        select:focus, input:focus {
            border-color: var(--gold);
        }
        .page-stepper {
            display: flex;
            align-items: center;
            gap: 6px;
        }
        .btn-step {
            background-color: #1a3237;
            color: var(--gold);
            border: 1px solid var(--card-border);
            width: 40px;
            height: 40px;
            border-radius: 8px;
            font-size: 1.2rem;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            user-select: none;
        }
        .btn-step:active {
            background-color: var(--gold);
            color: #000;
        }
        .page-input {
            width: 75px;
            text-align: center;
            font-size: 1.25rem;
            font-weight: bold;
            color: var(--gold);
        }
        .font-bar {
            background: #0d1a1c;
            border: 1px solid var(--card-border);
            border-radius: 10px;
            padding: 10px 14px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 12px;
        }
        .font-btn {
            background: #1a3237;
            color: #fff;
            border: 1px solid var(--card-border);
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 0.9rem;
            cursor: pointer;
            font-weight: bold;
        }
        .font-btn:active {
            background: var(--gold);
            color: #000;
        }
        .surah-banner {
            text-align: center;
            padding: 10px 14px;
            background: rgba(212, 175, 55, 0.08);
            border: 1px dashed var(--gold);
            border-radius: 10px;
            color: var(--gold-light);
            font-family: 'Amiri', serif;
            font-size: 1.45rem;
            margin-bottom: 12px;
        }
        .verse-box {
            font-family: 'Amiri Quran', 'Amiri', serif;
            font-size: 1.85rem;
            line-height: 2.4;
            text-align: justify;
            text-align-last: center;
            padding: 22px 18px;
            background: #091315;
            border-radius: 12px;
            border: 1px solid var(--card-border);
            min-height: 280px;
        }
        .ayah-span {
            cursor: pointer;
            padding: 4px 8px;
            border-radius: 6px;
            transition: all 0.25s ease;
            display: inline;
        }
        .ayah-span:hover {
            background: rgba(212, 175, 55, 0.15);
        }
        .ayah-span.active {
            background-color: var(--highlight);
            color: #ffffff;
            font-weight: bold;
            box-shadow: 0 0 12px rgba(212, 175, 55, 0.5);
            border-bottom: 3px solid var(--highlight-border);
        }
        .ayah-badge {
            display: inline-block;
            margin: 0 6px;
            color: var(--gold);
            font-size: 1.3rem;
            user-select: none;
        }
        /* Sticky bottom player */
        .bottom-player {
            position: fixed;
            bottom: 0;
            left: 0;
            right: 0;
            background: #111f22;
            border-top: 2px solid var(--gold);
            padding: 12px 16px;
            box-shadow: 0 -4px 20px rgba(0,0,0,0.5);
            z-index: 100;
        }
        .player-inner {
            max-width: 800px;
            margin: 0 auto;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
        }
        .player-info {
            flex: 1;
            overflow: hidden;
        }
        .player-info-title {
            font-size: 0.95rem;
            font-weight: 700;
            color: var(--gold);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .player-info-sub {
            font-size: 0.8rem;
            color: var(--text-muted);
        }
        .player-buttons {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .btn-circle {
            background: #1a3237;
            border: 1px solid var(--card-border);
            color: #fff;
            width: 44px;
            height: 44px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            font-size: 1.1rem;
            transition: all 0.2s;
        }
        .btn-circle.btn-play {
            background: var(--gold);
            color: #000;
            width: 52px;
            height: 52px;
            font-size: 1.5rem;
        }
        .btn-circle:active {
            transform: scale(0.92);
        }
        .badge-loop {
            background: rgba(46, 160, 67, 0.2);
            color: #3fb950;
            border: 1px solid #2ea043;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 0.75rem;
            font-weight: bold;
        }
        .loading-spinner {
            text-align: center;
            padding: 30px;
            color: var(--gold);
            font-size: 1.1rem;
        }
    </style>
</head>
<body>

<header>
    <h1>مُكَرِّرُ صَفَحَاتِ القُرْآنِ الكَرِيمِ</h1>
    <p>خاص بالتحفيظ والمراجعة المتكررة في الخلفية</p>
</header>

<div class="container">
    <div class="card">
        <!-- Page & Reciter controls -->
        <div class="control-row">
            <div>
                <label>رقم الصفحة (1 - 604):</label>
                <div class="page-stepper" style="margin-top: 4px;">
                    <button class="btn-step" onclick="changePage(-1)">◀</button>
                    <input type="number" id="pageInput" class="page-input" value="1" min="1" max="604" onchange="loadPageData()">
                    <button class="btn-step" onclick="changePage(1)">▶</button>
                </div>
            </div>

            <div style="flex: 1; min-width: 220px;">
                <label>القارئ (الشيخ):</label>
                <select id="reciterSelect" style="width: 100%; margin-top: 4px;" onchange="loadPageData()">
                    {% for r in reciters %}
                    <option value="{{ r.id }}">{{ r.name }}</option>
                    {% endfor %}
                </select>
            </div>
        </div>

        <!-- Repetition settings -->
        <div class="control-row">
            <div>
                <label>تكرار الصفحة كاملة:</label>
                <select id="repeatPageSelect" style="margin-top: 4px;" onchange="updateRepeatSettings()">
                    <option value="inf" selected>مستمر (لا نهائي ∞)</option>
                    <option value="1">مرة واحدة (1)</option>
                    <option value="3">3 مرات</option>
                    <option value="5">5 مرات</option>
                    <option value="10">10 مرات</option>
                </select>
            </div>

            <div>
                <label>تكرار كل آية منفردة:</label>
                <select id="repeatAyahSelect" style="margin-top: 4px;" onchange="updateRepeatSettings()">
                    <option value="1" selected>مرة واحدة (1x)</option>
                    <option value="2">مرتين (2x)</option>
                    <option value="3">3 مرات (3x)</option>
                    <option value="5">5 مرات (5x)</option>
                </select>
            </div>

            <div>
                <label>السرعة:</label>
                <select id="speedSelect" style="margin-top: 4px;" onchange="updateSpeed()">
                    <option value="0.85">0.85x (متأنٍ جداً)</option>
                    <option value="0.9">0.9x (بطيء للتعلم)</option>
                    <option value="1.0" selected>1.0x (طبيعي)</option>
                    <option value="1.15">1.15x (سريع)</option>
                </select>
            </div>
        </div>

        <!-- Font & Readability Bar -->
        <div class="font-bar">
            <div style="display: flex; align-items: center; gap: 8px;">
                <label>نوع الخط:</label>
                <select id="fontSelect" onchange="updateFontFamily()">
                    <option value="'Amiri Quran', serif" selected>Amiri Quran (خط المصحف الأصيل)</option>
                    <option value="'Amiri', serif">Amiri (خط الأميري الواضح)</option>
                    <option value="'Tajawal', sans-serif">Tajawal (خط حديث ناعم)</option>
                </select>
            </div>

            <div style="display: flex; align-items: center; gap: 8px;">
                <label>رسم الآيات:</label>
                <select id="scriptSelect" onchange="toggleScriptType()">
                    <option value="simple" selected>رسم مبسط مشكول (سهل وواضح جداً)</option>
                    <option value="uthmani">رسم عثماني (المصحف الشريف)</option>
                </select>
            </div>

            <div style="display: flex; align-items: center; gap: 6px;">
                <button class="font-btn" onclick="changeFontSize(0.15)">🔍 A+ تكبير</button>
                <button class="font-btn" onclick="changeFontSize(-0.15)">A- تصغير</button>
            </div>
        </div>
    </div>

    <!-- Surah Header Banner -->
    <div id="surahBanner" class="surah-banner">
        جارٍ التحميل...
    </div>

    <!-- Quran text box -->
    <div class="card" style="padding: 10px;">
        <div id="versesBox" class="verse-box">
            <div class="loading-spinner">جارٍ تحميل آيات الصفحة...</div>
        </div>
    </div>
</div>

<!-- Sticky Bottom Audio Player -->
<div class="bottom-player">
    <div class="player-inner">
        <div class="player-info">
            <div id="playerTitle" class="player-info-title">صفحة 1</div>
            <div class="player-info-sub">
                <span id="playerAyahStatus">جاهز للتشغيل</span>
                <span id="loopBadge" class="badge-loop">تكرار مستمر ∞</span>
            </div>
        </div>

        <div class="player-buttons">
            <button class="btn-circle" title="الآية السابقة" onclick="prevAyah()">⏮</button>
            <button id="btnPlayPause" class="btn-circle btn-play" title="تشغيل" onclick="togglePlay()">▶</button>
            <button class="btn-circle" title="الآية التالية" onclick="nextAyah()">⏭</button>
            <button class="btn-circle" title="إيقاف" onclick="stopAudio()">⏹</button>
        </div>
    </div>
</div>

<audio id="audioEl" preload="auto"></audio>

<script>
    let currentPage = 1;
    let currentAyahs = [];
    let activeAyahIndex = 0;
    let currentAyahRepetition = 1;
    let targetAyahRepetitions = 1;
    let pageRepetitionCycle = 1;
    let isPlaying = false;
    let currentFontSizeRem = 1.85;
    let currentScript = "simple";

    const audioEl = document.getElementById('audioEl');
    const pageInput = document.getElementById('pageInput');
    const reciterSelect = document.getElementById('reciterSelect');
    const repeatPageSelect = document.getElementById('repeatPageSelect');
    const repeatAyahSelect = document.getElementById('repeatAyahSelect');
    const speedSelect = document.getElementById('speedSelect');
    const fontSelect = document.getElementById('fontSelect');
    const scriptSelect = document.getElementById('scriptSelect');
    const btnPlayPause = document.getElementById('btnPlayPause');
    const versesBox = document.getElementById('versesBox');
    const surahBanner = document.getElementById('surahBanner');
    const playerTitle = document.getElementById('playerTitle');
    const playerAyahStatus = document.getElementById('playerAyahStatus');
    const loopBadge = document.getElementById('loopBadge');

    function changePage(delta) {
        let p = parseInt(pageInput.value) + delta;
        if (p >= 1 && p <= 604) {
            pageInput.value = p;
            loadPageData();
        }
    }

    function changeFontSize(delta) {
        currentFontSizeRem = Math.max(1.3, Math.min(3.0, currentFontSizeRem + delta));
        versesBox.style.fontSize = currentFontSizeRem + 'rem';
    }

    function updateFontFamily() {
        versesBox.style.fontFamily = fontSelect.value;
    }

    function toggleScriptType() {
        currentScript = scriptSelect.value;
        if (currentAyahs && currentAyahs.length > 0) {
            renderAyahs();
        }
    }

    async function loadPageData() {
        currentPage = parseInt(pageInput.value);
        const reciter = reciterSelect.value;
        versesBox.innerHTML = '<div class="loading-spinner">جارٍ تحميل الصفحة ' + currentPage + '...</div>';
        surahBanner.innerText = 'صفحة ' + currentPage;
        
        stopAudio();

        try {
            const res = await fetch(`/api/page/${currentPage}?reciter=${reciter}`);
            const data = await res.json();
            
            if (data && data.ayahs) {
                currentAyahs = data.ayahs;
                const surahNames = data.surahs.map(s => s.name).join(' • ');
                surahBanner.innerText = `${surahNames} (صفحة ${currentPage} • ${currentAyahs.length} آيات)`;
                renderAyahs();
                playerTitle.innerText = `صفحة ${currentPage} • ${reciterSelect.options[reciterSelect.selectedIndex].text}`;
                playerAyahStatus.innerText = `${currentAyahs.length} آيات على الصفحة`;
            } else {
                versesBox.innerHTML = '<p style="color:red; text-align:center;">تعذر تحميل الآيات، يرجى المحاولة ثانية.</p>';
            }
        } catch(err) {
            versesBox.innerHTML = '<p style="color:red; text-align:center;">خطأ في الاتصال بالشبكة</p>';
        }
    }

    function renderAyahs() {
        let html = '';
        currentAyahs.forEach((a, idx) => {
            const arabicNum = a.numberInSurah.toLocaleString('ar-EG');
            const txt = (currentScript === 'uthmani' && a.text_uthmani) ? a.text_uthmani : (a.text_simple || a.text);
            const cleanTxt = txt.replace(/^\\uFEFF/, '').trim();

            html += `<span class="ayah-span" id="ayah-${idx}" onclick="jumpToAyah(${idx})">` +
                    cleanTxt + 
                    ` <span class="ayah-badge">﴿${arabicNum}﴾</span></span> `;
        });
        versesBox.innerHTML = html;
        if (activeAyahIndex >= 0 && activeAyahIndex < currentAyahs.length) {
            highlightAyah(activeAyahIndex);
        }
    }

    function updateRepeatSettings() {
        targetAyahRepetitions = parseInt(repeatAyahSelect.value);
        const pLoop = repeatPageSelect.value;
        if (pLoop === 'inf') {
            loopBadge.innerText = 'تكرار الصفحة: مستمر ∞';
        } else {
            loopBadge.innerText = `تكرار الصفحة: ${pLoop} مرات`;
        }
    }

    function updateSpeed() {
        audioEl.playbackRate = parseFloat(speedSelect.value);
    }

    function highlightAyah(idx) {
        document.querySelectorAll('.ayah-span').forEach(el => el.classList.remove('active'));
        const target = document.getElementById(`ayah-${idx}`);
        if (target) {
            target.classList.add('active');
            target.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
        if (currentAyahs[idx]) {
            const a = currentAyahs[idx];
            playerAyahStatus.innerText = `الآية ${a.numberInSurah} من ${a.surah.name} (التكرار ${currentAyahRepetition}/${targetAyahRepetitions})`;
        }
    }

    function playAyahAtIndex(idx) {
        if (!currentAyahs || idx >= currentAyahs.length) {
            handlePageEnd();
            return;
        }

        activeAyahIndex = idx;
        highlightAyah(idx);

        const ayah = currentAyahs[idx];
        audioEl.src = ayah.audio;
        updateSpeed();
        audioEl.play().catch(e => console.log('Audio autoplay prevented:', e));

        btnPlayPause.innerText = '⏸';
        isPlaying = true;

        if ('mediaSession' in navigator) {
            navigator.mediaSession.metadata = new MediaMetadata({
                title: `${ayah.surah.name} - آية ${ayah.numberInSurah}`,
                artist: reciterSelect.options[reciterSelect.selectedIndex].text,
                album: `صفحة ${currentPage} (تكرار الحفظ)`
            });
        }
    }

    audioEl.onended = () => {
        if (currentAyahRepetition < targetAyahRepetitions) {
            currentAyahRepetition++;
            highlightAyah(activeAyahIndex);
            audioEl.currentTime = 0;
            audioEl.play();
        } else {
            currentAyahRepetition = 1;
            if (activeAyahIndex + 1 < currentAyahs.length) {
                playAyahAtIndex(activeAyahIndex + 1);
            } else {
                handlePageEnd();
            }
        }
    };

    function handlePageEnd() {
        const loopMode = repeatPageSelect.value;
        if (loopMode === 'inf' || pageRepetitionCycle < parseInt(loopMode)) {
            pageRepetitionCycle++;
            currentAyahRepetition = 1;
            playAyahAtIndex(0);
        } else {
            stopAudio();
            playerAyahStatus.innerText = 'اكتمل التكرار المحدد للصفحة بنجاح ✅';
        }
    }

    function togglePlay() {
        if (isPlaying) {
            if (audioEl.paused) {
                audioEl.play();
                btnPlayPause.innerText = '⏸';
            } else {
                audioEl.pause();
                btnPlayPause.innerText = '▶';
            }
        } else {
            currentAyahRepetition = 1;
            pageRepetitionCycle = 1;
            playAyahAtIndex(0);
        }
    }

    function stopAudio() {
        audioEl.pause();
        audioEl.currentTime = 0;
        isPlaying = false;
        btnPlayPause.innerText = '▶';
        document.querySelectorAll('.ayah-span').forEach(el => el.classList.remove('active'));
    }

    function nextAyah() {
        currentAyahRepetition = 1;
        if (activeAyahIndex + 1 < currentAyahs.length) {
            playAyahAtIndex(activeAyahIndex + 1);
        } else {
            handlePageEnd();
        }
    }

    function prevAyah() {
        currentAyahRepetition = 1;
        if (activeAyahIndex > 0) {
            playAyahAtIndex(activeAyahIndex - 1);
        }
    }

    function jumpToAyah(idx) {
        currentAyahRepetition = 1;
        playAyahAtIndex(idx);
    }

    if ('mediaSession' in navigator) {
        navigator.mediaSession.setActionHandler('play', () => togglePlay());
        navigator.mediaSession.setActionHandler('pause', () => togglePlay());
        navigator.mediaSession.setActionHandler('nexttrack', () => nextAyah());
        navigator.mediaSession.setActionHandler('previoustrack', () => prevAyah());
    }

    window.onload = () => {
        updateRepeatSettings();
        versesBox.style.fontSize = currentFontSizeRem + 'rem';
        loadPageData();
    };
</script>

</body>
</html>
"""

def get_local_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE, reciters=RECITERS)

@app.route("/api/reciters")
def api_reciters():
    return jsonify(RECITERS)

@app.route("/api/page/<int:page_number>")
def api_page(page_number):
    reciter_id = request.args.get("reciter", "ar.husary")
    data = fetch_page_data(page_number, reciter_id)
    if data:
        return jsonify(data)
    return jsonify({"error": "Failed to fetch page"}), 404

def run_server(port: int = 5050):
    local_ip = get_local_ip()
    print("=" * 60)
    print(" 📖 خادم مكرر صفحات القرآن الكريم (Quran Page Looper)")
    print(f" 🏠 على الكمبيوتر:  http://localhost:{port}")
    print(f" 📱 على هاتف الوالدة: http://{local_ip}:{port}")
    print("=" * 60)
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)

if __name__ == "__main__":
    run_server()
