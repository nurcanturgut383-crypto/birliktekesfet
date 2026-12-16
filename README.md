# Birlikte Keşfet

Yerel insanlarla yeni şehirleri birlikte keşfetme platformu (web sitesi).
Programlama Dilleri dersi dönem projesi, Sivas Cumhuriyet Üniversitesi.

Teknolojiler: **Python (Flask) + SQLite + HTML/CSS/JavaScript**

---

## 1) Kurulum ve çalıştırma

Bilgisayarında Python 3.10 veya üstü kurulu olmalı.

```bash
# proje klasöründe:
python -m venv venv

# Windows:
venv\Scripts\activate
# Mac / Linux:
source venv/bin/activate

pip install -r requirements.txt
python app.py
```

Tarayıcıda şu adresi aç: **http://127.0.0.1:5000**

İlk çalıştırmada `.env` dosyası ve veritabanı (`instance/birlikte_kesfet.db`) kendiliğinden oluşur.

### Sunum için örnek (kurgusal) veri

```bash
python ornek_veri.py
```

Dört kurgusal kullanıcı, ilanlar, kabul edilmiş bir başvuru (sohbetli), bekleyen bir başvuru ve puanlanmış geçmiş bir gezi oluşturur.
Giriş: `ayse@demo.com`, `mehmet@demo.com`, `zeynep@demo.com`, `can@demo.com` — şifre hepsi için `Demo1234`.

Sıfırdan başlamak istersen `instance/birlikte_kesfet.db` dosyasını ve `static/uploads/profil/` içindekileri sil.

---

## 2) Neler var?

| İstek | Nerede |
|---|---|
| Kayıt / giriş, profil, ilgi alanları, diller | `/register`, `/login`, `/profile`, `/profile/edit` |
| Zorunlu profil fotoğrafı + otomatik yüz kontrolü | `guvenlik/foto.py` |
| E-posta, telefon, T.C. kimlik doğrulama + "Doğrulanmış hesap" rozeti | `/verify` |
| Seyahat isteği (81 il listesinden), başvuru, kabul/red | `/trips`, `/applications`, `/my-applications` |
| Kabul/red olunca başvurana bildirim | `/notifications` (menüde 🔔) |
| Mesajlaşma: küfür / IBAN / kart / T.C. engeli | `guvenlik/icerik_denetimi.py`, `/messages/<id>` |
| Halka açık buluşma noktası önerisi | sohbet sayfasında, `veri.py` |
| Gezi sonu karşılıklı puan + yorum | `/review/<id>` |
| Kullanıcı engelleme / şikâyet | `/block`, `/report`, yönetici: `/admin/reports` |
| Türkçe / İngilizce | menüde TR / EN, metinler `diller.py` |
| Sivas öncelikli gezi rotaları + Türkiye rotaları | `/rotalar`, `veri.py` |
| Güvenlik ipuçları | `/guvenlik` + sohbet, ilan ve başvuru sayfalarında hatırlatmalar |
| Mobil uyumlu tasarım | `static/style.css` |

Akış: **Gezgin** ilan açar → **yerel rehber** başvurur → gezgin profilini inceleyip kabul/red eder → rehber bildirim alır →
sohbet ve buluşma noktası → **"Geziyi tamamla"** → ikisi birbirini puanlar.

---

## 3) Ayarlar (`.env`)

| Ayar | Anlamı |
|---|---|
| `SECRET_KEY` | Otomatik üretilir. **Kimseyle paylaşma**, GitHub'a yükleme. |
| `DEMO_MODE=1` | Doğrulama kodları ekranda gösterilir; "Geziyi tamamla" gezi tarihinden önce de çalışır. Sunumda 1 kalsın. |
| `DEMO_MODE=0` | Gerçek kullanım: kodlar SMS/e-posta ile gider, gezi tarihi gelmeden tamamlanamaz. |
| `ADMIN_EMAILS` | Şikâyet panelini görecek e-posta(lar). O e-postayla kayıt ol, e-postanı doğrula, menüde "Yönetici paneli" çıkar. |
| `FOTO_YUZ_ZORUNLU` | 1: fotoğrafta yüz aranır. 0: aranmaz. |
| `SMTP_*` | Gerçek e-posta göndermek için (isteğe bağlı). |

---

## 4) Dürüst notlar (sunumda söyleyebilirsin)

- **T.C. kimlik:** Sistem yalnızca numaranın *biçimini* (resmî algoritma) ve başka hesapta kullanılmadığını denetler.
  Gerçek doğrulama, NVİ Kimlik Paylaşım Sistemi'ne kurumsal yetki gerektirir. Numara **saklanmaz**, yalnızca geri döndürülemeyen bir özet (HMAC) tutulur (KVKK açısından da güvenli yol budur).
- **SMS:** Bir SMS firmasına (Netgsm, Twilio vb.) bağlı değil. `iletisim.py` içindeki `sms_gonder()` yer tutucudur; sunumda demo kodu ekranda görünür.
- **Yüz kontrolü:** OpenCV ile "fotoğrafta yüz var mı" bakılır. Fotoğrafın gerçekten o kişiye ait olduğunu *kanıtlamaz*.
- **Mesaj filtresi:** Kural tabanlıdır; hiçbir filtre %100 değildir. Yanlışlıkla bir ifadeyi engelleyebilir veya nadir yazım biçimlerini kaçırabilir. Kelime listesi `guvenlik/icerik_denetimi.py` içinde düzenlenebilir.
- Sunumdaki gibi: doğrulama rozetleri güvenilirliği **garanti etmez**.

---

## 5) Güvenlik önlemleri

Parametreli SQL (SQL enjeksiyonu yok) · şifreler hash'li · CSRF koruması (tüm formlar) · oturum çerezi HttpOnly + SameSite ·
giriş denemesi sınırı (5 hata / 10 dk) · giriş mesajı e-posta/şifre ayrımı yapmaz · yükleme: gerçek resim kontrolü, yeniden kodlama (EXIF silinir), rastgele dosya adı, 4 MB sınırı ·
güvenlik başlıkları (CSP, X-Frame-Options…) · tüm çıktılar otomatik kaçışlı (XSS) · yetki kontrolleri (başkasının başvurusu/sohbeti açılamaz) ·
engellenen kişiler birbirini göremez / mesajlaşamaz · hata ayıklama modu varsayılan kapalı.

---

## 6) Dosya yapısı

```
app.py                  sayfalar ve veritabanı
config.py / .env        ayarlar
veri.py                 81 il, gezi rotaları, buluşma noktaları
diller.py               Türkçe/İngilizce metinler
iletisim.py             e-posta / SMS gönderimi
ornek_veri.py           sunum için kurgusal veri
guvenlik/               oturum, içerik denetimi, doğrulama, fotoğraf
templates/              sayfalar (HTML)
static/                 style.css, app.js, yüklenen fotoğraflar
tests/test_akis.py      otomatik testler (python tests/test_akis.py)
```

## 7) Sık yapacağın değişiklikler

- **Renk:** `static/style.css` en üstündeki `:root { ... }` bölümü (`--turkuaz-700` ana renk, `--vurgu` kehribar).
- **Yeni rota:** `veri.py` içindeki `ROTALAR` listesine bir `_rota(...)` bloğu ekle (kopyala-yapıştır yeterli).
- **Metin değiştirmek / yeni metin:** `diller.py` içinde hem `TR` hem `EN` sözlüğüne aynı anahtarı yaz.
- **Küfür listesi:** `guvenlik/icerik_denetimi.py` en üstündeki kelime listeleri.

## 8) Test

```bash
python tests/test_akis.py
```

Geçici veritabanıyla kayıt, doğrulama, ilan, başvuru, bildirim, mesaj filtresi, puanlama, engelleme, şikâyet,
yetki kontrolleri, CSRF ve iki dilde tüm sayfaları dener.

## 9) İleride eklenebilecekler

Harita üzerinde rota (Leaflet / OpenStreetMap) · "yakınımdaki şehri bul" (tarayıcı konumu) · gerçek SMS ve e-posta servisi ·
sohbette anlık mesaj (WebSocket) · e-posta ile bildirim · rota favorileri · yönetici için kullanıcı arama.
