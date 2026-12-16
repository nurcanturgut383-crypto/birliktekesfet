/* Birlikte Kesfet - kucuk yardimci betik (CSP uyumlu: sayfa icinde kod yok) */
(function () {
    "use strict";

    // 1) Karakter sayaclari: <textarea data-sayac="elemanin-id">
    document.querySelectorAll("textarea[data-sayac]").forEach(function (alan) {
        var sayac = document.getElementById(alan.dataset.sayac);
        if (!sayac) { return; }
        function guncelle() { sayac.textContent = alan.value.length; }
        alan.addEventListener("input", guncelle);
        guncelle();
    });

    // 2) Fotograf onizleme: <input type=file data-onizleme="img-id">
    document.querySelectorAll("input[type=file][data-onizleme]").forEach(function (giris) {
        var img = document.getElementById(giris.dataset.onizleme);
        if (!img) { return; }
        giris.addEventListener("change", function () {
            var dosya = giris.files && giris.files[0];
            if (!dosya || dosya.type.indexOf("image/") !== 0) {
                img.hidden = true;
                return;
            }
            img.src = URL.createObjectURL(dosya);
            img.hidden = false;
        });
    });

    // 3) Onay istenen formlar: <form data-onay="Emin misin?">
    document.querySelectorAll("form[data-onay]").forEach(function (form) {
        form.addEventListener("submit", function (olay) {
            if (!window.confirm(form.dataset.onay)) {
                olay.preventDefault();
            }
        });
    });

    // 4) Sohbet: en alta kaydir
    var sohbet = document.querySelector(".sohbet");
    if (sohbet) { sohbet.scrollTop = sohbet.scrollHeight; }

    // 5) Acilir menuyu disina tiklayinca kapat
    document.addEventListener("click", function (olay) {
        document.querySelectorAll("details.acilir[open]").forEach(function (d) {
            if (!d.contains(olay.target)) { d.removeAttribute("open"); }
        });
    });
})();
