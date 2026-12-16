"""
Birlikte Kesfet - Yerel insanlarla yeni sehirleri birlikte kesfetme platformu
Programlama Dilleri dersi donem projesi

Dosya duzeni:
  app.py                  -> sayfalar (rotalar) ve veritabani
  config.py, .env         -> ayarlar
  veri.py                 -> iller, gezi rotalari, bulusma noktalari
  diller.py               -> Turkce / Ingilizce metinler
  iletisim.py             -> e-posta / SMS gonderimi
  guvenlik/               -> oturum, icerik denetimi, dogrulama, fotograf
  templates/, static/     -> sayfalar ve tasarim
"""

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from functools import wraps
from urllib.parse import urlparse

from flask import (
    Flask, Response, abort, flash, g, redirect, render_template, request, session, url_for,
)
from flask_wtf.csrf import CSRFError
from werkzeug.security import check_password_hash, generate_password_hash

import diller
import ikonlar
import veri
from config import Config
from extensions import eklentileri_baslat
from guvenlik.dogrulama import (
    kod_dogru_mu, kod_ozeti, kod_uret, tc_kimlik_gecerli_mi, tc_ozeti,
    telefon_maskele, telefon_normalize,
)
from guvenlik.foto import YUZ_KONTROLU_VAR, fotografi_sil, profil_fotografi_kaydet
from guvenlik.icerik_denetimi import icerik_denetle
from guvenlik.oturum_guvenligi import (
    basarisiz_giris_kaydet, giris_engelli_mi, giris_temizle,
    oturum_guvenligini_yapilandir, yeni_oturum_baslat,
)
from iletisim import eposta_gonder, sms_gonder


# --------------------------------------------------
# UYGULAMA AYARLARI
# --------------------------------------------------

app = Flask(__name__)
app.config.from_object(Config)

if not app.config.get("SECRET_KEY"):
    raise RuntimeError(
        "SECRET_KEY bulunamadi. Ana proje klasorundeki .env dosyasini kontrol edin."
    )

app.config["VERITABANI_YOLU"].parent.mkdir(parents=True, exist_ok=True)
app.config["YUKLEME_KLASORU"].mkdir(parents=True, exist_ok=True)

eklentileri_baslat(app)
oturum_guvenligini_yapilandir(app)

# Durum degerleri
DURUM_BEKLEMEDE = "pending"
DURUM_KABUL = "accepted"
DURUM_RED = "rejected"
DURUM_TAMAMLANDI = "completed"
DURUM_IPTAL = "cancelled"

SIKAYET_NEDENLERI = [
    "taciz", "sahte_profil", "uygunsuz_icerik", "dolandiricilik",
    "guvensiz_davranis", "diger",
]


# --------------------------------------------------
# VERITABANI BAGLANTISI
# --------------------------------------------------

def get_db_connection():
    veritabani_yolu = app.config["VERITABANI_YOLU"]

    conn = sqlite3.connect(str(veritabani_yolu), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


@contextmanager
def db():
    """with db() as conn:  -> is bitince baglanti otomatik kapanir."""
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()


# --------------------------------------------------
# VERITABANI TABLOLARI
# --------------------------------------------------

def _sutun_ekle(conn, tablo, sutun, tanim):
    mevcut = {r["name"] for r in conn.execute(f"PRAGMA table_info({tablo})").fetchall()}
    if sutun not in mevcut:
        conn.execute(f"ALTER TABLE {tablo} ADD COLUMN {sutun} {tanim}")


def create_database():
    conn = get_db_connection()

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS trips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                destination TEXT NOT NULL,
                travel_date TEXT NOT NULL,
                description TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trip_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (trip_id, user_id),
                FOREIGN KEY (trip_id) REFERENCES trips(id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id INTEGER NOT NULL,
                sender_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (application_id) REFERENCES applications(id),
                FOREIGN KEY (sender_id) REFERENCES users(id)
            )
        """)

        # --- Yeni tablolar ---

        conn.execute("""
            CREATE TABLE IF NOT EXISTS blocks (
                blocker_id INTEGER NOT NULL,
                blocked_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (blocker_id, blocked_id),
                FOREIGN KEY (blocker_id) REFERENCES users(id),
                FOREIGN KEY (blocked_id) REFERENCES users(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id INTEGER NOT NULL,
                reviewer_id INTEGER NOT NULL,
                reviewee_id INTEGER NOT NULL,
                rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                comment TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (application_id, reviewer_id),
                FOREIGN KEY (application_id) REFERENCES applications(id),
                FOREIGN KEY (reviewer_id) REFERENCES users(id),
                FOREIGN KEY (reviewee_id) REFERENCES users(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                tur TEXT NOT NULL,
                parametre TEXT,
                baglanti TEXT,
                okundu INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reporter_id INTEGER NOT NULL,
                reported_id INTEGER NOT NULL,
                application_id INTEGER,
                reason TEXT NOT NULL,
                details TEXT,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (reporter_id) REFERENCES users(id),
                FOREIGN KEY (reported_id) REFERENCES users(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS verification_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                tur TEXT NOT NULL,
                hedef TEXT,
                kod_ozeti TEXT NOT NULL,
                bitis TEXT NOT NULL,
                deneme INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # --- Eski veritabanlarini yeni surume tasi ---

        for sutun, tanim in {
            "age": "INTEGER",
            "city": "TEXT",
            "interests": "TEXT",
            "languages": "TEXT",
            "bio": "TEXT",
            "photo": "TEXT",
            "email_verified": "INTEGER NOT NULL DEFAULT 0",
            "phone": "TEXT",
            "phone_verified": "INTEGER NOT NULL DEFAULT 0",
            "tc_hash": "TEXT",
            "tc_verified": "INTEGER NOT NULL DEFAULT 0",
            "is_suspended": "INTEGER NOT NULL DEFAULT 0",
            "oturum_surumu": "INTEGER NOT NULL DEFAULT 0",
        }.items():
            _sutun_ekle(conn, "users", sutun, tanim)

        _sutun_ekle(conn, "applications", "note", "TEXT")
        _sutun_ekle(conn, "applications", "completed_at", "TEXT")

        # Ayni TC ozeti ve ayni dogrulanmis telefon iki hesapta kullanilamaz
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_tc "
            "ON users(tc_hash) WHERE tc_hash IS NOT NULL"
        )
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_telefon "
            "ON users(phone) WHERE phone_verified = 1"
        )

        conn.commit()

    finally:
        conn.close()


# --------------------------------------------------
# YARDIMCI FONKSIYONLAR
# --------------------------------------------------

def bildir(anahtar, kategori="info", *parametreler):
    """Ceviri anahtarini flash mesaji olarak gonderir (dil sayfada secilir)."""
    flash("|".join([anahtar, *[str(p) for p in parametreler]]), kategori)


def bugun():
    return date.today().isoformat()


def kullanici_alanlari(alias, on_ek=""):
    """SQL'de bir kullanicinin herkese acik alanlarini + puan ortalamasini getirir."""
    sutunlar = [
        "id", "username", "age", "city", "interests", "languages", "bio", "photo",
        "email_verified", "phone_verified", "tc_verified",
    ]
    parcalar = [f"{alias}.{s} AS {on_ek}{s}" for s in sutunlar]
    parcalar.append(
        f"(SELECT ROUND(AVG(rating), 1) FROM reviews "
        f"WHERE reviewee_id = {alias}.id) AS {on_ek}avg_rating"
    )
    parcalar.append(
        f"(SELECT COUNT(*) FROM reviews "
        f"WHERE reviewee_id = {alias}.id) AS {on_ek}review_count"
    )
    return ", ".join(parcalar)


def engelli_mi(conn, a, b):
    """a ile b arasinda (herhangi bir yonde) engel var mi?"""
    return conn.execute(
        """
        SELECT 1 FROM blocks
        WHERE (blocker_id = ? AND blocked_id = ?)
           OR (blocker_id = ? AND blocked_id = ?)
        """,
        (a, b, b, a),
    ).fetchone() is not None


def engelli_kimlikler(conn, kullanici_id):
    """Bu kullanicinin engelledigi veya onu engelleyen kisilerin id kumesi."""
    satirlar = conn.execute(
        """
        SELECT blocked_id AS kim FROM blocks WHERE blocker_id = ?
        UNION
        SELECT blocker_id AS kim FROM blocks WHERE blocked_id = ?
        """,
        (kullanici_id, kullanici_id),
    ).fetchall()
    return {r["kim"] for r in satirlar}


def engel_filtresi(alan):
    """SQL parcasi: alan=kullanici id. 2 adet '?' icerir (ikisi de benim id'm)."""
    return (
        "NOT EXISTS (SELECT 1 FROM blocks bl WHERE "
        f"(bl.blocker_id = ? AND bl.blocked_id = {alan}) OR "
        f"(bl.blocker_id = {alan} AND bl.blocked_id = ?))"
    )


def bildirim_ekle(conn, kullanici_id, tur, parametre=None, baglanti=None, tekil=False):
    if tekil:
        var = conn.execute(
            "SELECT 1 FROM notifications "
            "WHERE user_id = ? AND tur = ? AND baglanti = ? AND okundu = 0",
            (kullanici_id, tur, baglanti),
        ).fetchone()
        if var:
            return
    conn.execute(
        "INSERT INTO notifications (user_id, tur, parametre, baglanti) VALUES (?, ?, ?, ?)",
        (kullanici_id, tur, json.dumps(parametre or {}, ensure_ascii=False), baglanti),
    )


def sifre_yeterli_mi(sifre):
    return (
        8 <= len(sifre) <= 128
        and re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]", sifre) is not None
        and re.search(r"\d", sifre) is not None
    )


def eposta_gecerli_mi(eposta):
    return len(eposta) <= 120 and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", eposta) is not None


def basvuru_getir(conn, application_id):
    return conn.execute(
        """
        SELECT
            applications.*,
            trips.user_id AS owner_id,
            trips.destination,
            trips.travel_date,
            applicant.username AS applicant_username,
            owner.username AS owner_username
        FROM applications
        JOIN trips ON applications.trip_id = trips.id
        JOIN users AS applicant ON applications.user_id = applicant.id
        JOIN users AS owner ON trips.user_id = owner.id
        WHERE applications.id = ?
        """,
        (application_id,),
    ).fetchone()


def katilimci_mi(basvuru, kullanici_id):
    return kullanici_id in (basvuru["owner_id"], basvuru["user_id"])


def karsi_taraf_id(basvuru, kullanici_id):
    return basvuru["user_id"] if kullanici_id == basvuru["owner_id"] else basvuru["owner_id"]


# --------------------------------------------------
# OTURUM, DIL VE SABLON YARDIMCILARI
# --------------------------------------------------

@app.before_request
def kullaniciyi_yukle():
    g.user = None
    g.okunmamis = 0
    g.admin = False

    if request.endpoint == "static":
        return

    kullanici_id = session.get("user_id")
    if not kullanici_id:
        return

    with db() as conn:
        kullanici = conn.execute(
            "SELECT * FROM users WHERE id = ?", (kullanici_id,)
        ).fetchone()

        # Sifre degistirilince "oturum_surumu" artar; eski surumle acik kalan oturumlar kapanir
        if (kullanici is None or kullanici["is_suspended"]
                or session.get("sv", 0) != kullanici["oturum_surumu"]):
            dil = session.get("lang")
            session.clear()
            if dil:
                session["lang"] = dil
            return

        g.user = kullanici
        g.okunmamis = conn.execute(
            "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND okundu = 0",
            (kullanici_id,),
        ).fetchone()[0]

    g.admin = (
        kullanici["email"] in app.config["ADMIN_EMAILS"]
        and bool(kullanici["email_verified"])
    )


# Sablonlarda {{ ikon('pin') }} seklinde kullanilan SVG ikonlar (ikonlar.py)
app.jinja_env.globals["ikon"] = ikonlar.ikon


@app.context_processor
def sablon_degiskenleri():
    def bildirim_metni(satir):
        try:
            parametre = json.loads(satir["parametre"] or "{}")
        except ValueError:
            parametre = {}
        return diller.cevir("bildirim." + satir["tur"], **parametre)

    return {
        "t": diller.cevir,
        "yerel": diller.yerel,
        "dil": diller.mevcut_dil(),
        "iller": veri.ILLER,
        "bildirim_metni": bildirim_metni,
        "demo_modu": app.config["DEMO_MODE"],
        "bugun": bugun(),
    }


@app.template_filter("tarih")
def tarih_filtresi(deger):
    if not deger:
        return ""
    try:
        if len(deger) > 10:
            return datetime.strptime(deger[:16], "%Y-%m-%d %H:%M").strftime("%d.%m.%Y %H:%M")
        return datetime.strptime(deger, "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return deger


@app.template_filter("liste")
def liste_filtresi(deger):
    """'muze, yemek, doga' -> ['muze', 'yemek', 'doga']"""
    return [p.strip() for p in (deger or "").split(",") if p.strip()]


def giris_gerekli(f):
    @wraps(f)
    def sarmal(*args, **kwargs):
        if g.user is None:
            bildir("flash.giris_gerekli", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return sarmal


def foto_gerekli(f):
    """Profil fotografi olmayan hesap etkilesim (ilan, basvuru, mesaj) yapamaz."""
    @wraps(f)
    def sarmal(*args, **kwargs):
        if g.user is not None and not g.user["photo"]:
            bildir("flash.foto_gerekli", "warning")
            return redirect(url_for("edit_profile"))
        return f(*args, **kwargs)
    return sarmal


def yonetici_gerekli(f):
    @wraps(f)
    def sarmal(*args, **kwargs):
        if g.user is None or not g.admin:
            abort(404)
        return f(*args, **kwargs)
    return sarmal


@app.route("/dil/<kod>")
def dil_degistir(kod):
    if kod in diller.DESTEKLENEN:
        session["lang"] = kod

    onceki = request.referrer
    if onceki:
        parca = urlparse(onceki)
        # Sadece ayni siteye ve guvenli bir yola yonlendir (open redirect korumasi)
        if (
            parca.netloc == request.host
            and parca.path.startswith("/")
            and not parca.path.startswith("//")
        ):
            return redirect(parca.path + ("?" + parca.query if parca.query else ""))
    return redirect(url_for("home"))


# --------------------------------------------------
# ANA SAYFA, ROTALAR, GUVENLIK IPUCLARI
# --------------------------------------------------

@app.route("/")
def home():
    return render_template("index.html", sivas_rotalari=veri.sivas_rotalari())


@app.route("/rotalar")
def routes():
    return render_template(
        "routes.html",
        sivas_rotalari=veri.sivas_rotalari(),
        diger_rotalar=veri.diger_rotalar(),
    )


@app.route("/rotalar/<slug>")
def route_detail(slug):
    rota = veri.rota_bul(slug)
    if rota is None:
        abort(404)
    return render_template("route_detail.html", rota=rota)


@app.route("/guvenlik")
def safety():
    return render_template("safety.html")


# --------------------------------------------------
# KAYIT OL
# --------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if g.user is not None:
        return redirect(url_for("profile"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        kvkk = request.form.get("kvkk") == "on"
        yas18 = request.form.get("yas18") == "on"
        dosya = request.files.get("photo")

        hata = None
        if not username or not email or not password:
            hata = "flash.alanlar_bos"
        elif not (2 <= len(username) <= 40) or icerik_denetle(username):
            hata = "flash.kullanici_adi_gecersiz"
        elif not eposta_gecerli_mi(email):
            hata = "flash.eposta_gecersiz"
        elif not sifre_yeterli_mi(password):
            hata = "flash.sifre_zayif"
        elif not kvkk:
            hata = "flash.kvkk_gerekli"
        elif not yas18:
            hata = "flash.yas18_gerekli"

        foto_adi = None
        if hata is None:
            foto_adi, foto_hata = profil_fotografi_kaydet(
                dosya, app.config["YUKLEME_KLASORU"], app.config["FOTO_YUZ_ZORUNLU"]
            )
            if foto_hata:
                hata = foto_hata

        if hata:
            bildir(hata, "error")
            return render_template("register.html", form=request.form)

        with db() as conn:
            try:
                imlec = conn.execute(
                    "INSERT INTO users (username, email, password, photo) VALUES (?, ?, ?, ?)",
                    (username, email, generate_password_hash(password), foto_adi),
                )
                conn.commit()
                yeni_id = imlec.lastrowid
            except sqlite3.IntegrityError:
                fotografi_sil(app.config["YUKLEME_KLASORU"], foto_adi)
                bildir("flash.eposta_kayitli", "error")
                return render_template("register.html", form=request.form)

        yeni_oturum_baslat(yeni_id, username)
        session["sv"] = 0
        bildir("flash.kayit_basarili", "success")
        return redirect(url_for("verify"))

    return render_template("register.html", form={})


# --------------------------------------------------
# GIRIS YAP / CIKIS
# --------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            bildir("flash.alanlar_bos", "error")
            return render_template("login.html")

        sinir_anahtari = f"{email}|{request.remote_addr}"
        if giris_engelli_mi(sinir_anahtari):
            bildir("flash.cok_deneme", "error")
            return render_template("login.html")

        with db() as conn:
            user = conn.execute(
                "SELECT id, username, email, password, is_suspended, oturum_surumu FROM users WHERE email = ?",
                (email,),
            ).fetchone()

        # E-posta mi sifre mi yanlis oldugunu soylemiyoruz (guvenlik)
        if user is None or not check_password_hash(user["password"], password):
            basarisiz_giris_kaydet(sinir_anahtari)
            bildir("flash.giris_hatali", "error")
            return render_template("login.html")

        if user["is_suspended"]:
            bildir("flash.hesap_askida", "error")
            return render_template("login.html")

        giris_temizle(sinir_anahtari)
        yeni_oturum_baslat(user["id"], user["username"])
        session["sv"] = user["oturum_surumu"]

        bildir("flash.hos_geldin", "success")
        return redirect(url_for("home"))

    return render_template("login.html")


# --------------------------------------------------
# SIFRE SIFIRLAMA (sifremi unuttum)
# --------------------------------------------------

def _sifirlama_siniri_asildi_mi(eposta):
    """Ayni IP'den veya ayni e-postaya cok sik kod istenmesini engeller."""
    ip_anahtari = f"sifirlama-ip|{request.remote_addr}"
    eposta_anahtari = f"sifirlama-eposta|{eposta}"
    if giris_engelli_mi(ip_anahtari) or giris_engelli_mi(eposta_anahtari):
        return True
    basarisiz_giris_kaydet(ip_anahtari)
    basarisiz_giris_kaydet(eposta_anahtari)
    return False


@app.route("/sifremi-unuttum", methods=["GET", "POST"])
def forgot_password():

    if g.user is not None:
        return redirect(url_for("profile"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        if not eposta_gecerli_mi(email):
            bildir("flash.eposta_gecersiz", "error")
            return render_template("forgot_password.html")

        if _sifirlama_siniri_asildi_mi(email):
            bildir("flash.cok_deneme", "error")
            return render_template("forgot_password.html")

        with db() as conn:
            user = conn.execute(
                "SELECT id, is_suspended FROM users WHERE email = ?", (email,)
            ).fetchone()

            # Kayitli olup olmadigini disaridan belli etmiyoruz: cevap her durumda ayni.
            if user is not None and not user["is_suspended"]:
                kod = kod_uret()
                conn.execute(
                    "DELETE FROM verification_codes WHERE user_id = ? AND tur = 'sifre_sifirlama'",
                    (user["id"],),
                )
                conn.execute(
                    "INSERT INTO verification_codes (user_id, tur, hedef, kod_ozeti, bitis) "
                    "VALUES (?, 'sifre_sifirlama', ?, ?, datetime('now', ?))",
                    (
                        user["id"], email,
                        kod_ozeti(kod, app.config["SECRET_KEY"]),
                        f"+{app.config['KOD_GECERLILIK_DAKIKA']} minutes",
                    ),
                )
                conn.commit()

                eposta_gonder(
                    app.config, email,
                    diller.cevir("reset.eposta_konu"),
                    diller.cevir("reset.eposta_metin", kod=kod,
                                 dakika=app.config["KOD_GECERLILIK_DAKIKA"]),
                )
                if app.config["DEMO_MODE"]:
                    print(f"[DEMO] sifre sifirlama kodu ({email}): {kod}")
                    bildir("reset.demo_kod", "info", kod)

        session["sifirlama_eposta"] = email
        bildir("reset.gonderildi", "success")
        return redirect(url_for("reset_password"))

    return render_template("forgot_password.html")


@app.route("/sifre-sifirla", methods=["GET", "POST"])
def reset_password():

    if g.user is not None:
        return redirect(url_for("profile"))

    email = session.get("sifirlama_eposta")
    if not email:
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        kod = request.form.get("kod", "").strip()
        yeni = request.form.get("password", "")
        tekrar = request.form.get("password2", "")

        if not kod or not yeni or not tekrar:
            bildir("flash.alanlar_bos", "error")
            return render_template("reset_password.html", eposta=email)
        if yeni != tekrar:
            bildir("reset.sifreler_farkli", "error")
            return render_template("reset_password.html", eposta=email)
        if not sifre_yeterli_mi(yeni):
            bildir("flash.sifre_zayif", "error")
            return render_template("reset_password.html", eposta=email)

        hata = None
        with db() as conn:
            user = conn.execute(
                "SELECT id, is_suspended FROM users WHERE email = ?", (email,)
            ).fetchone()
            satir = None
            if user is not None and not user["is_suspended"]:
                satir = conn.execute(
                    "SELECT *, (bitis > datetime('now')) AS gecerli FROM verification_codes "
                    "WHERE user_id = ? AND tur = 'sifre_sifirlama'",
                    (user["id"],),
                ).fetchone()

            if satir is None or not satir["gecerli"]:
                hata = "verify.kod_yok"
            elif satir["deneme"] >= app.config["KOD_EN_FAZLA_DENEME"]:
                conn.execute("DELETE FROM verification_codes WHERE id = ?", (satir["id"],))
                conn.commit()
                hata = "verify.cok_deneme"
            else:
                conn.execute(
                    "UPDATE verification_codes SET deneme = deneme + 1 WHERE id = ?",
                    (satir["id"],),
                )
                conn.commit()
                if not re.fullmatch(r"\d{6}", kod) or not kod_dogru_mu(
                    kod, satir["kod_ozeti"], app.config["SECRET_KEY"]
                ):
                    hata = "verify.kod_yanlis"

            if hata is None:
                conn.execute(
                    "UPDATE users SET password = ?, oturum_surumu = oturum_surumu + 1 WHERE id = ?",
                    (generate_password_hash(yeni), user["id"]),
                )
                conn.execute(
                    "DELETE FROM verification_codes WHERE user_id = ? AND tur = 'sifre_sifirlama'",
                    (user["id"],),
                )
                bildirim_ekle(conn, user["id"], "sifre_degisti")
                conn.commit()

        if hata:
            bildir(hata, "error")
            return render_template("reset_password.html", eposta=email)

        # Eski hatali giris denemeleri kilidi temizlensin
        giris_temizle(f"{email}|{request.remote_addr}")
        dil = session.get("lang")
        session.clear()
        if dil:
            session["lang"] = dil
        bildir("reset.tamam", "success")
        return redirect(url_for("login"))

    return render_template("reset_password.html", eposta=email)


@app.route("/logout", methods=["POST"])
def logout():
    dil = session.get("lang")
    session.clear()
    if dil:
        session["lang"] = dil
    bildir("flash.cikis", "info")
    return redirect(url_for("home"))


# --------------------------------------------------
# PROFIL
# --------------------------------------------------

def yorumlari_getir(conn, kullanici_id, limit=20):
    return conn.execute(
        """
        SELECT reviews.rating, reviews.comment, reviews.created_at,
               users.id AS reviewer_id, users.username AS reviewer_username,
               users.photo AS reviewer_photo,
               CASE WHEN trips.user_id = reviews.reviewee_id THEN 'gezgin' ELSE 'rehber' END
                    AS reviewee_role
        FROM reviews
        JOIN users ON reviews.reviewer_id = users.id
        JOIN applications ON reviews.application_id = applications.id
        JOIN trips ON applications.trip_id = trips.id
        WHERE reviews.reviewee_id = ?
        ORDER BY reviews.id DESC
        LIMIT ?
        """,
        (kullanici_id, limit),
    ).fetchall()


@app.route("/profile")
@giris_gerekli
def profile():
    with db() as conn:
        user = conn.execute(
            """
            SELECT users.*,
                (SELECT ROUND(AVG(rating), 1) FROM reviews
                    WHERE reviewee_id = users.id) AS avg_rating,
                (SELECT COUNT(*) FROM reviews
                    WHERE reviewee_id = users.id) AS review_count
            FROM users WHERE id = ?
            """,
            (g.user["id"],),
        ).fetchone()
        yorumlar = yorumlari_getir(conn, g.user["id"])

    return render_template(
        "profile.html", user=user, yorumlar=yorumlar,
        telefon_gizli=telefon_maskele(user["phone"]),
    )


@app.route("/user/<int:kullanici_id>")
@giris_gerekli
def user_profile(kullanici_id):

    if kullanici_id == g.user["id"]:
        return redirect(url_for("profile"))

    with db() as conn:
        user = conn.execute(
            f"SELECT {kullanici_alanlari('users')} FROM users "
            "WHERE id = ? AND is_suspended = 0",
            (kullanici_id,),
        ).fetchone()

        if user is None:
            abort(404)

        if engelli_mi(conn, g.user["id"], kullanici_id):
            bildir("flash.profil_erisilemez", "warning")
            return redirect(url_for("trips"))

        yorumlar = yorumlari_getir(conn, kullanici_id)

    return render_template("user_profile.html", user=user, yorumlar=yorumlar)


@app.route("/profile/edit", methods=["GET", "POST"])
@giris_gerekli
def edit_profile():

    with db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE id = ?", (g.user["id"],)
        ).fetchone()

    if request.method == "POST":

        age = request.form.get("age", "").strip()
        city = request.form.get("city", "").strip()
        interests = request.form.get("interests", "").strip()[:300]
        languages = request.form.get("languages", "").strip()[:200]
        bio = request.form.get("bio", "").strip()[:500]
        dosya = request.files.get("photo")

        hata = None
        yas_degeri = None

        if age:
            try:
                yas_degeri = int(age)
                if yas_degeri < 18 or yas_degeri > 100:
                    hata = "flash.yas_gecersiz"
            except ValueError:
                hata = "flash.yas_gecersiz"

        if hata is None and city and not veri.il_gecerli_mi(city):
            hata = "flash.sehir_gecersiz"

        if hata is None:
            for metin in (interests, languages, bio):
                sorun = icerik_denetle(metin)
                if sorun:
                    hata = f"filtre.{sorun}"
                    break

        yeni_foto = None
        if hata is None and dosya is not None and dosya.filename:
            yeni_foto, foto_hata = profil_fotografi_kaydet(
                dosya, app.config["YUKLEME_KLASORU"], app.config["FOTO_YUZ_ZORUNLU"]
            )
            if foto_hata:
                hata = foto_hata

        if hata:
            bildir(hata, "error")
            duzenlenmis = dict(user)
            duzenlenmis.update(
                age=age, city=city, interests=interests, languages=languages, bio=bio
            )
            return render_template("edit_profile.html", user=duzenlenmis)

        with db() as conn:
            conn.execute(
                """
                UPDATE users
                SET age = ?, city = ?, interests = ?, languages = ?, bio = ?,
                    photo = COALESCE(?, photo)
                WHERE id = ?
                """,
                (yas_degeri, city, interests, languages, bio, yeni_foto, g.user["id"]),
            )
            conn.commit()

        if yeni_foto:
            fotografi_sil(app.config["YUKLEME_KLASORU"], user["photo"])

        bildir("flash.profil_kaydedildi", "success")
        return redirect(url_for("profile"))

    return render_template("edit_profile.html", user=user)


# --------------------------------------------------
# GIZLILIK (KVKK) VE HESAP / VERI YONETIMI
# --------------------------------------------------

@app.route("/gizlilik")
def privacy():
    return render_template("privacy.html")


@app.route("/hesabim")
@giris_gerekli
def account():
    return render_template("account.html")


def _satirlar(satirlar):
    return [dict(x) for x in satirlar]


@app.route("/hesabim/veri-indir", methods=["POST"])
@giris_gerekli
def export_data():
    """Kullanicinin kendi verilerini JSON olarak indirmesi (KVKK madde 11)."""
    uid = g.user["id"]
    with db() as conn:
        hesap = conn.execute(
            "SELECT id, username, email, age, city, interests, languages, bio, photo, "
            "phone, email_verified, phone_verified, tc_verified FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        paket = {
            "olusturulma": datetime.now().isoformat(timespec="seconds"),
            "not": "Sifren ve T.C. kimlik ozetin guvenlik nedeniyle bu dosyaya konmaz.",
            "hesap": dict(hesap),
            "ilanlarim": _satirlar(conn.execute(
                "SELECT id, destination, travel_date, description FROM trips WHERE user_id = ?",
                (uid,)).fetchall()),
            "basvurularim": _satirlar(conn.execute(
                "SELECT applications.id, trips.destination, trips.travel_date, applications.status, "
                "applications.note, applications.created_at, applications.completed_at "
                "FROM applications JOIN trips ON trips.id = applications.trip_id "
                "WHERE applications.user_id = ?", (uid,)).fetchall()),
            "gonderdigim_mesajlar": _satirlar(conn.execute(
                "SELECT application_id, message, created_at FROM messages WHERE sender_id = ?",
                (uid,)).fetchall()),
            "yaptigim_degerlendirmeler": _satirlar(conn.execute(
                "SELECT application_id, rating, comment, created_at FROM reviews WHERE reviewer_id = ?",
                (uid,)).fetchall()),
            "hakkimdaki_degerlendirmeler": _satirlar(conn.execute(
                "SELECT rating, comment, created_at FROM reviews WHERE reviewee_id = ?",
                (uid,)).fetchall()),
            "engelledigim_kullanicilar": _satirlar(conn.execute(
                "SELECT users.username, blocks.created_at FROM blocks "
                "JOIN users ON users.id = blocks.blocked_id WHERE blocks.blocker_id = ?",
                (uid,)).fetchall()),
            "yaptigim_sikayetler": _satirlar(conn.execute(
                "SELECT reason, details, status, created_at FROM reports WHERE reporter_id = ?",
                (uid,)).fetchall()),
            "bildirimlerim": _satirlar(conn.execute(
                "SELECT tur, parametre, okundu, created_at FROM notifications WHERE user_id = ?",
                (uid,)).fetchall()),
        }
    govde = json.dumps(paket, ensure_ascii=False, indent=2)
    return Response(
        govde,
        mimetype="application/json",
        headers={"Content-Disposition": 'attachment; filename="birlikte-kesfet-verilerim.json"'},
    )


SILINMIS_KULLANICI = "Silinmiş kullanıcı / Deleted user"


@app.route("/hesabim/sil", methods=["POST"])
@giris_gerekli
def delete_account():
    """Hesabi ve iliskili kisisel verileri kalici olarak siler (KVKK madde 7 ve 11)."""
    uid = g.user["id"]
    sinir = f"hesap-sil|{uid}"

    if giris_engelli_mi(sinir):
        bildir("flash.cok_deneme", "error")
        return redirect(url_for("account"))
    if request.form.get("onay") != "on":
        bildir("hesap.onay_gerekli", "error")
        return redirect(url_for("account"))

    with db() as conn:
        user = conn.execute(
            "SELECT username, password, photo FROM users WHERE id = ?", (uid,)
        ).fetchone()

        if user is None or not check_password_hash(user["password"], request.form.get("password", "")):
            basarisiz_giris_kaydet(sinir)
            bildir("hesap.sifre_yanlis", "error")
            return redirect(url_for("account"))

        # Kullanicinin ilanlari ile yaptigi/aldigi basvurular ve bunlara bagli mesaj/degerlendirmeler
        basvuru_idleri = [r["id"] for r in conn.execute(
            "SELECT id FROM applications WHERE user_id = ? "
            "OR trip_id IN (SELECT id FROM trips WHERE user_id = ?)", (uid, uid)).fetchall()]
        for basvuru_id in basvuru_idleri:
            conn.execute("DELETE FROM messages WHERE application_id = ?", (basvuru_id,))
            conn.execute("DELETE FROM reviews WHERE application_id = ?", (basvuru_id,))
            conn.execute("UPDATE reports SET application_id = NULL WHERE application_id = ?", (basvuru_id,))
            conn.execute("DELETE FROM applications WHERE id = ?", (basvuru_id,))

        conn.execute("DELETE FROM trips WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM messages WHERE sender_id = ?", (uid,))
        conn.execute("DELETE FROM reviews WHERE reviewer_id = ? OR reviewee_id = ?", (uid, uid))
        conn.execute("DELETE FROM blocks WHERE blocker_id = ? OR blocked_id = ?", (uid, uid))
        conn.execute("DELETE FROM reports WHERE reporter_id = ? OR reported_id = ?", (uid, uid))
        conn.execute("DELETE FROM notifications WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM verification_codes WHERE user_id = ?", (uid,))

        # Baskalarinin eski bildirimlerinde gecen kullanici adini sil
        for satir in conn.execute(
            "SELECT id, parametre FROM notifications WHERE parametre LIKE ?",
            ("%" + json.dumps(user["username"], ensure_ascii=False)[1:-1] + "%",),
        ).fetchall():
            try:
                parametre = json.loads(satir["parametre"] or "{}")
            except ValueError:
                continue
            if parametre.get("kullanici") == user["username"]:
                parametre["kullanici"] = SILINMIS_KULLANICI
                conn.execute(
                    "UPDATE notifications SET parametre = ? WHERE id = ?",
                    (json.dumps(parametre, ensure_ascii=False), satir["id"]),
                )

        conn.execute("DELETE FROM users WHERE id = ?", (uid,))
        conn.commit()

    fotografi_sil(app.config["YUKLEME_KLASORU"], user["photo"])
    giris_temizle(sinir)

    dil = session.get("lang")
    session.clear()
    if dil:
        session["lang"] = dil
    bildir("hesap.silindi", "info")
    return redirect(url_for("home"))


# --------------------------------------------------
# HESAP DOGRULAMA (e-posta, telefon, T.C. kimlik)
# --------------------------------------------------

def _kod_hazirla(conn, tur, hedef):
    """
    Yeni tek kullanimlik kod uretir ve kaydeder.
    Doner: (kod, hata_anahtari)
    """
    cok_sik = conn.execute(
        "SELECT 1 FROM verification_codes "
        "WHERE user_id = ? AND tur = ? AND created_at > datetime('now', ?)",
        (g.user["id"], tur, f"-{app.config['KOD_TEKRAR_BEKLEME_SANIYE']} seconds"),
    ).fetchone()
    if cok_sik:
        return None, "verify.cok_sik"

    kod = kod_uret()
    conn.execute(
        "DELETE FROM verification_codes WHERE user_id = ? AND tur = ?",
        (g.user["id"], tur),
    )
    conn.execute(
        "INSERT INTO verification_codes (user_id, tur, hedef, kod_ozeti, bitis) "
        "VALUES (?, ?, ?, ?, datetime('now', ?))",
        (
            g.user["id"], tur, hedef,
            kod_ozeti(kod, app.config["SECRET_KEY"]),
            f"+{app.config['KOD_GECERLILIK_DAKIKA']} minutes",
        ),
    )
    conn.commit()
    return kod, None


def _kodu_ilet(tur, hedef, kod):
    """Kodu e-posta/SMS ile gonderir; DEMO modunda ekranda da gosterir."""
    if tur == "eposta":
        gonderildi = eposta_gonder(
            app.config, hedef,
            diller.cevir("verify.eposta_konu"),
            diller.cevir("verify.eposta_metin", kod=kod,
                         dakika=app.config["KOD_GECERLILIK_DAKIKA"]),
        )
    else:
        gonderildi = sms_gonder(
            app.config, hedef,
            diller.cevir("verify.sms_metin", kod=kod),
        )

    if app.config["DEMO_MODE"]:
        print(f"[DEMO] {tur} dogrulama kodu ({hedef}): {kod}")
        bildir("verify.demo_kod", "info", kod)
        return True

    if gonderildi:
        bildir("verify.kod_gonderildi", "success")
        return True

    return False


def _kodu_kontrol_et(conn, tur, girilen):
    """Doner: (hedef, hata_anahtari)"""
    satir = conn.execute(
        "SELECT *, (bitis > datetime('now')) AS gecerli "
        "FROM verification_codes WHERE user_id = ? AND tur = ?",
        (g.user["id"], tur),
    ).fetchone()

    if satir is None or not satir["gecerli"]:
        return None, "verify.kod_yok"

    if satir["deneme"] >= app.config["KOD_EN_FAZLA_DENEME"]:
        conn.execute("DELETE FROM verification_codes WHERE id = ?", (satir["id"],))
        conn.commit()
        return None, "verify.cok_deneme"

    conn.execute(
        "UPDATE verification_codes SET deneme = deneme + 1 WHERE id = ?", (satir["id"],)
    )
    conn.commit()

    if not re.fullmatch(r"\d{6}", girilen or "") or not kod_dogru_mu(
        girilen, satir["kod_ozeti"], app.config["SECRET_KEY"]
    ):
        return None, "verify.kod_yanlis"

    conn.execute("DELETE FROM verification_codes WHERE id = ?", (satir["id"],))
    conn.commit()
    return satir["hedef"], None


@app.route("/verify")
@giris_gerekli
def verify():
    with db() as conn:
        bekleyen = {
            r["tur"]: r["hedef"]
            for r in conn.execute(
                "SELECT tur, hedef FROM verification_codes "
                "WHERE user_id = ? AND bitis > datetime('now')",
                (g.user["id"],),
            ).fetchall()
        }
    return render_template(
        "verify.html",
        bekleyen=bekleyen,
        telefon_gizli=telefon_maskele(g.user["phone"]),
        yuz_kontrolu=YUZ_KONTROLU_VAR and app.config["FOTO_YUZ_ZORUNLU"],
    )


@app.route("/verify/email/send", methods=["POST"])
@giris_gerekli
def verify_email_send():
    if g.user["email_verified"]:
        return redirect(url_for("verify"))

    with db() as conn:
        kod, hata = _kod_hazirla(conn, "eposta", g.user["email"])
        if hata:
            bildir(hata, "warning")
            return redirect(url_for("verify"))
        if not _kodu_ilet("eposta", g.user["email"], kod):
            conn.execute(
                "DELETE FROM verification_codes WHERE user_id = ? AND tur = 'eposta'",
                (g.user["id"],),
            )
            conn.commit()
            bildir("verify.gonderilemedi", "error")
    return redirect(url_for("verify"))


@app.route("/verify/email/confirm", methods=["POST"])
@giris_gerekli
def verify_email_confirm():
    with db() as conn:
        _hedef, hata = _kodu_kontrol_et(
            conn, "eposta", request.form.get("kod", "").strip()
        )
        if hata:
            bildir(hata, "error")
        else:
            conn.execute(
                "UPDATE users SET email_verified = 1 WHERE id = ?", (g.user["id"],)
            )
            conn.commit()
            bildir("verify.eposta_dogrulandi", "success")
    return redirect(url_for("verify"))


@app.route("/verify/phone/send", methods=["POST"])
@giris_gerekli
def verify_phone_send():
    if g.user["phone_verified"]:
        return redirect(url_for("verify"))

    telefon = telefon_normalize(request.form.get("phone", ""))
    if telefon is None:
        bildir("verify.telefon_gecersiz", "error")
        return redirect(url_for("verify"))

    with db() as conn:
        baska = conn.execute(
            "SELECT 1 FROM users WHERE phone = ? AND phone_verified = 1 AND id != ?",
            (telefon, g.user["id"]),
        ).fetchone()
        if baska:
            bildir("verify.telefon_kullanimda", "error")
            return redirect(url_for("verify"))

        kod, hata = _kod_hazirla(conn, "telefon", telefon)
        if hata:
            bildir(hata, "warning")
            return redirect(url_for("verify"))
        if not _kodu_ilet("telefon", telefon, kod):
            conn.execute(
                "DELETE FROM verification_codes WHERE user_id = ? AND tur = 'telefon'",
                (g.user["id"],),
            )
            conn.commit()
            bildir("verify.gonderilemedi", "error")
    return redirect(url_for("verify"))


@app.route("/verify/phone/confirm", methods=["POST"])
@giris_gerekli
def verify_phone_confirm():
    with db() as conn:
        telefon, hata = _kodu_kontrol_et(
            conn, "telefon", request.form.get("kod", "").strip()
        )
        if hata:
            bildir(hata, "error")
        else:
            try:
                conn.execute(
                    "UPDATE users SET phone = ?, phone_verified = 1 WHERE id = ?",
                    (telefon, g.user["id"]),
                )
                conn.commit()
                bildir("verify.telefon_dogrulandi", "success")
            except sqlite3.IntegrityError:
                bildir("verify.telefon_kullanimda", "error")
    return redirect(url_for("verify"))


@app.route("/verify/kimlik", methods=["POST"])
@giris_gerekli
def verify_kimlik():
    """
    Sadece T.C. numarasinin BICIMINI dogrular. Numara kaydedilmez,
    yalnizca tek yonlu ozeti saklanir (ayni numaranin iki hesapta kullanilmamasi icin).
    """
    if g.user["tc_verified"]:
        return redirect(url_for("verify"))

    tc = re.sub(r"\s", "", request.form.get("tc", ""))
    if not tc_kimlik_gecerli_mi(tc):
        bildir("verify.kimlik_gecersiz", "error")
        return redirect(url_for("verify"))

    ozet = tc_ozeti(tc, app.config["SECRET_KEY"])
    with db() as conn:
        try:
            conn.execute(
                "UPDATE users SET tc_hash = ?, tc_verified = 1 WHERE id = ?",
                (ozet, g.user["id"]),
            )
            conn.commit()
            bildir("verify.kimlik_kaydedildi", "success")
        except sqlite3.IntegrityError:
            bildir("verify.kimlik_kullanimda", "error")
    return redirect(url_for("verify"))


# --------------------------------------------------
# SEYAHAT ILANLARI
# --------------------------------------------------

def _tarih_gecerli_mi(metin):
    try:
        datetime.strptime(metin, "%Y-%m-%d")
        return True
    except ValueError:
        return False


_KATLA_HARITA = (("ı", "i"), ("ç", "c"), ("ş", "s"), ("ğ", "g"), ("ö", "o"), ("ü", "u"), ("â", "a"), ("î", "i"), ("û", "u"))


def _arama_katla(metin):
    """Arama icin: Turkce buyuk/kucuk harf ve aksan farklarini yok sayar (Istanbul = istanbul = ISTANBUL)."""
    metin = (metin or "").replace("İ", "i").replace("I", "ı").lower()
    for a, b in _KATLA_HARITA:
        metin = metin.replace(a, b)
    return metin


SIRALAMALAR = ("sehrim", "yakin", "uzak")
EN_FAZLA_ILAN = 100


def _ilan_dogrula(destination, travel_date, description):
    """Ilan formunu dogrular. Hata varsa ceviri anahtarini, yoksa None dondurur."""
    if not destination or not travel_date:
        return "flash.ilan_alanlar"
    if not veri.il_gecerli_mi(destination):
        return "flash.sehir_gecersiz"
    if not _tarih_gecerli_mi(travel_date):
        return "flash.tarih_gecersiz"
    if travel_date < bugun():
        return "flash.tarih_gecmis"
    sorun = icerik_denetle(description)
    if sorun:
        return f"filtre.{sorun}"
    return None


@app.route("/trips", methods=["GET", "POST"])
@giris_gerekli
def trips():

    if request.method == "POST":

        if not g.user["photo"]:
            bildir("flash.foto_gerekli", "warning")
            return redirect(url_for("edit_profile"))

        destination = request.form.get("destination", "").strip()
        travel_date = request.form.get("travel_date", "").strip()
        description = request.form.get("description", "").strip()[:500]

        hata = _ilan_dogrula(destination, travel_date, description)

        if hata:
            bildir(hata, "error")
            return redirect(url_for("trips", sehir=destination or None) + "#yeni-ilan")

        with db() as conn:
            conn.execute(
                "INSERT INTO trips (user_id, destination, travel_date, description) "
                "VALUES (?, ?, ?, ?)",
                (g.user["id"], destination, travel_date, description),
            )
            conn.commit()

        bildir("flash.ilan_olusturuldu", "success")
        # Sayfa yenilenince ayni ilan tekrar eklenmesin diye yonlendiriyoruz
        return redirect(url_for("trips"))

    sehir_filtresi = request.args.get("sehir", "").strip()
    if sehir_filtresi and not veri.il_gecerli_mi(sehir_filtresi):
        sehir_filtresi = ""

    arama = " ".join(request.args.get("q", "").split())[:60]
    baslangic = request.args.get("baslangic", "").strip()
    bitis = request.args.get("bitis", "").strip()
    if baslangic and not _tarih_gecerli_mi(baslangic):
        baslangic = ""
    if bitis and not _tarih_gecerli_mi(bitis):
        bitis = ""
    if baslangic and bitis and baslangic > bitis:
        baslangic, bitis = bitis, baslangic      # ters girilmisse yer degistir
    sadece_dogrulanmis = request.args.get("dogrulanmis") == "on"
    sadece_yeni = request.args.get("yeni") == "on"
    siralama = request.args.get("siralama", "sehrim")
    if siralama not in SIRALAMALAR:
        siralama = "sehrim"

    benim_id = g.user["id"]
    benim_sehrim = g.user["city"] or ""

    with db() as conn:
        sorgu = f"""
            SELECT
                trips.id, trips.user_id, trips.destination, trips.travel_date,
                trips.description,
                {kullanici_alanlari('users', 'o_')},
                (SELECT status FROM applications
                    WHERE trip_id = trips.id AND user_id = ?) AS application_status,
                (SELECT id FROM applications
                    WHERE trip_id = trips.id AND user_id = ?) AS application_id
            FROM trips
            JOIN users ON trips.user_id = users.id
            WHERE users.is_suspended = 0
              AND trips.user_id != ?
              AND trips.travel_date >= date('now')
              AND {engel_filtresi('trips.user_id')}
        """
        parametreler = [benim_id, benim_id, benim_id, benim_id, benim_id]
        if sehir_filtresi:
            sorgu += " AND trips.destination = ?"
            parametreler.append(sehir_filtresi)
        if baslangic:
            sorgu += " AND trips.travel_date >= ?"
            parametreler.append(baslangic)
        if bitis:
            sorgu += " AND trips.travel_date <= ?"
            parametreler.append(bitis)
        if sadece_dogrulanmis:
            sorgu += " AND users.email_verified = 1 AND users.phone_verified = 1 AND users.tc_verified = 1"
        if sadece_yeni:
            sorgu += " AND NOT EXISTS (SELECT 1 FROM applications a2 WHERE a2.trip_id = trips.id AND a2.user_id = ?)"
            parametreler.append(benim_id)

        # Siralama secenekleri sabit listeden gelir (kullanici girdisi SQL'e yazilmaz)
        if siralama == "yakin":
            sorgu += " ORDER BY trips.travel_date ASC, trips.id ASC"
        elif siralama == "uzak":
            sorgu += " ORDER BY trips.travel_date DESC, trips.id DESC"
        else:
            sorgu += " ORDER BY (trips.destination = ?) DESC, trips.travel_date ASC, trips.id ASC"
            parametreler.append(benim_sehrim)
        sorgu += " LIMIT 500"

        tum_ilanlar = conn.execute(sorgu, parametreler).fetchall()

        benim_ilanlarim = conn.execute(
            """
            SELECT trips.*,
                (SELECT COUNT(*) FROM applications
                    WHERE trip_id = trips.id AND status = 'pending') AS bekleyen,
                (SELECT COUNT(*) FROM applications
                    WHERE trip_id = trips.id AND status IN ('accepted', 'completed')) AS kabul
            FROM trips
            WHERE trips.user_id = ?
            ORDER BY trips.travel_date DESC
            """,
            (benim_id,),
        ).fetchall()

    # Anahtar kelime aramasi: tum kelimeler (sehir, aciklama, kullanici adi, ilgi alanlari) icinde gecmeli
    if arama:
        kelimeler = [_arama_katla(k) for k in arama.split()[:5]]
        acik_ilanlar = []
        for ilan in tum_ilanlar:
            samanlik = _arama_katla(" ".join(
                str(ilan[alan] or "") for alan in ("destination", "description", "o_username", "o_interests")
            ))
            if all(k in samanlik for k in kelimeler):
                acik_ilanlar.append(ilan)
    else:
        acik_ilanlar = list(tum_ilanlar)

    toplam = len(acik_ilanlar)
    acik_ilanlar = acik_ilanlar[:EN_FAZLA_ILAN]

    filtre = {
        "q": arama, "sehir": sehir_filtresi, "baslangic": baslangic, "bitis": bitis,
        "dogrulanmis": sadece_dogrulanmis, "yeni": sadece_yeni, "siralama": siralama,
    }
    filtre_aktif = bool(arama or sehir_filtresi or baslangic or bitis
                        or sadece_dogrulanmis or sadece_yeni or siralama != "sehrim")

    return render_template(
        "trips.html",
        acik_ilanlar=acik_ilanlar,
        benim_ilanlarim=benim_ilanlarim,
        sehir_filtresi=sehir_filtresi,
        onerilen_sehir=sehir_filtresi,
        filtre=filtre,
        filtre_aktif=filtre_aktif,
        toplam=toplam,
        en_fazla_ilan=EN_FAZLA_ILAN,
    )


@app.route("/trips/<int:trip_id>/delete", methods=["POST"])
@giris_gerekli
def delete_trip(trip_id):
    with db() as conn:
        ilan = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()

        if ilan is None or ilan["user_id"] != g.user["id"]:
            bildir("flash.yetki_yok", "error")
            return redirect(url_for("trips"))

        kabullu = conn.execute(
            "SELECT 1 FROM applications WHERE trip_id = ? "
            "AND status IN ('accepted', 'completed')",
            (trip_id,),
        ).fetchone()
        if kabullu:
            bildir("flash.ilan_silinemez", "error")
            return redirect(url_for("trips"))

        conn.execute("DELETE FROM applications WHERE trip_id = ?", (trip_id,))
        conn.execute("DELETE FROM trips WHERE id = ?", (trip_id,))
        conn.commit()

    bildir("flash.ilan_silindi", "success")
    return redirect(url_for("trips"))


@app.route("/trips/<int:trip_id>/edit", methods=["GET", "POST"])
@giris_gerekli
@foto_gerekli
def edit_trip(trip_id):
    """Ilan sahibi sehir, tarih ve aciklamayi degistirebilir (kabul edilmis basvuru yoksa)."""
    with db() as conn:
        ilan = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()

        if ilan is None or ilan["user_id"] != g.user["id"]:
            bildir("flash.yetki_yok", "error")
            return redirect(url_for("trips"))

        kabullu = conn.execute(
            "SELECT 1 FROM applications WHERE trip_id = ? "
            "AND status IN ('accepted', 'completed')",
            (trip_id,),
        ).fetchone()
        if kabullu:
            bildir("flash.ilan_duzenlenemez", "error")
            return redirect(url_for("trips"))

        if request.method == "POST":
            destination = request.form.get("destination", "").strip()
            travel_date = request.form.get("travel_date", "").strip()
            description = request.form.get("description", "").strip()[:500]

            hata = _ilan_dogrula(destination, travel_date, description)
            if hata:
                bildir(hata, "error")
                taslak = {"destination": destination, "travel_date": travel_date,
                          "description": description}
                return render_template("edit_trip.html", ilan=taslak, trip_id=trip_id)

            degisti = (destination != ilan["destination"]
                       or travel_date != ilan["travel_date"])

            conn.execute(
                "UPDATE trips SET destination = ?, travel_date = ?, description = ? WHERE id = ?",
                (destination, travel_date, description, trip_id),
            )

            # Sehir veya tarih degistiyse bekleyen basvuru sahipleri haberdar olsun
            if degisti:
                bekleyenler = conn.execute(
                    "SELECT user_id FROM applications WHERE trip_id = ? AND status = 'pending'",
                    (trip_id,),
                ).fetchall()
                for b in bekleyenler:
                    bildirim_ekle(
                        conn, b["user_id"], "ilan_guncellendi",
                        {"kullanici": g.user["username"], "sehir": destination},
                        url_for("my_applications"),
                    )
            conn.commit()

            bildir("flash.ilan_guncellendi", "success")
            return redirect(url_for("trips"))

    return render_template("edit_trip.html", ilan=ilan, trip_id=trip_id)


# --------------------------------------------------
# SEYAHATE KATILMA BASVURUSU
# --------------------------------------------------

@app.route("/apply/<int:trip_id>", methods=["POST"])
@giris_gerekli
@foto_gerekli
def apply_trip(trip_id):

    note = request.form.get("note", "").strip()[:300]

    with db() as conn:
        trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()

        if trip is None:
            bildir("flash.ilan_bulunamadi", "error")
            return redirect(url_for("trips"))

        if trip["user_id"] == g.user["id"]:
            bildir("flash.kendi_ilanin", "error")
            return redirect(url_for("trips"))

        if trip["travel_date"] < bugun():
            bildir("flash.ilan_suresi_gecti", "error")
            return redirect(url_for("trips"))

        if engelli_mi(conn, g.user["id"], trip["user_id"]):
            bildir("flash.engel_var", "error")
            return redirect(url_for("trips"))

        sorun = icerik_denetle(note)
        if sorun:
            bildir(f"filtre.{sorun}", "error")
            return redirect(url_for("trips"))

        try:
            conn.execute(
                "INSERT INTO applications (trip_id, user_id, note) VALUES (?, ?, ?)",
                (trip_id, g.user["id"], note),
            )
            bildirim_ekle(
                conn, trip["user_id"], "basvuru_geldi",
                {"kullanici": g.user["username"], "sehir": trip["destination"]},
                url_for("applications"),
            )
            conn.commit()
            bildir("flash.basvuru_gonderildi", "success")

        except sqlite3.IntegrityError:
            conn.rollback()
            mevcut = conn.execute(
                "SELECT status FROM applications WHERE trip_id = ? AND user_id = ?",
                (trip_id, g.user["id"]),
            ).fetchone()

            if mevcut:
                if mevcut["status"] == DURUM_RED:
                    bildir("flash.basvuru_reddedilmisti", "warning")
                elif mevcut["status"] in (DURUM_KABUL, DURUM_TAMAMLANDI):
                    bildir("flash.basvuru_zaten_kabul", "info")
                else:
                    bildir("flash.basvuru_beklemede", "info")

    return redirect(url_for("trips"))


# --------------------------------------------------
# ILAN SAHIBININ GELEN BASVURULARI
# --------------------------------------------------

@app.route("/applications")
@giris_gerekli
def applications():

    benim_id = g.user["id"]

    with db() as conn:
        gelenler = conn.execute(
            f"""
            SELECT
                applications.id, applications.status, applications.created_at,
                applications.note, applications.completed_at,
                trips.destination, trips.travel_date,
                {kullanici_alanlari('users', 'a_')},
                (SELECT 1 FROM reviews
                    WHERE application_id = applications.id AND reviewer_id = ?) AS yorumladim
            FROM applications
            JOIN users ON applications.user_id = users.id
            JOIN trips ON applications.trip_id = trips.id
            WHERE trips.user_id = ?
              AND users.is_suspended = 0
              AND {engel_filtresi('users.id')}
            ORDER BY applications.id DESC
            """,
            (benim_id, benim_id, benim_id, benim_id),
        ).fetchall()

    return render_template("applications.html", applications=gelenler)


# --------------------------------------------------
# BASVURU KABUL VEYA RED
# --------------------------------------------------

@app.route("/application/<int:application_id>/<action>", methods=["POST"])
@giris_gerekli
@foto_gerekli
def manage_application(application_id, action):

    if action not in ("accept", "reject"):
        bildir("flash.gecersiz_islem", "error")
        return redirect(url_for("applications"))

    yeni_durum = DURUM_KABUL if action == "accept" else DURUM_RED

    with db() as conn:
        basvuru = basvuru_getir(conn, application_id)

        if basvuru is None or basvuru["owner_id"] != g.user["id"]:
            bildir("flash.yetki_yok", "error")
            return redirect(url_for("applications"))

        if basvuru["status"] != DURUM_BEKLEMEDE:
            bildir("flash.basvuru_zaten_islendi", "warning")
            return redirect(url_for("applications"))

        if engelli_mi(conn, g.user["id"], basvuru["user_id"]):
            bildir("flash.engel_var", "error")
            return redirect(url_for("applications"))

        conn.execute(
            "UPDATE applications SET status = ? WHERE id = ?",
            (yeni_durum, application_id),
        )

        # Basvuran kisi kararı bildirim olarak gorur
        if yeni_durum == DURUM_KABUL:
            bildirim_ekle(
                conn, basvuru["user_id"], "basvuru_kabul",
                {"kullanici": g.user["username"], "sehir": basvuru["destination"]},
                url_for("messages", application_id=application_id),
            )
        else:
            bildirim_ekle(
                conn, basvuru["user_id"], "basvuru_red",
                {"kullanici": g.user["username"], "sehir": basvuru["destination"]},
                url_for("my_applications"),
            )
        conn.commit()

    bildir("flash.basvuru_guncellendi", "success")
    return redirect(url_for("applications"))


@app.route("/application/<int:application_id>/withdraw", methods=["POST"])
@giris_gerekli
def withdraw_application(application_id):
    """Basvuran kisi, henuz yanitlanmamis basvurusunu geri ceker."""
    with db() as conn:
        basvuru = basvuru_getir(conn, application_id)

        if basvuru is None or basvuru["user_id"] != g.user["id"]:
            bildir("flash.yetki_yok", "error")
            return redirect(url_for("my_applications"))

        if basvuru["status"] != DURUM_BEKLEMEDE:
            bildir("flash.gecersiz_islem", "error")
            return redirect(url_for("my_applications"))

        conn.execute("DELETE FROM applications WHERE id = ?", (application_id,))
        bildirim_ekle(
            conn, basvuru["owner_id"], "basvuru_geri_cekildi",
            {"kullanici": g.user["username"], "sehir": basvuru["destination"]},
            url_for("applications"),
        )
        conn.commit()

    bildir("flash.basvuru_geri_cekildi", "success")
    return redirect(url_for("my_applications"))


@app.route("/application/<int:application_id>/cancel", methods=["POST"])
@giris_gerekli
def cancel_trip(application_id):
    """Kabul edilmis ama tamamlanmamis geziyi taraflardan biri iptal eder."""
    with db() as conn:
        basvuru = basvuru_getir(conn, application_id)

        if basvuru is None or not katilimci_mi(basvuru, g.user["id"]):
            bildir("flash.yetki_yok", "error")
            return redirect(url_for("chats"))

        if basvuru["status"] != DURUM_KABUL:
            bildir("flash.gecersiz_islem", "error")
            return redirect(url_for("chats"))

        conn.execute(
            "UPDATE applications SET status = ? WHERE id = ?",
            (DURUM_IPTAL, application_id),
        )
        diger_id = karsi_taraf_id(basvuru, g.user["id"])
        hedef = (url_for("my_applications") if diger_id == basvuru["user_id"]
                 else url_for("applications"))
        bildirim_ekle(
            conn, diger_id, "gezi_iptal",
            {"kullanici": g.user["username"], "sehir": basvuru["destination"]},
            hedef,
        )
        conn.commit()

    bildir("flash.gezi_iptal_edildi", "success")
    return redirect(url_for("chats"))


# --------------------------------------------------
# KULLANICININ YAPTIGI BASVURULAR
# --------------------------------------------------

@app.route("/my-applications")
@giris_gerekli
def my_applications():

    benim_id = g.user["id"]

    with db() as conn:
        benimkiler = conn.execute(
            f"""
            SELECT
                applications.id, applications.status, applications.created_at,
                applications.note, applications.completed_at,
                trips.destination, trips.travel_date,
                {kullanici_alanlari('users', 'o_')},
                (SELECT 1 FROM reviews
                    WHERE application_id = applications.id AND reviewer_id = ?) AS yorumladim
            FROM applications
            JOIN trips ON applications.trip_id = trips.id
            JOIN users ON trips.user_id = users.id
            WHERE applications.user_id = ?
            ORDER BY applications.id DESC
            """,
            (benim_id, benim_id),
        ).fetchall()

    return render_template("my_applications.html", applications=benimkiler)


# --------------------------------------------------
# SOHBETLER
# --------------------------------------------------

@app.route("/chats")
@giris_gerekli
def chats():
    benim_id = g.user["id"]

    with db() as conn:
        satirlar = conn.execute(
            """
            SELECT
                applications.id, applications.status,
                trips.destination, trips.travel_date,
                CASE WHEN trips.user_id = :ben THEN applicant.id ELSE owner.id END AS diger_id,
                CASE WHEN trips.user_id = :ben THEN applicant.username ELSE owner.username END AS diger_ad,
                CASE WHEN trips.user_id = :ben THEN applicant.photo ELSE owner.photo END AS diger_foto,
                (SELECT message FROM messages WHERE application_id = applications.id
                    ORDER BY id DESC LIMIT 1) AS son_mesaj
            FROM applications
            JOIN trips ON applications.trip_id = trips.id
            JOIN users AS applicant ON applications.user_id = applicant.id
            JOIN users AS owner ON trips.user_id = owner.id
            WHERE applications.status IN ('accepted', 'completed')
              AND (trips.user_id = :ben OR applications.user_id = :ben)
            ORDER BY applications.id DESC
            """,
            {"ben": benim_id},
        ).fetchall()
        engelliler = engelli_kimlikler(conn, benim_id)

    sohbetler = [s for s in satirlar if s["diger_id"] not in engelliler]
    return render_template("chats.html", sohbetler=sohbetler)


# --------------------------------------------------
# MESAJLASMA
# --------------------------------------------------

def _sohbet_erisimi(conn, application_id):
    """Sohbete girebilir mi kontrol eder. Doner: (basvuru, yonlendirme_veya_None)"""
    basvuru = basvuru_getir(conn, application_id)

    if basvuru is None:
        bildir("flash.basvuru_bulunamadi", "error")
        return None, redirect(url_for("chats"))

    if not katilimci_mi(basvuru, g.user["id"]):
        bildir("flash.sohbet_yetki_yok", "error")
        return None, redirect(url_for("chats"))

    if basvuru["status"] == DURUM_IPTAL:
        bildir("flash.gezi_iptal_edilmis", "info")
        return None, redirect(url_for("chats"))

    if basvuru["status"] not in (DURUM_KABUL, DURUM_TAMAMLANDI):
        bildir("flash.kabul_gerekli", "warning")
        return None, redirect(url_for("chats"))

    return basvuru, None


def _sohbet_sayfasi(conn, basvuru, taslak=""):
    diger_id = karsi_taraf_id(basvuru, g.user["id"])
    diger = conn.execute(
        f"SELECT {kullanici_alanlari('users')} FROM users WHERE id = ?", (diger_id,)
    ).fetchone()
    mesajlar = conn.execute(
        """
        SELECT messages.*, users.username
        FROM messages JOIN users ON messages.sender_id = users.id
        WHERE messages.application_id = ?
        ORDER BY messages.id ASC
        """,
        (basvuru["id"],),
    ).fetchall()
    engelli = engelli_mi(conn, g.user["id"], diger_id)

    return render_template(
        "messages.html",
        messages=mesajlar,
        application=basvuru,
        diger=diger,
        engelli=engelli,
        taslak=taslak,
        bulusma_noktalari=veri.bulusma_noktalari(
            basvuru["destination"], diller.mevcut_dil()
        ),
        rolum="gezgin" if g.user["id"] == basvuru["owner_id"] else "rehber",
    )


@app.route("/messages/<int:application_id>", methods=["GET", "POST"])
@giris_gerekli
def messages(application_id):

    with db() as conn:
        basvuru, yonlendirme = _sohbet_erisimi(conn, application_id)
        if yonlendirme:
            return yonlendirme

        if request.method == "POST":

            if not g.user["photo"]:
                bildir("flash.foto_gerekli", "warning")
                return redirect(url_for("edit_profile"))

            diger_id = karsi_taraf_id(basvuru, g.user["id"])

            if engelli_mi(conn, g.user["id"], diger_id):
                bildir("flash.engel_var", "error")
                return redirect(url_for("messages", application_id=application_id))

            mesaj = request.form.get("message", "").strip()

            if not mesaj:
                bildir("flash.mesaj_bos", "warning")
                return redirect(url_for("messages", application_id=application_id))

            if len(mesaj) > 1000:
                bildir("flash.mesaj_uzun", "warning")
                return _sohbet_sayfasi(conn, basvuru, taslak=mesaj[:1000])

            # Kufur, IBAN, kart bilgisi, TC kimlik kontrolu
            sorun = icerik_denetle(mesaj)
            if sorun:
                bildir(f"filtre.{sorun}", "error")
                return _sohbet_sayfasi(conn, basvuru, taslak=mesaj)

            conn.execute(
                "INSERT INTO messages (application_id, sender_id, message) VALUES (?, ?, ?)",
                (application_id, g.user["id"], mesaj),
            )
            bildirim_ekle(
                conn, diger_id, "yeni_mesaj",
                {"kullanici": g.user["username"]},
                url_for("messages", application_id=application_id),
                tekil=True,
            )
            conn.commit()
            return redirect(url_for("messages", application_id=application_id) + "#son")

        return _sohbet_sayfasi(conn, basvuru)


@app.route("/messages/<int:application_id>/meeting", methods=["POST"])
@giris_gerekli
@foto_gerekli
def suggest_meeting(application_id):
    """Halka acik bir bulusma noktasi onerisini sohbete yazar."""
    with db() as conn:
        basvuru, yonlendirme = _sohbet_erisimi(conn, application_id)
        if yonlendirme:
            return yonlendirme

        diger_id = karsi_taraf_id(basvuru, g.user["id"])
        if engelli_mi(conn, g.user["id"], diger_id):
            bildir("flash.engel_var", "error")
            return redirect(url_for("messages", application_id=application_id))

        secilen = request.form.get("place", "")
        gecerli = veri.bulusma_noktalari(basvuru["destination"], diller.mevcut_dil())
        if secilen not in gecerli:
            bildir("flash.gecersiz_islem", "error")
            return redirect(url_for("messages", application_id=application_id))

        metin = f"📍 {diller.cevir('msg.bulusma_oneri')}: {secilen}"
        conn.execute(
            "INSERT INTO messages (application_id, sender_id, message) VALUES (?, ?, ?)",
            (application_id, g.user["id"], metin),
        )
        bildirim_ekle(
            conn, diger_id, "yeni_mesaj", {"kullanici": g.user["username"]},
            url_for("messages", application_id=application_id), tekil=True,
        )
        conn.commit()

    return redirect(url_for("messages", application_id=application_id) + "#son")


# --------------------------------------------------
# GEZIYI TAMAMLA VE DEGERLENDIR
# --------------------------------------------------

@app.route("/application/<int:application_id>/complete", methods=["POST"])
@giris_gerekli
@foto_gerekli
def complete_trip(application_id):
    with db() as conn:
        basvuru = basvuru_getir(conn, application_id)

        if basvuru is None or not katilimci_mi(basvuru, g.user["id"]):
            bildir("flash.yetki_yok", "error")
            return redirect(url_for("chats"))

        if basvuru["status"] != DURUM_KABUL:
            bildir("flash.gecersiz_islem", "error")
            return redirect(url_for("chats"))

        # Gezi tarihi gelmeden tamamlanamaz (sunum/demo modunda serbest)
        if basvuru["travel_date"] > bugun() and not app.config["DEMO_MODE"]:
            bildir("flash.tarih_gelmedi", "warning")
            return redirect(url_for("messages", application_id=application_id))

        conn.execute(
            "UPDATE applications SET status = ?, completed_at = datetime('now') WHERE id = ?",
            (DURUM_TAMAMLANDI, application_id),
        )
        diger_id = karsi_taraf_id(basvuru, g.user["id"])
        bildirim_ekle(
            conn, diger_id, "gezi_tamamlandi",
            {"kullanici": g.user["username"], "sehir": basvuru["destination"]},
            url_for("review", application_id=application_id),
        )
        conn.commit()

    bildir("flash.gezi_tamamlandi", "success")
    return redirect(url_for("review", application_id=application_id))


@app.route("/review/<int:application_id>", methods=["GET", "POST"])
@giris_gerekli
@foto_gerekli
def review(application_id):

    with db() as conn:
        basvuru = basvuru_getir(conn, application_id)

        if basvuru is None or not katilimci_mi(basvuru, g.user["id"]):
            bildir("flash.yetki_yok", "error")
            return redirect(url_for("chats"))

        if basvuru["status"] != DURUM_TAMAMLANDI:
            bildir("flash.gezi_tamamlanmadi", "warning")
            return redirect(url_for("chats"))

        diger_id = karsi_taraf_id(basvuru, g.user["id"])

        zaten = conn.execute(
            "SELECT 1 FROM reviews WHERE application_id = ? AND reviewer_id = ?",
            (application_id, g.user["id"]),
        ).fetchone()
        if zaten:
            bildir("flash.yorum_zaten", "info")
            return redirect(url_for("user_profile", kullanici_id=diger_id))

        diger = conn.execute(
            f"SELECT {kullanici_alanlari('users')} FROM users WHERE id = ?", (diger_id,)
        ).fetchone()

        if request.method == "POST":
            try:
                puan = int(request.form.get("rating", ""))
            except ValueError:
                puan = 0
            yorum = request.form.get("comment", "").strip()[:500]

            hata = None
            if not 1 <= puan <= 5:
                hata = "flash.puan_gecersiz"
            else:
                sorun = icerik_denetle(yorum)
                if sorun:
                    hata = f"filtre.{sorun}"

            if hata:
                bildir(hata, "error")
                return render_template(
                    "review.html", application=basvuru, diger=diger,
                    puan=puan, yorum=yorum,
                    hedef_rol="rehber" if diger_id == basvuru["user_id"] else "gezgin",
                )

            try:
                conn.execute(
                    "INSERT INTO reviews (application_id, reviewer_id, reviewee_id, rating, comment) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (application_id, g.user["id"], diger_id, puan, yorum),
                )
                bildirim_ekle(
                    conn, diger_id, "yeni_degerlendirme",
                    {"kullanici": g.user["username"], "puan": puan},
                    url_for("profile"),
                )
                conn.commit()
                bildir("flash.yorum_yapildi", "success")
            except sqlite3.IntegrityError:
                bildir("flash.yorum_zaten", "info")
            return redirect(url_for("user_profile", kullanici_id=diger_id))

        return render_template(
            "review.html", application=basvuru, diger=diger, puan=0, yorum="",
            hedef_rol="rehber" if diger_id == basvuru["user_id"] else "gezgin",
        )


# --------------------------------------------------
# ENGELLEME
# --------------------------------------------------

@app.route("/blocks")
@giris_gerekli
def blocks():
    with db() as conn:
        engellenenler = conn.execute(
            f"""
            SELECT {kullanici_alanlari('users')}, blocks.created_at AS engel_tarihi
            FROM blocks JOIN users ON blocks.blocked_id = users.id
            WHERE blocks.blocker_id = ?
            ORDER BY blocks.created_at DESC
            """,
            (g.user["id"],),
        ).fetchall()
    return render_template("blocks.html", engellenenler=engellenenler)


@app.route("/block/<int:kullanici_id>", methods=["POST"])
@giris_gerekli
def block_user(kullanici_id):
    if kullanici_id == g.user["id"]:
        bildir("flash.kendini_engelleme", "error")
        return redirect(url_for("blocks"))

    with db() as conn:
        var = conn.execute("SELECT 1 FROM users WHERE id = ?", (kullanici_id,)).fetchone()
        if var is None:
            abort(404)
        conn.execute(
            "INSERT OR IGNORE INTO blocks (blocker_id, blocked_id) VALUES (?, ?)",
            (g.user["id"], kullanici_id),
        )
        conn.commit()

    bildir("flash.engellendi", "success")
    return redirect(url_for("blocks"))


@app.route("/unblock/<int:kullanici_id>", methods=["POST"])
@giris_gerekli
def unblock_user(kullanici_id):
    with db() as conn:
        conn.execute(
            "DELETE FROM blocks WHERE blocker_id = ? AND blocked_id = ?",
            (g.user["id"], kullanici_id),
        )
        conn.commit()
    bildir("flash.engel_kalkti", "success")
    return redirect(url_for("blocks"))


# --------------------------------------------------
# SIKAYET
# --------------------------------------------------

@app.route("/report/<int:kullanici_id>", methods=["GET", "POST"])
@giris_gerekli
def report_user(kullanici_id):

    if kullanici_id == g.user["id"]:
        abort(404)

    with db() as conn:
        sikayet_edilen = conn.execute(
            f"SELECT {kullanici_alanlari('users')} FROM users WHERE id = ?",
            (kullanici_id,),
        ).fetchone()
        if sikayet_edilen is None:
            abort(404)

        if request.method == "POST":
            neden = request.form.get("reason", "")
            ayrinti = request.form.get("details", "").strip()[:1000]
            basvuru_id = request.form.get("application_id", type=int)

            if neden not in SIKAYET_NEDENLERI:
                bildir("flash.gecersiz_islem", "error")
                return redirect(url_for("report_user", kullanici_id=kullanici_id))

            # Sikayet ettigi kisiyle gercekten bir basvurusu var mi? (yoksa baglama)
            if basvuru_id:
                b = basvuru_getir(conn, basvuru_id)
                if b is None or not katilimci_mi(b, g.user["id"]):
                    basvuru_id = None

            conn.execute(
                "INSERT INTO reports (reporter_id, reported_id, application_id, reason, details) "
                "VALUES (?, ?, ?, ?, ?)",
                (g.user["id"], kullanici_id, basvuru_id, neden, ayrinti),
            )
            conn.commit()
            bildir("flash.sikayet_alindi", "success")
            return redirect(url_for("trips"))

    return render_template(
        "report.html",
        hedef=sikayet_edilen,
        nedenler=SIKAYET_NEDENLERI,
        basvuru_id=request.args.get("application", type=int),
    )


# --------------------------------------------------
# BILDIRIMLER
# --------------------------------------------------

@app.route("/notifications")
@giris_gerekli
def notifications():
    with db() as conn:
        liste = conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 50",
            (g.user["id"],),
        ).fetchall()
        conn.execute(
            "UPDATE notifications SET okundu = 1 WHERE user_id = ? AND okundu = 0",
            (g.user["id"],),
        )
        conn.commit()
    return render_template("notifications.html", bildirimler=liste)


# --------------------------------------------------
# YONETICI PANELI (sikayetler)
# --------------------------------------------------

@app.route("/admin/reports")
@giris_gerekli
@yonetici_gerekli
def admin_reports():
    with db() as conn:
        sikayetler = conn.execute(
            """
            SELECT reports.*,
                   reporter.username AS reporter_name,
                   reported.username AS reported_name,
                   reported.is_suspended AS reported_suspended
            FROM reports
            JOIN users AS reporter ON reports.reporter_id = reporter.id
            JOIN users AS reported ON reports.reported_id = reported.id
            ORDER BY (reports.status = 'open') DESC, reports.id DESC
            LIMIT 200
            """
        ).fetchall()
    return render_template("admin_reports.html", sikayetler=sikayetler)


@app.route("/admin/reports/<int:rapor_id>/resolve", methods=["POST"])
@giris_gerekli
@yonetici_gerekli
def admin_resolve(rapor_id):
    with db() as conn:
        conn.execute("UPDATE reports SET status = 'resolved' WHERE id = ?", (rapor_id,))
        conn.commit()
    bildir("flash.guncellendi", "success")
    return redirect(url_for("admin_reports"))


@app.route("/admin/users/<int:kullanici_id>/suspend", methods=["POST"])
@giris_gerekli
@yonetici_gerekli
def admin_suspend(kullanici_id):
    if kullanici_id == g.user["id"]:
        bildir("flash.gecersiz_islem", "error")
        return redirect(url_for("admin_reports"))

    with db() as conn:
        conn.execute(
            "UPDATE users SET is_suspended = 1 - is_suspended WHERE id = ?",
            (kullanici_id,),
        )
        conn.commit()
    bildir("flash.guncellendi", "success")
    return redirect(url_for("admin_reports"))


# --------------------------------------------------
# HATA SAYFALARI
# --------------------------------------------------

def _hata_sayfasi(kod, anahtar):
    return render_template("error.html", kod=kod, mesaj_anahtari=anahtar), kod


@app.errorhandler(404)
def hata_404(_e):
    return _hata_sayfasi(404, "err.404")


@app.errorhandler(403)
def hata_403(_e):
    return _hata_sayfasi(403, "err.403")


@app.errorhandler(413)
def hata_413(_e):
    return _hata_sayfasi(413, "err.413")


@app.errorhandler(CSRFError)
def hata_csrf(_e):
    return _hata_sayfasi(400, "err.csrf")


@app.errorhandler(500)
def hata_500(_e):
    return _hata_sayfasi(500, "err.500")


# --------------------------------------------------
# UYGULAMAYI BASLAT
# --------------------------------------------------

# Tablolar her durumda olusturulsun (flask run ile baslatsan da).
create_database()

if __name__ == "__main__":
    import os

    # Hata ayiklama modu sadece kendi bilgisayarinda gelistirirken acilmalidir.
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")