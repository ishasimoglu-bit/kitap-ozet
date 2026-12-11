"""API'siz özetleme: kitabı en iyi temsil eden cümleleri seçer.

Yöntem: her cümle TF-IDF vektörüne çevrilir; kitabın (ve bulunduğu kısmın)
geneline en çok benzeyen cümleler, tekrara düşmeden seçilir.
"""

import math
import re
from collections import Counter

# (genel bakış cümlesi, kısım sayısı, kısım başına cümle)
UZUNLUKLAR = {"Kısa": (5, 0, 0), "Orta": (4, 5, 2), "Detaylı": (6, 10, 4)}

_ETKISIZ = set(
    """
    acaba ama ancak artık aslında bana bazı belki ben beni benim bile bir biraz biri
    birkaç böyle bunu bunun buna bunlar burada çok çünkü daha değil diye dedi gibi göre
    hem henüz her hiç için ile ise kadar kendi kez kim mı mi mu mü nasıl neden onu onun
    ona onlar orada oysa sadece sanki sen senin sonra şey şimdi şöyle şunu tüm var vardı
    veya yani yine yok zaten
    the and that was for with his her had not you but she they him have from were this
    what all are one would there been their said who when which them then could into
    out its about your just like will more some than other only very
    der die das und ist ich sie nicht mit ein eine den dem auf auch war aber als
    les des est que qui dans pas une pour sur mais avec elle nous vous
    los las por con una para pero como más sus
    """.split()
)

_CJK = "぀-ヿ㐀-䶿一-鿿"
_CJK_RE = re.compile(f"[{_CJK}]")
_KELIME = re.compile(rf"[{_CJK}]+|(?:(?![{_CJK}])[^\W\d_])+")
_BITIS = re.compile(r'[.!?…؟]+["”’»\')\]]*(?=\s)|[。！？]+["”’」』）]*')
_KISALTMALAR = {"dr", "prof", "doç", "mr", "mrs", "ms", "st", "vb", "vs", "örn", "bkz", "yy", "no", "sn", "av", "hz"}


def _paragraflar(metin):
    metin = metin.replace("\r\n", "\n").replace("­", "")
    metin = re.sub(r"(?<=[^\W\d_])-\n(?=[a-zçğıöşü])", "", metin)  # satır sonu tirelemesi
    sonuc, parca = [], []
    for satir in metin.split("\n"):
        satir = satir.strip()
        # Boş satır veya kısa bir satırdan (başlık) sonra büyük harf: yeni paragraf
        if parca and (not satir or (len(parca[-1]) < 40 and satir[:1].isupper())):
            sonuc.append(" ".join(parca))
            parca = []
        if satir:
            parca.append(satir)
    if parca:
        sonuc.append(" ".join(parca))
    return sonuc


def _kisaltma_mi(metin, nokta, son):
    if metin[son:son + 40].lstrip()[:1].islower():
        return True
    onceki = re.search(r"([^\W\d_]+)$", metin[max(0, nokta - 12):nokta])
    if not onceki:
        return False
    kelime = onceki.group(1)
    return (len(kelime) == 1 and kelime.isupper()) or kelime.lower() in _KISALTMALAR


def cumlelere_bol(metin):
    cumleler = []
    for paragraf in _paragraflar(metin):
        bas = 0
        for m in _BITIS.finditer(paragraf):
            if m.group()[0] == "." and _kisaltma_mi(paragraf, m.start(), m.end()):
                continue
            cumleler.append(paragraf[bas:m.end()].strip())
            bas = m.end()
        cumleler.append(paragraf[bas:].strip())
    return [c for c in cumleler if c]


def _kokler(cumle):
    """(kök, kelime) çiftleri. Türkçe ekler için kök = ilk 5 harf."""
    ciftler = []
    for k in _KELIME.findall(cumle.replace("İ", "i").lower()):
        if _CJK_RE.match(k):
            ciftler += [(k[i:i + 2], k[i:i + 2]) for i in range(len(k) - 1)]
        elif len(k) > 2 and k not in _ETKISIZ:
            ciftler.append((k[:5], k))
    return ciftler


def _uygun_mu(cumle):
    alt, ust = (12, 200) if _CJK_RE.search(cumle) else (40, 400)
    return alt <= len(cumle) <= ust


def _birim(vektor):
    boy = math.sqrt(sum(v * v for v in vektor.values())) or 1.0
    return {k: v / boy for k, v in vektor.items()}


def _merkez(indisler, vektorler):
    toplam = Counter()
    for i in indisler:
        toplam.update(vektorler[i])
    return _birim(toplam)


def _benzerlik(a, b):
    return sum(v * b.get(k, 0.0) for k, v in a.items())


def _sec(adaylar, puan, adet, secilen, kumeler):
    yeni = []
    for i in sorted(adaylar, key=lambda i: -puan[i]):
        if len(yeni) == adet:
            break
        tekrar = any(
            len(kumeler[i] & kumeler[j]) > 0.5 * len(kumeler[i] | kumeler[j])
            for j in secilen
        )
        if i not in secilen and not tekrar:
            yeni.append(i)
            secilen.add(i)
    return sorted(yeni)


def ozetle(metin, uzunluk):
    """{'genel': [...], 'kisimlar': [[...]], 'kavramlar': [...]} döndürür."""
    genel_adet, kisim_sayisi, kisim_adet = UZUNLUKLAR[uzunluk]
    cumleler = cumlelere_bol(metin)
    ciftler = [_kokler(c) for c in cumleler]
    n = len(cumleler)

    sayilar = [Counter(kok for kok, _ in c) for c in ciftler]
    df = Counter(kok for s in sayilar for kok in s)
    # Uzun metinde her yerde geçen kelimeler (bilinmeyen dillerin bağlaçları) elenir
    yaygin = {k for k, v in df.items() if n > 50 and v > 0.2 * n}
    vektorler = [
        _birim({
            k: (1 + math.log(v)) * math.log((n + 1) / (df[k] + 1))
            for k, v in s.items() if k not in yaygin
        })
        for s in sayilar
    ]
    kumeler = [set(v) for v in vektorler]

    adaylar = [i for i in range(n) if _uygun_mu(cumleler[i]) and len(kumeler[i]) >= 2]
    if len(adaylar) < 4:
        raise ValueError("Metin özetlemek için çok kısa. Daha uzun bir metin verin.")

    kitap_merkezi = _merkez(adaylar, vektorler)
    puan = {i: _benzerlik(vektorler[i], kitap_merkezi) for i in adaylar}
    for i in adaylar:
        if cumleler[i][0] in "\"“«—–-":  # tek bir diyalog satırı özet için zayıftır
            puan[i] *= 0.7

    if len(adaylar) < genel_adet + 2 * kisim_sayisi * kisim_adet:
        kisim_sayisi = 0  # kısa metin: yalnızca genel bakış
        genel_adet = min(genel_adet, max(3, len(adaylar) // 3))

    secilen = set()
    genel = _sec(adaylar, puan, genel_adet, secilen, kumeler)

    kisimlar = []
    for k in range(kisim_sayisi):
        dilim = adaylar[k * len(adaylar) // kisim_sayisi:(k + 1) * len(adaylar) // kisim_sayisi]
        merkez = _merkez(dilim, vektorler)
        yerel = {i: 0.4 * puan[i] + 0.6 * _benzerlik(vektorler[i], merkez) for i in dilim}
        indisler = _sec(dilim, yerel, kisim_adet, secilen, kumeler)
        kisimlar.append([cumleler[i] for i in indisler])

    return {
        "genel": [cumleler[i] for i in genel],
        "kisimlar": kisimlar,
        "kavramlar": _kavramlar(ciftler, df, yaygin, n),
    }


def _kavramlar(ciftler, df, yaygin, n, adet=10):
    toplam, bicimler = Counter(), {}
    for cumle in ciftler:
        for kok, kelime in cumle:
            if kok in yaygin or (len(kok) < 4 and not _CJK_RE.match(kok)):
                continue
            toplam[kok] += 1
            bicimler.setdefault(kok, Counter())[kelime] += 1
    sirali = sorted(toplam, key=lambda k: -toplam[k] * math.log((n + 1) / (df[k] + 1)))
    # En sık görülen biçim; eşitlikte en kısa olan (ek almamış hali)
    return [
        min(bicimler[k].items(), key=lambda x: (-x[1], len(x[0])))[0]
        for k in sirali[:adet] if toplam[k] > 1
    ]
