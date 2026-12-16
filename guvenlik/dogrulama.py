"""Dogrulama yardimcilari: T.C. kimlik, telefon, tek kullanimlik kodlar."""

import hashlib
import hmac
import re
import secrets


# --------------------------------------------------
# T.C. KIMLIK NUMARASI
# --------------------------------------------------

def tc_kimlik_gecerli_mi(tc):
    """
    T.C. kimlik numarasinin BICIMINI (algoritmasini) kontrol eder.
    DIKKAT: Bu, kisinin gercekten o numaranin sahibi oldugunu kanitlamaz.
    Gercek dogrulama icin NVI Kimlik Paylasim Sistemi'ne (kurumsal yetki) gerekir.
    """
    if not isinstance(tc, str) or not re.fullmatch(r"[1-9]\d{10}", tc):
        return False
    d = [int(c) for c in tc]
    onuncu = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
    on_birinci = sum(d[:10]) % 10
    return d[9] == onuncu and d[10] == on_birinci


def tc_ozeti(tc, gizli_anahtar):
    """
    TC numarasi veritabaninda DUZ YAZI olarak SAKLANMAZ.
    Sadece tek yonlu (HMAC) ozet saklanir; boylece ayni numara iki hesapta
    kullanilamaz ama numara geri cikarilamaz.
    """
    return hmac.new(
        gizli_anahtar.encode("utf-8"), tc.encode("utf-8"), hashlib.sha256
    ).hexdigest()


# --------------------------------------------------
# TELEFON
# --------------------------------------------------

def telefon_normalize(metin):
    """Turkiye cep telefonunu +905XXXXXXXXX bicimine cevirir; gecersizse None."""
    rakamlar = re.sub(r"\D", "", metin or "")
    if rakamlar.startswith("90") and len(rakamlar) == 12:
        pass
    elif rakamlar.startswith("0") and len(rakamlar) == 11:
        rakamlar = "90" + rakamlar[1:]
    elif len(rakamlar) == 10 and rakamlar.startswith("5"):
        rakamlar = "90" + rakamlar
    else:
        return None
    if rakamlar[2] != "5":
        return None
    return "+" + rakamlar


def telefon_maskele(telefon):
    if not telefon or len(telefon) < 6:
        return ""
    return telefon[:4] + " *** ** " + telefon[-2:]


# --------------------------------------------------
# TEK KULLANIMLIK KOD
# --------------------------------------------------

def kod_uret():
    return f"{secrets.randbelow(1_000_000):06d}"


def kod_ozeti(kod, gizli_anahtar):
    return hmac.new(
        gizli_anahtar.encode("utf-8"), kod.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def kod_dogru_mu(girilen, ozet, gizli_anahtar):
    return hmac.compare_digest(kod_ozeti(girilen, gizli_anahtar), ozet)
