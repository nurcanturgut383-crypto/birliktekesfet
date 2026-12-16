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


def kayit(istemci, ad, eposta, sifre="Sifre1234", foto=YUZLU, dosya_adi="f.jpg", kvkk=True):
    veri = {"username": ad, "email": eposta, "password": sifre,
            "photo": (io.BytesIO(foto), dosya_adi)}
    if kvkk:
        veri["kvkk"] = "on"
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
kontrol("Ingilizce ana sayfa", "New cities, new people" in html_en)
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
r = k.post("/register", data={"username": "Ali", "email": "ali@test.com", "password": "Sifre1234", "kvkk": "on"},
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

print()
print(f"SONUC: {GECTI} basarili, {KALDI} basarisiz")
sys.exit(1 if KALDI else 0)
