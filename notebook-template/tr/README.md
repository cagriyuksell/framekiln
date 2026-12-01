<!-- Notebook pattern adapted from avenoxbeyin (MIT), https://github.com/avenoxai/avenoxbeyin, commit a83e0df67e47002ee1050fae51dd813a08113e9e, extras/video-motoru -->
# Video defteri

Defter, video işinin hafızasıdır. framekiln skill'i geneldir; sana, markana ve hesaplarına ait her şey burada durur. Bu klasörü kendi denetlediğin bir yere kopyala, skill'e göster (`framekiln.config.json` içindeki `notebook` alanı ya da `FRAMEKILN_NOTEBOOK` ortam değişkeni). İstersen sürüm denetiminde tut.

Dosyaları yeniden adlandırabilirsin; yalnız bu dizini güncel tut, çünkü asistan adları buradan okur.

## Dizin (dosya adını değiştirirsen burayı da değiştir)

| Bölüm | Dosya | Ne zaman okunur | Ne zaman yazılır |
|---|---|---|---|
| Marka | `Marka.md` | video bu marka ya da hesap içinse | marka hakkında kalıcı bir şey öğrenilince |
| Dersler | `Dersler.md` | her işte | kullanıcı bir şeyi düzeltince ya da onaylayınca |
| Sahne envanteri | `Sahne-Envanteri.md` | her işte, sahne yazmadan önce | yeniden kullanılabilir bir sahne çıkınca |
| Kütüphane | `Kutuphane.md` | yeni ses ya da görsel üretmeden önce | ses, müzik ya da görsel üretilince ya da indirilince |
| Referanslar | `Referanslar.md` | kullanıcı "böyle olsun" derse | kullanıcı örnek video verince |
| Araçlar | `Araclar.md` | komut çalıştırmadan önce | araç kurulunca ya da yeni bir hata çıkınca |
| Açık işler | `Acik-Isler.md` | her işte | iş yarım ya da kararsız kalırsa |
| Kurgu notu | `Kurgu-Notu.md` (şablon) | her videonun başında ve sonunda | her videonun kendi klasöründe kendi kopyası |

## Kurallar
1. Yalnız kullanıcının söylediği ya da onayladığı şey kural olur. Asistanın gözlemi satır sonunda `(gözlem)` ile işaretlenir ve kullanıcı onaylayana kadar ağırlık taşımaz.
2. İkinci kez çıkan ya da kullanıcının "hep böyle" dediği ders Dersler'de `[kalıcı]` olur ve Marka'ya kural olarak taşınır. Ölçülebiliyorsa bir denetim eklenir.
3. Çelişen eski ders silinmez, üstü çizilir; yenisi üstüne yazılır.
4. Ağır medya (ham çekim, çıktı, ses) deftere girmez; defterde yalnız not ve yol bulunur.
5. Deftere anahtar, token ya da parola yazılmaz.
6. Her dosya tek okumada bitecek kısalıkta kalır. Yirmi tarihli satırdan sonrasını Dersler'in Arşiv bölümüne taşı.
