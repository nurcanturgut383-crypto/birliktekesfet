"""
Sabit veriler: iller, gezi rotalari, buluşma noktasi onerileri.

Rota ekleme/duzenleme: ROTALAR listesine _rota(...) satiri eklemeniz yeterli.
Her durak: (ad_tr, ad_en, aciklama_tr, aciklama_en)
"""

from urllib.parse import quote_plus

# --------------------------------------------------
# ILLER (81)
# --------------------------------------------------

_ILLER_HAM = [
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara",
    "Antalya", "Ardahan", "Artvin", "Aydın", "Balıkesir", "Bartın", "Batman",
    "Bayburt", "Bilecik", "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa",
    "Çanakkale", "Çankırı", "Çorum", "Denizli", "Diyarbakır", "Düzce", "Edirne",
    "Elazığ", "Erzincan", "Erzurum", "Eskişehir", "Gaziantep", "Giresun",
    "Gümüşhane", "Hakkâri", "Hatay", "Iğdır", "Isparta", "İstanbul", "İzmir",
    "Kahramanmaraş", "Karabük", "Karaman", "Kars", "Kastamonu", "Kayseri",
    "Kilis", "Kırıkkale", "Kırklareli", "Kırşehir", "Kocaeli", "Konya", "Kütahya",
    "Malatya", "Manisa", "Mardin", "Mersin", "Muğla", "Muş", "Nevşehir", "Niğde",
    "Ordu", "Osmaniye", "Rize", "Sakarya", "Samsun", "Siirt", "Sinop", "Sivas",
    "Şanlıurfa", "Şırnak", "Tekirdağ", "Tokat", "Trabzon", "Tunceli", "Uşak",
    "Van", "Yalova", "Yozgat", "Zonguldak",
]

_TR_SIRA = "abcçdefgğhıijklmnoöprsştuüvyz"


def _tr_anahtar(kelime):
    kelime = kelime.replace("İ", "i").replace("I", "ı").lower().replace("â", "a").replace("î", "i")
    return [_TR_SIRA.index(c) if c in _TR_SIRA else 99 for c in kelime]


# Sivas en basta, digerleri Turkce alfabe sirasiyla
ILLER = ["Sivas"] + sorted((i for i in _ILLER_HAM if i != "Sivas"), key=_tr_anahtar)
assert len(ILLER) == 81, "Il sayisi 81 olmali"


def il_gecerli_mi(il):
    return il in ILLER


# --------------------------------------------------
# ROTALAR
# --------------------------------------------------

def _rota(slug, il, baslik, ozet, sure, sezon, duraklar, one_cikan=False):
    return {
        "slug": slug,
        "il": il,
        "baslik": {"tr": baslik[0], "en": baslik[1]},
        "ozet": {"tr": ozet[0], "en": ozet[1]},
        "sure": {"tr": sure[0], "en": sure[1]},
        "sezon": {"tr": sezon[0], "en": sezon[1]},
        "duraklar": [
            {
                "ad": {"tr": d[0], "en": d[1]},
                "aciklama": {"tr": d[2], "en": d[3]},
                "harita": "https://www.google.com/maps/search/?api=1&query="
                + quote_plus(f"{d[0]} {il}"),
            }
            for d in duraklar
        ],
        "one_cikan": one_cikan,
    }


ROTALAR = [
    # ---------------- SIVAS ----------------
    _rota(
        "sivas-selcuklu-medreseleri", "Sivas",
        ("Sivas Selçuklu Medreseleri Yürüyüşü", "Sivas Seljuk Madrasas Walk"),
        ("Şehir merkezinde birbirine çok yakın Selçuklu eserlerini yürüyerek gezdiğin klasik Sivas rotası.",
         "The classic Sivas route: Seljuk monuments clustered in the city centre, all reachable on foot."),
        ("Yarım gün", "Half a day"),
        ("Tüm yıl; ilkbahar ve sonbahar en keyiflisi", "All year; spring and autumn are the most pleasant"),
        [
            ("Çifte Minareli Medrese", "Twin Minaret Madrasa",
             "13. yüzyıldan kalma, taç kapısı ve çini süslemeleriyle Sivas'ın simgelerinden biri.",
             "A 13th-century landmark of Sivas, known for its grand portal and tile decoration."),
            ("Gök Medrese", "Gök Madrasa (Sahibiye)",
             "Adını mavi çinilerinden alan, cephesindeki taş işçiliğiyle ünlü Selçuklu medresesi.",
             "A Seljuk madrasa named after its blue tiles, famous for the stonework of its façade."),
            ("Buruciye Medresesi", "Buruciye Madrasa",
             "Avlusu ve kemerli revakları ile sakin bir mola noktası.",
             "A calm stop with a courtyard and arched arcades."),
            ("Şifaiye Medresesi", "Şifaiye Madrasa",
             "Hem hastane hem tıp medresesi olarak kullanılmış, 1217 tarihli önemli bir yapı.",
             "Used as both a hospital and a medical school; an important building dating to 1217."),
            ("Sivas Ulu Camii", "Sivas Grand Mosque",
             "Şehrin en eski camilerinden biri; sade ve etkileyici bir iç mekâna sahip.",
             "One of the city's oldest mosques, with a simple and impressive interior."),
        ],
        one_cikan=True,
    ),
    _rota(
        "sivas-kongre-ve-lezzet", "Sivas",
        ("Sivas Kongre ve Lezzet Turu", "Sivas Congress and Flavours Tour"),
        ("1919 Sivas Kongresi'nin izlerini sür, ardından Sivas mutfağını tat.",
         "Follow the traces of the 1919 Sivas Congress, then taste Sivas cuisine."),
        ("Yarım gün", "Half a day"),
        ("Tüm yıl", "All year"),
        [
            ("Sivas Kongre ve Etnografya Müzesi", "Sivas Congress and Ethnography Museum",
             "Kongrenin yapıldığı tarihi binada hem Kurtuluş Savaşı hem yöresel kültür sergilenir.",
             "Housed in the historic building where the Congress was held; shows both the War of Independence and local culture."),
            ("Tarihi Kent Meydanı", "Historic City Square",
             "Şehrin kalbi; çevresindeki tarihi yapılara kısa bir yürüyüşle ulaşılır.",
             "The heart of the city, with historic buildings a short walk away."),
            ("Sivas köftesi", "Sivas köfte (local meatballs)",
             "Sivas'a özgü köfteyi yerel bir lokantada deneyin; yanında madımak yemeği de sorabilirsiniz.",
             "Try Sivas's own köfte at a local restaurant; you can also ask for the madımak dish."),
        ],
        one_cikan=True,
    ),
    _rota(
        "kangal-ve-yildiz-dagi", "Sivas",
        ("Kangal Şifa ve Yıldız Dağı Doğa Rotası", "Kangal Thermal Waters and Yıldız Mountain Nature Route"),
        ("Kangal'ın ünlü balıklı kaplıcası ve kışın kayak, yazın doğa yürüyüşü için Yıldız Dağı.",
         "Kangal's famous fish thermal spring, plus Yıldız Mountain for skiing in winter and hiking in summer."),
        ("1 tam gün (iki ayrı durak, araç gerekir)", "1 full day (two separate stops, a vehicle is needed)"),
        ("Kaplıca tüm yıl; kayak kış aylarında", "Spa all year; skiing in winter"),
        [
            ("Kangal Balıklı Kaplıca", "Kangal Fish Spa (Balıklı Kaplıca)",
             "Sıcak su havuzlarında küçük balıkların bulunduğu, dünyada az rastlanan bir kaplıca.",
             "A rare thermal spring where small fish live in the warm pools."),
            ("Yıldız Dağı Kayak Merkezi", "Yıldız Mountain Ski Resort",
             "Kışın kayak, yazın yürüyüş ve manzara için şehir merkezine yakın bir doğa durağı.",
             "Skiing in winter, hiking and views in summer, close to the city centre."),
        ],
        one_cikan=True,
    ),
    _rota(
        "divrigi-unesco", "Sivas",
        ("Divriği UNESCO Günü", "Divriği UNESCO Day"),
        ("UNESCO Dünya Mirası Listesi'ndeki Divriği Ulu Camii ve Darüşşifası için günübirlik gezi.",
         "A day trip to the Divriği Great Mosque and Hospital, a UNESCO World Heritage Site."),
        ("1 tam gün (merkezden yaklaşık 2-3 saatlik yol)", "1 full day (about 2-3 hours' drive from the centre)"),
        ("İlkbahar ve yaz", "Spring and summer"),
        [
            ("Divriği Ulu Camii ve Darüşşifası", "Divriği Great Mosque and Hospital",
             "Taş oymacılığının zirvesi sayılan kapıları ile 1985'ten beri UNESCO Dünya Mirası.",
             "On the UNESCO World Heritage list since 1985, famous for its richly carved stone portals."),
            ("Divriği Kalesi", "Divriği Castle",
             "İlçeye yukarıdan bakan kale; manzara ve fotoğraf için güzel bir mola.",
             "The castle overlooking the town; a good stop for views and photos."),
        ],
        one_cikan=True,
    ),
    # ---------------- TURKIYE ----------------
    _rota(
        "istanbul-tarihi-yarimada", "İstanbul",
        ("İstanbul Tarihi Yarımada ve Boğaz", "Istanbul Historic Peninsula and the Bosphorus"),
        ("İstanbul'un klasik rotası: tarihi yapılar, çarşı ve Boğaz manzarası.",
         "The classic Istanbul route: historic sites, the bazaar and Bosphorus views."),
        ("1-2 gün", "1-2 days"),
        ("İlkbahar ve sonbahar", "Spring and autumn"),
        [
            ("Ayasofya", "Hagia Sophia", "Bin yılı aşkın tarihiyle dünyanın en etkileyici yapılarından biri.",
             "One of the world's most impressive buildings, with over a thousand years of history."),
            ("Sultanahmet Camii", "Blue Mosque", "İç mekânındaki mavi çinilerle 'Mavi Cami' olarak bilinir.",
             "Known as the Blue Mosque for the blue tiles inside."),
            ("Topkapı Sarayı", "Topkapı Palace", "Osmanlı padişahlarının yüzyıllarca yaşadığı saray ve müze.",
             "The palace and museum where Ottoman sultans lived for centuries."),
            ("Kapalıçarşı", "Grand Bazaar", "Binlerce dükkânıyla dünyanın en eski ve en büyük kapalı çarşılarından.",
             "One of the oldest and largest covered markets in the world."),
            ("Galata Kulesi", "Galata Tower", "Şehrin panoramik manzarası için en sevilen noktalardan biri.",
             "One of the favourite spots for a panoramic view of the city."),
        ],
    ),
    _rota(
        "kapadokya", "Nevşehir",
        ("Kapadokya Peri Bacaları", "Cappadocia Fairy Chimneys"),
        ("Peri bacaları, kaya kiliseler ve gün doğumunda balon manzarası.",
         "Fairy chimneys, rock-cut churches and balloons at sunrise."),
        ("2 gün", "2 days"),
        ("İlkbahar ve sonbahar", "Spring and autumn"),
        [
            ("Göreme Açık Hava Müzesi", "Göreme Open-Air Museum", "Kayalara oyulmuş freskli kiliseler.",
             "Rock-cut churches with frescoes."),
            ("Uçhisar Kalesi", "Uçhisar Castle", "Bölgenin en yüksek noktalarından biri; geniş manzara.",
             "One of the highest points in the region, with wide views."),
            ("Paşabağları", "Paşabağları (Monks Valley)", "Üç başlı peri bacalarıyla ünlü vadi.",
             "A valley famous for its multi-headed fairy chimneys."),
            ("Ürgüp", "Ürgüp", "Taş evleri, butik otelleri ve yerel şarap kültürüyle sakin bir kasaba.",
             "A calm town with stone houses, boutique hotels and local wine culture."),
        ],
    ),
    _rota(
        "efes-ve-sirince", "İzmir",
        ("Efes ve Şirince", "Ephesus and Şirince"),
        ("Antik kent, Meryem Ana Evi ve taş evleriyle şirin Şirince köyü.",
         "The ancient city, the House of the Virgin Mary and the charming stone village of Şirince."),
        ("1 gün", "1 day"),
        ("İlkbahar ve sonbahar", "Spring and autumn"),
        [
            ("Efes Antik Kenti", "Ephesus Ancient City", "Celsus Kütüphanesi ve Büyük Tiyatro ile Anadolu'nun en iyi korunmuş antik kentlerinden.",
             "With the Library of Celsus and the Great Theatre, one of Anatolia's best-preserved ancient cities."),
            ("Meryem Ana Evi", "House of the Virgin Mary", "Ormanlık bir tepede sakin bir hac ve ziyaret yeri.",
             "A quiet pilgrimage and visiting place on a wooded hill."),
            ("Şirince", "Şirince Village", "Taş evleri, meyve şarapları ve dar sokaklarıyla küçük bir köy.",
             "A small village with stone houses, fruit wines and narrow streets."),
        ],
    ),
    _rota(
        "pamukkale-hierapolis", "Denizli",
        ("Pamukkale ve Hierapolis", "Pamukkale and Hierapolis"),
        ("Beyaz travertenler ve hemen yanındaki antik kent.",
         "White travertine terraces and the ancient city right next to them."),
        ("Yarım gün - 1 gün", "Half a day to 1 day"),
        ("Tüm yıl; gün batımı çok güzel", "All year; sunset is beautiful"),
        [
            ("Pamukkale Travertenleri", "Pamukkale Travertines", "Kalsiyum birikimiyle oluşmuş beyaz teraslar (UNESCO).",
             "White terraces formed by calcium deposits (UNESCO)."),
            ("Hierapolis Antik Kenti", "Hierapolis Ancient City", "Antik tiyatro ve mezarlığıyla travertenlerin üstünde yer alır.",
             "Sits above the travertines with an ancient theatre and necropolis."),
            ("Kleopatra Antik Havuzu", "Cleopatra's Antique Pool", "Antik sütunların arasında yüzülebilen termal havuz.",
             "A thermal pool where you can swim among ancient columns."),
        ],
    ),
    _rota(
        "antalya-kaleici", "Antalya",
        ("Antalya Kaleiçi ve Çevresi", "Antalya Old Town and Surroundings"),
        ("Tarihi liman, şelaleler ve antik tiyatro bir arada.",
         "The old harbour, waterfalls and an ancient theatre in one route."),
        ("1-2 gün", "1-2 days"),
        ("İlkbahar, sonbahar ve kış başı", "Spring, autumn and early winter"),
        [
            ("Kaleiçi", "Kaleiçi (Old Town)", "Dar sokakları, Osmanlı evleri ve tarihi limanıyla şehrin eski merkezi.",
             "The old centre, with narrow streets, Ottoman houses and the historic harbour."),
            ("Hadrian Kapısı", "Hadrian's Gate", "Kaleiçi'ne giriş sağlayan, Roma döneminden kalma anıtsal kapı.",
             "A monumental Roman-era gate leading into Kaleiçi."),
            ("Düden Şelalesi", "Düden Waterfalls", "Şehrin içinde, denize dökülen şelale.",
             "A waterfall inside the city that falls into the sea."),
            ("Aspendos Antik Tiyatrosu", "Aspendos Ancient Theatre", "Dünyanın en iyi korunmuş Roma tiyatrolarından biri.",
             "One of the best-preserved Roman theatres in the world."),
        ],
    ),
    _rota(
        "mardin", "Mardin",
        ("Mardin Taş Şehir Rotası", "Mardin Stone City Route"),
        ("Taş evleri ve Mezopotamya Ovası manzarasıyla Mardin.",
         "Mardin, with its stone houses and views over the Mesopotamian plain."),
        ("1-2 gün", "1-2 days"),
        ("İlkbahar ve sonbahar", "Spring and autumn"),
        [
            ("Mardin Eski Şehir", "Mardin Old Town", "Yamaca kurulu taş evler ve çarşıyla yürüyerek keşfedilir.",
             "Explore on foot: stone houses built on the hillside and the bazaar."),
            ("Zinciriye Medresesi", "Zinciriye Madrasa", "Şehre ve ovaya bakan terasıyla ünlü medrese.",
             "A madrasa known for its terrace overlooking the city and plain."),
            ("Deyrulzafaran Manastırı", "Deyrulzafaran Monastery", "Kentin yakınında, uzun geçmişi olan Süryani manastırı.",
             "A Syriac monastery with a long history near the city."),
        ],
    ),
    _rota(
        "trabzon-sumela", "Trabzon",
        ("Trabzon, Sümela ve Uzungöl", "Trabzon, Sumela and Uzungöl"),
        ("Dağa oyulmuş manastır, yeşil yaylalar ve göl manzarası.",
         "A monastery carved into the mountain, green highlands and a lake."),
        ("2 gün", "2 days"),
        ("Yaz; yaz dışında sis ve yağmur olabilir", "Summer; fog and rain are common otherwise"),
        [
            ("Sümela Manastırı", "Sumela Monastery", "Kayalıklara kurulu, vadiye bakan tarihi manastır.",
             "A historic monastery built into the cliffs above the valley."),
            ("Uzungöl", "Uzungöl", "Dağlarla çevrili sakin bir göl ve yürüyüş yolları.",
             "A calm mountain lake with walking paths."),
            ("Trabzon Ayasofya Müzesi", "Trabzon Hagia Sophia Museum", "Deniz kıyısında, freskleriyle bilinen Bizans dönemi yapısı.",
             "A Byzantine-era building by the sea, known for its frescoes."),
        ],
    ),
    _rota(
        "ankara", "Ankara",
        ("Ankara Başkent Rotası", "Ankara Capital Route"),
        ("Cumhuriyet tarihi, kale ve Anadolu medeniyetleri bir arada.",
         "Republic history, the castle and Anatolian civilisations together."),
        ("1 gün", "1 day"),
        ("Tüm yıl", "All year"),
        [
            ("Anıtkabir", "Anıtkabir", "Atatürk'ün anıt mezarı ve müzesi.",
             "The mausoleum and museum of Atatürk."),
            ("Anadolu Medeniyetleri Müzesi", "Museum of Anatolian Civilizations", "Anadolu'nun binlerce yıllık tarihi, çok iyi düzenlenmiş bir müzede.",
             "Thousands of years of Anatolian history in a very well-organised museum."),
            ("Ankara Kalesi", "Ankara Castle", "Şehri yukarıdan gören tarihi kale ve dar sokaklar.",
             "A historic castle overlooking the city, with narrow streets."),
            ("Hamamönü", "Hamamönü", "Aslına uygun yenilenmiş eski Ankara evleri, kafeler ve çarşı.",
             "Restored old Ankara houses, cafés and a market street."),
        ],
    ),
    _rota(
        "gaziantep", "Gaziantep",
        ("Gaziantep Mozaik ve Lezzet Rotası", "Gaziantep Mosaics and Flavours Route"),
        ("Dünyaca ünlü mozaikler, tarihi çarşılar ve baklava.",
         "World-famous mosaics, historic bazaars and baklava."),
        ("1-2 gün", "1-2 days"),
        ("İlkbahar ve sonbahar", "Spring and autumn"),
        [
            ("Zeugma Mozaik Müzesi", "Zeugma Mosaic Museum", "Antik Zeugma kentinden çıkarılan mozaikler.",
             "Mosaics recovered from the ancient city of Zeugma."),
            ("Gaziantep Kalesi", "Gaziantep Castle", "Şehrin ortasında, tarihi bir kale ve müze.",
             "A historic castle and museum in the middle of the city."),
            ("Bakırcılar Çarşısı", "Coppersmiths' Bazaar", "Geleneksel bakır işçiliğini yerinde görebileceğiniz çarşı.",
             "A bazaar where you can see traditional copper-working."),
        ],
    ),
]

_ROTA_SOZLUK = {r["slug"]: r for r in ROTALAR}


# --------------------------------------------------
# HARITA KOORDINATLARI (yaklasik; enlem, boylam)
# Anahtar: (rota slug, durak adi). Koordinati olmayan durak haritada gorunmez,
# ama "Haritada ac" baglantisi yine calisir.
# --------------------------------------------------

KOORDINATLAR = {
    ("sivas-selcuklu-medreseleri", "Çifte Minareli Medrese"): (39.7504, 37.0175),
    ("sivas-selcuklu-medreseleri", "Gök Medrese"): (39.7500, 37.0182),
    ("sivas-selcuklu-medreseleri", "Buruciye Medresesi"): (39.7498, 37.0170),
    ("sivas-selcuklu-medreseleri", "Şifaiye Medresesi"): (39.7502, 37.0188),
    ("sivas-selcuklu-medreseleri", "Sivas Ulu Camii"): (39.7490, 37.0160),
    ("sivas-kongre-ve-lezzet", "Sivas Kongre ve Etnografya Müzesi"): (39.7476, 37.0200),
    ("sivas-kongre-ve-lezzet", "Tarihi Kent Meydanı"): (39.7477, 37.0179),
    ("divrigi-unesco", "Divriği Ulu Camii ve Darüşşifası"): (39.3715, 38.1155),
    ("divrigi-unesco", "Divriği Kalesi"): (39.3735, 38.1120),
    ("istanbul-tarihi-yarimada", "Ayasofya"): (41.0086, 28.9802),
    ("istanbul-tarihi-yarimada", "Sultanahmet Camii"): (41.0054, 28.9768),
    ("istanbul-tarihi-yarimada", "Topkapı Sarayı"): (41.0115, 28.9834),
    ("istanbul-tarihi-yarimada", "Kapalıçarşı"): (41.0107, 28.9680),
    ("istanbul-tarihi-yarimada", "Galata Kulesi"): (41.0256, 28.9744),
    ("kapadokya", "Göreme Açık Hava Müzesi"): (38.6435, 34.8450),
    ("kapadokya", "Uçhisar Kalesi"): (38.6306, 34.8043),
    ("kapadokya", "Paşabağları"): (38.6745, 34.8960),
    ("kapadokya", "Ürgüp"): (38.6310, 34.9130),
    ("efes-ve-sirince", "Efes Antik Kenti"): (37.9395, 27.3417),
    ("efes-ve-sirince", "Meryem Ana Evi"): (37.9120, 27.3340),
    ("efes-ve-sirince", "Şirince"): (37.9467, 27.4414),
    ("pamukkale-hierapolis", "Pamukkale Travertenleri"): (37.9203, 29.1210),
    ("pamukkale-hierapolis", "Hierapolis Antik Kenti"): (37.9260, 29.1260),
    ("pamukkale-hierapolis", "Kleopatra Antik Havuzu"): (37.9265, 29.1243),
    ("antalya-kaleici", "Kaleiçi"): (36.8847, 30.7056),
    ("antalya-kaleici", "Hadrian Kapısı"): (36.8876, 30.7088),
    ("antalya-kaleici", "Düden Şelalesi"): (36.9165, 30.7395),
    ("antalya-kaleici", "Aspendos Antik Tiyatrosu"): (36.9387, 31.1723),
    ("mardin", "Mardin Eski Şehir"): (37.3128, 40.7357),
    ("mardin", "Deyrulzafaran Manastırı"): (37.2920, 40.8000),
    ("trabzon-sumela", "Sümela Manastırı"): (40.6903, 39.6586),
    ("trabzon-sumela", "Uzungöl"): (40.6178, 40.2937),
    ("trabzon-sumela", "Trabzon Ayasofya Müzesi"): (40.9980, 39.6970),
    ("ankara", "Anıtkabir"): (39.9250, 32.8369),
    ("ankara", "Anadolu Medeniyetleri Müzesi"): (39.9366, 32.8630),
    ("ankara", "Ankara Kalesi"): (39.9410, 32.8640),
    ("ankara", "Hamamönü"): (39.9355, 32.8590),
    ("gaziantep", "Gaziantep Kalesi"): (37.0655, 37.3830),
    ("gaziantep", "Bakırcılar Çarşısı"): (37.0635, 37.3835),
}


def _koordinat_ekle():
    for rota in ROTALAR:
        for durak in rota["duraklar"]:
            nokta = KOORDINATLAR.get((rota["slug"], durak["ad"]["tr"]))
            durak["enlem"], durak["boylam"] = nokta if nokta else (None, None)


_koordinat_ekle()


def rota_bul(slug):
    return _ROTA_SOZLUK.get(slug)


def sivas_rotalari():
    return [r for r in ROTALAR if r["il"] == "Sivas"]


def diger_rotalar():
    return [r for r in ROTALAR if r["il"] != "Sivas"]


# --------------------------------------------------
# HALKA ACIK BULUSMA NOKTASI ONERILERI
# --------------------------------------------------

GENEL_BULUSMA_NOKTALARI = [
    {"tr": "Şehir meydanı (kalabalık bir açık alan)", "en": "City main square (a busy open area)"},
    {"tr": "Müze veya tarihi yapı girişi", "en": "Museum or historic building entrance"},
    {"tr": "Kalabalık bir kafe", "en": "A busy café"},
    {"tr": "Alışveriş merkezi giriş katı", "en": "Shopping mall entrance floor"},
]


def bulusma_noktalari(il, dil):
    """
    Seyahat edilen ile ait rotalardaki duraklar (hepsi halka acik, turistik yerler)
    + genel oneriler. Liste of (metin) doner.
    """
    sonuc = []
    for rota in ROTALAR:
        if rota["il"] == il:
            for durak in rota["duraklar"]:
                ad = durak["ad"][dil]
                if ad not in sonuc and "köftesi" not in durak["ad"]["tr"].lower():
                    sonuc.append(ad)
    sonuc = sonuc[:8]
    sonuc += [g[dil] for g in GENEL_BULUSMA_NOKTALARI]
    return sonuc