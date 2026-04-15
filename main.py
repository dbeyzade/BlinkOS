#!/usr/bin/env python3
"""
BlinkOS – Ana Giriş Noktası
Konuşamayan bireyler için göz-takipli iletişim uygulaması.

Çalıştırmak için:
    pip install -r requirements.txt
    python main.py

Demo modu (kamera olmadan, fareyle test):
    python main.py --demo
"""
import sys
import os

# ─── Qt uygulaması ───────────────────────────────────────────────────────────
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import Qt

# src dizinini Python yoluna ekle
sys.path.insert(0, os.path.dirname(__file__))

from src.config          import Config, CALIBRATION_PATH
from src.gaze_calibration import GazeCalibration
from src.eye_tracker     import EyeTracker
from src.tts_engine      import TTSEngine
from src.template_manager import TemplateManager
from src.keyboard_window  import KeyboardWindow
from src.calibration_window import CalibrationWindow


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName('BlinkOS')
    app.setAttribute(Qt.AA_UseHighDpiPixmaps)

    demo_mode = '--demo' in sys.argv

    # ── Yapılandırma ──────────────────────────────────────────────────────────
    config    = Config.load()
    tts       = TTSEngine(config)
    templates = TemplateManager()

    # ── Kalibrasyon ───────────────────────────────────────────────────────────
    calibration = GazeCalibration()
    has_calib   = calibration.load(CALIBRATION_PATH)

    # ── Göz takipçisi ─────────────────────────────────────────────────────────
    eye_tracker = EyeTracker(config, calibration if has_calib else None)

    # ── Klavye Penceresi ──────────────────────────────────────────────────────
    keyboard = KeyboardWindow(config, tts, templates)

    def on_camera_error(msg: str) -> None:
        if not demo_mode:
            print(f"[Kamera Hatası] {msg}")
            # Mevcut metni göster, klavye çalışmaya devam eder (fare ile kullanım)

    eye_tracker.camera_error.connect(on_camera_error)
    eye_tracker.gaze_updated.connect(keyboard.update_gaze)

    # ── Akış: kalibrasyon gerekiyor mu? ───────────────────────────────────────
    def launch_keyboard() -> None:
        keyboard.showFullScreen()

    def start_calibration() -> None:
        calib_win = CalibrationWindow(config, eye_tracker)

        def on_calib_done(new_calib: GazeCalibration) -> None:
            new_calib.save(CALIBRATION_PATH)
            eye_tracker.calibration = new_calib
            launch_keyboard()

        calib_win.calibration_complete.connect(on_calib_done)
        calib_win.showFullScreen()

    if demo_mode:
        # Demo modunda kalibrasyon atlanır; klavye fare ile çalışır
        print("[BlinkOS] Demo modu – kamera devre dışı, fare ile kontrol edilebilir.")
        launch_keyboard()
    elif not has_calib:
        # İlk çalışma: kalibrasyon penceresi aç, sonra klavye
        eye_tracker.start()
        start_calibration()
    else:
        # Kalibrasyon mevcut; kalibrasyonu yükle ve klavyeyi aç
        eye_tracker.calibration = calibration
        eye_tracker.start()
        launch_keyboard()

    # ── F5 ile yeniden kalibrasyon isteği ─────────────────────────────────────
    def check_recalibrate() -> None:
        if getattr(keyboard, '_recalibrate_flag', False):
            keyboard._recalibrate_flag = False
            eye_tracker.stop()
            new_et = EyeTracker(config)
            new_et.camera_error.connect(on_camera_error)
            new_et.gaze_updated.connect(keyboard.update_gaze)
            calib_win = CalibrationWindow(config, new_et)

            def on_done(nc: GazeCalibration) -> None:
                nc.save(CALIBRATION_PATH)
                new_et.calibration = nc
                new_et.start()

            calib_win.calibration_complete.connect(on_done)
            calib_win.showFullScreen()
            new_et.start()

    from PyQt5.QtCore import QTimer
    recal_timer = QTimer()
    recal_timer.timeout.connect(check_recalibrate)
    recal_timer.start(500)

    code = app.exec_()
    eye_tracker.stop()
    config.save()
    sys.exit(code)


if __name__ == '__main__':
    main()
