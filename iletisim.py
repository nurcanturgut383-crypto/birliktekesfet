"""
Kod gonderimi (e-posta / SMS).

E-posta: .env dosyasinda SMTP ayarlari doluysa gercekten gonderilir.
SMS:     Bir SMS servisi (Netgsm, Twilio vb.) hesabi gerektirir. Burada sadece
         bir YER TUTUCU var; sms_gonder() icine servis kodunu yazabilirsiniz.
         DEMO_MODE=1 iken kod ekranda gosterilir.
"""

import smtplib
from email.message import EmailMessage


def eposta_gonder(ayarlar, alici, konu, metin):
    """Gonderildiyse True, ayar yoksa veya hata olursa False."""
    if not (ayarlar.get("SMTP_HOST") and ayarlar.get("SMTP_FROM")):
        return False

    ileti = EmailMessage()
    ileti["Subject"] = konu
    ileti["From"] = ayarlar["SMTP_FROM"]
    ileti["To"] = alici
    ileti.set_content(metin)

    try:
        with smtplib.SMTP(ayarlar["SMTP_HOST"], ayarlar["SMTP_PORT"], timeout=10) as sunucu:
            sunucu.starttls()
            if ayarlar.get("SMTP_USER"):
                sunucu.login(ayarlar["SMTP_USER"], ayarlar["SMTP_PASSWORD"])
            sunucu.send_message(ileti)
        return True
    except (smtplib.SMTPException, OSError):
        return False


def sms_gonder(ayarlar, telefon, metin):
    """
    Yer tutucu: Gercek bir SMS saglayicisi baglanmadigi icin her zaman False doner.
    Baglamak icin burada saglayicinin API'sini cagirin ve basariliysa True donun.
    """
    return False
