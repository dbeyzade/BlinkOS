"""
BlinkOS – Konfigürasyon
"""
import json
import os
from dataclasses import dataclass, asdict

# ─── Veri dizini ──────────────────────────────────────────────────────────────
DATA_DIR          = os.path.join(os.path.dirname(__file__), '..', 'data')
CONFIG_PATH       = os.path.join(DATA_DIR, 'config.json')
CALIBRATION_PATH  = os.path.join(DATA_DIR, 'calibration.json')
TEMPLATES_PATH    = os.path.join(DATA_DIR, 'templates.json')


@dataclass
class Config:
    # Göz takibi
    camera_index:      int   = 0
    smoothing_alpha:   float = 0.25   # EMA katsayısı (düşük = daha yumuşak)
    dwell_time_ms:     int   = 1500   # Bekleme süresi (ms)

    # Ekran (başlangıçta varsayılan; pencere açılınca güncellenir)
    screen_width:      int   = 1920
    screen_height:     int   = 1080

    # TTS
    tts_backend:           str = 'pyttsx3'        # 'pyttsx3' veya 'elevenlabs'
    tts_volume_level:      str = 'normal'         # 'quiet' | 'normal' | 'loud'
    elevenlabs_api_key:    str = ''
    elevenlabs_voice_id:   str = 'ErXwobaYiN019PkySvjV'

    # UI
    theme: str = 'dark'   # Yansıtma için siyah arka plan

    # ── Yükle / Kaydet ────────────────────────────────────────────────────────
    def save(self) -> None:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(asdict(self), f, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls) -> 'Config':
        cfg = cls()
        try:
            if os.path.exists(CONFIG_PATH):
                with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for k, v in data.items():
                    if hasattr(cfg, k):
                        setattr(cfg, k, v)
        except Exception:
            pass
        return cfg
