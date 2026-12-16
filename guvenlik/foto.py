"""
Profil fotografi: yukleme guvenligi + yuz kontrolu.

Guvenlik:
  - Dosya gercekten bir resim mi (Pillow ile acilir)? Sadece JPEG/PNG/WEBP.
  - Resim yeniden kodlanir (EXIF/konum bilgisi ve gizli veri silinir).
  - Dosya adi rastgele uretilir (kullanicinin verdigi ad kullanilmaz).

Yuz kontrolu:
  - OpenCV'nin Haar cascade yuz bulucusu kullanilir.
  - Bu yontem "fotografta bir yuz var mi" sorusunu cevaplar; fotografin
    GERCEKTEN o kisiye ait oldugunu kanitlayamaz. Bunu sunumda dürüstçe belirtin.
"""

import uuid
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

try:
    import cv2
    import numpy as np

    _CASCADE_YOLU = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    _YUZ_BULUCU = cv2.CascadeClassifier(str(_CASCADE_YOLU))
    YUZ_KONTROLU_VAR = not _YUZ_BULUCU.empty()
except Exception:  # opencv kurulu degilse site yine calisir
    YUZ_KONTROLU_VAR = False
    _YUZ_BULUCU = None

Image.MAX_IMAGE_PIXELS = 40_000_000
IZINLI_FORMATLAR = {"JPEG", "PNG", "WEBP"}
EN_KUCUK_KENAR = 200
CIKTI_KENAR = 640


def _yuz_say(rgb_resim):
    """Fotograftaki yuz sayisini ve en buyuk yuzun resme orani doner."""
    gri = np.array(rgb_resim.convert("L"))
    yuksek, genis = gri.shape
    en_kucuk_yuz = max(48, int(min(yuksek, genis) * 0.12))
    yuzler = _YUZ_BULUCU.detectMultiScale(
        gri, scaleFactor=1.1, minNeighbors=5, minSize=(en_kucuk_yuz, en_kucuk_yuz)
    )
    if len(yuzler) == 0:
        return 0, 0.0
    en_buyuk = max(int(w) for (_x, _y, w, _h) in yuzler)
    return len(yuzler), en_buyuk / float(genis)


def profil_fotografi_kaydet(dosya, klasor, yuz_zorunlu=True):
    """
    Basarili: (dosya_adi, None)
    Hatali:   (None, hata_anahtari)   -> hata anahtari diller.py'de cevrilir
    """
    if dosya is None or not getattr(dosya, "filename", ""):
        return None, "foto.yok"

    try:
        resim = Image.open(dosya.stream)
        resim.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
        return None, "foto.gecersiz"

    if resim.format not in IZINLI_FORMATLAR:
        return None, "foto.format"

    resim = ImageOps.exif_transpose(resim).convert("RGB")
    genis, yuksek = resim.size
    if min(genis, yuksek) < EN_KUCUK_KENAR:
        return None, "foto.kucuk"

    if yuz_zorunlu and YUZ_KONTROLU_VAR:
        # Hizli kontrol icin buyuk resmi kucult
        kontrol = resim.copy()
        kontrol.thumbnail((900, 900))
        yuz_sayisi, oran = _yuz_say(kontrol)
        if yuz_sayisi == 0:
            return None, "foto.yuz_yok"
        if oran < 0.12:
            return None, "foto.yuz_kucuk"

    resim.thumbnail((CIKTI_KENAR, CIKTI_KENAR))

    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    dosya_adi = uuid.uuid4().hex + ".jpg"
    resim.save(klasor / dosya_adi, "JPEG", quality=85, optimize=True)
    return dosya_adi, None


def fotografi_sil(klasor, dosya_adi):
    if not dosya_adi:
        return
    # Yol atlatma (../) saldirisina karsi sadece dosya adi kismini kullan
    yol = Path(klasor) / Path(dosya_adi).name
    try:
        yol.unlink(missing_ok=True)
    except OSError:
        pass
