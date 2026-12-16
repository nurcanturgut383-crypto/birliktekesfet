/* Birlikte Kesfet - rota haritasi (Leaflet, CSP uyumlu: sayfa icinde kod yok) */
(function () {
    "use strict";

    function baslat() {
        var kutu = document.getElementById("rota-harita");
        if (!kutu || typeof L === "undefined") { return; }

        var noktalar;
        try { noktalar = JSON.parse(kutu.dataset.noktalar); } catch (e) { return; }
        if (!noktalar || !noktalar.length) { return; }

        var harita = L.map(kutu, { scrollWheelZoom: false });
        L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 18,
            attribution: "&copy; OpenStreetMap"
        }).addTo(harita);

        var sinirlar = [];
        noktalar.forEach(function (n) {
            var simge = L.divIcon({
                className: "",
                html: '<div class="harita-isaret">' + Number(n.no) + '</div>',   // sadece sayi: guvenli
                iconSize: [30, 30],
                iconAnchor: [15, 15]
            });
            var isaret = L.marker([n.enlem, n.boylam], { icon: simge, title: n.ad }).addTo(harita);
            var balon = document.createElement("div");
            balon.textContent = n.no + ". " + n.ad;               // metin olarak yazilir (HTML degil)
            isaret.bindPopup(balon);
            sinirlar.push([n.enlem, n.boylam]);
        });

        if (sinirlar.length === 1) {
            harita.setView(sinirlar[0], 15);
        } else {
            harita.fitBounds(sinirlar, { padding: [30, 30], maxZoom: 16 });
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", baslat);
    } else {
        baslat();
    }
})();