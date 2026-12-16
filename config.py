"""
Birlikte Kesfet - ayarlar

Ayarlar ana klasordeki .env dosyasindan okunur.
.env yoksa ilk calistirmada otomatik olusturulur (rastgele SECRET_KEY ile).
"""

import os
import secrets
from datetime import timedelta
from pathlib import Path

TEMEL_KLASOR = Path(__file__).resolve().parent
ENV_DOSYASI = TEMEL_KLASOR / ".env"


def _env_yukle():
    """Basit .env okuyucu (ek paket gerektirmez)."""
    if not ENV_DOSYASI.exists():
        ENV_DOSYASI.write_text(
            "# Birlikte Kesfet ayarlari - bu dosyayi kimseyle paylasma!\n"
            f"SECRET_KEY={secrets.token_hex(32)}\n"
            "# 1 = gelistirme/sunum modu: dogrulama kodlari ekranda gosterilir.\n"
            "# Gercek kullanimda 0 yapin ve SMTP ayarlarini doldurun.\n"
            "DEMO_MODE=1\n"
            "# Yonetici hesaplari (virgulle ayirin). Bu e-postayla kayit olan\n"
            "# ve e-postasini dogrulayan kisi sikayet panelini gorebilir.\n"
            "ADMIN_EMAILS=\n"
            "# Sadece https ile yayinlarken 1 yapin.\n"
            "COOKIE_SECURE=0\n"
            "# Profil fotografinda yuz aranir (1) veya aranmaz (0).\n"
            "FOTO_YUZ_ZORUNLU=1\n"
            "# E-posta gonderimi icin (isteğe bagli):\n"
            "SMTP_HOST=\n"
            "SMTP_PORT=587\n"
            "SMTP_USER=\n"
            "SMTP_PASSWORD=\n"
            "SMTP_FROM=\n",
            encoding="utf-8",
        )

    for satir in ENV_DOSYASI.read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#") or "=" not in satir:
            continue
        anahtar, deger = satir.split("=", 1)
        os.environ.setdefault(anahtar.strip(), deger.strip())


_env_yukle()


def _acik_mi(ad, varsayilan="0"):
    return os.environ.get(ad, varsayilan).strip() == "1"


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "")

    # Veritabani ve yuklemeler
    VERITABANI_YOLU = TEMEL_KLASOR / "instance" / "birlikte_kesfet.db"
    YUKLEME_KLASORU = TEMEL_KLASOR / "static" / "uploads" / "profil"
    MAX_CONTENT_LENGTH = 4 * 1024 * 1024  # en fazla 4 MB yukleme

    # Oturum cerezi guvenligi
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _acik_mi("COOKIE_SECURE")
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # CSRF jetonu oturum boyunca gecerli olsun
    WTF_CSRF_TIME_LIMIT = None

    # Ozellik ayarlari
    DEMO_MODE = _acik_mi("DEMO_MODE", "1")
    FOTO_YUZ_ZORUNLU = _acik_mi("FOTO_YUZ_ZORUNLU", "1")
    ADMIN_EMAILS = {
        e.strip().lower()
        for e in os.environ.get("ADMIN_EMAILS", "").split(",")
        if e.strip()
    }

    # KVKK: aydinlatma metninde gorunen iletisim adresi (.env icinde KVKK_ILETISIM ile degistirin)
    KVKK_ILETISIM = os.environ.get("KVKK_ILETISIM", "iletisim@birlikte-kesfet.example")

    # E-posta (SMTP)
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587") or 587)
    SMTP_USER = os.environ.get("SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_FROM = os.environ.get("SMTP_FROM", "")

    # Kod ayarlari
    KOD_GECERLILIK_DAKIKA = 10
    KOD_EN_FAZLA_DENEME = 5
    KOD_TEKRAR_BEKLEME_SANIYE = 30