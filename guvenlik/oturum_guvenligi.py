"""Oturum guvenligi: cerez ayarlari, guvenlik basliklari, giris denemesi siniri."""

import time
from collections import defaultdict, deque

from flask import request, session

# --------------------------------------------------
# GIRIS DENEMESI SINIRI (kaba kuvvet saldirisina karsi)
# --------------------------------------------------

_PENCERE_SANIYE = 10 * 60   # 10 dakika
_EN_FAZLA_HATA = 5
_denemeler = defaultdict(deque)


def giris_engelli_mi(anahtar):
    simdi = time.time()
    kuyruk = _denemeler[anahtar]
    while kuyruk and simdi - kuyruk[0] > _PENCERE_SANIYE:
        kuyruk.popleft()
    return len(kuyruk) >= _EN_FAZLA_HATA


def basarisiz_giris_kaydet(anahtar):
    _denemeler[anahtar].append(time.time())


def giris_temizle(anahtar):
    _denemeler.pop(anahtar, None)


# --------------------------------------------------
# OTURUM
# --------------------------------------------------

def yeni_oturum_baslat(kullanici_id, kullanici_adi):
    """Giriste eski oturumu tamamen siler (session fixation korumasi)."""
    dil = session.get("lang")
    session.clear()
    session.permanent = True
    session["user_id"] = kullanici_id
    session["username"] = kullanici_adi
    if dil:
        session["lang"] = dil


# --------------------------------------------------
# GUVENLIK BASLIKLARI
# --------------------------------------------------

def oturum_guvenligini_yapilandir(app):
    @app.after_request
    def guvenlik_basliklari(yanit):
        yanit.headers["X-Content-Type-Options"] = "nosniff"
        yanit.headers["X-Frame-Options"] = "DENY"
        yanit.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        yanit.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        yanit.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data: https://tile.openstreetmap.org; "
             "style-src 'self' https://unpkg.com; "
            "script-src 'self' https://unpkg.com; "
            "frame-ancestors 'none'; "
            "form-action 'self'; "
            "base-uri 'self'"
        )
        if app.config.get("SESSION_COOKIE_SECURE"):
            yanit.headers["Strict-Transport-Security"] = "max-age=31536000"
        # Giris yapmis kullanicinin sayfalari onbellekte kalmasin
        if session.get("user_id") and request.endpoint != "static":
            yanit.headers["Cache-Control"] = "no-store"
        return yanit