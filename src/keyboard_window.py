"""
BlinkOS – Ana Klavye Penceresi
Tam ekran göz-takipli klavye.
"""
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

from PyQt5.QtCore import Qt, QRect, QRectF, QTimer, pyqtSlot
from PyQt5.QtGui import (
    QBrush, QColor, QFont, QPainter, QPainterPath, QPen,
    QKeySequence, QLinearGradient,
)
from PyQt5.QtWidgets import QShortcut, QWidget

from .config import Config
from .template_manager import TemplateManager
from .tts_engine import TTSEngine

# ─── Renk Paleti (Karanlık / IR Projeksiyon Teması) ──────────────────────────
C_BG          = QColor(8,   8,  18)
C_KEY         = QColor(32,  32, 52)
C_KEY_HOVER   = QColor(55,  55, 95)
C_KEY_SEL     = QColor(40, 180, 90)
C_KEY_SPECIAL = QColor(18,  38, 75)
C_KEY_ACTION  = QColor(18,  70, 38)
C_KEY_EMOTION = QColor(55,  18, 55)
C_KEY_VOL     = QColor(18,  55, 75)
C_BORDER      = QColor(55,  55, 85)
C_TEXT        = QColor(215, 215, 228)
C_TEXT_SPEC   = QColor(90, 170, 255)
C_TEXT_ACT    = QColor(90, 240, 140)
C_TEXT_EMO    = QColor(240, 150, 240)
C_TEXT_VOL    = QColor(100, 210, 255)
C_DWELL       = QColor(70,  220, 140)
C_GAZE        = QColor(255,  90,  90, 170)
C_TEXTAREA    = QColor(4,    4,  12)
C_TEXTCOLOR   = QColor(225, 225, 250)
C_LASTSPOKEN  = QColor(90,  90, 110)
C_CURSOR      = QColor(80,  180, 255)


@dataclass
class Key:
    label:    str
    action:   str
    rect:     QRect
    key_type: str   # 'letter' | 'special' | 'action' | 'emotion' | 'vol'


# ─── Klavye Layout Sabitleri ──────────────────────────────────────────────────
KEY_W       = 148
KEY_H       = 92
KEY_GAP     = 8
KEY_RADIUS  = 11
COLS        = 10

TEXT_H      = 150
TOP_PAD     = 12
ROW_START_Y = TEXT_H + TOP_PAD

BOTTOM_H    = 105

FONT_KEY    = 22
FONT_KEY_SM = 17
FONT_TEXT   = 30
FONT_LAST   = 15


def _row_y(row: int) -> int:
    return ROW_START_Y + row * (KEY_H + KEY_GAP)


class KeyboardWindow(QWidget):
    """
    Tam ekran dwell-tabanlı klavye.
    update_gaze(x, y) sinyali göz takipçisinden ekran koordinatı alır.
    Fare hareketi de gaze olarak işlenir (geliştirme / demo modu).
    """

    def __init__(
        self,
        config: Config,
        tts:       TTSEngine,
        templates: TemplateManager,
    ) -> None:
        super().__init__()
        self.config    = config
        self.tts       = tts
        self.templates = templates

        # Metin durumu
        self.text:        str  = ''
        self.last_spoken: str  = ''
        self._cursor_on:  bool = True

        # Gaze / dwell
        self.gaze:         Optional[Tuple[float, float]] = None
        self.hovered:      Optional[Key]   = None
        self.dwell_start:  Optional[float] = None
        self.dwell_prog:   float           = 0.0
        self.sel_flash:    Optional[Key]   = None
        self.sel_flash_end: float          = 0.0

        # Ekran modu
        # 'keyboard' | 'templates' | 'create_template'
        self.mode = 'keyboard'
        self._template_keys: List[Key] = []
        self._create_mode_text: str = ''   # create_template modunda yazılan metin

        self._setup_window()
        self._build_keys()
        self._build_create_tmpl_keys()

    def _build_create_tmpl_keys(self) -> None:
        """KAYDET ve İPTAL butonları (create_template modunda klavyenin üstünde görünür)."""
        sw = self.config.screen_width
        bw, bh = 320, 90
        y   = 30
        mid = sw // 2
        self._create_tmpl_keys: List[Key] = list(self.keys)  # normal klavye
        self._create_tmpl_keys.append(Key(
            '✅  KAYDET', 'confirm_create_tmpl',
            QRect(mid - bw - 10, y, bw, bh), 'action'))
        self._create_tmpl_keys.append(Key(
            '✕  İPTAL', 'cancel_create_tmpl',
            QRect(mid + 10, y, bw, bh), 'special'))

        # Zamanlayıcılar
        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._tick)
        self._tick_timer.start(33)  # ~30 fps

        self._cursor_timer = QTimer(self)
        self._cursor_timer.timeout.connect(self._blink)
        self._cursor_timer.start(500)

        self.setMouseTracking(True)

        # Kısayollar
        QShortcut(QKeySequence('Escape'), self, self._on_escape)
        QShortcut(QKeySequence('F5'),     self, self._on_f5_calibrate)

        # Durum mesajı (TTS geri bildirimi)
        self._status_msg:    str   = ''
        self._status_until:  float = 0.0

    # ─── Pencere Kurulum ─────────────────────────────────────────────────────
    def _setup_window(self) -> None:
        self.setWindowTitle('BlinkOS')
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        from PyQt5.QtWidgets import QApplication
        from PyQt5.QtGui import QIcon
        import os
        icon_path = os.path.join(os.path.dirname(__file__), '..', 'assets', 'icon.png')
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        scr = QApplication.primaryScreen().geometry()
        self.config.screen_width  = scr.width()
        self.config.screen_height = scr.height()
        self.setGeometry(scr)

        total_kb_w = COLS * KEY_W + (COLS - 1) * KEY_GAP
        self._kb_x0 = (scr.width() - total_kb_w) // 2

    # ─── Layout ──────────────────────────────────────────────────────────────
    def _build_keys(self) -> None:
        self.keys: List[Key] = []
        x0 = self._kb_x0

        def k(label, action, col, row, span=1, kt='letter'):
            kw = span * KEY_W + (span - 1) * KEY_GAP
            r  = QRect(x0 + col * (KEY_W + KEY_GAP), _row_y(row), kw, KEY_H)
            self.keys.append(Key(label, action, r, kt))

        # Satır 0: Q W E R T Y U İ O P
        for i, ch in enumerate('QWERTYUI'):
            k(ch, f'ch:{ch}', i, 0)
        k('İ', 'ch:İ', 8, 0)
        k('P', 'ch:P', 9, 0)

        # Satır 1: A S D F G H J K L ⌫
        for i, ch in enumerate('ASDFGHJKL'):
            k(ch, f'ch:{ch}', i, 1)
        k('⌫', 'backspace', 9, 1, kt='special')

        # Satır 2: Z X C V B N M Ö Ç Ş
        for i, ch in enumerate('ZXCVBNM'):
            k(ch, f'ch:{ch}', i, 2)
        k('Ö', 'ch:Ö', 7, 2)
        k('Ç', 'ch:Ç', 8, 2)
        k('Ş', 'ch:Ş', 9, 2)

        # Satır 3: Ğ Ü I [BOŞLUK×4] , . !
        k('Ğ', 'ch:Ğ', 0, 3)
        k('Ü', 'ch:Ü', 1, 3)
        k('I',  'ch:I',  2, 3)
        k('BOŞLUK', 'space', 3, 3, span=4, kt='special')
        k(',', 'ch:,', 7, 3)
        k('.', 'ch:.', 8, 3)
        k('!', 'ch:!', 9, 3)

        # Satır 4: Rakamlar
        for i, ch in enumerate('1234567890'):
            k(ch, f'ch:{ch}', i, 4, kt='special')

        # ─── Alt eylem çubuğu (7 buton) ──────────────────────────────────────
        bottom_y = _row_y(5) + 10
        total_w  = COLS * KEY_W + (COLS - 1) * KEY_GAP
        btn_w_7  = (total_w - 6 * KEY_GAP) // 7

        def btn(label, action, col_idx, kt='action'):
            bw = btn_w_7
            bx = x0 + col_idx * (btn_w_7 + KEY_GAP)
            r  = QRect(bx, bottom_y, bw, BOTTOM_H)
            self.keys.append(Key(label, action, r, kt))

        btn('ŞABLONLAR',   'show_templates',   0, kt='action')
        btn('ŞABLON EKLE', 'start_create_tmpl', 1, kt='action')
        btn('SES ↑/↓',     'vol_cycle',         2, kt='vol')
        btn('👩 GÜL',      'emotion:laugh_female', 3, kt='emotion')
        btn('👨 GÜL',      'emotion:laugh_male',   4, kt='emotion')
        btn('SESLENDİR',   'speak',             5, kt='action')
        btn('TEMİZLE',     'clear',             6, kt='special')

    # ─── Şablon Overlay ──────────────────────────────────────────────────────
    def _build_template_keys(self) -> None:
        self._template_keys.clear()
        sw, sh = self.config.screen_width, self.config.screen_height
        cols = 4
        bw, bh, gap = 360, 105, 12

        tmpls = self.templates.get_all()
        rows  = (len(tmpls) + cols - 1) // cols
        total_w = cols * bw + (cols - 1) * gap
        total_h = rows * bh + (rows - 1) * gap
        x0 = (sw - total_w) // 2
        y0 = max(100, (sh - total_h) // 2)

        # Kapat
        self._template_keys.append(Key(
            '✕  KAPAT', 'hide_templates',
            QRect(sw - 200, 20, 180, 65), 'special'))

        for idx, tmpl in enumerate(tmpls):
            col  = idx % cols
            row  = idx // cols
            base_x = x0 + col * (bw + gap)
            base_y = y0 + row * (bh + gap)

            # Ana şablon butonu (metin)
            preview = tmpl['text'][:32] + ('…' if len(tmpl['text']) > 32 else '')
            self._template_keys.append(
                Key(f"{tmpl['name']}\n{preview}",
                    f"tmpl:{tmpl['id']}",
                    QRect(base_x, base_y, bw - 72, bh), 'action'))

            # Sil butonu
            self._template_keys.append(
                Key('🗑', f"del_tmpl:{tmpl['id']}",
                    QRect(base_x + bw - 66, base_y, 60, bh), 'special'))

    # ─── Gaze güncelleme ─────────────────────────────────────────────────────
    @pyqtSlot(float, float)
    def update_gaze(self, x: float, y: float) -> None:
        self.gaze = (x, y)
        active    = self._active_keys()
        new_hover: Optional[Key] = None
        for key in active:
            if key.rect.contains(int(x), int(y)):
                new_hover = key
                break
        if new_hover is not self.hovered:
            self.hovered     = new_hover
            self.dwell_start = time.time() if new_hover else None
            self.dwell_prog  = 0.0

    # ─── create_template modunda text yönlendirmesi ──────────────────────────
    def _ct_target(self) -> str:
        """create_template modunda yazma hangi alana gidiyor."""
        return self._create_mode_text

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        """Fare ile test / demo."""
        self.update_gaze(float(event.x()), float(event.y()))

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        """Sol tık → anında dwell tamamla (test / demo kolaylığı)."""
        if event.button() == Qt.LeftButton:
            self.update_gaze(float(event.x()), float(event.y()))
            if self.hovered:
                key = self.hovered
                self.hovered     = None
                self.dwell_start = None
                self.dwell_prog  = 0.0
                self._select(key)

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self.activateWindow()
        self.raise_()

    # ─── Zamanlayıcılar ───────────────────────────────────────────────────────
    def _tick(self) -> None:
        now = time.time()
        if self.hovered and self.dwell_start:
            elapsed         = now - self.dwell_start
            self.dwell_prog = min(elapsed / (self.config.dwell_time_ms / 1000.0), 1.0)
            if self.dwell_prog >= 1.0:
                key = self.hovered
                self.hovered     = None
                self.dwell_start = None
                self.dwell_prog  = 0.0
                self._select(key)
        else:
            self.dwell_prog = 0.0

        if self.sel_flash and now > self.sel_flash_end:
            self.sel_flash = None

        if self._status_msg and now > self._status_until:
            self._status_msg = ''

        self.update()

    def _blink(self) -> None:
        self._cursor_on = not self._cursor_on

    # ─── Tuş seçimi ──────────────────────────────────────────────────────────
    def _select(self, key: Key) -> None:
        self.sel_flash     = key
        self.sel_flash_end = time.time() + 0.3

        a = key.action

        if a.startswith('ch:'):
            ch = a[3:]
            if self.mode == 'create_template':
                self._create_mode_text += ch
            else:
                self.text += ch

        elif a == 'backspace':
            if self.mode == 'create_template':
                self._create_mode_text = self._create_mode_text[:-1]
            else:
                self.text = self.text[:-1]

        elif a == 'space':
            if self.mode == 'create_template':
                self._create_mode_text += ' '
            else:
                self.text += ' '

        elif a == 'clear':
            self.text = ''

        elif a == 'speak':
            t = self.text.strip()
            if t:
                self.last_spoken = t
                self._status_msg   = f'🔊  "{t[:40]}"'
                self._status_until = time.time() + 4.0
                self.tts.speak(t)
                self.text = ''
            else:
                self._status_msg   = '⚠  Önce bir şeyler yazın'
                self._status_until = time.time() + 2.0

        elif a == 'show_templates':
            self._build_template_keys()
            self.mode = 'templates'

        elif a == 'hide_templates':
            self.mode = 'keyboard'

        # ── Şablon Oluşturma Modu ────────────────────────────────────────────
        elif a == 'start_create_tmpl':
            self._create_mode_text = ''
            self._status_msg   = '✏  Şablon metnini yazın → KAYDET'
            self._status_until = time.time() + 999  # sabit göster
            self.mode = 'create_template'

        elif a == 'confirm_create_tmpl':
            t = self._create_mode_text.strip()
            if t:
                name = t[:28] + ('…' if len(t) > 28 else '')
                self.templates.add(name, t)
                self._status_msg   = f'✅  Şablon kaydedildi: "{name}"'
                self._status_until = time.time() + 3.0
            else:
                self._status_msg   = '⚠  Metin boş, kaydedilmedi'
                self._status_until = time.time() + 2.0
            self._create_mode_text = ''
            self.mode = 'keyboard'

        elif a == 'cancel_create_tmpl':
            self._create_mode_text = ''
            self._status_msg   = ''
            self.mode = 'keyboard'

        elif a.startswith('tmpl:'):
            tid = a[5:]
            for tmpl in self.templates.get_all():
                if tmpl['id'] == tid:
                    self.text = tmpl['text']
                    self.mode = 'keyboard'
                    break

        elif a.startswith('del_tmpl:'):
            tid = a[9:]
            self.templates.delete(tid)
            self._build_template_keys()   # listeyi yenile

        elif a == 'vol_cycle':
            lvls = ['quiet', 'normal', 'loud']
            i    = lvls.index(self.config.tts_volume_level)
            self.config.tts_volume_level = lvls[(i + 1) % len(lvls)]
            self.config.save()

        elif a.startswith('emotion:'):
            self.tts.speak_emotion(a[8:])

    # ─── Yardımcılar ─────────────────────────────────────────────────────────
    def _active_keys(self) -> List[Key]:
        if self.mode == 'templates':
            return self._template_keys
        if self.mode == 'create_template':
            return self._create_tmpl_keys
        return self.keys

    def _on_escape(self) -> None:
        if self.mode != 'keyboard':
            self.mode = 'keyboard'
        else:
            self.close()

    def _on_f5_calibrate(self) -> None:
        """Ana uygulama kalibrasyonu yeniden başlatmak için bu bayrağı kontrol eder."""
        self._recalibrate_flag = True

    # ─── Boyama ──────────────────────────────────────────────────────────────
    def paintEvent(self, _) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)

        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, C_BG)

        self._paint_text_area(p, w)
        self._paint_keys(p, self._active_keys())

        if self.mode == 'templates':
            self._paint_overlay_bg(p, w, h)
            self._paint_keys(p, self._template_keys)
            p.setPen(C_TEXT_ACT)
            p.setFont(QFont('Segoe UI', 26, QFont.Bold))
            p.drawText(0, 30, w, 60, Qt.AlignCenter, '— HAZIR CÜMLELER —')

        if self.mode == 'create_template':
            # KAYDET / İPTAL butonlarını klavyenin üstüne çiz
            for key in self._create_tmpl_keys:
                if key.action in ('confirm_create_tmpl', 'cancel_create_tmpl'):
                    self._paint_single_key(p, key)

        if self.gaze:
            self._paint_gaze(p, self.gaze)

        p.end()

    # ── Metin Alanı ───────────────────────────────────────────────────────────
    def _paint_text_area(self, p: QPainter, w: int) -> None:
        p.fillRect(0, 0, w, TEXT_H, C_TEXTAREA)
        p.setPen(QPen(C_BORDER, 1))
        p.drawLine(0, TEXT_H, w, TEXT_H)

        # Durum mesajı (TTS geri bildirimi / mod bilgisi)
        if self._status_msg and time.time() < self._status_until:
            p.setPen(C_TEXT_ACT)
            p.setFont(QFont('Segoe UI', 16, QFont.Bold))
            p.drawText(0, TEXT_H + 4, w, 28, Qt.AlignCenter, self._status_msg)

        vol_label = {
            'quiet':  '🔉 Alçak',
            'normal': '🔊 Normal',
            'loud':   '📢 Yüksek',
        }.get(self.config.tts_volume_level, '🔊 Normal')
        p.setPen(C_TEXT_VOL)
        p.setFont(QFont('Segoe UI', 14))
        p.drawText(w - 210, 10, 200, 30, Qt.AlignRight | Qt.AlignVCenter, vol_label)

        if self.mode == 'create_template':
            # Üst: mod başlığı
            p.setPen(QColor(255, 200, 60))
            p.setFont(QFont('Segoe UI', 15, QFont.Bold))
            p.drawText(20, 6, w - 240, 28, Qt.AlignLeft | Qt.AlignVCenter,
                       '✏  Yeni Şablon — metni yazın, sonra KAYDET')
            # Altta: yazılan metin
            disp = self._create_mode_text + ('|' if self._cursor_on else ' ')
            p.setPen(C_TEXTCOLOR)
            p.setFont(QFont('Segoe UI', FONT_TEXT, QFont.Medium))
            p.drawText(20, 38, w - 40, TEXT_H - 48, Qt.AlignLeft | Qt.AlignVCenter, disp)
        else:
            if self.last_spoken:
                p.setPen(C_LASTSPOKEN)
                p.setFont(QFont('Segoe UI', FONT_LAST))
                p.drawText(20, 6, w - 240, 28, Qt.AlignLeft | Qt.AlignVCenter,
                           f'Önce: "{self.last_spoken}"')
            disp = self.text + ('|' if self._cursor_on else ' ')
            p.setPen(C_TEXTCOLOR)
            p.setFont(QFont('Segoe UI', FONT_TEXT, QFont.Medium))
            p.drawText(20, 38, w - 40, TEXT_H - 48, Qt.AlignLeft | Qt.AlignVCenter, disp)

    # ── Tuşlar ────────────────────────────────────────────────────────────────
    def _paint_keys(self, p: QPainter, keys: List[Key]) -> None:
        for key in keys:
            self._paint_single_key(p, key)

    def _paint_single_key(self, p: QPainter, key: Key) -> None:
        now = time.time()
        is_hovered  = key is self.hovered
        is_selected = (key is self.sel_flash and now < self.sel_flash_end)

        if is_selected:
            bg = C_KEY_SEL
        elif is_hovered:
            bg = C_KEY_HOVER
        elif key.key_type == 'action':
            bg = C_KEY_ACTION
        elif key.key_type == 'special':
            bg = C_KEY_SPECIAL
        elif key.key_type == 'emotion':
            bg = C_KEY_EMOTION
        elif key.key_type == 'vol':
            bg = C_KEY_VOL
        else:
            bg = C_KEY

        path = QPainterPath()
        path.addRoundedRect(
            float(key.rect.x()), float(key.rect.y()),
            float(key.rect.width()), float(key.rect.height()),
            KEY_RADIUS, KEY_RADIUS,
        )
        p.fillPath(path, QBrush(bg))
        p.setPen(QPen(C_BORDER, 1))
        p.drawPath(path)

        # Etiket rengi / boyutu
        if key.key_type == 'action':
            tc, fs = C_TEXT_ACT, FONT_KEY_SM
        elif key.key_type == 'special':
            tc, fs = C_TEXT_SPEC, FONT_KEY_SM
        elif key.key_type == 'emotion':
            tc, fs = C_TEXT_EMO, FONT_KEY_SM
        elif key.key_type == 'vol':
            tc, fs = C_TEXT_VOL, FONT_KEY_SM
        else:
            tc, fs = C_TEXT, FONT_KEY

        p.setPen(tc)
        p.setFont(QFont('Segoe UI', fs, QFont.Medium))
        p.drawText(key.rect, Qt.AlignCenter | Qt.TextWordWrap, key.label)

        # Dwell yayı
        if is_hovered and self.dwell_prog > 0:
            self._paint_arc(p, key.rect, self.dwell_prog)

    # ── Dwell Yayı ────────────────────────────────────────────────────────────
    def _paint_arc(self, p: QPainter, rect: QRect, prog: float) -> None:
        m    = 5
        size = min(rect.width(), rect.height()) - m * 2
        ax   = rect.x() + (rect.width()  - size) // 2
        ay   = rect.y() + (rect.height() - size) // 2
        arc  = QRectF(ax, ay, size, size)

        pen = QPen(C_DWELL, 4)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawArc(arc, 90 * 16, -int(prog * 360 * 16))

    # ── Gaze İmleci ───────────────────────────────────────────────────────────
    def _paint_gaze(self, p: QPainter, pos: Tuple[float, float]) -> None:
        x, y = int(pos[0]), int(pos[1])
        p.setPen(QPen(C_GAZE, 2))
        p.setBrush(QBrush(C_GAZE))
        p.drawEllipse(x - 9, y - 9, 18, 18)

    # ── Şablon Overlay Arka Planı ─────────────────────────────────────────────
    def _paint_overlay_bg(self, p: QPainter, w: int, h: int) -> None:
        p.fillRect(0, 0, w, h, QColor(0, 0, 0, 210))
