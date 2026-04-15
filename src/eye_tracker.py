"""
BlinkOS – Göz Takibi
MediaPipe Face Mesh (iris refinement) ile gerçek zamanlı iris konumu çıkarır.
Ayrı bir QThread içinde çalışır; sinyal ile ana pencereye koordinat gönderir.
"""
from typing import Optional

import cv2
import numpy as np
from PyQt5.QtCore import QThread, pyqtSignal

from .config import Config
from .gaze_calibration import GazeCalibration


class EyeTracker(QThread):
    """
    Sinyaller
    ---------
    raw_iris_updated(float, float)
        Normalleştirilmiş ham iris koordinatları [0..1] – kalibrasyon penceresi kullanır.
    gaze_updated(float, float)
        Kalibre edilmiş ekran koordinatları (piksel) – klavye penceresi kullanır.
    camera_error(str)
        Kamera açılamaması veya kütüphane hatası.
    """

    raw_iris_updated = pyqtSignal(float, float)
    gaze_updated     = pyqtSignal(float, float)
    camera_error     = pyqtSignal(str)

    # MediaPipe Face Mesh iris merkezi indeksleri (refine_landmarks=True gerekli)
    _LEFT_IRIS_CENTER  = 468
    _RIGHT_IRIS_CENTER = 473

    def __init__(
        self,
        config: Config,
        calibration: Optional[GazeCalibration] = None,
    ) -> None:
        super().__init__()
        self.config      = config
        self.calibration = calibration
        self._running    = False

        # EMA durumu
        self._sx = 0.5
        self._sy = 0.5

    # ── İş parçacığı ──────────────────────────────────────────────────────────
    def run(self) -> None:
        try:
            import mediapipe as mp
        except ImportError:
            self.camera_error.emit(
                "mediapipe paketi bulunamadı. "
                "Terminalde:  pip install mediapipe"
            )
            return

        mp_fm = mp.solutions.face_mesh
        face_mesh = mp_fm.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        cap = cv2.VideoCapture(self.config.camera_index)
        if not cap.isOpened():
            self.camera_error.emit(
                f"Kamera {self.config.camera_index} açılamadı. "
                "USB bağlantısını veya kamera dizinini kontrol edin."
            )
            face_mesh.close()
            return

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)

        self._running = True
        alpha = self.config.smoothing_alpha

        while self._running:
            ret, frame = cap.read()
            if not ret:
                continue

            # Aynalama (selfie görünümü)
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            results = face_mesh.process(rgb)
            rgb.flags.writeable = True

            if not results.multi_face_landmarks:
                continue

            lm = results.multi_face_landmarks[0].landmark
            lx = lm[self._LEFT_IRIS_CENTER].x
            ly = lm[self._LEFT_IRIS_CENTER].y
            rx = lm[self._RIGHT_IRIS_CENTER].x
            ry = lm[self._RIGHT_IRIS_CENTER].y

            raw_x = (lx + rx) / 2.0
            raw_y = (ly + ry) / 2.0

            # EMA yumuşatma
            self._sx = alpha * raw_x + (1.0 - alpha) * self._sx
            self._sy = alpha * raw_y + (1.0 - alpha) * self._sy

            self.raw_iris_updated.emit(self._sx, self._sy)

            # Kalibre edilmiş ekran konumu
            if self.calibration and self.calibration.is_fitted:
                result = self.calibration.predict(self._sx, self._sy)
                if result:
                    sx = float(np.clip(result[0], 0, self.config.screen_width  - 1))
                    sy = float(np.clip(result[1], 0, self.config.screen_height - 1))
                    self.gaze_updated.emit(sx, sy)
            else:
                # Kalibrasyon yoksa basit doğrusal eşleme (hatalı olabilir)
                sx = (self._sx - 0.25) / 0.50 * self.config.screen_width
                sy = (self._sy - 0.15) / 0.55 * self.config.screen_height
                sx = float(np.clip(sx, 0, self.config.screen_width  - 1))
                sy = float(np.clip(sy, 0, self.config.screen_height - 1))
                self.gaze_updated.emit(sx, sy)

        cap.release()
        face_mesh.close()

    def stop(self) -> None:
        self._running = False
        self.quit()
        self.wait()
