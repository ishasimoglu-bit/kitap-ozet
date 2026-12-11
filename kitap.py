"""PDF, EPUB, DOCX ve TXT kitap dosyalarından metin çıkarma."""

import io
import posixpath
import re
import warnings
import zipfile
from collections import Counter
from urllib.parse import unquote
from xml.etree import ElementTree

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from docx import Document
from docx.table import Table
from pypdf import PdfReader

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

MAX_KARAKTER = 3_000_000
MAX_EPUB_METIN_BAYT = 30 * 1024 * 1024


class OkumaHatasi(Exception):
    """Kullanıcıya olduğu gibi gösterilecek okuma hatası."""


def dosyadan_metin(ad: str, veri: bytes) -> str:
    """Yüklenen PDF, EPUB, DOCX veya TXT dosyasının metnini döndürür."""
    okuyucular = {"pdf": _pdf, "epub": _epub, "docx": _docx, "txt": _txt}
    uzanti = ad.rsplit(".", 1)[-1].lower()
    if uzanti not in okuyucular:
        raise OkumaHatasi("Desteklenen dosya türleri: PDF, EPUB, DOCX, TXT.")

    try:
        metin = okuyucular[uzanti](veri).strip()
    except OkumaHatasi:
        raise
    except Exception as hata:
        raise OkumaHatasi("Dosya okunamadı. Bozuk veya şifreli (DRM korumalı) olabilir.") from hata

    if not metin:
        raise OkumaHatasi("Dosyada okunabilir metin bulunamadı.")
    return metin


def _txt(veri: bytes) -> str:
    if veri.startswith((b"\xff\xfe", b"\xfe\xff")):
        return veri.decode("utf-16")
    try:
        return veri.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Windows'ta Türkçe kaydedilmiş eski dosyalar
        return veri.decode("cp1254", errors="replace")


def _pdf(veri: bytes) -> str:
    okuyucu = PdfReader(io.BytesIO(veri))
    if okuyucu.is_encrypted and not okuyucu.decrypt(""):
        raise OkumaHatasi("Bu PDF şifreli. Şifresiz bir kopya yükleyin.")

    sayfalar = _ust_alt_bilgiyi_at([sayfa.extract_text() or "" for sayfa in okuyucu.pages])
    metin = "\n".join(sayfalar)
    if len(sayfalar) > 5 and len(metin.strip()) < 50 * len(sayfalar):
        raise OkumaHatasi(
            "Bu PDF taranmış sayfalardan (resimden) oluşuyor gibi görünüyor; "
            "metni okunamıyor."
        )
    return metin


def _ust_alt_bilgiyi_at(sayfalar):
    """Her sayfada tekrar eden üst/alt bilgi ve sayfa numaralarını çıkarır."""
    if len(sayfalar) <= 5:
        return sayfalar
    satirli = [s.strip().split("\n") for s in sayfalar]

    def sade(satir):
        return re.sub(r"\d+", "", satir).strip().lower()

    sayim = Counter()
    for satirlar in satirli:
        sayim.update({sade(satirlar[0]), sade(satirlar[-1])})
    esik = max(3, len(satirli) // 3)
    for satirlar in satirli:
        if satirlar and sayim[sade(satirlar[-1])] >= esik:
            satirlar.pop()
        if satirlar and sayim[sade(satirlar[0])] >= esik:
            satirlar.pop(0)
    return ["\n".join(satirlar) for satirlar in satirli]


def _docx(veri: bytes) -> str:
    satirlar = []
    for oge in Document(io.BytesIO(veri)).iter_inner_content():
        if isinstance(oge, Table):
            satirlar.extend(" | ".join(h.text for h in satir.cells) for satir in oge.rows)
        else:
            satirlar.append(oge.text)
    return "\n".join(satirlar)


def _epub(veri: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(veri)) as arsiv:
        kap = ElementTree.fromstring(arsiv.read("META-INF/container.xml"))
        opf_yolu = kap.find(".//{*}rootfile").attrib["full-path"]
        opf = ElementTree.fromstring(arsiv.read(opf_yolu))
        kok = posixpath.dirname(opf_yolu)
        ogeler = {
            o.attrib["id"]: o.attrib["href"]
            for o in opf.findall(".//{*}manifest/{*}item")
        }

        bolumler, toplam = [], 0
        # "spine" bölümlerin okuma sırasını verir
        for sira in opf.findall(".//{*}spine/{*}itemref"):
            adres = ogeler.get(sira.attrib.get("idref"))
            if not adres:
                continue
            yol = posixpath.normpath(posixpath.join(kok, unquote(adres.split("#")[0])))
            toplam += arsiv.getinfo(yol).file_size
            if toplam > MAX_EPUB_METIN_BAYT:
                raise OkumaHatasi("EPUB dosyasının metni çok büyük.")

            sayfa = BeautifulSoup(arsiv.read(yol), "html.parser")
            govde = sayfa.body or sayfa
            for etiket in govde(["script", "style"]):
                etiket.decompose()
            for etiket in govde(["p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6"]):
                etiket.insert_after("\n")
            bolumler.append(govde.get_text().strip())

    return "\n\n".join(b for b in bolumler if b)
