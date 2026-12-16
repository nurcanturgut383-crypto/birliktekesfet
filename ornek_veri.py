"""
Sunum icin KURGUSAL ornek veriler olusturur (gercek kisi degildir).

Calistirma:   python ornek_veri.py
Hepsinin sifresi:  Demo1234

Olusturulanlar:
  ayse@demo.com    Ayşe   (gezgin, Ankara)     -> Istanbul ve Sivas ilanlari
  mehmet@demo.com  Mehmet (rehber, Istanbul)   -> Ayse'nin Istanbul gezisi KABUL edildi (sohbet var)
  zeynep@demo.com  Zeynep (rehber, Sivas)      -> Can'in Sivas ilanina BEKLEYEN basvuru
  can@demo.com     Can    (gezgin, Izmir)      -> Sivas ilani; ayrica gecmiste tamamlanmis bir gezi (puanli)

Demo avatarlari renkli bas harf resimleridir; gercek kullanicilar yuz fotografi yukler.
Sunumdan sonra bu hesaplari silmek icin instance/birlikte_kesfet.db dosyasini silmeniz yeterlidir.
"""

import uuid
from datetime import date, timedelta

from PIL import Image, ImageDraw, ImageFont
from werkzeug.security import generate_password_hash

import app as uygulama

SIFRE = "Demo1234"
RENKLER = [(10, 126, 140), (217, 119, 6), (124, 58, 237), (22, 163, 74)]


def avatar_olustur(harf, renk):
    boyut = 400
    resim = Image.new("RGB", (boyut, boyut), renk)
    cizim = ImageDraw.Draw(resim)
    yazi = ImageFont.load_default(size=220)
    kutu = cizim.textbbox((0, 0), harf, font=yazi)
    x = (boyut - (kutu[2] - kutu[0])) / 2 - kutu[0]
    y = (boyut - (kutu[3] - kutu[1])) / 2 - kutu[1]
    cizim.text((x, y), harf, fill=(255, 255, 255), font=yazi)
    ad = uuid.uuid4().hex + ".jpg"
    klasor = uygulama.app.config["YUKLEME_KLASORU"]
    klasor.mkdir(parents=True, exist_ok=True)
    resim.save(klasor / ad, "JPEG", quality=88)
    return ad


def gun(fark):
    return (date.today() + timedelta(days=fark)).isoformat()


def kullanici_ekle(conn, no, ad, eposta, yas, sehir, ilgi, diller, bio):
    var = conn.execute("SELECT id FROM users WHERE email = ?", (eposta,)).fetchone()
    if var:
        return var["id"]
    imlec = conn.execute(
        """
        INSERT INTO users (username, email, password, age, city, interests, languages, bio,
                           photo, email_verified, phone, phone_verified, tc_hash, tc_verified)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 1, ?, 1)
        """,
        (ad, eposta, generate_password_hash(SIFRE), yas, sehir, ilgi, diller, bio,
         avatar_olustur(ad[0], RENKLER[no]), f"+9050000000{no:02d}", f"demo-tc-ozeti-{no}"),
    )
    return imlec.lastrowid


def main():
    uygulama.create_database()
    with uygulama.db() as conn:
        ayse = kullanici_ekle(conn, 0, "Ayşe", "ayse@demo.com", 24, "Ankara",
                              "tarih, fotoğraf, yemek", "Türkçe, İngilizce",
                              "Yeni şehirleri yerel birinin gözünden görmeyi severim.")
        mehmet = kullanici_ekle(conn, 1, "Mehmet", "mehmet@demo.com", 29, "İstanbul",
                                "tarih, yürüyüş, kahve", "Türkçe, İngilizce",
                                "İstanbul'da doğup büyüdüm; şehrin sokaklarını çok iyi bilirim.")
        zeynep = kullanici_ekle(conn, 2, "Zeynep", "zeynep@demo.com", 27, "Sivas",
                                "tarih, doğa, yemek", "Türkçe, Almanca",
                                "Sivas'ı ve Selçuklu eserlerini tanıtmaktan keyif alırım.")
        can = kullanici_ekle(conn, 3, "Can", "can@demo.com", 31, "İzmir",
                             "müzik, doğa, fotoğraf", "Türkçe, İngilizce",
                             "Gezmeyi ve yeni insanlarla tanışmayı severim.")

        if conn.execute("SELECT COUNT(*) FROM trips").fetchone()[0] == 0:
            # 1) Ayse -> Istanbul, Mehmet basvurdu ve KABUL edildi (sohbet var)
            t1 = conn.execute("INSERT INTO trips (user_id, destination, travel_date, description) VALUES (?,?,?,?)",
                              (ayse, "İstanbul", gun(14), "Tarihi yarımadayı ve Boğaz'ı gezmek, simit-çay molası vermek istiyorum.")).lastrowid
            a1 = conn.execute("INSERT INTO applications (trip_id, user_id, status, note) VALUES (?,?,?,?)",
                              (t1, mehmet, "accepted", "Merhaba! Tarihi Yarımada'yı bütün gün gezdirebilirim.")).lastrowid
            for gonderen, metin in [
                (mehmet, "Merhaba Ayşe! İstanbul'a hoş geldin, nereden başlamak istersin?"),
                (ayse, "Merhaba Mehmet! Sultanahmet'ten başlayıp Kapalıçarşı'ya gitmeyi düşünüyorum."),
                (mehmet, "📍 Buluşma noktası önerisi: Sultanahmet Camii"),
            ]:
                conn.execute("INSERT INTO messages (application_id, sender_id, message) VALUES (?,?,?)", (a1, gonderen, metin))
            uygulama.bildirim_ekle(conn, mehmet, "basvuru_kabul", {"kullanici": "Ayşe", "sehir": "İstanbul"}, f"/messages/{a1}")

            # 2) Can -> Sivas, Zeynep'ten BEKLEYEN basvuru
            t2 = conn.execute("INSERT INTO trips (user_id, destination, travel_date, description) VALUES (?,?,?,?)",
                              (can, "Sivas", gun(21), "Selçuklu medreselerini görmek ve Sivas köftesi denemek istiyorum.")).lastrowid
            conn.execute("INSERT INTO applications (trip_id, user_id, status, note) VALUES (?,?,?,?)",
                         (t2, zeynep, "pending", "Merhaba Can! Medreseleri birlikte gezelim, köfteyi de ben ısmarlamayayım ama yerini göstereyim :)"))
            uygulama.bildirim_ekle(conn, can, "basvuru_geldi", {"kullanici": "Zeynep", "sehir": "Sivas"}, "/applications")

            # 3) Ayse -> Sivas (basvuru yok: basvuru akisini denemek icin)
            conn.execute("INSERT INTO trips (user_id, destination, travel_date, description) VALUES (?,?,?,?)",
                         (ayse, "Sivas", gun(30), "Divriği Ulu Camii ve Kangal'ı görmek istiyorum."))

            # 4) Gecmiste tamamlanmis gezi: Can (gezgin) - Mehmet (rehber), karsilikli puan
            t3 = conn.execute("INSERT INTO trips (user_id, destination, travel_date, description) VALUES (?,?,?,?)",
                              (can, "İstanbul", gun(-30), "Boğaz kıyısında yürüyüş.")).lastrowid
            a3 = conn.execute("INSERT INTO applications (trip_id, user_id, status, completed_at) VALUES (?,?,?,datetime('now'))",
                              (t3, mehmet, "completed")).lastrowid
            conn.execute("INSERT INTO reviews (application_id, reviewer_id, reviewee_id, rating, comment) VALUES (?,?,?,?,?)",
                         (a3, can, mehmet, 5, "Şehri çok iyi tanıyor, harika bir gün geçirdik."))
            conn.execute("INSERT INTO reviews (application_id, reviewer_id, reviewee_id, rating, comment) VALUES (?,?,?,?,?)",
                         (a3, mehmet, can, 4, "Keyifli ve saygılı bir gezgindi."))

        conn.commit()

    print("Örnek veriler hazır. Giriş: ayse@demo.com / mehmet@demo.com / zeynep@demo.com / can@demo.com")
    print(f"Şifre (hepsi için): {SIFRE}")


if __name__ == "__main__":
    main()
