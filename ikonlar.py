"""Site ikonlari.

Emoji yerine tum cihazlarda ayni gorunen, renk ve boyutu yaziyi izleyen
satir ici (inline) SVG ikonlar kullanilir. Sablonlarda su sekilde cagrilir:

    {{ ikon('pin') }}

Dis dosya ya da internet baglantisi gerekmez.
Yeni ikon eklemek icin IKONLAR sozlugune ad ve SVG ic kismi eklemeniz yeterlidir.
"""

from markupsafe import Markup

# 24x24 alanda, cizgi (stroke) tabanli ikonlar.
IKONLAR = {
    "pin": '<path d="M12 21s-7-6.2-7-11a7 7 0 1 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.2 8.2-8 9-4.8-.8-8-4.5-8-9V6l8-3z"/><path d="M8.5 12l2.5 2.5 4.5-4.5"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
    "phone": '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
    "id": '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="11" r="2"/>'
          '<path d="M6 16c.6-1.6 1.8-2.4 3-2.4s2.4.8 3 2.4M14.5 10h4M14.5 13.5h3"/>',
    "bell": '<path d="M6 16v-5a6 6 0 1 1 12 0v5l1.5 2h-15L6 16z"/><path d="M10 21h4"/>',
    "home": '<path d="M3 11l9-7.5 9 7.5"/><path d="M5.5 9.5V20h13V9.5"/><path d="M10 20v-5h4v5"/>',
    "bag": '<rect x="3" y="7.5" width="18" height="12.5" rx="2"/>'
           '<path d="M9 7.5v-2A1.5 1.5 0 0 1 10.5 4h3A1.5 1.5 0 0 1 15 5.5v2M3 13h18"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15.5" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    "flag": '<path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/>',
    "message": '<path d="M4 5.5h16a1 1 0 0 1 1 1V16a1 1 0 0 1-1 1H10l-4.5 3.5V17H4a1 1 0 0 1-1-1V6.5a1 1 0 0 1 1-1z"/>',
    "camera": '<path d="M4 8h3l1.5-2.5h7L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/>'
              '<circle cx="12" cy="13" r="3.5"/>',
    "ban": '<circle cx="12" cy="12" r="9"/><path d="M5.6 5.6l12.8 12.8"/>',
    "hourglass": '<path d="M7 3h10M7 21h10M8 3c0 4 8 5 8 9s-8 5-8 9M16 3c0 4-8 5-8 9s8 5 8 9"/>',
    "map": '<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2-6-2z"/><path d="M9 4v14M15 6v14"/>',
    "alert": '<path d="M12 3.5l9.5 16.5h-19L12 3.5z"/><path d="M12 10v4.5M12 17.5v.01"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>',
    "ayar": '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
    "ucak": '<path d="M21 3L3 10.5l6.5 2.5L12 19.5 21 3z"/><path d="M9.5 13L21 3"/>',
    "bulb": '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
    "gunes": '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6L7 7M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/>',
    "rota": '<circle cx="6" cy="18" r="2.2"/><circle cx="18" cy="6" r="2.2"/><path d="M8.2 18H15a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h6.8"/>',
    "bilgi": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.01"/>',
    "yildiz": '<path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.8-5.2 2.8 1-5.9L3.5 9.7l5.9-.8L12 3.5z"/>',
    "ay": '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
    "ok-sag": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "ok-sol": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    "asagi": '<path d="M6 9l6 6 6-6"/>',
    # Selcuklu cini desenini (sekizgen yildiz) anan logo isareti
    "logo": '<rect x="5.5" y="5.5" width="13" height="13" rx="1"/>'
            '<rect x="5.5" y="5.5" width="13" height="13" rx="1" transform="rotate(45 12 12)"/>'
            '<circle cx="12" cy="12" r="2"/>',
}

_OZNITELIK = (
    'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"'
)


def ikon(ad, sinif=""):
    """Verilen adli ikonu SVG olarak dondurur. Bilinmeyen ad bos doner."""
    icerik = IKONLAR.get(ad)
    if icerik is None:
        return Markup("")
    siniflar = "ikon ikon-" + ad
    if sinif and all(c.isalnum() or c in "-_ " for c in sinif):
        siniflar += " " + sinif
    return Markup('<svg class="%s" %s>%s</svg>' % (siniflar, _OZNITELIK, icerik))