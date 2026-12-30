import os, json, datetime, subprocess
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QFormLayout, QMessageBox, QApplication, QInputDialog
from PyQt6.QtCore import Qt, QTimer, QMimeData, QUrl
from ui.extras import extract_cover

def parse_mmss(txt: str):
    parts = [p.strip() for p in txt.strip().split(":")]
    try:
        if len(parts) == 1: return max(0.0, float(parts[0]))
        if len(parts) == 2: return max(0.0, int(parts[0]) * 60 + float(parts[1]))
        if len(parts) == 3: return max(0.0, int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2]))
    except Exception:
        return None
    return None

def show_track_details(player, idx: int):
    tracks = player.playlists.get(player.cur_tab, [])
    if not (0 <= idx < len(tracks)): return
    tr = tracks[idx]
    uri, title = tr.get("uri", ""), tr.get("title", "Без назви")

    dlg = QDialog(player)
    dlg.setWindowTitle(f"📊 Інформація: {title}")
    dlg.resize(520, 400)
    lay = QVBoxLayout(dlg)

    top = QHBoxLayout()
    art = QLabel("🎵")
    art.setFixedSize(96, 96)
    art.setAlignment(Qt.AlignmentFlag.AlignCenter)
    art.setStyleSheet("border: 1px solid #555; border-radius: 6px; font-size: 32px;")
    try:
        pix = extract_cover(uri)
        if pix and not pix.isNull():
            art.setPixmap(pix.scaled(96, 96, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
    except Exception:
        pass
    top.addWidget(art)

    lines = [f"<b>Назва:</b> {title}"]
    is_file = os.path.isfile(uri)
    if is_file:
        lines.append(f"<b>Розмір:</b> {os.path.getsize(uri)/(1024*1024):.2f} МБ")
        lines.append(f"<b>Папка:</b> {os.path.dirname(uri)}")
    else:
        lines.append(f"<b>Джерело:</b> {uri}")

    try:
        cmd = ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", uri]
        info = json.loads(subprocess.check_output(cmd, timeout=3).decode("utf-8", "ignore"))
        fmt = info.get("format", {})
        dur = float(fmt.get("duration", 0))
        if dur > 0: lines.append(f"<b>Тривалість:</b> {int(dur)//60:02d}:{int(dur)%60:02d}")
        br = int(fmt.get("bit_rate", 0)) // 1000
        if br > 0: lines.append(f"<b>Бітрейт:</b> {br} kbps")
        for st in info.get("streams", []):
            if st.get("codec_type") == "audio":
                ch = st.get("channels", 2)
                ch_t = "Стерео (2.0)" if ch == 2 else ("Моно (1.0)" if ch == 1 else f"{ch} кан.")
                bits = st.get("bits_per_raw_sample") or st.get("bits_per_sample") or ""
                bt = f" | {bits}-bit" if bits and str(bits) != "0" else ""
                lines.append(f"<b>Аудіо:</b> {st.get('codec_name','').upper()} | {st.get('sample_rate','')} Гц{bt} | {ch_t}")
                break
        for k, v in fmt.get("tags", {}).items():
            if k.lower() in ("artist", "album", "date", "year", "genre", "title", "track"):
                lines.append(f"<b>{k.capitalize()}:</b> {v}")
    except Exception:
        pass

    lbl = QLabel("<br>".join(lines))
    lbl.setWordWrap(True)
    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    top.addWidget(lbl, 1)
    lay.addLayout(top, 1)

    bot = QHBoxLayout()
    b_cp = QPushButton("📋 Копіювати")
    b_cp.clicked.connect(lambda: QApplication.clipboard().setText("\n".join(x.replace("<b>","").replace("</b>","") for x in lines)))
    bot.addWidget(b_cp)
    if is_file:
        b_fd = QPushButton("📂 Відкрити папку")
        b_fd.clicked.connect(lambda: subprocess.Popen(["xdg-open", os.path.dirname(uri)]))
        bot.addWidget(b_fd)
    b_fv = QPushButton("⭐ В Улюблені")
    b_fv.clicked.connect(lambda: player.toggle_favorite_track(tr))
    bot.addWidget(b_fv)
    bot.addStretch(1)
    b_ok = QPushButton("✅ Закрити")
    b_ok.clicked.connect(dlg.accept)
    bot.addWidget(b_ok)
    lay.addLayout(bot)
    dlg.exec()

def open_ab_dialog(player, idx: int):
    tracks = player.playlists.get(player.cur_tab, [])
    if not (0 <= idx < len(tracks)): return
    if player.cur_idx != idx: player.play_idx(idx)

    cur = float(player.core.get("time-pos") or 0.0)
    dlg = QDialog(player)
    dlg.setWindowTitle(f"🔁 Інтервал A → B: {tracks[idx].get('title', '')}")
    dlg.resize(350, 160)
    lay = QVBoxLayout(dlg)
    form = QFormLayout()
    ed_a = QLineEdit(f"{int(cur)//60:02d}:{int(cur)%60:02d}")
    ed_b = QLineEdit(f"{int(cur+20)//60:02d}:{int(cur+20)%60:02d}")
    form.addRow("Початок A (хв:сек):", ed_a)
    form.addRow("Кінець B (хв:сек):", ed_b)
    lay.addLayout(form)

    row = QHBoxLayout()
    b_ok = QPushButton("✅ Увімкнути A → B")
    def apply():
        a, b = parse_mmss(ed_a.text()), parse_mmss(ed_b.text())
        if a is not None and b is not None and b > a + 0.5:
            player.ab_a, player.ab_b = a, b
            player.btn_ab.setText("A-B ✓")
            player.core.set("time-pos", a)
            dlg.accept()
        else:
            QMessageBox.warning(dlg, "Помилка", "Вкажіть час у форматі 01:15 і 01:45 (B > A).")
    b_ok.clicked.connect(apply)
    row.addWidget(b_ok)

    b_rst = QPushButton("↺ Скинути")
    def reset():
        player.ab_a = player.ab_b = None
        player.btn_ab.setText("A-B")
        dlg.accept()
    b_rst.clicked.connect(reset)
    row.addWidget(b_rst)
    lay.addLayout(row)
    dlg.exec()

def schedule_track_play(player, idx: int):
    tracks = player.playlists.get(player.cur_tab, [])
    if not (0 <= idx < len(tracks)): return
    tr = tracks[idx]
    val, ok = QInputDialog.getText(player, "⏰ Запуск пісні за часом", f"Пісня: {tr.get('title','')}\nЧерез скільки хвилин увімкнути (напр. 15) або час (напр. 07:30):")
    if not ok or not val.strip(): return
    s = val.strip()
    if ":" in s:
        try:
            hh, mm = [int(x) for x in s.split(":")[:2]]
            now = datetime.datetime.now()
            tgt = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if tgt <= now: tgt += datetime.timedelta(days=1)
            ms = int((tgt - now).total_seconds() * 1000)
            msg = f"о {hh:02d}:{mm:02d}"
        except Exception:
            return
    else:
        try:
            mins = float(s.replace(",", "."))
            ms = max(1000, int(mins * 60 * 1000))
            msg = f"через {mins:g} хв."
        except Exception:
            return

    if getattr(player, "_alarm_tmr", None): player._alarm_tmr.stop()
    player._alarm_tmr = QTimer(player)
    player._alarm_tmr.setSingleShot(True)
    tab_snap = player.cur_tab
    def go():
        for i in range(player.tabs.count()):
            if player.tabs.tabText(i).split(" (")[0] == tab_snap:
                player.tabs.setCurrentIndex(i); break
        player.play_idx(idx)
    player._alarm_tmr.timeout.connect(go)
    player._alarm_tmr.start(ms)
    QMessageBox.information(player, "⏰ Таймер встановлено", f"Пісню «{tr.get('title','')}» буде увімкнено {msg}.")

def share_track(player, idx: int):
    tracks = player.playlists.get(player.cur_tab, [])
    if not (0 <= idx < len(tracks)): return
    tr = tracks[idx]
    uri, title = tr.get("uri", ""), tr.get("title", "Без назви")
    if os.path.isfile(uri):
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(uri)])
        md.setText(f"🎵 {title}")
        QApplication.clipboard().setMimeData(md)
        QMessageBox.information(player, "📤 Поширити пісню", f"Файл «{title}» скопійовано в буфер обміну!\nНатисніть Ctrl+V у Telegram чи іншому чаті.")
    else:
        QApplication.clipboard().setText(f"🎵 {title} — {uri}")
        QMessageBox.information(player, "📤 Поширити пісню", f"Посилання на «{title}» скопійовано в буфер обміну!")
