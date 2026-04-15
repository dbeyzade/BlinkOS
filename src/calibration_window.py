"""
BlinkOS – Kalibrasyon Penceresi
9 noktalı kalibrasyon: kullanıcı her noktaya bakar, iris verisi toplanır.
Tamamlanınca calibration_complete(GazeCalibration) sinyali gönderir.
"""
import time
from typing import List, Optional, Tuple

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen, QBrush, QPainterPath
from PyQt5.QtWidgets import QWidget

from .config import Config
from .gaze_calibration import GazeCalibration

# 3x3 ızgara (normalleştirilmiş ekran konumları)
CALIB_GRID: List[Tuple[float, float]] = [
    (0.10, 0.10), (0.50, 0.10), (0.90, 0.10),
    (0.10, 0.50), (0.50, 0.50), (0.90, 0.50),
    (0.10, 0.90), (0.50, 0.90), (0.90, 0.90),
]

PREPARE_MS = 1500   # Noktaya yönelme süresi
RECORD_MS  = 2000   # Kayıt süresi
FLASH_MS   = 400    # Noktanın "alındı" yanıp söndüğü süre


class CalibrationWindow(QWidget):
    """
    Göz takibi kalibrasyonu.
    EyeTracker'ın raw_iris_updated sinyaline bağlanır.
    """

    calibration_complete = pyqtSignal(object)   # GazeCalibration

    def __init__(self, config: Config, eye_tracker) -> None:
        super().__init__()
        self.config       = config
        self.eye_tracker  = eye_tracker
        self.calibration  = GazeCalibration()

        self.point_idx = 0
        self.phase     = 'prepare'   # 'prepare' | 'record' | 'flash'
        self._samples: List[Tuple[float, float]] = []
        self._flash_until: float = 0.0
        self._skip_after  = time.time() + 6.0   # İlk 6 saniyeden sonra ATLA butonu

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setFocusPolicy(Qt.StrongFocus)

        eye_tracker.raw_iris_updated.connect(self._on_iris)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._next_phase)
        self._timer.setSingleShot(True)
        self._timer.start(PREPARE_MS)

        # Repaint zamanlayıcı
        self._repaint_timer = QTimer(self)
        self._repaint_timer.timeout.connect(self.update)
        self._repaint_timer.start(50)

    # ── Sinyal alıcısı ────────────────────────────────────────────────────────
    def _on_iris(self, x: float, y: float) -> None:
        if self.phase == 'record':
            self._samples.append((x, y))

    # ── Faz geçişleri ─────────────────────────────────────────────────────────
    def _next_phase(self) -> None:
        if self.phase == 'prepare':
            self.phase   = 'record'
            self._samples = []
            self._timer.start(RECORD_MS)

        elif self.phase == 'record':
            self.phase = 'flash'
            self._flash_until = time.time() + FLASH_MS / 1000.0

            if self._samples:
                avg_x = sum(s[0] for s in self._samples) / len(self._samples)
                avg_y = sum(s[1] for s in self._samples) / len(self._samples)
                px, py = CALIB_GRID[self.point_idx]
                self.calibration.add_sample(
                    avg_x, avg_y,
                    px * self.config.screen_width,
                    py * self.config.screen_height,
                )

            self._timer.start(FLASH_MS)

        elif self.phase == 'flash':
            self.point_idx += 1
            if self.point_idx >= len(CALIB_GRID):
                self._finish()
                return
            self.phase = 'prepare'
            self._timer.start(PREPARE_MS)

        self.update()

    def _finish(self) -> None:
        self._repaint_timer.stop()
        self.eye_tracker.raw_iris_updated.disconnect(self._on_iris)
        ok = self.calibration.fit()
        if not ok:
            # Çok az örnek varsa varsayılan kalibrasyon ile devam et
            print("[Kalibrasyon] Yeterli veri yok – kalibrasyonsuz devam edildi.")
        self.calibration_complete.emit(self.calibration)
        self.close()

    # ── Klavye kısayolları ────────────────────────────────────────────────────
    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if event.key() in (Qt.Key_Escape, Qt.Key_Space, Qt.Key_Return):
            # Acil atla
            self._timer.stop()
            self._finish()

    # ── Boyama ────────────────────────────────────────────────────────────────
    def paintEvent(self, _) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        # Siyah arka plan
        p.fillRect(0, 0, w, h, QColor(0, 0, 0))

        total = len(CALIB_GRID)
        idx   = min(self.point_idx, total - 1)

        # Üst bilgi
        p.setPen(QColor(80, 80, 80))
        p.setFont(QFont('Segoe UI', 18))
        p.drawText(0, 0, w, 60, Qt.AlignCenter,
                   f"Kalibrasyon  {self.point_idx + 1} / {total}")

        # Faz mesajı
        if self.phase == 'prepare':
            msg_color = QColor(200, 200, 200)
            msg       = "Noktaya bakın…"
        elif self.phase == 'record':
            msg_color = QColor(100, 255, 150)
            msg       = "Kaydediliyor…"
        else:
            msg_color = QColor(255, 200, 50)
            msg       = "✓"

        p.setPen(msg_color)
        p.setFont(QFont('Segoe UI', 24, QFont.Bold))
        p.drawText(0, h // 2 - 100, w, 50, Qt.AlignCenter, msg)

        # Nokta
        px, py = CALIB_GRID[idx]
        dot_x  = int(px * w)
        dot_y  = int(py * h)

        if self.phase == 'flash':
            outer = QColor(255, 200, 50)
            inner = QColor(255, 200, 50)
        elif self.phase == 'record':
            outer = QColor(100, 255, 150)
            inner = QColor(100, 255, 150)
        else:
            outer = QColor(255, 255, 100)
            inner = QColor(255, 255, 100)

        p.setPen(QPen(outer, 3))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(dot_x - 28, dot_y - 28, 56, 56)

        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(inner))
        p.drawEllipse(dot_x - 10, dot_y - 10, 20, 20)

        # ATLA butonu
        if time.time() > self._skip_after:
            p.setPen(QColor(60, 60, 60))
            p.setFont(QFont('Segoe UI', 14))
            p.drawText(w - 180, h - 55, 160, 40, Qt.AlignCenter,
                       "ESC – Atla")

        p.end()
