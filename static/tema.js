/* Birlikte Kesfet - tema (aydinlik / karanlik)
   <head> icinde yuklenir: sayfa cizilmeden once tema secilir, boylece ekran yanip sonmez.
   CSP uyumlu: sayfa icinde kod yok. */
(function () {
    "use strict";
    var kok = document.documentElement;
    var ANAHTAR = "tema";

    function kayitli() {
        try { return localStorage.getItem(ANAHTAR); } catch (e) { return null; }
    }
    function kaydet(deger) {
        try { localStorage.setItem(ANAHTAR, deger); } catch (e) { /* gizli sekme vb. */ }
    }
    function sistem() {
        return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
            ? "dark" : "light";
    }
    function uygula(tema) {
        kok.setAttribute("data-theme", tema);
        var dugme = document.querySelector("[data-tema-degistir]");
        if (dugme) { dugme.setAttribute("aria-pressed", tema === "dark" ? "true" : "false"); }
        var meta = document.querySelector('meta[name="theme-color"]');
        if (meta) { meta.setAttribute("content", tema === "dark" ? "#2B1A14" : "#FBF4EC"); }
    }

    var tercih = kayitli();
    uygula(tercih === "dark" || tercih === "light" ? tercih : sistem());

    document.addEventListener("DOMContentLoaded", function () {
        var dugme = document.querySelector("[data-tema-degistir]");
        uygula(kok.getAttribute("data-theme"));
        if (dugme) {
            dugme.addEventListener("click", function () {
                var yeni = kok.getAttribute("data-theme") === "dark" ? "light" : "dark";
                uygula(yeni);
                kaydet(yeni);
            });
        }
    });

    // Kullanici hic secim yapmadiysa isletim sistemi degisince tema da degissin
    if (window.matchMedia) {
        var mq = window.matchMedia("(prefers-color-scheme: dark)");
        var degisti = function () {
            var t = kayitli();
            if (t !== "dark" && t !== "light") { uygula(sistem()); }
        };
        if (mq.addEventListener) { mq.addEventListener("change", degisti); }
        else if (mq.addListener) { mq.addListener(degisti); }
    }
})();
