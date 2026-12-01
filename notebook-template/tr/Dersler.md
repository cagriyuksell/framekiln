<!-- Adapted from avenoxbeyin (MIT), https://github.com/avenoxai/avenoxbeyin, commit a83e0df67e47002ee1050fae51dd813a08113e9e, extras/video-motoru -->
# Dersler

En yeni üstte. Biçim:

`- YYYY-AA-GG [video adı ya da "genel"] Ne öğrenildi. Neden: kullanıcının gerekçesi. (kim söyledi, kim yazdı)`

- Kullanıcının söylediği ya da onayladığı ders kuraldır.
- Yalnız asistanın fark ettiği şey `(gözlem)` ile biter ve kullanıcının onayını bekler.
- İkinci kez çıkan ya da kullanıcının "hep böyle" dediği ders `[kalıcı]` olur. Marka'ya kural olarak taşınır; ölçülebiliyorsa bir denetim eklenir.
- Çelişen eski ders silinmez, üstü çizilir.
- Asistan her işten önce bütün `[kalıcı]` satırları ve son 20 tarihli satırı okur.

## Dersler

<!-- örnek, ilk gerçek satırdan sonra sil:
- 2026-01-15 [ornek-video] Altyazı çok aşağıdaydı, platform düğmeleri örttü. Neden: "Son kelimeyi okuyamadım." (kullanıcı, asistan yazdı)
-->

## Arşiv
Son 20 satırdan eski dersler aynı biçimde buraya taşınır.
