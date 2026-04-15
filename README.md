<p align="center">
  <img src="assets/logo.jpg" alt="BlinkOS Logo" width="320"/>
</p>

<h1 align="center">BlinkOS</h1>
<p align="center">
  <b>Göz bakışıyla iletişim — Doğuştan konuşamayan bireyler için açık iletişim sistemi</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/license-CC%20BY--NC--ND%204.0-red?style=flat-square"/>
  <img src="https://img.shields.io/badge/python-3.9%2B-blue?style=flat-square"/>
  <img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-lightgrey?style=flat-square"/>
  <img src="https://img.shields.io/badge/status-aktif%20geliştirme-brightgreen?style=flat-square"/>
</p>

---

## Nedir?

BlinkOS, doğuştan konuşamayan veya fiziksel engeli nedeniyle konuşamayan bireylerin **yalnızca gözleriyle** metin oluşturmasını ve sesli olarak ifade etmesini sağlayan bir iletişim sistemidir.

Küçük bir projektörle klavye herhangi bir yüzeye (duvar, masa, koltuk kolu) yansıtılır. Kullanıcı bir harfin üzerinde **1.5 saniye** gözünü tuttuğunda o harf seçilir, kelimeler ve cümleler oluşturulur, ardından yüksek kaliteli ses motoru bu cümleyi seslendirir.

> **IR Projeksiyon desteği:** Kızılötesi projektör + IR kamera ile klavye yalnızca kullanıcı tarafından görülebilir. Çevre bireyleri klavyeyi göremez.

---

## Özellikler

- 👁 **Göz takibi** — MediaPipe iris tespiti, normal USB webcam ile çalışır
- ⏱ **Dwell seçimi** — 1.5 sn göz teması → harf seçilir (ayarlanabilir)
- 🎙 **Yüksek kaliteli TTS** — macOS Yelda sesi, Windows SAPI5, isteğe bağlı ElevenLabs
- 📋 **Hazır şablonlar** — 15 varsayılan Türkçe cümle + kullanıcı kendi oluşturabilir
- 😄 **Duygu sesleri** — Kız gülüşü, erkek gülüşü ve diğer ifadeler
- 🔊 **Ses seviyesi kontrolü** — Alçak / Normal / Yüksek göz hareketiyle değiştirilebilir
- 🌡 **IR projeksiyon uyumlu** — Görünür ışık veya kızılötesi projektörle çalışır
- 🎛 **9 noktalı kalibrasyon** — RBF interpolasyonu ile hassas göz kalibrasyonu
- 💾 **Şablon kaydetme & silme** — Kişiselleştirilmiş iletişim sözlüğü

---

## Kurulum

```bash
# Depoyu klonla
git clone https://github.com/KULLANICI_ADI/BlinkOS.git
cd BlinkOS

# Bağımlılıkları yükle
pip install -r requirements.txt

# Demo modunda başlat (kamera olmadan, fare ile test)
python main.py --demo

# Gerçek göz takibi ile başlat
python main.py
```

**Gereksinimler:**
- Python 3.9+
- Webcam (herhangi bir USB kamera)
- macOS / Windows / Linux

---

## Kullanım

| Eylem | Nasıl |
|---|---|
| Harf seç | O harfin üzerinde 1.5 sn gözünü tut |
| Sil | ⌫ tuşuna bak |
| Seslendir | SESLENDİR butonuna bak |
| Hazır cümle | ŞABLONLAR → istediğin cümleye bak |
| Yeni şablon ekle | ŞABLON EKLE → yaz → KAYDET |
| Gülüş | 😄 GÜL → Kız / Erkek seç |
| Ses seviyesi | SES ↑/↓ butonuna bak |
| Kalibrasyon yenile | F5 |
| Kapat | ESC |

---

## Donanım Senaryoları

```
[Masaüstü Kullanım]
Dizüstü/PC  +  Harici projektör  +  USB webcam
     ↓               ↓                  ↓
  BlinkOS        Yüzeye yansır      Göz takibi

[Giyilebilir / Mobil]
Raspberry Pi 4  +  Mini IR projektör (gözlüğe monte)  +  IR kamera
      ↓                       ↓                              ↓
   BlinkOS              Sadece kullanıcı görür           Göz takibi
```

---

## Proje Yapısı

```
BlinkOS/
├── main.py                    # Giriş noktası
├── requirements.txt
├── assets/
│   ├── logo.jpg               # Proje logosu
│   └── icon.png               # Uygulama ikonu
├── src/
│   ├── config.py              # Kullanıcı ayarları
│   ├── gaze_calibration.py    # RBF kalibrasyon motoru
│   ├── eye_tracker.py         # MediaPipe iris takibi
│   ├── calibration_window.py  # 9 noktalı kalibrasyon UI
│   ├── keyboard_window.py     # Ana klavye arayüzü
│   ├── tts_engine.py          # Ses motoru
│   └── template_manager.py   # Şablon CRUD
└── data/
    ├── templates.json         # Hazır Türkçe cümleler
    ├── config.json            # Kaydedilen ayarlar
    └── calibration.json       # Göz kalibrasyonu
```

---

## ElevenLabs (Gelişmiş TTS)

Daha gerçekçi bir ses için ElevenLabs API kullanabilirsiniz:

`data/config.json` dosyasına ekleyin:
```json
{
  "tts_backend": "elevenlabs",
  "elevenlabs_api_key": "sk-...",
  "elevenlabs_voice_id": "..."
}
```

---

## Lisans

**© 2026 Dogukan Beyzade — Tüm hakları saklıdır.**

Bu proje [CC BY-NC-ND 4.0](LICENSE) lisansı altında yayınlanmaktadır.

- ✅ Kişisel ve eğitim amaçlı kullanım serbesttir
- ❌ Ticari kullanım **yasaktır**
- ❌ Değiştirilerek dağıtım **yasaktır**
- ❌ Yeniden markalaştırma **yasaktır**
- ⚠️ Her kullanımda kaynak gösterimi zorunludur: *"BlinkOS — Dogukan Beyzade (2026)"*

Ticari lisans için iletişime geçin.

---

<p align="center">
  <i>Sesi olmayanların sesi olmak için geliştirildi.</i>
</p>
