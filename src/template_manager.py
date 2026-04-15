"""
BlinkOS – Şablon Yöneticisi
Hazır cümlelerin kaydedilmesi, yüklenmesi ve silinmesi.
"""
import json
import os
from typing import Dict, List

from .config import TEMPLATES_PATH, DATA_DIR

DEFAULT_TEMPLATES: List[Dict] = [
    {"id": "evet",      "name": "Evet",        "text": "Evet"},
    {"id": "hayir",     "name": "Hayır",       "text": "Hayır"},
    {"id": "tesekkur",  "name": "Teşekkürler", "text": "Teşekkür ederim"},
    {"id": "yardim",    "name": "Yardım!",     "text": "Lütfen bana yardım edin"},
    {"id": "su",        "name": "Su",          "text": "Su içmek istiyorum"},
    {"id": "yemek",     "name": "Yemek",       "text": "Acıktım, yemek yemek istiyorum"},
    {"id": "tuvalet",   "name": "Tuvalet",     "text": "Tuvalete gitmem gerekiyor"},
    {"id": "aci",       "name": "Acı var",     "text": "Acı çekiyorum, lütfen doktoru arayın"},
    {"id": "merhaba",   "name": "Merhaba",     "text": "Merhaba, nasılsınız?"},
    {"id": "iyiyim",    "name": "İyiyim",      "text": "İyiyim, teşekkür ederim"},
    {"id": "yorgun",    "name": "Yorgunum",    "text": "Çok yorgunum, dinlenmem gerekiyor"},
    {"id": "seviyorum", "name": "Seviyorum",   "text": "Seni çok seviyorum"},
    {"id": "soguk",     "name": "Soğudum",     "text": "Soğudum, bir battaniye alabilir misiniz?"},
    {"id": "sicak",     "name": "Sıcak",       "text": "Çok sıcak, pencereyi açabilir misiniz?"},
    {"id": "iyi_gun",   "name": "İyi günler",  "text": "İyi günler"},
]


class TemplateManager:
    def __init__(self) -> None:
        self.templates: List[Dict] = []
        self._load()

    # ── CRUD ──────────────────────────────────────────────────────────────────
    def get_all(self) -> List[Dict]:
        return list(self.templates)

    def add(self, name: str, text: str) -> Dict:
        uid = f"user_{len(self.templates)}_{name[:10].lower().replace(' ', '_')}"
        tmpl = {"id": uid, "name": name.strip(), "text": text.strip()}
        self.templates.append(tmpl)
        self._save()
        return tmpl

    def delete(self, template_id: str) -> bool:
        before = len(self.templates)
        self.templates = [t for t in self.templates if t['id'] != template_id]
        if len(self.templates) < before:
            self._save()
            return True
        return False

    # ── Disk ──────────────────────────────────────────────────────────────────
    def _load(self) -> None:
        try:
            if os.path.exists(TEMPLATES_PATH):
                with open(TEMPLATES_PATH, 'r', encoding='utf-8') as f:
                    self.templates = json.load(f)
                return
        except Exception:
            pass
        self.templates = list(DEFAULT_TEMPLATES)
        self._save()

    def _save(self) -> None:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(TEMPLATES_PATH, 'w', encoding='utf-8') as f:
            json.dump(self.templates, f, indent=2, ensure_ascii=False)
