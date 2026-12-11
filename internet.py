"""Anahtar ve ücret gerektirmeyen internet hizmetleri: Google Çeviri ve Vikipedi."""

import re

import requests
from deep_translator import GoogleTranslator

# Ekranda görünen ad -> (Google dil kodu, Vikipedi dil kodu)
DILLER = {
    "Türkçe": ("tr", "tr"),
    "Kitabın kendi dili (çevirme)": (None, "en"),
    "English": ("en", "en"),
    "Deutsch": ("de", "de"),
    "Français": ("fr", "fr"),
    "Español": ("es", "es"),
    "Italiano": ("it", "it"),
    "Português": ("pt", "pt"),
    "Русский": ("ru", "ru"),
    "العربية": ("ar", "ar"),
    "فارسی": ("fa", "fa"),
    "中文": ("zh-CN", "zh"),
    "日本語": ("ja", "ja"),
    "한국어": ("ko", "ko"),
}

_SINIR = 4500  # Google Çeviri tek istekte en çok 5000 karakter alır
_BASLIK = {"User-Agent": "KitapOzeti/1.0 (https://github.com/ishasimoglu-bit/kitap-ozet)"}
_KONU_BASLIKLARI = (
    "konu", "olay örgüsü", "özet", "plot", "synopsis", "summary", "handlung", "inhalt",
    "résumé", "intrigue", "argumento", "trama", "enredo", "сюжет", "الحبكة", "قصة",
    "خلاصه", "داستان", "剧情", "情节", "あらすじ", "줄거리",
)


def cevir(satirlar, hedef, kaynak="auto"):
    """Satır listesini hedef dile çevirir; sıra ve sayı korunur."""
    cevirmen = GoogleTranslator(source=kaynak, target=hedef)
    gruplar, grup, boy = [], [], 0
    for satir in satirlar:
        satir = " ".join(satir.split())[:_SINIR]
        if grup and boy + len(satir) + 1 > _SINIR:
            gruplar.append(grup)
            grup, boy = [], 0
        grup.append(satir)
        boy += len(satir) + 1
    if grup:
        gruplar.append(grup)

    sonuc = []
    for grup in gruplar:
        parcalar = (cevirmen.translate("\n".join(grup)) or "").split("\n")
        parcalar = [p.strip() for p in parcalar if p.strip()]
        if len(parcalar) != len(grup):  # satırlar birleştiyse tek tek çevir
            parcalar = [cevirmen.translate(s) or s for s in grup]
        sonuc.extend(parcalar)
    return sonuc


def _viki(dil, **parametreler):
    cevap = requests.get(
        f"https://{dil}.wikipedia.org/w/api.php",
        params={"action": "query", "format": "json", **parametreler},
        headers=_BASLIK,
        timeout=15,
    )
    cevap.raise_for_status()
    return cevap.json()["query"]


def viki_ara(sorgu, dil):
    """Sorguya uyan en çok 5 madde adı."""
    return [s["title"] for s in _viki(dil, list="search", srsearch=sorgu, srlimit=5)["search"]]


def viki_oku(baslik, dil):
    """Maddenin giriş paragrafları ve (varsa) konu bölümü."""
    sayfalar = _viki(dil, prop="extracts", explaintext=1, redirects=1, titles=baslik)["pages"]
    return konu_ayikla(next(iter(sayfalar.values())).get("extract", ""))


def konu_ayikla(metin):
    # Yalnızca "== Başlık ==" düzeyinden böl; alt başlıklar bölümün içinde kalır
    parcalar = re.split(r"(?m)^==(?!=)\s*(.+?)\s*==\s*$", metin)
    secilen = [parcalar[0]]
    for ad, govde in zip(parcalar[1::2], parcalar[2::2]):
        if any(ad.lower().startswith(k) for k in _KONU_BASLIKLARI):
            secilen.append(govde)
    tam = re.sub(r"(?m)^=+.*=+\s*$", "", "\n".join(secilen))
    satirlar = [s.strip() for s in tam.split("\n") if s.strip()]

    sonuc, boy = [], 0
    for satir in satirlar:
        if sonuc and boy + len(satir) > 8000:
            break
        sonuc.append(satir)
        boy += len(satir)
    return sonuc
