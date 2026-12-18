"""
Uctan uca testler. Calistirmak icin proje klasorunde:   python tests/test_akis.py
(Gecici bir veritabani kullanir; gercek verilerine dokunmaz.)
"""

import io
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
from PIL import Image

import html as html_modulu

from werkzeug.test import TestResponse

import app as uygulama
from guvenlik.foto import YUZ_KONTROLU_VAR

# Jinja ' isaretini &#39; yapar; karsilastirmalar kolay olsun diye cevaplari cozeriz.
_ORIJINAL_GET_DATA = TestResponse.get_data


def _get_data(self, as_text=False, **kw):
    veri = _ORIJINAL_GET_DATA(self, as_text=as_text, **kw)
    return html_modulu.unescape(veri) if as_text else veri


TestResponse.get_data = _get_data


def ham(yanit):
    """HTML kacislarini cozmeden donen ham metin (XSS testleri icin)."""
    return _ORIJINAL_GET_DATA(yanit, as_text=True)

app = uygulama.app
GECICI = Path(tempfile.mkdtemp())
app.config.update(
    TESTING=True,
    WTF_CSRF_ENABLED=False,
    VERITABANI_YOLU=GECICI / "test.db",
    YUKLEME_KLASORU=GECICI / "yuklemeler",
    KOD_TEKRAR_BEKLEME_SANIYE=0,
    DEMO_MODE=True,
    ADMIN_EMAILS={"yonetici@test.com"},
)
app.config["YUKLEME_KLASORU"].mkdir()
uygulama.create_database()

GECTI, KALDI = 0, 0


def kontrol(ad, kosul, ayrinti=""):
    global GECTI, KALDI
    if kosul:
        GECTI += 1
    else:
        KALDI += 1
        print(f"  KALDI: {ad} {ayrinti}")


# ---- Test fotograflari ----

def yuzlu_foto():
    try:
        from skimage import data
        goruntu = Image.fromarray(data.astronaut())
    except Exception:
        goruntu = Image.new("RGB", (400, 400), (200, 160, 140))
    tampon = io.BytesIO()
    goruntu.save(tampon, "JPEG")
    return tampon.getvalue()


def bos_foto():
    tampon = io.BytesIO()
    Image.new("RGB", (400, 400), (120, 130, 140)).save(tampon, "JPEG")
    return tampon.getvalue()


YUZLU = yuzlu_foto()
BOS = bos_foto()


def kayit(istemci, ad, eposta, sifre="Sifre1234", foto=YUZLU, dosya_adi="f.jpg", kvkk=True, yas18=True):
    veri = {"username": ad, "email": eposta, "password": sifre,
            "photo": (io.BytesIO(foto), dosya_adi)}
    if kvkk:
        veri["kvkk"] = "on"
    if yas18:
        veri["yas18"] = "on"
    return istemci.post("/register", data=veri, content_type="multipart/form-data",
                        follow_redirects=True)


def giris(istemci, eposta, sifre="Sifre1234"):
    return istemci.post("/login", data={"email": eposta, "password": sifre},
                        follow_redirects=True)


def kullanici_id(eposta):
    with uygulama.db() as c:
        return c.execute("SELECT id FROM users WHERE email = ?", (eposta,)).fetchone()["id"]


def yeni_kullanici(ad, eposta, **kw):
    istemci = app.test_client()
    kayit(istemci, ad, eposta, **kw)
    return istemci


# =====================================================
print("1) Herkese acik sayfalar ve dil")
# =====================================================
anonim = app.test_client()
for yol in ["/", "/rotalar", "/rotalar/sivas-selcuklu-medreseleri", "/guvenlik", "/login", "/register"]:
    kontrol(f"GET {yol}", anonim.get(yol).status_code == 200)
kontrol("olmayan rota 404", anonim.get("/rotalar/yok").status_code == 404)
kontrol("giris istenen sayfa yonlendirir", anonim.get("/trips").status_code == 302)
kontrol("Sivas rotalari once geliyor", anonim.get("/rotalar").get_data(as_text=True).find("Sivas rotaları")
        < anonim.get("/rotalar").get_data(as_text=True).find("popüler rotaları"))

anonim.get("/dil/en", headers={"Referer": "http://localhost/rotalar"})
html_en = anonim.get("/").get_data(as_text=True)
kontrol("Ingilizce ana sayfa", "Discover the city with the person who knows it best" in html_en)
yanit = anonim.get("/dil/tr", headers={"Referer": "http://localhost/rotalar"})
kontrol("dil degisince ayni sayfaya doner", yanit.headers["Location"].endswith("/rotalar"))
yanit = anonim.get("/dil/en", headers={"Referer": "http://evil.com/x"})
kontrol("baska siteye yonlendirmez", yanit.headers["Location"] == "/")
yanit = anonim.get("/dil/en", headers={"Referer": "http://localhost//evil.com"})
kontrol("// ile acik yonlendirme yok", not yanit.headers["Location"].startswith("//"))
anonim.get("/dil/tr")

# =====================================================
print("2) Kayit ve fotograf kurallari")
# =====================================================
k = app.test_client()
kontrol("zayif sifre reddedilir", "Şifre en az 8" in kayit(k, "Ali", "ali@test.com", sifre="abc").get_data(as_text=True))
kontrol("rakamsiz sifre reddedilir", "Şifre en az 8" in kayit(k, "Ali", "ali@test.com", sifre="abcdefghij").get_data(as_text=True))
kontrol("kvkk onayi zorunlu", "kabul etmelisin" in kayit(k, "Ali", "ali@test.com", kvkk=False).get_data(as_text=True))
kontrol("kufurlu kullanici adi reddedilir", "Kullanıcı adı" in kayit(k, "siktir", "k1@test.com").get_data(as_text=True))
r = k.post("/register", data={"username": "Ali", "email": "ali@test.com", "password": "Sifre1234", "kvkk": "on", "yas18": "on"},
           follow_redirects=True)
kontrol("fotografsiz kayit olmaz", "fotoğrafı yüklemek zorunludur" in r.get_data(as_text=True))
kontrol("resim olmayan dosya reddedilir",
        "geçerli bir resim değil" in kayit(k, "Ali", "ali@test.com", foto=b"<script>alert(1)</script>").get_data(as_text=True))
if YUZ_KONTROLU_VAR:
    kontrol("yuzsuz foto reddedilir", "yüzün net görünmüyor" in kayit(k, "Ali", "ali@test.com", foto=BOS).get_data(as_text=True))
else:
    print("  (OpenCV yok: yuz kontrolu testi atlandi)")

kullanici_a = yeni_kullanici("Ayşe", "ayse@test.com")
kullanici_b = yeni_kullanici("Mehmet", "mehmet@test.com")
kullanici_c = yeni_kullanici("Cem", "cem@test.com")
yonetici = yeni_kullanici("Yönetici", "yonetici@test.com")
kontrol("kayit sonrasi otomatik giris", "Hesap doğrulama" in kullanici_a.get("/verify").get_data(as_text=True))

with uygulama.db() as c:
    foto = c.execute("SELECT photo FROM users WHERE email='ayse@test.com'").fetchone()["photo"]
yol = app.config["YUKLEME_KLASORU"] / foto
kontrol("foto kaydedildi (rastgele ad .jpg)", yol.exists() and re.fullmatch(r"[0-9a-f]{32}\.jpg", foto) is not None)
with Image.open(yol) as im:
    kontrol("foto yeniden kodlandi (EXIF yok)", im.format == "JPEG" and not im.getexif())

kontrol("ayni e-posta ikinci kez kayit olmaz", "zaten kayıtlı" in kayit(app.test_client(), "Xavier", "ayse@test.com").get_data(as_text=True))

# Giris
g = app.test_client()
kontrol("yanlis sifre", "E-posta veya şifre hatalı" in giris(g, "ayse@test.com", "Yanlis1234").get_data(as_text=True))
kontrol("olmayan e-posta ayni mesaj", "E-posta veya şifre hatalı" in giris(g, "yok@test.com").get_data(as_text=True))
kontrol("SQL enjeksiyonu denemesi calismaz", "E-posta veya şifre hatalı" in giris(g, "' OR 1=1 --", "x").get_data(as_text=True))
kontrol("dogru giris", "Hoş geldin" in giris(g, "ayse@test.com").get_data(as_text=True))

# =====================================================
print("3) Hesap dogrulama")
# =====================================================
def demo_kod(yanit):
    m = re.search(r"kodun (\d{6})", yanit.get_data(as_text=True))
    return m.group(1) if m else None

for ist, eposta in ((kullanici_a, "ayse"), (kullanici_b, "mehmet"), (kullanici_c, "cem"), (yonetici, "yonetici")):
    kod = demo_kod(ist.post("/verify/email/send", follow_redirects=True))
    kontrol(f"{eposta}: demo kod uretildi", kod is not None)
    kontrol(f"{eposta}: yanlis kod reddedilir", "Kod hatalı" in ist.post("/verify/email/confirm", data={"kod": "000000" if kod != "000000" else "111111"}, follow_redirects=True).get_data(as_text=True))
    r = ist.post("/verify/email/confirm", data={"kod": kod}, follow_redirects=True)
    kontrol(f"{eposta}: e-posta dogrulandi", "e-posta adresin doğrulandı" in r.get_data(as_text=True).lower() or "E-posta adresin doğrulandı" in r.get_data(as_text=True))

kontrol("gecersiz telefon", "Geçerli bir Türkiye cep telefonu" in kullanici_a.post("/verify/phone/send", data={"phone": "123"}, follow_redirects=True).get_data(as_text=True))
telefonlar = {"ayse": "0532 111 22 33", "mehmet": "0533 222 33 44", "cem": "0534 333 44 55", "yonetici": "0535 444 55 66"}
for ist, ad in ((kullanici_a, "ayse"), (kullanici_b, "mehmet"), (kullanici_c, "cem"), (yonetici, "yonetici")):
    kod = demo_kod(ist.post("/verify/phone/send", data={"phone": telefonlar[ad]}, follow_redirects=True))
    r = ist.post("/verify/phone/confirm", data={"kod": kod}, follow_redirects=True)
    kontrol(f"{ad}: telefon dogrulandi", "numaran doğrulandı" in r.get_data(as_text=True))
yeni = yeni_kullanici("Deneme", "deneme@test.com")
kontrol("baskasinin dogrulanmis telefonu reddedilir",
        "başka bir hesapta" in yeni.post("/verify/phone/send", data={"phone": telefonlar["ayse"]}, follow_redirects=True).get_data(as_text=True))

kontrol("gecersiz TC reddedilir", "Geçerli bir T.C." in kullanici_a.post("/verify/kimlik", data={"tc": "12345678901"}, follow_redirects=True).get_data(as_text=True))
tc_listesi = {"ayse": "10000000146", "mehmet": "11111111110", "cem": "22222222223", "yonetici": "33333333334"}
from guvenlik.dogrulama import tc_kimlik_gecerli_mi
gecerli_tcler = [t for t in ("10000000146", "11111111110", "22222222222", "33333333330", "44444444440", "55555555550") if tc_kimlik_gecerli_mi(t)]
kontrol("test icin yeterli gecerli TC var", len(gecerli_tcler) >= 4, str(gecerli_tcler))
for ist, tc in zip((kullanici_a, kullanici_b, kullanici_c, yonetici), gecerli_tcler):
    r = ist.post("/verify/kimlik", data={"tc": tc}, follow_redirects=True)
    kontrol("TC dogrulandi", "Kimlik numaran doğrulandı" in r.get_data(as_text=True))
kontrol("ayni TC baska hesapta kullanilamaz",
        "başka bir hesapta" in yeni.post("/verify/kimlik", data={"tc": gecerli_tcler[0]}, follow_redirects=True).get_data(as_text=True))
with uygulama.db() as c:
    satir = c.execute("SELECT tc_hash FROM users WHERE email='ayse@test.com'").fetchone()
    kontrol("TC duz yazi saklanmiyor", satir["tc_hash"] and gecerli_tcler[0] not in satir["tc_hash"] and len(satir["tc_hash"]) == 64)
kontrol("Dogrulanmis hesap rozeti", "Doğrulanmış hesap" in kullanici_a.get("/profile").get_data(as_text=True))

# =====================================================
print("4) Ilan, basvuru, bildirim")
# =====================================================
kontrol("gecmis tarih reddedilir", "Geçmiş bir tarih" in kullanici_a.post("/trips", data={"destination": "İstanbul", "travel_date": "2020-01-01"}, follow_redirects=True).get_data(as_text=True))
kontrol("gecersiz sehir reddedilir", "geçerli bir şehir" in kullanici_a.post("/trips", data={"destination": "Atlantis", "travel_date": "2099-01-01"}, follow_redirects=True).get_data(as_text=True))
kontrol("ilanda IBAN engellenir", "IBAN" in kullanici_a.post("/trips", data={"destination": "Sivas", "travel_date": "2099-01-01", "description": "TR33 0006 1005 1978 6457 8413 26"}, follow_redirects=True).get_data(as_text=True))
r = kullanici_a.post("/trips", data={"destination": "Sivas", "travel_date": "2099-05-10", "description": "Medreseleri gezmek istiyorum"}, follow_redirects=True)
kontrol("ilan olusturuldu", "ilanın oluşturuldu" in r.get_data(as_text=True))
kontrol("ilan tekrar gonderilemez (yonlendirme)", kullanici_a.post("/trips", data={"destination": "Sivas", "travel_date": "2099-05-10"}).status_code == 302)

# Mehmet Sivas'ta yasiyor
kullanici_b.post("/profile/edit", data={"age": "30", "city": "Sivas", "interests": "tarih, yemek", "languages": "Türkçe, İngilizce", "bio": "Sivas'ı çok severim"}, follow_redirects=True)
kontrol("profil kaydedildi", "Sivas" in kullanici_b.get("/profile").get_data(as_text=True))
kontrol("profil yas kontrolu", "18 ile 100" in kullanici_b.post("/profile/edit", data={"age": "15"}, follow_redirects=True).get_data(as_text=True))
kontrol("profilde kufur engellenir", "uygunsuz" in kullanici_b.post("/profile/edit", data={"age": "30", "bio": "sen bir salaksin"}, follow_redirects=True).get_data(as_text=True))

html = kullanici_b.get("/trips").get_data(as_text=True)
kontrol("Mehmet Ayşe'nin ilanını görüyor", "Medreseleri gezmek" in html)
kontrol("kendi şehrine gelen ilan etiketi", "Senin şehrine geliyor" in html)
kontrol("sehir filtresi calisiyor", "Medreseleri gezmek" not in kullanici_b.get("/trips?sehir=Ankara").get_data(as_text=True))
kontrol("Ayse kendi ilanini acik listede gormez", "Medreseleri gezmek" not in kullanici_a.get("/trips").get_data(as_text=True).split("Oluşturduğum ilanlar")[0].split("Açık ilanlar")[1])

with uygulama.db() as c:
    trip_id = c.execute("SELECT id FROM trips ORDER BY id DESC LIMIT 1").fetchone()["id"]

kontrol("kendi ilanina basvurulamaz", "Kendi ilanına" in kullanici_a.post(f"/apply/{trip_id}", follow_redirects=True).get_data(as_text=True))
kontrol("notta kart bilgisi engellenir", "Kredi/banka" in kullanici_b.post(f"/apply/{trip_id}", data={"note": "kartım 4242 4242 4242 4242"}, follow_redirects=True).get_data(as_text=True))
r = kullanici_b.post(f"/apply/{trip_id}", data={"note": "Merhaba, seni gezdirebilirim"}, follow_redirects=True)
kontrol("basvuru gonderildi", "Başvurun gönderildi" in r.get_data(as_text=True))
kontrol("ikinci basvuru engellenir", "hâlâ değerlendirme" in kullanici_b.post(f"/apply/{trip_id}", follow_redirects=True).get_data(as_text=True))

bildirimler = kullanici_a.get("/notifications").get_data(as_text=True)
kontrol("ilan sahibine bildirim gitti", "Mehmet" in bildirimler and "başvurdu" in bildirimler)

html = kullanici_a.get("/applications").get_data(as_text=True)
kontrol("gelen basvuruda profil bilgisi", "tarih, yemek" in html and "Sivas'ı çok severim" in html)
kontrol("gelen basvuruda rozet", "Doğrulanmış hesap" in html)
kontrol("basvuru notu gorunuyor", "seni gezdirebilirim" in html)

with uygulama.db() as c:
    basvuru_id = c.execute("SELECT id FROM applications ORDER BY id DESC LIMIT 1").fetchone()["id"]

kontrol("baskasi basvuruyu kabul edemez (IDOR)", "yetkin yok" in kullanici_c.post(f"/application/{basvuru_id}/accept", follow_redirects=True).get_data(as_text=True))
kontrol("basvuran kendini kabul edemez", "yetkin yok" in kullanici_b.post(f"/application/{basvuru_id}/accept", follow_redirects=True).get_data(as_text=True))
kontrol("kabul oncesi mesajlasilamaz", "kabul edilmesi gerekiyor" in kullanici_a.get(f"/messages/{basvuru_id}", follow_redirects=True).get_data(as_text=True))
kontrol("gecersiz islem", "Geçersiz işlem" in kullanici_a.post(f"/application/{basvuru_id}/sil", follow_redirects=True).get_data(as_text=True))

r = kullanici_a.post(f"/application/{basvuru_id}/accept", follow_redirects=True)
kontrol("basvuru kabul edildi", "durumu güncellendi" in r.get_data(as_text=True))
bildirimler = kullanici_b.get("/notifications").get_data(as_text=True)
kontrol("basvurana kabul bildirimi gitti", "kabul etti" in bildirimler)
kontrol("karar bir kez verilir", "zaten verilmiş" in kullanici_a.post(f"/application/{basvuru_id}/reject", follow_redirects=True).get_data(as_text=True))

# =====================================================
print("5) Mesajlasma ve filtre")
# =====================================================
mesaj_url = f"/messages/{basvuru_id}"
kontrol("ucuncu kisi sohbete giremez", "erişim iznin yok" in kullanici_c.get(mesaj_url, follow_redirects=True).get_data(as_text=True))

engellenecek = {
    "kufur": "sen tam bir salaksın amk",
    "iban": "Paramı şuraya gönder: TR33 0006 1005 1978 6457 8413 26",
    "kart": "kartım 4111 1111 1111 1111 cvv 123",
    "tc": "kimlik numaram 10000000146",
}
beklenen_uyari = {"kufur": "uygunsuz", "iban": "IBAN", "kart": "Kredi/banka", "tc": "T.C. kimlik"}
for ad, metin in engellenecek.items():
    r = kullanici_a.post(mesaj_url, data={"message": metin}, follow_redirects=True)
    html = r.get_data(as_text=True)
    kontrol(f"{ad} mesaji uyari veriyor", beklenen_uyari[ad] in html)
with uygulama.db() as c:
    sayi = c.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
kontrol("engellenen mesajlar KAYDEDILMEDI", sayi == 0, f"kayitli mesaj: {sayi}")

r = kullanici_a.post(mesaj_url, data={"message": "Merhaba Mehmet! Çifte Minareli Medrese önünde saat 15:00'te buluşalım mı?"}, follow_redirects=True)
kontrol("normal mesaj gonderildi", "Çifte Minareli Medrese önünde" in r.get_data(as_text=True))
kontrol("karsi taraf mesaji goruyor", "buluşalım mı" in kullanici_b.get(mesaj_url).get_data(as_text=True))
kontrol("yeni mesaj bildirimi", "yeni mesaj gönderdi" in kullanici_b.get("/notifications").get_data(as_text=True))
kontrol("bos mesaj reddedilir", "Boş mesaj" in kullanici_b.post(mesaj_url, data={"message": "   "}, follow_redirects=True).get_data(as_text=True))
kontrol("XSS kacirilir", "&lt;script&gt;alert(1)" in ham(kullanici_b.post(mesaj_url, data={"message": "<script>alert(1)</script>"}, follow_redirects=True)))

html = kullanici_b.get(mesaj_url).get_data(as_text=True)
kontrol("buluşma noktasi listesinde Sivas yerleri", "Çifte Minareli Medrese" in html and "Kalabalık bir kafe" in html)
r = kullanici_b.post(f"{mesaj_url}/meeting", data={"place": "Gök Medrese"}, follow_redirects=True)
kontrol("buluşma noktasi onerisi sohbete yazildi", "Buluşma noktası önerisi: Gök Medrese" in r.get_data(as_text=True))
kontrol("listede olmayan yer reddedilir", "Geçersiz" in kullanici_b.post(f"{mesaj_url}/meeting", data={"place": "Gizli bir ev"}, follow_redirects=True).get_data(as_text=True))

# =====================================================
print("6) Gezi tamamlama ve karsilikli degerlendirme")
# =====================================================
kontrol("degerlendirme gezi bitmeden olmaz", "tamamlanması gerekiyor" in kullanici_b.get(f"/review/{basvuru_id}", follow_redirects=True).get_data(as_text=True))
kontrol("ucuncu kisi tamamlayamaz", "yetkin yok" in kullanici_c.post(f"/application/{basvuru_id}/complete", follow_redirects=True).get_data(as_text=True))
r = kullanici_b.post(f"/application/{basvuru_id}/complete", follow_redirects=True)
kontrol("gezi tamamlandi", "Gezi tamamlandı" in r.get_data(as_text=True))
kontrol("diger tarafa bildirim", "gezisi tamamlandı" in kullanici_a.get("/notifications").get_data(as_text=True))

kontrol("puan zorunlu", "1 ile 5" in kullanici_b.post(f"/review/{basvuru_id}", data={"rating": "9"}, follow_redirects=True).get_data(as_text=True))
kontrol("yorumda kufur engellenir", "uygunsuz" in kullanici_b.post(f"/review/{basvuru_id}", data={"rating": "5", "comment": "orospu"}, follow_redirects=True).get_data(as_text=True))
r = kullanici_b.post(f"/review/{basvuru_id}", data={"rating": "5", "comment": "Harika bir gezgindi, çok keyifliydi"}, follow_redirects=True)
kontrol("Mehmet Ayşe'yi puanladı", "Harika bir gezgindi" in r.get_data(as_text=True))
kontrol("ayni gezi icin ikinci degerlendirme olmaz", "zaten değerlendirme" in kullanici_b.post(f"/review/{basvuru_id}", data={"rating": "1"}, follow_redirects=True).get_data(as_text=True))
r = kullanici_a.post(f"/review/{basvuru_id}", data={"rating": "4", "comment": "Sivas'ı çok güzel anlattı"}, follow_redirects=True)
kontrol("Ayşe Mehmet'i puanladı", "Sivas'ı çok güzel anlattı" in r.get_data(as_text=True))
kontrol("degerlendirme bildirimi", "5/5" in kullanici_a.get("/notifications").get_data(as_text=True))
html = kullanici_a.get("/profile").get_data(as_text=True)
kontrol("profilde puan ortalamasi", "★ 5.0" in html and "Harika bir gezgindi" in html)
kontrol("baska profilde yorumlar", "Sivas'ı çok güzel anlattı" in kullanici_c.get(f"/user/{kullanici_id('mehmet@test.com')}").get_data(as_text=True))
kontrol("gezi sonrasi sohbet acik", kullanici_a.get(mesaj_url).status_code == 200)

# =====================================================
print("7) Engelleme")
# =====================================================
mehmet_id = kullanici_id("mehmet@test.com")
ayse_id = kullanici_id("ayse@test.com")
kullanici_a.post("/trips", data={"destination": "Ankara", "travel_date": "2099-06-01", "description": "Anıtkabir"}, follow_redirects=True)
kontrol("kendini engelleyemez", "kendini engelleyemezsin" in kullanici_a.post(f"/block/{ayse_id}", follow_redirects=True).get_data(as_text=True).lower())
r = kullanici_a.post(f"/block/{mehmet_id}", follow_redirects=True)
kontrol("engellendi", "Kullanıcı engellendi" in r.get_data(as_text=True))
kontrol("engelleyen engellenenler listesinde", "Mehmet" in kullanici_a.get("/blocks").get_data(as_text=True))
kontrol("engellenen kisi ilanlari gormez", "Anıtkabir" not in kullanici_b.get("/trips").get_data(as_text=True))
kontrol("engellenen mesaj gonderemez", "engel var" in kullanici_b.post(mesaj_url, data={"message": "selam"}, follow_redirects=True).get_data(as_text=True))
kontrol("engelli profil acilmaz", "erişilemiyor" in kullanici_b.get(f"/user/{ayse_id}", follow_redirects=True).get_data(as_text=True))
kontrol("engelleyen de mesaj gonderemez", "engel var" in kullanici_a.post(mesaj_url, data={"message": "selam"}, follow_redirects=True).get_data(as_text=True))
kontrol("sohbet listesinden gizlenir", "Mehmet" not in kullanici_a.get("/chats").get_data(as_text=True))
kullanici_a.post(f"/unblock/{mehmet_id}", follow_redirects=True)
kontrol("engel kaldirilinca ilan gorunur", "Anıtkabir" in kullanici_b.get("/trips").get_data(as_text=True))

# =====================================================
print("8) Sikayet ve yonetici paneli")
# =====================================================
kontrol("sikayet gonderildi", "Şikâyetin alındı" in kullanici_b.post(f"/report/{ayse_id}", data={"reason": "taciz", "details": "Test şikâyeti", "application_id": basvuru_id}, follow_redirects=True).get_data(as_text=True))
kontrol("gecersiz neden reddedilir", "Geçersiz" in kullanici_b.post(f"/report/{ayse_id}", data={"reason": "xxx"}, follow_redirects=True).get_data(as_text=True))
kontrol("kendini sikayet edemez", kullanici_b.get(f"/report/{mehmet_id}").status_code == 404)
kontrol("normal kullanici panele giremez", kullanici_b.get("/admin/reports").status_code == 404)
kontrol("giris yapmamis panele giremez", app.test_client().get("/admin/reports").status_code == 302)
html = yonetici.get("/admin/reports").get_data(as_text=True)
kontrol("yonetici sikayeti gorur", "Test şikâyeti" in html and "Taciz" in html)
with uygulama.db() as c:
    rapor_id = c.execute("SELECT id FROM reports ORDER BY id DESC LIMIT 1").fetchone()["id"]
kontrol("incelendi isaretlenir", "Güncellendi" in yonetici.post(f"/admin/reports/{rapor_id}/resolve", follow_redirects=True).get_data(as_text=True))
kontrol("normal kullanici askiya alamaz", kullanici_b.post(f"/admin/users/{ayse_id}/suspend").status_code == 404)
yonetici.post(f"/admin/users/{kullanici_id('cem@test.com')}/suspend", follow_redirects=True)
kontrol("askidaki kullanici sistemden dusurulur", kullanici_c.get("/trips").status_code == 302)
kontrol("askidaki kullanici giris yapamaz", "askıya alınmış" in giris(app.test_client(), "cem@test.com").get_data(as_text=True))

# =====================================================
print("9) Guvenlik")
# =====================================================
yanit = anonim.get("/")
basliklar = yanit.headers
kontrol("CSP basligi", "script-src 'self'" in basliklar.get("Content-Security-Policy", ""))
kontrol("X-Frame-Options", basliklar.get("X-Frame-Options") == "DENY")
kontrol("nosniff", basliklar.get("X-Content-Type-Options") == "nosniff")
kontrol("sayfada satir ici script yok", "<script>" not in yanit.get_data(as_text=True))

# CSRF gercekten acikken
app.config["WTF_CSRF_ENABLED"] = True
csrf_istemci = app.test_client()
r = csrf_istemci.post("/login", data={"email": "ayse@test.com", "password": "Sifre1234"})
kontrol("CSRF jetonu olmayan POST reddedilir", r.status_code == 400)
sayfa = csrf_istemci.get("/login").get_data(as_text=True)
jeton = re.search(r'name="csrf_token" value="([^"]+)"', sayfa).group(1)
r = csrf_istemci.post("/login", data={"email": "ayse@test.com", "password": "Sifre1234", "csrf_token": jeton})
kontrol("gecerli CSRF jetonuyla giris", r.status_code == 302)
r = csrf_istemci.post("/logout")
kontrol("cikis da CSRF ister", r.status_code == 400)
app.config["WTF_CSRF_ENABLED"] = False

# Giris denemesi siniri
sinir = app.test_client()
for _ in range(5):
    giris(sinir, "deneme@test.com", "Yanlis1234")
kontrol("5 hatali denemeden sonra kilitlenir", "Çok fazla hatalı" in giris(sinir, "deneme@test.com", "Sifre1234").get_data(as_text=True))

# Buyuk dosya
buyuk = app.test_client()
r = buyuk.post("/register", data={"username": "B", "email": "b@test.com", "password": "Sifre1234", "kvkk": "on",
                                   "photo": (io.BytesIO(b"x" * (5 * 1024 * 1024)), "f.jpg")},
               content_type="multipart/form-data")
kontrol("4 MB ustu dosya reddedilir (413)", r.status_code == 413)

# XSS: kullanici adi
xss = yeni_kullanici("<img src=x onerror=alert(1)>", "xss@test.com")
html = ham(xss.get("/profile"))
kontrol("kullanici adinda HTML kacirilir", "<img src=x" not in html and "&lt;img src=x" in html)

# =====================================================
print("10) Iki dilde tum sayfalar, ham anahtar sizintisi yok")
# =====================================================
anahtar_deseni = re.compile(r"\b(?:app|nav|footer|home|rol|routes|safety|auth|profile|rozet|review|verify|trips|apps|durum|chat|msg|block|report|notif|bildirim|admin|err|foto|filtre|flash|common)\.[a-z0-9_]{3,}\b")
sayfalar = ["/", "/rotalar", "/rotalar/kapadokya", "/guvenlik", "/login", "/register", "/profile", "/profile/edit", "/verify",
            "/trips", "/applications", "/my-applications", "/chats", "/notifications", "/blocks", f"/user/{mehmet_id}",
            f"/report/{mehmet_id}", mesaj_url, "/asla-yok"]
for dil in ("tr", "en"):
    istemci = app.test_client()
    giris(istemci, "ayse@test.com")
    istemci.get(f"/dil/{dil}")
    for yol in sayfalar:
        r = istemci.get(yol)
        metin = r.get_data(as_text=True)
        kontrol(f"[{dil}] {yol} cevap veriyor", r.status_code in (200, 404) or (yol == "/register" and r.status_code == 302), str(r.status_code))
        sizinti = anahtar_deseni.findall(re.sub(r"<(script|style).*?</\1>", "", metin, flags=re.S))
        # URL ve dosya adlarini ele
        sizinti = [s for s in sizinti if not s.endswith((".css", ".js", ".jpg", ".svg", ".html"))]
        kontrol(f"[{dil}] {yol} ham ceviri anahtari gostermiyor", not sizinti, str(sizinti[:3]))

# =====================================================
print("11) Rota haritasi")
# =====================================================
import json as _json, html as _html
import veri as _veri
for rota in _veri.ROTALAR:
    istemci = app.test_client()
    istemci.get("/dil/tr")
    r = istemci.get(f"/rotalar/{rota['slug']}")
    metin = r.get_data(as_text=True)
    beklenen = sum(1 for d in rota["duraklar"] if d["enlem"] is not None)
    m = re.search(r"data-noktalar='([^']*)'", metin)
    if beklenen:
        sayi = len(_json.loads(_html.unescape(m.group(1)))) if m else -1
        kontrol(f"{rota['slug']}: haritada {beklenen} durak", sayi == beklenen, str(sayi))
    else:
        kontrol(f"{rota['slug']}: konum yoksa harita yerine bilgi notu", m is None)
koord_ok = all(-90 <= d["enlem"] <= 90 and -180 <= d["boylam"] <= 180 and 35 <= d["enlem"] <= 43 and 25 <= d["boylam"] <= 45
               for rota in _veri.ROTALAR for d in rota["duraklar"] if d["enlem"] is not None)
kontrol("tum koordinatlar Turkiye sinirlari icinde", koord_ok)
csp = app.test_client().get("/rotalar/mardin").headers.get("Content-Security-Policy", "")
kontrol("CSP sadece harita karolarina izin veriyor", "tile.openstreetmap.org" in csp and "script-src 'self' https://unpkg.com;" in csp and "unsafe" not in csp)

# =====================================================
print("12) Sifremi unuttum")
# =====================================================
def sifirlama_siniri_temizle(eposta=None):
    uygulama.giris_temizle("sifirlama-ip|127.0.0.1")
    if eposta:
        uygulama.giris_temizle(f"sifirlama-eposta|{eposta}")

def sifirlama_kodu(yanit):
    m = re.search(r"sıfırlama kodun (\d{6})", yanit.get_data(as_text=True))
    return m.group(1) if m else None

unutkan = yeni_kullanici("Unutkan", "unutkan@test.com", sifre="EskiSifre1")
kontrol("giris sayfasinda 'Sifremi unuttum' baglantisi var", "/sifremi-unuttum" in app.test_client().get("/login").get_data(as_text=True))
kontrol("sifremi unuttum sayfasi aciliyor", app.test_client().get("/sifremi-unuttum").status_code == 200)
kontrol("kod girmeden sifirlama sayfasi forma yonlendirir", app.test_client().get("/sifre-sifirla").status_code == 302)

# Kayitsiz e-posta: cevap ayni, ekranda kod yok
sifirlama_siniri_temizle()
ist = app.test_client()
r = ist.post("/sifremi-unuttum", data={"email": "yok-boyle-biri@test.com"}, follow_redirects=True)
kontrol("kayitsiz e-posta: ayni genel mesaj", "kayıtlıysa" in r.get_data(as_text=True))
kontrol("kayitsiz e-posta: kod gosterilmiyor", sifirlama_kodu(r) is None)
kontrol("gecersiz e-posta bicimi reddedilir", "Geçerli bir e-posta adresi gir" in app.test_client().post("/sifremi-unuttum", data={"email": "abc"}, follow_redirects=True).get_data(as_text=True))

# Dogru akis
sifirlama_siniri_temizle("unutkan@test.com")
ist = app.test_client()
r = ist.post("/sifremi-unuttum", data={"email": "UNUTKAN@test.com "}, follow_redirects=True)
kod = sifirlama_kodu(r)
kontrol("kayitli e-posta: demo kod uretildi", kod is not None)
with uygulama.db() as c:
    satirlar = [str(dict(x)) for x in c.execute("SELECT * FROM verification_codes").fetchall()]
kontrol("kod veritabaninda duz yazi saklanmiyor", kod is not None and satirlar and not any(kod in x for x in satirlar))
kontrol("sifre sifirla sayfasi acik", ist.get("/sifre-sifirla").status_code == 200)

yanlis = "000000" if kod != "000000" else "111111"
r = ist.post("/sifre-sifirla", data={"kod": yanlis, "password": "YeniSifre1", "password2": "YeniSifre1"}, follow_redirects=True)
kontrol("yanlis kod reddedilir", "Kod hatalı" in r.get_data(as_text=True))
r = ist.post("/sifre-sifirla", data={"kod": kod, "password": "YeniSifre1", "password2": "Baska1234"}, follow_redirects=True)
kontrol("iki sifre farkliysa reddedilir", "aynı değil" in r.get_data(as_text=True))
r = ist.post("/sifre-sifirla", data={"kod": kod, "password": "zayif", "password2": "zayif"}, follow_redirects=True)
kontrol("zayif sifre reddedilir", "en az 8 karakter" in r.get_data(as_text=True))
kontrol("hatalardan sonra eski sifre hala gecerli", "Hoş geldin" in giris(app.test_client(), "unutkan@test.com", "EskiSifre1").get_data(as_text=True))

r = ist.post("/sifre-sifirla", data={"kod": kod, "password": "YeniSifre1", "password2": "YeniSifre1"}, follow_redirects=True)
kontrol("dogru kodla sifre degisir", "Şifren değiştirildi" in r.get_data(as_text=True))
kontrol("eski sifre artik calismiyor", "hatalı" in giris(app.test_client(), "unutkan@test.com", "EskiSifre1").get_data(as_text=True).lower())
yeni_giris = giris(app.test_client(), "unutkan@test.com", "YeniSifre1")
kontrol("yeni sifre ile giris yapilir", "Hoş geldin" in yeni_giris.get_data(as_text=True))
with uygulama.db() as c:
    kalan = c.execute("SELECT COUNT(*) AS n FROM verification_codes WHERE tur = 'sifre_sifirlama' AND user_id = ?",
                      (kullanici_id("unutkan@test.com"),)).fetchone()["n"]
kontrol("kullanilan kod silinir (ikinci kez kullanilamaz)", kalan == 0)
r2 = ist.post("/sifre-sifirla", data={"kod": kod, "password": "Baska12345", "password2": "Baska12345"}, follow_redirects=True)
kontrol("sifirlamadan sonra ayni oturumla tekrar denenemez", "Şifren değiştirildi" not in r2.get_data(as_text=True)
        and "Yeni şifre belirle" not in r2.get_data(as_text=True))
kontrol("tekrar deneme sifreyi degistirmedi", "Hoş geldin" in giris(app.test_client(), "unutkan@test.com", "YeniSifre1").get_data(as_text=True))
with uygulama.db() as c:
    bil = c.execute("SELECT COUNT(*) AS n FROM notifications WHERE user_id = ? AND tur = 'sifre_degisti'",
                    (kullanici_id("unutkan@test.com"),)).fetchone()["n"]
kontrol("sifre_degisti bildirimi kaydedildi", bil == 1)

# Deneme sinirı: 5 yanlis denemeden sonra kod iptal
sifirlama_siniri_temizle("unutkan@test.com")
ist = app.test_client()
kod = sifirlama_kodu(ist.post("/sifremi-unuttum", data={"email": "unutkan@test.com"}, follow_redirects=True))
yanlis = "000000" if kod != "000000" else "111111"
for _ in range(5):
    ist.post("/sifre-sifirla", data={"kod": yanlis, "password": "YeniSifre2", "password2": "YeniSifre2"})
r = ist.post("/sifre-sifirla", data={"kod": kod, "password": "YeniSifre2", "password2": "YeniSifre2"}, follow_redirects=True)
kontrol("5 yanlis denemeden sonra dogru kod da kabul edilmez", "Şifren değiştirildi" not in r.get_data(as_text=True))
kontrol("sifre degismedi", "Hoş geldin" in giris(app.test_client(), "unutkan@test.com", "YeniSifre1").get_data(as_text=True))

# Surenin dolmasi
sifirlama_siniri_temizle("unutkan@test.com")
ist = app.test_client()
kod = sifirlama_kodu(ist.post("/sifremi-unuttum", data={"email": "unutkan@test.com"}, follow_redirects=True))
with uygulama.db() as c:
    c.execute("UPDATE verification_codes SET bitis = datetime('now', '-1 minutes') WHERE tur = 'sifre_sifirlama'")
    c.commit()
r = ist.post("/sifre-sifirla", data={"kod": kod, "password": "YeniSifre3", "password2": "YeniSifre3"}, follow_redirects=True)
kontrol("suresi dolan kod reddedilir", "süresi doldu" in r.get_data(as_text=True))

# Cok sik istek siniri
sifirlama_siniri_temizle("unutkan@test.com")
sonuclar = []
for _ in range(7):
    sonuclar.append("Çok fazla" in app.test_client().post("/sifremi-unuttum", data={"email": "unutkan@test.com"}, follow_redirects=True).get_data(as_text=True))
kontrol("cok sik kod istenirse engellenir", sonuclar[-1] and not sonuclar[0])
sifirlama_siniri_temizle("unutkan@test.com")

# Giris yapmis kullanici sayfaya giremez, askidaki hesaba kod uretilmez
girisli12 = yeni_kullanici("Girisli12", "girisli12@test.com")
kontrol("giris yapmis kullanici profile yonlendirilir", girisli12.get("/sifremi-unuttum").status_code == 302)
kontrol("sifresi sifirlanan hesabin eski oturumu kapanir", unutkan.get("/profile").status_code == 302)
with uygulama.db() as c:
    c.execute("UPDATE users SET is_suspended = 1 WHERE email = 'cem@test.com'")
    c.commit()
r = app.test_client().post("/sifremi-unuttum", data={"email": "cem@test.com"}, follow_redirects=True)
kontrol("askidaki hesaba kod uretilmez", sifirlama_kodu(r) is None)
with uygulama.db() as c:
    c.execute("UPDATE users SET is_suspended = 0 WHERE email = 'cem@test.com'")
    c.commit()
sifirlama_siniri_temizle("cem@test.com")

# Iki dilde ham anahtar sizintisi yok, CSRF zorunlu
for dil in ("tr", "en"):
    ist = app.test_client()
    ist.get(f"/dil/{dil}")
    ist.post("/sifremi-unuttum", data={"email": "unutkan@test.com"})
    for yol in ("/sifremi-unuttum", "/sifre-sifirla", "/login"):
        metin = ist.get(yol).get_data(as_text=True)
        sizinti = [x for x in re.findall(r"\b(?:reset|auth|verify|flash|bildirim)\.[a-z0-9_]{3,}\b", re.sub(r"<(script|style).*?</\1>", "", metin, flags=re.S))
                   if not x.endswith((".css", ".js"))]
        kontrol(f"[{dil}] {yol} ham ceviri anahtari yok", not sizinti, str(sizinti[:3]))
sifirlama_siniri_temizle("unutkan@test.com")

app.config["WTF_CSRF_ENABLED"] = True
r = app.test_client().post("/sifremi-unuttum", data={"email": "unutkan@test.com"})
kontrol("CSRF jetonu olmadan sifre sifirlama istegi reddedilir", r.status_code == 400)
app.config["WTF_CSRF_ENABLED"] = False

# =====================================================
print("13) KVKK: gizlilik sayfasi, 18 yas, veri indirme, hesabi silme")
# =====================================================
import json as _json2
from werkzeug.security import check_password_hash as _cph

for dil in ("tr", "en"):
    ist = app.test_client()
    ist.get(f"/dil/{dil}")
    r = ist.get("/gizlilik")
    metin = r.get_data(as_text=True)
    kontrol(f"[{dil}] gizlilik sayfasi herkese acik", r.status_code == 200)
    kontrol(f"[{dil}] iletisim adresi gorunuyor", app.config["KVKK_ILETISIM"] in metin)
    kontrol(f"[{dil}] gizlilik sayfasi ham anahtar gostermiyor", not re.findall(r"\b(?:gizlilik|hesap|auth|footer)\.[a-z0-9_]{3,}\b", re.sub(r"<(script|style).*?</\1>", "", metin, flags=re.S)))
    kontrol(f"[{dil}] alt bilgide gizlilik baglantisi", "/gizlilik" in ist.get("/").get_data(as_text=True))
    kayit_sayfasi = ist.get("/register").get_data(as_text=True)
    kontrol(f"[{dil}] kayit formunda 18 yas kutusu zorunlu", 'name="yas18" required' in kayit_sayfasi)
    kontrol(f"[{dil}] kayit formunda aydinlatma baglantisi", "/gizlilik" in kayit_sayfasi)

kontrol("18 yas onayi olmadan kayit olunmaz", "18 yaşından büyük" in kayit(app.test_client(), "Genc", "genc@test.com", yas18=False).get_data(as_text=True))
with uygulama.db() as c:
    kontrol("18 yas onaysiz kayit veritabanina yazilmadi", c.execute("SELECT 1 FROM users WHERE email = 'genc@test.com'").fetchone() is None)

kontrol("hesabim sayfasi giris ister", app.test_client().get("/hesabim").status_code == 302)
kontrol("veri indirme giris ister", app.test_client().post("/hesabim/veri-indir").status_code == 302)
kontrol("hesap silme giris ister", app.test_client().post("/hesabim/sil").status_code == 302)

silinecek = yeni_kullanici("Silinecek", "silinecek@test.com")
kalan = yeni_kullanici("Kalan", "kalan@test.com")
sid, kid = kullanici_id("silinecek@test.com"), kullanici_id("kalan@test.com")
kontrol("hesabim sayfasi aciliyor", silinecek.get("/hesabim").status_code == 200)
kontrol("profilde hesap baglantisi var", "/hesabim" in silinecek.get("/profile").get_data(as_text=True))

with uygulama.db() as c:
    foto_adi = c.execute("SELECT photo FROM users WHERE id = ?", (sid,)).fetchone()["photo"]
    c.execute("UPDATE users SET phone = '+905551112233', age = 30, city = 'Sivas' WHERE id = ?", (sid,))
    c.execute("INSERT INTO trips (user_id, destination, travel_date, description) VALUES (?, 'Sivas', '2027-01-01', 'gizli aciklama')", (sid,))
    trip_s = c.execute("SELECT last_insert_rowid() AS i").fetchone()["i"]
    c.execute("INSERT INTO trips (user_id, destination, travel_date, description) VALUES (?, 'Mardin', '2027-02-01', 'kalan ilan')", (kid,))
    trip_k = c.execute("SELECT last_insert_rowid() AS i").fetchone()["i"]
    c.execute("INSERT INTO applications (trip_id, user_id, status) VALUES (?, ?, 'accepted')", (trip_s, kid))   # Kalan, Silinecek'in ilanina basvurdu
    bas1 = c.execute("SELECT last_insert_rowid() AS i").fetchone()["i"]
    c.execute("INSERT INTO applications (trip_id, user_id, status) VALUES (?, ?, 'accepted')", (trip_k, sid))   # Silinecek, Kalan'in ilanina basvurdu
    bas2 = c.execute("SELECT last_insert_rowid() AS i").fetchone()["i"]
    for bas in (bas1, bas2):
        c.execute("INSERT INTO messages (application_id, sender_id, message) VALUES (?, ?, 'merhaba')", (bas, sid))
        c.execute("INSERT INTO messages (application_id, sender_id, message) VALUES (?, ?, 'selam')", (bas, kid))
        c.execute("INSERT INTO reviews (application_id, reviewer_id, reviewee_id, rating, comment) VALUES (?, ?, ?, 5, 'iyi')", (bas, sid, kid))
        c.execute("INSERT INTO reviews (application_id, reviewer_id, reviewee_id, rating, comment) VALUES (?, ?, ?, 4, 'guzel')", (bas, kid, sid))
    c.execute("INSERT INTO blocks (blocker_id, blocked_id) VALUES (?, ?)", (sid, kid))
    c.execute("INSERT INTO reports (reporter_id, reported_id, application_id, reason, details) VALUES (?, ?, ?, 'diger', 'x')", (kid, sid, bas1))
    uygulama.bildirim_ekle(c, kid, "basvuru_kabul", {"kullanici": "Silinecek", "sehir": "Mardin"})
    uygulama.bildirim_ekle(c, sid, "yeni_mesaj", {"kullanici": "Kalan"})
    c.commit()

# --- Veri indirme ---
r = silinecek.post("/hesabim/veri-indir")
kontrol("veri indirme JSON dosyasi olarak iner", r.status_code == 200 and "attachment" in r.headers.get("Content-Disposition", ""))
paket = _json2.loads(r.get_data(as_text=True))
kontrol("indirilen dosyada kendi verisi var", paket["hesap"]["username"] == "Silinecek" and paket["hesap"]["phone"] == "+905551112233"
        and any(i["description"] == "gizli aciklama" for i in paket["ilanlarim"]) and paket["gonderdigim_mesajlar"])
ham_metin = r.get_data(as_text=True)
with uygulama.db() as c:
    sifre_ozeti = c.execute("SELECT password FROM users WHERE id = ?", (sid,)).fetchone()["password"]
kontrol("indirilen dosyada sifre ozeti yok", sifre_ozeti not in ham_metin and "tc_hash" not in ham_metin and "password" not in ham_metin)
kontrol("indirilen dosyada baskasinin e-postasi yok", "kalan@test.com" not in ham_metin)

# --- Hesap silme: korumalar ---
kontrol("onay kutusu olmadan silinmez", "onay kutusunu" in silinecek.post("/hesabim/sil", data={"password": "Sifre1234"}, follow_redirects=True).get_data(as_text=True))
kontrol("yanlis sifreyle silinmez", "Şifre hatalı" in silinecek.post("/hesabim/sil", data={"password": "Yanlis1234", "onay": "on"}, follow_redirects=True).get_data(as_text=True))
with uygulama.db() as c:
    kontrol("korumalardan sonra hesap duruyor", c.execute("SELECT 1 FROM users WHERE id = ?", (sid,)).fetchone() is not None)

# --- Hesap silme: basarili ---
r = silinecek.post("/hesabim/sil", data={"password": "Sifre1234", "onay": "on"}, follow_redirects=True)
kontrol("hesap silinince bilgi mesaji gorunur", "silindi" in r.get_data(as_text=True))
kontrol("silinen hesabin oturumu kapanir", silinecek.get("/profile").status_code == 302)
with uygulama.db() as c:
    def sayi(sql, *p):
        return c.execute(sql, p).fetchone()[0]
    kontrol("kullanici satiri silindi", sayi("SELECT COUNT(*) FROM users WHERE id = ?", sid) == 0)
    kontrol("ilanlari silindi", sayi("SELECT COUNT(*) FROM trips WHERE user_id = ?", sid) == 0)
    kontrol("iliskili basvurular silindi", sayi("SELECT COUNT(*) FROM applications WHERE id IN (?, ?)", bas1, bas2) == 0)
    kontrol("iliskili mesajlar silindi (karsi tarafinkiler dahil)", sayi("SELECT COUNT(*) FROM messages WHERE application_id IN (?, ?)", bas1, bas2) == 0)
    kontrol("iliskili degerlendirmeler silindi", sayi("SELECT COUNT(*) FROM reviews WHERE application_id IN (?, ?)", bas1, bas2) == 0)
    kontrol("engellemeler silindi", sayi("SELECT COUNT(*) FROM blocks WHERE blocker_id = ? OR blocked_id = ?", sid, sid) == 0)
    kontrol("sikayetler silindi", sayi("SELECT COUNT(*) FROM reports WHERE reporter_id = ? OR reported_id = ?", sid, sid) == 0)
    kontrol("bildirimleri silindi", sayi("SELECT COUNT(*) FROM notifications WHERE user_id = ?", sid) == 0)
    kontrol("dogrulama kodlari silindi", sayi("SELECT COUNT(*) FROM verification_codes WHERE user_id = ?", sid) == 0)
    kontrol("baskasinin hesabi ve ilani duruyor", sayi("SELECT COUNT(*) FROM users WHERE id = ?", kid) == 1 and sayi("SELECT COUNT(*) FROM trips WHERE id = ?", trip_k) == 1)
    eski_bildirim = c.execute("SELECT parametre FROM notifications WHERE user_id = ?", (kid,)).fetchall()
    kontrol("baskasinin bildiriminde eski kullanici adi kalmadi", eski_bildirim and all("Silinecek" not in x["parametre"] or "Silinmiş" in x["parametre"] for x in eski_bildirim)
            and not any('"kullanici": "Silinecek"' in x["parametre"] for x in eski_bildirim))
    kontrol("silinen veritabani artik foreign key hatasi vermiyor", c.execute("PRAGMA foreign_key_check").fetchall() == [])
kontrol("profil fotografi dosyasi diskten silindi", not (app.config["YUKLEME_KLASORU"] / foto_adi).exists())
kontrol("silinen hesapla giris yapilamaz", "hatalı" in giris(app.test_client(), "silinecek@test.com").get_data(as_text=True).lower())
yeniden = kayit(app.test_client(), "Silinecek2", "silinecek@test.com")
kontrol("ayni e-posta ile yeniden kayit olunabilir", "Silinecek2" in yeniden.get_data(as_text=True) or yeniden.status_code == 200)

# --- Cok sayida yanlis sifre ile deneme siniri ---
denen = yeni_kullanici("Deneyen", "deneyen@test.com")
sonuc = [denen.post("/hesabim/sil", data={"password": "Yanlis1234", "onay": "on"}, follow_redirects=True).get_data(as_text=True) for _ in range(7)]
kontrol("yanlis sifreyle cok deneme engellenir", "Çok fazla" in sonuc[-1])
kontrol("kilitliyken dogru sifre bile kabul edilmez", "Çok fazla" in denen.post("/hesabim/sil", data={"password": "Sifre1234", "onay": "on"}, follow_redirects=True).get_data(as_text=True))

# --- CSRF ---
app.config["WTF_CSRF_ENABLED"] = True
kontrol("CSRF jetonu olmadan hesap silme reddedilir", denen.post("/hesabim/sil", data={"password": "Sifre1234", "onay": "on"}).status_code == 400)
kontrol("CSRF jetonu olmadan veri indirme reddedilir", denen.post("/hesabim/veri-indir").status_code == 400)
app.config["WTF_CSRF_ENABLED"] = False

# --- Iki dilde hesabim sayfasi ---
for dil in ("tr", "en"):
    ist = app.test_client()
    giris(ist, "deneyen@test.com")
    ist.get(f"/dil/{dil}")
    metin = ist.get("/hesabim").get_data(as_text=True)
    kontrol(f"[{dil}] hesabim sayfasi ham anahtar gostermiyor", not re.findall(r"\b(?:hesap|gizlilik|footer|profile)\.[a-z0-9_]{3,}\b", re.sub(r"<(script|style).*?</\1>", "", metin, flags=re.S)))

# =====================================================
print("14) Ilan arama ve filtreleme")
# =====================================================
from datetime import date as _date, timedelta as _td

def gun(n):
    return (_date.today() + _td(days=n)).isoformat()

ara1 = yeni_kullanici("Ara1", "ara1@test.com")
ara2 = yeni_kullanici("Ara2", "ara2@test.com")
gozcu = yeni_kullanici("Gozcu", "gozcu@test.com")
a1, a2, gz = kullanici_id("ara1@test.com"), kullanici_id("ara2@test.com"), kullanici_id("gozcu@test.com")
with uygulama.db() as c:
    c.execute("UPDATE users SET email_verified = 1, phone_verified = 1, tc_verified = 1 WHERE id = ?", (a2,))
    c.execute("UPDATE users SET interests = 'fotograf, yuruyus' WHERE id = ?", (a1,))
    for uid, sehir, g_, aciklama in (
        (a1, "İstanbul", gun(10), "Galata kahve turu ZZKAHVE"),
        (a1, "Sivas", gun(20), "Gok medrese gezisi ZZMEDRESE"),
        (a2, "Antalya", gun(30), "Sahil plaj gunu ZZPLAJ"),
        (a2, "Sivas", gun(5), "Kale yuruyusu ZZYAKIN"),
    ):
        c.execute("INSERT INTO trips (user_id, destination, travel_date, description) VALUES (?, ?, ?, ?)", (uid, sehir, g_, aciklama))
    yakin_ilan = c.execute("SELECT id FROM trips WHERE description LIKE '%ZZYAKIN%'").fetchone()["id"]
    c.execute("INSERT INTO applications (trip_id, user_id, status) VALUES (?, ?, 'pending')", (yakin_ilan, gz))
    c.commit()

def sayfa(ist, sorgu=""):
    r = ist.get("/trips" + sorgu)
    return r.status_code, r.get_data(as_text=True)

IIIII = ("ZZKAHVE", "ZZMEDRESE", "ZZPLAJ", "ZZYAKIN")
def gorunen(metin):
    return {k for k in IIIII if k in metin}

kod, tum = sayfa(gozcu)
kontrol("filtresiz liste dort ilani da gosterir", kod == 200 and gorunen(tum) == set(IIIII))
kontrol("arama formu ve alanlar var", all(x in tum for x in ('name="q"', 'name="baslangic"', 'name="bitis"', 'name="siralama"', 'name="dogrulanmis"', 'name="yeni"')))
kontrol("giris yapmadan ilan aramasi yapilamaz", app.test_client().get("/trips?q=istanbul").status_code == 302)

# Anahtar kelime
for q in ("istanbul", "ISTANBUL", "İstanbul", "İSTANBUL", "istanbuL"):
    _, m = sayfa(gozcu, f"?q={q}")
    kontrol(f"arama harf buyuklugunu/Turkce harfleri yok sayar: {q}", gorunen(m) == {"ZZKAHVE"})
_, m = sayfa(gozcu, "?q=kahve")
kontrol("aciklamada gecen kelime bulunur", gorunen(m) == {"ZZKAHVE"})
_, m = sayfa(gozcu, "?q=ara1")
kontrol("kullanici adina gore aranir", gorunen(m) == {"ZZKAHVE", "ZZMEDRESE"})
_, m = sayfa(gozcu, "?q=fotograf")
kontrol("ilgi alanina gore aranir (ilan sahibinin ilgi alani)", gorunen(m) == {"ZZKAHVE", "ZZMEDRESE"})
_, m = sayfa(gozcu, "?q=galata+kahve")
kontrol("birden cok kelime hepsi gecmeli (VE)", gorunen(m) == {"ZZKAHVE"})
_, m = sayfa(gozcu, "?q=galata+medrese")
kontrol("kelimelerden biri yoksa sonuc yok", gorunen(m) == set() and "Bu aramaya uyan ilan bulunamadı" in m)
_, m = sayfa(gozcu, "?q=gok+medrese")
kontrol("aksansiz yazim bulur (gok = Gök)", gorunen(m) == {"ZZMEDRESE"})

# Ozel karakterler / saldiri denemeleri
for ad, q in (("yuzde isareti", "%25"), ("alt cizgi", "_"), ("tek tirnak SQL", "%27+OR+1%3D1+--"), ("SQL deneme", "%27%3B+DROP+TABLE+trips%3B--"), ("cok uzun", "a" * 500)):
    kod, m = sayfa(gozcu, f"?q={q}")
    kontrol(f"ozel girdi hata vermez: {ad}", kod == 200)
_, m = sayfa(gozcu, "?q=%25")
kontrol("% isareti joker degil, harfiyen aranir", gorunen(m) == set())
with uygulama.db() as c:
    kontrol("SQL deneme sonrasi tablo duruyor", c.execute("SELECT COUNT(*) FROM trips").fetchone()[0] >= 4)
ham_sayfa = ham(gozcu.get("/trips?q=%3Cscript%3Ealert(1)%3C%2Fscript%3E"))
kontrol("arama metni sayfada kacirilir (XSS yok)", "<script>alert(1)" not in ham_sayfa and "&lt;script&gt;" in ham_sayfa)

# Sehir
_, m = sayfa(gozcu, "?sehir=Sivas")
kontrol("sehir filtresi calisir", gorunen(m) == {"ZZMEDRESE", "ZZYAKIN"})
_, m = sayfa(gozcu, "?sehir=Yokistan")
kontrol("gecersiz sehir yok sayilir", gorunen(m) == set(IIIII))
_, m = sayfa(gozcu, "?q=kale&sehir=Sivas")
kontrol("arama ve sehir birlikte calisir", gorunen(m) == {"ZZYAKIN"})

# Tarih
_, m = sayfa(gozcu, f"?baslangic={gun(15)}&bitis={gun(25)}")
kontrol("tarih araligi calisir", gorunen(m) == {"ZZMEDRESE"})
_, m = sayfa(gozcu, f"?baslangic={gun(25)}&bitis={gun(15)}")
kontrol("ters girilen tarih araligi duzeltilir", gorunen(m) == {"ZZMEDRESE"})
_, m = sayfa(gozcu, f"?baslangic={gun(25)}")
kontrol("sadece baslangic tarihi calisir", gorunen(m) == {"ZZPLAJ"})
_, m = sayfa(gozcu, f"?bitis={gun(7)}")
kontrol("sadece bitis tarihi calisir", gorunen(m) == {"ZZYAKIN"})
kod, m = sayfa(gozcu, "?baslangic=abc&bitis=2020-13-45")
kontrol("gecersiz tarih yok sayilir", kod == 200 and gorunen(m) == set(IIIII))

# Dogrulanmis / henuz basvurmadigim
_, m = sayfa(gozcu, "?dogrulanmis=on")
kontrol("yalnizca dogrulanmis hesaplar", gorunen(m) == {"ZZPLAJ", "ZZYAKIN"})
_, m = sayfa(gozcu, "?yeni=on")
kontrol("basvurdugum ilan gizlenir", gorunen(m) == {"ZZKAHVE", "ZZMEDRESE", "ZZPLAJ"})
_, m = sayfa(gozcu, "?yeni=on&dogrulanmis=on")
kontrol("iki secenek birlikte", gorunen(m) == {"ZZPLAJ"})

# Siralama
_, m = sayfa(gozcu, "?siralama=yakin")
sira = [m.find(k) for k in ("ZZYAKIN", "ZZKAHVE", "ZZMEDRESE", "ZZPLAJ")]
kontrol("en yakin tarih once", all(x >= 0 for x in sira) and sira == sorted(sira))
_, m = sayfa(gozcu, "?siralama=uzak")
sira = [m.find(k) for k in ("ZZPLAJ", "ZZMEDRESE", "ZZKAHVE", "ZZYAKIN")]
kontrol("en uzak tarih once", all(x >= 0 for x in sira) and sira == sorted(sira))
kod, m = sayfa(gozcu, "?siralama=1%3B+DROP+TABLE+trips")
kontrol("gecersiz siralama degeri varsayilana doner", kod == 200 and gorunen(m) == set(IIIII))

# Mesajlar, engelleme, kendi ilanlarim
_, m = sayfa(gozcu, "?q=zz")
kontrol("sonuc sayisi yaziyor", "ilan bulundu" in m)
_, m = sayfa(ara1, "?q=ZZKAHVE")
kontrol("kendi ilanim acik ilanlar listesinde cikmaz (benim ilanlarim bolumunde)", "Bu aramaya uyan ilan bulunamadı" in m)
gozcu.post(f"/block/{a2}", follow_redirects=True)
_, m = sayfa(gozcu, "?q=zz")
kontrol("engellenen kullanicinin ilanlari aramada cikmaz", gorunen(m) == {"ZZKAHVE", "ZZMEDRESE"})
gozcu.post(f"/unblock/{a2}", follow_redirects=True)
_, m = sayfa(gozcu, "?q=zz")
kontrol("engel kalkinca ilanlar geri gelir", gorunen(m) == set(IIIII))

# Iki dil
for dil in ("tr", "en"):
    ist = app.test_client()
    giris(ist, "gozcu@test.com")
    ist.get(f"/dil/{dil}")
    for sorgu in ("", "?q=zz&siralama=yakin&dogrulanmis=on", "?q=yokboyleilan"):
        kod, m = sayfa(ist, sorgu)
        sizinti = [x for x in re.findall(r"\b(?:trips|filtre|common|nav|footer)\.[a-z0-9_]{3,}\b", re.sub(r"<(script|style).*?</\1>", "", m, flags=re.S))]
        kontrol(f"[{dil}] /trips{sorgu[:20]} ham anahtar yok", kod == 200 and not sizinti, str(sizinti[:3]))
en_metin = sayfa(giris_en := app.test_client(), "")[1]
ist = app.test_client(); giris(ist, "gozcu@test.com"); ist.get("/dil/en")
kontrol("Ingilizce arama etiketleri gorunur", "Search requests" in sayfa(ist, "?q=zz")[1] and "requests found" in sayfa(ist, "?q=zz")[1])

# =====================================================
print("15) Ilan duzenleme, basvuru geri cekme, gezi iptali, oturum kapatma")
# =====================================================
from datetime import date as _d15

def bildirim_sayisi(kid, tur):
    with uygulama.db() as c:
        return c.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND tur = ?", (kid, tur)).fetchone()[0]

def ilan_satiri(tid):
    with uygulama.db() as c:
        return c.execute("SELECT * FROM trips WHERE id = ?", (tid,)).fetchone()

def basvuru_satiri(bid):
    with uygulama.db() as c:
        return c.execute("SELECT * FROM applications WHERE id = ?", (bid,)).fetchone()

def metin(r):
    return r.get_data(as_text=True)

sahip = yeni_kullanici("Sahip15", "sahip15@test.com")
b1 = yeni_kullanici("Basvuran15a", "basvuran15a@test.com")
b2 = yeni_kullanici("Basvuran15b", "basvuran15b@test.com")
disaridan = yeni_kullanici("Disari15", "disari15@test.com")
sid, b1id, b2id = (kullanici_id(e) for e in ("sahip15@test.com", "basvuran15a@test.com", "basvuran15b@test.com"))

sahip.post("/trips", data={"destination": "Sivas", "travel_date": "2099-05-05", "description": "ilk aciklama"})
with uygulama.db() as c:
    tid = c.execute("SELECT id FROM trips WHERE user_id = ?", (sid,)).fetchone()["id"]

# --- Ilan duzenleme ---
r = sahip.get(f"/trips/{tid}/edit")
kontrol("duzenleme sayfasi acilir ve mevcut degerler dolu", r.status_code == 200 and "2099-05-05" in metin(r) and "ilk aciklama" in metin(r))
kontrol("kendi ilanlarim listesinde Duzenle baglantisi var", f"/trips/{tid}/edit" in metin(sahip.get("/trips")))
kontrol("baskasinin ilanini duzenleme sayfasi acilmaz", disaridan.get(f"/trips/{tid}/edit").status_code == 302)
disaridan.post(f"/trips/{tid}/edit", data={"destination": "Ankara", "travel_date": "2099-06-06", "description": "hack"})
kontrol("baskasi ilani degistiremez", ilan_satiri(tid)["destination"] == "Sivas")
kontrol("giris yapmayan duzenleyemez", app.test_client().get(f"/trips/{tid}/edit").status_code == 302)
kontrol("olmayan ilan duzenleme", sahip.get("/trips/999999/edit").status_code == 302)

b1.post(f"/apply/{tid}", data={"note": "ben gelirim"})
b2.post(f"/apply/{tid}", data={"note": "ben de"})
with uygulama.db() as c:
    a1 = c.execute("SELECT id FROM applications WHERE user_id = ?", (b1id,)).fetchone()["id"]
    a2 = c.execute("SELECT id FROM applications WHERE user_id = ?", (b2id,)).fetchone()["id"]

for ad, veri_, beklenen in [
    ("gecersiz sehir", {"destination": "Atlantis", "travel_date": "2099-06-06", "description": ""}, "geçerli bir şehir"),
    ("gecmis tarih", {"destination": "Ankara", "travel_date": "2020-01-01", "description": ""}, "Geçmiş bir tarih"),
    ("IBAN iceren aciklama", {"destination": "Ankara", "travel_date": "2099-06-06", "description": "TR33 0006 1005 1978 6457 8413 26"}, "IBAN"),
    ("bos alanlar", {"destination": "", "travel_date": "", "description": ""}, "Şehir"),
]:
    r = sahip.post(f"/trips/{tid}/edit", data=veri_, follow_redirects=True)
    kontrol(f"duzenleme: {ad} reddedilir", beklenen in metin(r), beklenen)
    kontrol(f"duzenleme: {ad} ilani degistirmez", ilan_satiri(tid)["destination"] == "Sivas" and ilan_satiri(tid)["travel_date"] == "2099-05-05")
r = sahip.post(f"/trips/{tid}/edit", data={"destination": "Atlantis", "travel_date": "2099-06-06", "description": "yazdigim"})
kontrol("hatali gonderimde yazilan metin forma geri doner", "yazdigim" in metin(r))

# Sadece aciklama degisirse bildirim gitmez
sahip.post(f"/trips/{tid}/edit", data={"destination": "Sivas", "travel_date": "2099-05-05", "description": "yeni aciklama <b>x</b>"})
kontrol("aciklama guncellendi", ilan_satiri(tid)["description"] == "yeni aciklama <b>x</b>")
kontrol("sadece aciklama degisince bildirim yok", bildirim_sayisi(b1id, "ilan_guncellendi") == 0)
kontrol("aciklamadaki HTML kacislanir", "<b>x</b>" not in ham(sahip.get(f"/trips/{tid}/edit")) and "&lt;b&gt;x&lt;/b&gt;" in ham(sahip.get(f"/trips/{tid}/edit")))

# Sehir/tarih degisince bekleyenlere bildirim
r = sahip.post(f"/trips/{tid}/edit", data={"destination": "Ankara", "travel_date": "2099-07-07", "description": "yeni"}, follow_redirects=True)
kontrol("duzenleme basarili mesaji", "İlan güncellendi" in metin(r))
t = ilan_satiri(tid)
kontrol("sehir ve tarih guncellendi", t["destination"] == "Ankara" and t["travel_date"] == "2099-07-07")
kontrol("bekleyen basvuranlara bildirim gitti", bildirim_sayisi(b1id, "ilan_guncellendi") == 1 and bildirim_sayisi(b2id, "ilan_guncellendi") == 1)
kontrol("bildirim sayfasinda metin gorunur", "güncelledi" in metin(b1.get("/notifications")))
kontrol("ilan sahibine bildirim gitmez", bildirim_sayisi(sid, "ilan_guncellendi") == 0)

# --- Basvuruyu geri cekme ---
kontrol("bekleyen basvuruda 'geri cek' dugmesi var", f"/application/{a1}/withdraw" in metin(b1.get("/my-applications")))
b2.post(f"/application/{a1}/withdraw")
kontrol("baskasi baskasinin basvurusunu geri cekemez", basvuru_satiri(a1) is not None)
disaridan.post(f"/application/{a1}/withdraw")
kontrol("ilgisiz kullanici geri cekemez", basvuru_satiri(a1) is not None)
sahip.post(f"/application/{a1}/withdraw")
kontrol("ilan sahibi basvuruyu 'geri cek' ile silemez", basvuru_satiri(a1) is not None)
app.test_client().post(f"/application/{a1}/withdraw")
kontrol("giris yapmayan geri cekemez", basvuru_satiri(a1) is not None)
r = b1.post(f"/application/{a1}/withdraw", follow_redirects=True)
kontrol("geri cekme basarili mesaji", "geri çekildi" in metin(r))
kontrol("basvuru silindi", basvuru_satiri(a1) is None)
kontrol("ilan sahibine bildirim gitti", bildirim_sayisi(sid, "basvuru_geri_cekildi") == 1)
kontrol("bildirim metni gorunur", "geri çekti" in metin(sahip.get("/notifications")))
kontrol("olmayan basvuru geri cekme", b1.post("/application/999999/withdraw").status_code == 302)
b1.post(f"/apply/{tid}", data={"note": "tekrar"})
with uygulama.db() as c:
    a1 = c.execute("SELECT id FROM applications WHERE user_id = ? AND trip_id = ?", (b1id, tid)).fetchone()["id"]
kontrol("geri cekince ayni ilana tekrar basvurulabilir", basvuru_satiri(a1)["status"] == "pending")

# Kabul edilmis basvuru geri cekilemez; kabul varken ilan duzenlenemez
sahip.post(f"/application/{a2}/accept")
b2.post(f"/application/{a2}/withdraw")
kontrol("kabul edilmis basvuru geri cekilemez", basvuru_satiri(a2)["status"] == "accepted")
r = sahip.post(f"/trips/{tid}/edit", data={"destination": "Izmir", "travel_date": "2099-08-08", "description": "x"}, follow_redirects=True)
kontrol("kabul varken ilan duzenlenemez", "düzenlenemez" in metin(r) and ilan_satiri(tid)["destination"] == "Ankara")
kontrol("kabul varken duzenleme sayfasi acilmaz", sahip.get(f"/trips/{tid}/edit").status_code == 302)

# --- Gezi iptali ---
kontrol("kabul edilmis gezide 'iptal' dugmesi sohbet sayfasinda", f"/application/{a2}/cancel" in metin(sahip.get(f"/messages/{a2}")))
kontrol("iptal dugmesi basvurularimda", f"/application/{a2}/cancel" in metin(b2.get("/my-applications")))
kontrol("iptal dugmesi gelen basvurularda", f"/application/{a2}/cancel" in metin(sahip.get("/applications")))
disaridan.post(f"/application/{a2}/cancel")
kontrol("ilgisiz kullanici iptal edemez", basvuru_satiri(a2)["status"] == "accepted")
app.test_client().post(f"/application/{a2}/cancel")
kontrol("giris yapmayan iptal edemez", basvuru_satiri(a2)["status"] == "accepted")
b1.post(f"/application/{a2}/cancel")
kontrol("baska basvuran iptal edemez", basvuru_satiri(a2)["status"] == "accepted")
kontrol("bekleyen basvuru iptal edilemez (geri cekilir)", (b1.post(f"/application/{a1}/cancel"), basvuru_satiri(a1)["status"])[1] == "pending")
r = b2.post(f"/application/{a2}/cancel", follow_redirects=True)
kontrol("iptal basarili mesaji", "iptal edildi" in metin(r))
kontrol("durum iptal oldu", basvuru_satiri(a2)["status"] == "cancelled")
kontrol("karsi tarafa bildirim gitti", bildirim_sayisi(sid, "gezi_iptal") == 1 and bildirim_sayisi(b2id, "gezi_iptal") == 0)
kontrol("iptal bildirimi gorunur", "iptal etti" in metin(sahip.get("/notifications")))
kontrol("iptal edilen gezinin sohbeti kapanir", "iptal edilmiş" in metin(sahip.get(f"/messages/{a2}", follow_redirects=True)))
b2.post(f"/messages/{a2}", data={"message": "merhaba"})
with uygulama.db() as c:
    mesaj_adedi = c.execute("SELECT COUNT(*) FROM messages WHERE application_id = ?", (a2,)).fetchone()[0]
kontrol("iptal edilen sohbete mesaj gonderilemez", mesaj_adedi == 0)
kontrol("sohbet listesinde iptal edilen gezi yok", f"/messages/{a2}" not in metin(sahip.get("/chats")))
kontrol("iptal edilmis gezi tekrar iptal edilemez", (sahip.post(f"/application/{a2}/cancel"), bildirim_sayisi(b2id, "gezi_iptal"))[1] == 0)
kontrol("iptal edilen gezi tamamlanamaz", (sahip.post(f"/application/{a2}/complete"), basvuru_satiri(a2)["status"])[1] == "cancelled")
kontrol("basvurularimda iptal durumu yaziyor", "İptal edildi" in metin(b2.get("/my-applications")) and "Bu gezi iptal edildi" in metin(b2.get("/my-applications")))
kontrol("gelen basvurularda iptal durumu yaziyor", "Bu gezi iptal edildi" in metin(sahip.get("/applications")))
kontrol("iptal edilmis basvuru geri cekilemez", (b2.post(f"/application/{a2}/withdraw"), basvuru_satiri(a2) is not None)[1])
kontrol("iptalden sonra ilan yeniden duzenlenebilir", sahip.get(f"/trips/{tid}/edit").status_code == 200)

# Tamamlanmis gezi iptal edilemez
sahip.post(f"/application/{a1}/accept")
b1.post(f"/application/{a1}/complete")
kontrol("gezi tamamlandi", basvuru_satiri(a1)["status"] == "completed")
sahip.post(f"/application/{a1}/cancel"); b1.post(f"/application/{a1}/cancel")
kontrol("tamamlanmis gezi iptal edilemez", basvuru_satiri(a1)["status"] == "completed")
kontrol("tamamlanmis gezide iptal dugmesi yok", "/cancel" not in metin(sahip.get(f"/messages/{a1}")))

# Iki dilde sayfalar, ham anahtar sizintisi yok
sahip.post("/trips", data={"destination": "İzmir", "travel_date": "2099-09-09", "description": "ikinci"})
with uygulama.db() as c:
    tid2 = c.execute("SELECT id FROM trips WHERE user_id = ? ORDER BY id DESC LIMIT 1", (sid,)).fetchone()["id"]
for dil in ("tr", "en"):
    for ist, yol in ((sahip, f"/trips/{tid2}/edit"), (b2, "/my-applications"), (sahip, "/applications"), (sahip, "/notifications"), (sahip, "/trips")):
        ist.get(f"/dil/{dil}")
        r = ist.get(yol)
        sizinti = re.findall(r"\b(?:trips|apps|durum|flash|bildirim)\.[a-z0-9_]{3,}\b", re.sub(r"<(script|style).*?</\1>", "", metin(r), flags=re.S))
        kontrol(f"[{dil}] {yol} ham anahtar yok", r.status_code == 200 and not sizinti, str(sizinti[:3]))
    ist.get("/dil/tr")

# --- Sifre degisince diger oturumlar kapanir ---
oturum_a = yeni_kullanici("Oturum15", "oturum15@test.com", sifre="Eski12345")
oturum_b = app.test_client(); giris(oturum_b, "oturum15@test.com", "Eski12345")
kontrol("iki ayri cihazda da oturum acik", oturum_a.get("/trips").status_code == 200 and oturum_b.get("/trips").status_code == 200)
sifirlama_siniri_temizle("oturum15@test.com")
r = app.test_client().post("/sifremi-unuttum", data={"email": "oturum15@test.com"}, follow_redirects=True)
ist = app.test_client()
sifirlama_siniri_temizle("oturum15@test.com")
r = ist.post("/sifremi-unuttum", data={"email": "oturum15@test.com"}, follow_redirects=True)
kod = sifirlama_kodu(r)
ist.post("/sifre-sifirla", data={"kod": kod, "password": "Yeni12345", "password2": "Yeni12345"}, follow_redirects=True)
kontrol("sifre degisince diger cihazdaki oturum kapanir", oturum_a.get("/trips").status_code == 302 and oturum_b.get("/trips").status_code == 302)
kontrol("yeni sifreyle giris yapilir ve oturum calisir", "Hoş geldin" in giris(app.test_client(), "oturum15@test.com", "Yeni12345").get_data(as_text=True))
yeni_cihaz = app.test_client(); giris(yeni_cihaz, "oturum15@test.com", "Yeni12345")
kontrol("yeni oturum sifre degisikligine ragmen acik kalir", yeni_cihaz.get("/trips").status_code == 200 and yeni_cihaz.get("/trips").status_code == 200)

print()
print(f"SONUC: {GECTI} basarili, {KALDI} basarisiz")
sys.exit(1 if KALDI else 0)