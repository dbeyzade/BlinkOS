"""
BlinkOS – Ses Motoru
macOS → sistem `say` komutu (Yelda / varsayılan yüksek kaliteli ses).
Diğer platformlar → pyttsx3.
İsteğe bağlı ElevenLabs desteği.
"""
import subprocess
import sys
import threading
from typing import Optional

from .config import Config


class TTSEngine:
    VOLUME_SETTINGS = {
        'quiet':  {'rate': 130, 'vol': 0.4},
        'normal': {'rate': 200, 'vol': 1.0},
        'loud':   {'rate': 230, 'vol': 1.0},
    }

    # Duygu ifadeleri — laugh ayrı işlenir (Jester)
    EMOTIONS = {
        'giggle':  'Hı hı hı hı hı!',
        'wow':     'Vay be!',
        'hmm':     'Hmm...',
        'bravo':   'Yaşasın! Bravo!',
        'sad':     'Hüh...',
    }

    # Kahkaha metinleri
    LAUGH_MALE_TEXTS   = ['Ha ha ha ha ha!', 'Ho ho ho ho ho!', 'Ah ha ha ha ha!']
    LAUGH_FEMALE_TEXTS = ['Hee hee hee hee!', 'Hi hi hi hi hi!', 'Kıkıkıkı kıkık!']

    def __init__(self, config: Config) -> None:
        self.config = config
        self._lock  = threading.Lock()
        self._voice: Optional[str] = self._best_voice()

    def _best_voice(self) -> Optional[str]:
        """Sırayla dene: Yelda (TR) → Siri-kaliteli Türkçe → None (sistem varsayılanı)."""
        if sys.platform != 'darwin':
            return None
        try:
            out = subprocess.run(['say', '-v', '?'],
                                 capture_output=True, text=True, timeout=5).stdout
            # Önce Türkçe sesler
            for line in out.splitlines():
                low = line.lower()
                if 'tr_' in low or 'yelda' in low or 'turkish' in low:
                    return line.split()[0]
            # Türkçe yoksa sistem varsayılanı (None → -v belirtme)
        except Exception:
            pass
        return None

    # ── Dış arayüz ────────────────────────────────────────────────────────────
    def speak(self, text: str, volume_override: Optional[str] = None) -> None:
        """Metni asenkron olarak seslendir."""
        if not text.strip():
            return
        vol = volume_override or self.config.tts_volume_level
        t = threading.Thread(target=self._run, args=(text, vol), daemon=True)
        t.start()

    def speak_laugh(self) -> None:
        """Erkek kahkahası — macOS Jester voice."""
        import random
        text = random.choice(self.LAUGH_MALE_TEXTS)
        t = threading.Thread(target=self._run_laugh,
                             args=(text, 'Jester', 220), daemon=True)
        t.start()

    def speak_laugh_female(self) -> None:
        """Kadın kahkahası — macOS Samantha voice."""
        import random
        text = random.choice(self.LAUGH_FEMALE_TEXTS)
        t = threading.Thread(target=self._run_laugh,
                             args=(text, 'Samantha', 230), daemon=True)
        t.start()

    def _run_laugh(self, text: str, voice: str = 'Jester', rate: int = 220) -> None:
        if sys.platform == 'darwin':
            try:
                subprocess.run(
                    ['say', '-v', voice, '-r', str(rate), text],
                    timeout=10,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except Exception:
                pass
        # voice yoksa normal TTS
        self._speak_native(text, 'loud')

    def speak_emotion(self, key: str) -> None:
        """Önceden tanımlı bir duyguyu seslendir."""
        if key == 'laugh_male':
            self.speak_laugh()
            return
        if key == 'laugh_female':
            self.speak_laugh_female()
            return
        text = self.EMOTIONS.get(key)
        if text:
            self.speak(text)

    def set_volume_level(self, level: str) -> None:
        if level in self.VOLUME_SETTINGS:
            self.config.tts_volume_level = level

    # ── İç uygulama ───────────────────────────────────────────────────────────
    def _run(self, text: str, vol: str) -> None:
        with self._lock:
            if self.config.tts_backend == 'elevenlabs' and self.config.elevenlabs_api_key:
                if not self._speak_elevenlabs(text):
                    self._speak_native(text, vol)
            else:
                self._speak_native(text, vol)

    def _speak_native(self, text: str, vol: str) -> bool:
        """macOS: say komutu (yüksek kalite). Diğer: pyttsx3."""
        if sys.platform == 'darwin':
            return self._speak_say(text, vol)
        return self._speak_pyttsx3(text, vol)

    # ── macOS say ─────────────────────────────────────────────────────────────
    def _speak_say(self, text: str, vol: str) -> bool:
        s   = self.VOLUME_SETTINGS.get(vol, self.VOLUME_SETTINGS['normal'])
        cmd = ['say', '-r', str(s['rate'])]
        if self._voice:
            cmd += ['-v', self._voice]
        # Ses seviyesini SSML ile ayarla
        cmd.append(f"[[volm {s['vol']}]]{text}")
        try:
            subprocess.run(cmd, timeout=30,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception as exc:
            print(f"[TTS-say] {exc}")
            return False

    # ── pyttsx3 (Windows / Linux) ─────────────────────────────────────────────
    def _speak_pyttsx3(self, text: str, vol: str) -> bool:
        import json
        s = self.VOLUME_SETTINGS.get(vol, self.VOLUME_SETTINGS['normal'])
        script = (
            "import pyttsx3\n"
            "engine = pyttsx3.init()\n"
            f"engine.setProperty('rate', {s['rate']})\n"
            f"engine.setProperty('volume', {s['vol']})\n"
            "voices = engine.getProperty('voices')\n"
            "for v in voices:\n"
            "    if 'tr' in v.id.lower() or 'turkish' in v.name.lower():\n"
            "        engine.setProperty('voice', v.id); break\n"
            f"engine.say({json.dumps(text)})\n"
            "engine.runAndWait()\n"
        )
        try:
            subprocess.run([sys.executable, '-c', script], timeout=30,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception as exc:
            print(f"[TTS-pyttsx3] {exc}")
            return False

    # ── ElevenLabs ────────────────────────────────────────────────────────────
    def _speak_elevenlabs(self, text: str) -> bool:
        try:
            from elevenlabs.client import ElevenLabs
            import io
            import pygame

            client = ElevenLabs(api_key=self.config.elevenlabs_api_key)
            audio_gen = client.text_to_speech.convert(
                voice_id=self.config.elevenlabs_voice_id,
                text=text,
                model_id='eleven_multilingual_v2',
                output_format='mp3_44100_128',
            )
            audio_bytes = b''.join(audio_gen)

            pygame.mixer.init()
            sound = pygame.mixer.Sound(io.BytesIO(audio_bytes))
            channel = sound.play()
            while channel.get_busy():
                pygame.time.wait(50)
            return True
        except Exception as exc:
            print(f"[TTS-ElevenLabs] {exc}")
            return False
