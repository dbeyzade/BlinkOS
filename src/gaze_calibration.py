"""
BlinkOS – Göz Kalibrasyonu
RBF interpolasyonu ile iris koordinatlarını ekran koordinatlarına dönüştürür.
"""
import json
import os
from typing import List, Optional, Tuple

import numpy as np


class GazeCalibration:
    """
    9 noktalı kalibrasyon: ham iris konumunu ekran piksel koordinatına çevirir.
    scipy RBFInterpolator (thin-plate spline) kullanır.
    """

    def __init__(self) -> None:
        self.iris_samples:   List[Tuple[float, float]] = []
        self.screen_points:  List[Tuple[float, float]] = []
        self.is_fitted: bool = False
        self._rbf_x = None
        self._rbf_y = None

    # ── Veri ekle ─────────────────────────────────────────────────────────────
    def add_sample(
        self,
        iris_x: float, iris_y: float,
        screen_x: float, screen_y: float,
    ) -> None:
        self.iris_samples.append((iris_x, iris_y))
        self.screen_points.append((screen_x, screen_y))

    # ── Model oturt ───────────────────────────────────────────────────────────
    def fit(self) -> bool:
        if len(self.iris_samples) < 4:
            return False
        try:
            from scipy.interpolate import RBFInterpolator
            iris   = np.array(self.iris_samples)
            screen = np.array(self.screen_points)
            self._rbf_x = RBFInterpolator(iris, screen[:, 0], smoothing=0.5)
            self._rbf_y = RBFInterpolator(iris, screen[:, 1], smoothing=0.5)
            self.is_fitted = True
            return True
        except Exception as exc:
            print(f"[Kalibrasyon] Fit hatası: {exc}")
            return False

    # ── Tahmin ────────────────────────────────────────────────────────────────
    def predict(
        self, iris_x: float, iris_y: float
    ) -> Optional[Tuple[float, float]]:
        if not self.is_fitted:
            return None
        try:
            pt = np.array([[iris_x, iris_y]])
            return float(self._rbf_x(pt)), float(self._rbf_y(pt))
        except Exception:
            return None

    # ── Kaydet / Yükle ────────────────────────────────────────────────────────
    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            json.dump({'iris': self.iris_samples, 'screen': self.screen_points}, f)

    def load(self, path: str) -> bool:
        try:
            with open(path, 'r') as f:
                data = json.load(f)
            self.iris_samples  = [tuple(p) for p in data['iris']]
            self.screen_points = [tuple(p) for p in data['screen']]
            return self.fit()
        except Exception:
            return False

    def clear(self) -> None:
        self.iris_samples  = []
        self.screen_points = []
        self.is_fitted     = False
        self._rbf_x = self._rbf_y = None
