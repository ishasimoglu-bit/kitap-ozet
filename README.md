# 📚 Kitap Özeti

PDF, EPUB, DOCX, TXT veya yapıştırılan metinden özet çıkaran Streamlit uygulaması.
**Ücretsizdir, API anahtarı gerektirmez.**

## Yayınlama (terminal gerekmez)

1. <https://share.streamlit.io> adresine GitHub hesabınızla girin.
2. Depo özel (private) olduğu için Streamlit özel depolara erişim isterse onay verin.
3. **Create app** deyin; bu depoyu, `main` dalını ve `app.py` dosyasını seçin.
4. **Deploy** düğmesine basın. Girilecek gizli anahtar yoktur.

## Nasıl çalışır?

- **Dosya / metin:** Özet yapay zekâ tarafından yeniden yazılmaz; kitabı en iyi temsil eden
  cümleler seçilir ve kitabın akışına göre dizilir.
- **Kitap adı:** İlgili Vikipedi maddesinin girişini ve konu bölümünü getirir.
- **Çeviri:** Google Çeviri'nin ücretsiz web hizmeti kullanılır. Resmi bir API olmadığı için
  zaman zaman yanıt vermeyebilir; o durumda özet özgün dilinde gösterilir.

## Sınırlar

- Taranmış (resimden oluşan) PDF'ler ve DRM korumalı e-kitaplar okunamaz.
- Çok uzun metinlerin yalnızca ilk 3.000.000 karakteri özetlenir.
