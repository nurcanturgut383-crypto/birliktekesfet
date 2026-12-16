"""
Icerik denetimi: mesaj, yorum ve profil yazilarini gondermeden once kontrol eder.

Engellenenler:
  - kufur / argo (Turkce ve Ingilizce)
  - IBAN
  - kredi / banka karti bilgisi
  - T.C. kimlik numarasi

icerik_denetle(metin) -> None (sorun yok) veya
                         "kufur" | "iban" | "kart" | "tc"  (uyari anahtari)
"""

import re

from guvenlik.dogrulama import tc_kimlik_gecerli_mi

# --------------------------------------------------
# YARDIMCI: yazim normallestirme
# --------------------------------------------------

_TR_HARITA = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_LEET_HARITA = str.maketrans("013457@$!", "oieastas" + "i")


def _kucult(metin):
    metin = metin.replace("İ", "i").replace("I", "ı")
    return metin.lower()


def _sadelestir(metin):
    """Kucuk harf + Turkce karakterleri ASCII'ye cevir (ç->c, ş->s ...)."""
    return _kucult(metin).translate(_TR_HARITA)


def _tekrarlari_azalt(kelime):
    """'amkkkk' -> 'amk', 'siiiktir' -> 'siktir'"""
    return re.sub(r"(.)\1+", r"\1", kelime)


# --------------------------------------------------
# KUFUR / ARGO LISTESI (sadelestirilmis yazimla)
# --------------------------------------------------

# Tam eslesmesi gereken kelimeler
_TAM_KELIMELER = {
    "amk", "aq", "amq", "amcik", "sik", "bok", "yarak", "gavat", "ibne",
    "pust", "kahpe", "salak", "aptal", "gerizekali", "dangalak", "embesil",
    "serefsiz", "pezevenk", "orospu", "fahise", "siktir", "sikik",
    "fuck", "fucker", "fucking", "fucked", "shit", "shitty", "bitch",
    "asshole", "bastard", "cunt", "slut", "whore", "motherfucker",
}

# Ile baslayan kelimeler (ek almis halleri de yakalar)
_ONEKLER = (
    "siktir", "sikim", "sikis", "sikeyim", "orospu", "yarrak", "yarak",
    "amcik", "aminakoy", "aminakod", "pezevenk", "gavat", "serefsiz",
    "gerizekali", "dangalak", "boktan", "fuck", "motherfuck", "bitch",
    "asshole", "ibneler", "pustlar", "kahpe", "salak", "aptal", "embesil",
)

# Harf harf ayrilmis yazimi yakalamak icin (s.i.k.t.i.r) - uzun kokler
_UZUN_KOKLER = (
    "siktir", "orospu", "yarak", "pezevenk", "serefsiz", "gerizekali",
    "dangalak", "motherfucker", "fuck",
)

_TAM_KELIMELER_AZ = {_tekrarlari_azalt(k) for k in _TAM_KELIMELER}
_ONEKLER_AZ = tuple(_tekrarlari_azalt(k) for k in _ONEKLER)
_UZUN_KOKLER_AZ = tuple(_tekrarlari_azalt(k) for k in _UZUN_KOKLER)


def _kufur_var_mi(metin):
    # 'piç' aksan gerektirir; 'pic' Ingilizcede 'resim' demek, o yuzden ham metinde ara
    ham = _kucult(metin)
    if re.search(r"\bpiç\w*", ham) or re.search(r"\bgöt(ünü|ün|veren|lek)\w*", ham):
        return True

    sade = _sadelestir(metin)
    kelimeler = re.findall(r"[a-z0-9@$!]+", sade)

    for kelime in kelimeler:
        # 1) yazildigi gibi, 2) leet duzeltmesi (s1kt1r, @mk)
        for varyant in {kelime, kelime.translate(_LEET_HARITA)}:
            azaltilmis = _tekrarlari_azalt(varyant)
            if azaltilmis in _TAM_KELIMELER_AZ:
                return True
            if azaltilmis.startswith(_ONEKLER_AZ):
                return True

    # Harfler arasina bosluk/nokta konarak yazilmis (s i k t i r, s.i.k.t.i.r)
    sadece_harf = re.sub(r"[^a-z]", "", sade)
    sadece_harf_az = _tekrarlari_azalt(sadece_harf)
    if any(kok in sadece_harf_az for kok in _UZUN_KOKLER_AZ):
        return True

    return False


# --------------------------------------------------
# IBAN
# --------------------------------------------------

def _iban_checksum_gecerli(iban):
    iban = iban.upper()
    if not (15 <= len(iban) <= 34):
        return False
    duzen = iban[4:] + iban[:4]
    sayisal = "".join(str(int(c, 36)) for c in duzen if c.isalnum())
    try:
        return int(sayisal) % 97 == 1
    except ValueError:
        return False


def _iban_var_mi(metin):
    # "IBAN" kelimesinin kendisi (odeme bilgisi isteme/paylasma)
    sade = _sadelestir(metin)
    if re.search(r"\biban\b", sade):
        return True

    # Bosluk, tire, nokta temizlenmis metinde ulke kodu + 2 rakam ile baslayan diziler
    birlesik = re.sub(r"[\s\-\.]", "", metin)
    for eslesme in re.finditer(r"[A-Za-z]{2}\d{2}[A-Za-z0-9]{11,30}", birlesik):
        parca = eslesme.group(0)
        for uzunluk in range(15, min(len(parca), 34) + 1):
            if _iban_checksum_gecerli(parca[:uzunluk]):
                return True
    # Turk IBAN bicimi (TR + 24 hane), checksum tutmasa bile engelle
    if re.search(r"\bTR\s?\d{2}(\s?\d{4}){5}\s?\d{2}\b", metin, flags=re.IGNORECASE):
        return True
    return False


# --------------------------------------------------
# KART NUMARASI (Luhn)
# --------------------------------------------------

def _luhn_gecerli(rakamlar):
    toplam = 0
    for i, c in enumerate(reversed(rakamlar)):
        d = int(c)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        toplam += d
    return toplam % 10 == 0


def _kart_var_mi(metin):
    # CVV/CVC kodu gecen mesajlar kart bilgisi paylasimidir
    if re.search(r"\b(cvv|cvc)\b", _sadelestir(metin)):
        return True
    # 13-19 haneli, bosluk/tire ile bolunmus rakam dizileri
    for eslesme in re.finditer(r"(?<!\d)\d(?:[ \-]?\d){12,18}(?!\d)", metin):
        rakamlar = re.sub(r"\D", "", eslesme.group(0))
        if 13 <= len(rakamlar) <= 19 and _luhn_gecerli(rakamlar):
            return True
    # 4'erli gruplanmis 16 hane (Luhn tutmasa bile kart gibi gorunur)
    if re.search(r"(?<!\d)\d{4}[ \-]\d{4}[ \-]\d{4}[ \-]\d{4}(?!\d)", metin):
        return True
    return False


# --------------------------------------------------
# T.C. KIMLIK NO
# --------------------------------------------------

def _tc_var_mi(metin):
    for eslesme in re.finditer(r"(?<!\d)\d{11}(?!\d)", metin):
        if tc_kimlik_gecerli_mi(eslesme.group(0)):
            return True
    return False


# --------------------------------------------------
# ANA FONKSIYON
# --------------------------------------------------

def icerik_denetle(metin):
    """Sorun yoksa None, varsa uyari anahtari doner."""
    if not metin:
        return None
    if _iban_var_mi(metin):
        return "iban"
    if _kart_var_mi(metin):
        return "kart"
    if _tc_var_mi(metin):
        return "tc"
    if _kufur_var_mi(metin):
        return "kufur"
    return None
