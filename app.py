"""Kitap Özeti: ücretsiz ve API anahtarsız Streamlit uygulaması."""

import re
from urllib.parse import quote

import streamlit as st

import internet
import kitap
import ozet

st.set_page_config(page_title="Kitap Özeti", page_icon="📚")


def duz_yazi(metin):
    """Kitaptan gelen metindeki işaretler biçimlendirme sayılmasın."""
    return re.sub(r"([\\`*_\[\]<>#$|~])", r"\\\1", metin)


def cevirmeyi_dene(satirlar, hedef, kaynak="auto"):
    """Çeviri başarısız olursa özgün metni döndürür."""
    if hedef is None or hedef == kaynak:
        return satirlar, True
    try:
        return internet.cevir(satirlar, hedef, kaynak), True
    except Exception:
        return satirlar, False


def kitap_ozeti(metin, uzunluk, hedef):
    """Özeti (ekran metni, indirilecek metin, çeviri oldu mu) olarak hazırlar."""
    o = ozet.ozetle(metin, uzunluk)

    # Hepsini tek listede çevir, sonra aynı sırayla geri dağıt
    gruplar = [o["genel"], *o["kisimlar"]]
    cumleler = [c for grup in gruplar for c in grup]
    if o["kavramlar"]:
        cumleler.append(", ".join(o["kavramlar"]))
    cevrilen, tamam = cevirmeyi_dene(cumleler, hedef)
    basliklar, _ = cevirmeyi_dene(
        ["Genel bakış", "Kitabın akışı", "Kısım", "Anahtar kavramlar"],
        hedef if tamam else None,
        "tr",
    )
    genel_b, akis_b, kisim_b, kavram_b = basliklar

    sira = iter(cevrilen)
    gruplar = [[next(sira) for _ in grup] for grup in gruplar]

    ekran = [f"## {genel_b}", duz_yazi(" ".join(gruplar[0]))]
    indir = [genel_b.upper(), " ".join(gruplar[0])]
    if o["kisimlar"]:
        ekran.append(f"## {akis_b}")
        indir.append(akis_b.upper())
        for no, grup in enumerate(gruplar[1:], 1):
            ekran.append(f"### {kisim_b} {no}")
            ekran.append("\n".join(f"- {duz_yazi(c)}" for c in grup))
            indir.append(f"{kisim_b} {no}\n" + "\n".join(f"- {c}" for c in grup))
    if o["kavramlar"]:
        kavramlar = next(sira)
        ekran += [f"## {kavram_b}", duz_yazi(kavramlar)]
        indir += [kavram_b.upper(), kavramlar]

    return "\n\n".join(ekran), "\n\n".join(indir), tamam


def goster(ekran, indir, cevrildi):
    if not cevrildi:
        st.warning("Çeviri servisine ulaşılamadı; özet özgün dilinde gösteriliyor.")
    st.markdown(ekran)
    st.download_button(
        "Özeti indir",
        data=indir.encode("utf-8-sig"),
        file_name="kitap-ozeti.txt",
        mime="text/plain",
        on_click="ignore",
    )


@st.cache_data(show_spinner=False, ttl=3600)
def viki_maddesi(baslik, viki_dili):
    return internet.viki_oku(baslik, viki_dili)


@st.cache_data(show_spinner=False, ttl=3600)
def viki_cevirisi(satirlar, hedef):
    return internet.cevir(satirlar, hedef)


st.title("📚 Kitap Özeti")

with st.sidebar:
    st.header("Ayarlar")
    dil = st.selectbox("Özet dili", list(internet.DILLER))
    uzunluk = st.radio("Özet uzunluğu", list(ozet.UZUNLUKLAR), index=1)
    st.caption(
        "Ücretsiz sürüm: özet, kitaptaki en önemli cümleler seçilerek oluşturulur. "
        "Çeviri için seçilen cümleler Google Çeviri'ye gönderilir."
    )
hedef, viki_dili = internet.DILLER[dil]

kaynak = st.radio("Kaynak", ["Dosya yükle", "Metin yapıştır", "Kitap adı yaz"], horizontal=True)

if kaynak == "Kitap adı yaz":
    ad = st.text_input("Kitap adı")
    yazar = st.text_input("Yazar (isteğe bağlı)")
    st.caption("Bu seçenek kitabın Vikipedi maddesini bulur. Uzunluk ayarı burada geçerli değildir.")

    if st.button("Ara", type="primary"):
        st.session_state.pop("viki", None)
        if not ad.strip():
            st.warning("Önce kitabın adını yazın.")
            st.stop()
        sorgu = f"{ad} {yazar}".strip()
        try:
            wd, basliklar = viki_dili, internet.viki_ara(sorgu, viki_dili)
            if not basliklar and viki_dili != "en":
                wd, basliklar = "en", internet.viki_ara(sorgu, "en")
        except Exception:
            st.error("Vikipedi'ye ulaşılamadı. Lütfen tekrar deneyin.")
            st.stop()
        if not basliklar:
            st.warning("Vikipedi'de bulunamadı. Adı farklı yazın veya kitabın dosyasını yükleyin.")
            st.stop()
        st.session_state.viki = (wd, basliklar)

    if "viki" in st.session_state:
        wd, basliklar = st.session_state.viki
        baslik = st.selectbox("Doğru madde hangisi?", basliklar)
        try:
            satirlar = viki_maddesi(baslik, wd)
        except Exception:
            st.error("Madde okunamadı. Lütfen tekrar deneyin.")
            st.stop()
        if not satirlar:
            st.warning("Bu maddede metin yok; listeden başka birini seçin.")
            st.stop()

        cevrildi = True
        if hedef and not (hedef.startswith(wd)):
            try:
                satirlar = viki_cevirisi(satirlar, hedef)
            except Exception:
                cevrildi = False
        adres = f"https://{wd}.wikipedia.org/wiki/{quote(baslik.replace(' ', '_'))}"
        goster(
            "\n\n".join(duz_yazi(s) for s in satirlar) + f"\n\nKaynak: [Vikipedi]({adres}) (CC BY-SA)",
            "\n\n".join(satirlar) + f"\n\nKaynak: {adres} (CC BY-SA)",
            cevrildi,
        )

else:
    if kaynak == "Dosya yükle":
        dosya = st.file_uploader("Kitap dosyası", type=["pdf", "epub", "docx", "txt"])
    else:
        yapistirilan = st.text_area("Kitap metni veya bölüm", height=250)

    if st.button("Özetle", type="primary"):
        st.session_state.pop("sonuc", None)
        try:
            with st.spinner("Okunuyor ve özetleniyor…"):
                if kaynak == "Metin yapıştır":
                    metin = yapistirilan.strip()
                    if not metin:
                        raise ValueError("Önce metni yapıştırın.")
                else:
                    if dosya is None:
                        raise ValueError("Önce bir dosya yükleyin.")
                    metin = kitap.dosyadan_metin(dosya.name, dosya.getvalue())
                if len(metin) > kitap.MAX_KARAKTER:
                    st.warning("Metin çok uzun; yalnızca ilk bölümü özetlenecek.")
                    metin = metin[: kitap.MAX_KARAKTER]
                st.session_state.sonuc = (kaynak, kitap_ozeti(metin, uzunluk, hedef))
        except (ValueError, kitap.OkumaHatasi) as hata:
            st.warning(str(hata))

    # Sayfa yenilense de özet ekranda kalsın
    if st.session_state.get("sonuc", (None,))[0] == kaynak:
        goster(*st.session_state.sonuc[1])
