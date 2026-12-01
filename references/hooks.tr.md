<!-- Adapted from motionforge (MIT), https://github.com/aykutucesai/motionforge, commit a7e53dfdb64feadc0813c5f982595f51ae99bef5 -->
# Kanca ve senaryo (Türkçe)

İngilizce karşılığı: `hooks.md` (kanca türleri, senaryo sırası, iddia listesi aynıdır). Finans ve kripto için ek kurallar: `finance.md`.

## Tempo
- 1,9-2,2 kelime/sn; Türkçe kelimeler ekler yüzünden uzundur. 30 sn yaklaşık 60 kelime, 60 sn yaklaşık 125 kelime.
- Hızlı bir sesle 2,4 kelime/sn'ye çıkabilir. Gerçek sesi ölçüp metni ona göre kes; sesi hızlandırma.

## Hitap
"Sen" samimi anlatıcı dilidir; markalar ve kurumlar çoğunlukla "siz" kullanır. Birini seç, video boyunca değiştirme. Seçimi defterin Marka dosyasına yaz.

## Üslup ilkeleri
1. **Sohbet dili.** Metni yazılı Türkçe gibi değil, bir arkadaşa anlatır gibi yaz. Sesli oku: nefes almadan söylenemeyen cümleyi böl.
2. **Kısa cümle, somut bilgi.** Rakam, isim, ne yaptığı. Sıfat yığma.
3. **Şaka az ve ince.** Göze sokulmaz, sık tekrarlanmaz. Bir videoda en çok bir iki yerde, bilgiyi taşıyan cümlenin içinde olur; şaka için ayrı cümle kurma.
4. **Parodi ve skeç kalıbı yok.** Her videoda geri gelen kalıp cümleler ya da başkasıyla dalga geçen skeç yapısı kullanma. Eğlence merak, görsel ve rahat anlatımdan gelir.
5. **Fazla yerel ya da argo söz yok.** Hedef kitle belirli bir bölgeden değilse deyimleri ve lakapları çıkar; ton sıcak kalsın, dil herkese açık olsun.
6. **Çeviri kokusu yok.** İngilizceden akan yapılar ve gereksiz "gerçekleştirmek", "yapmak" fiilleri yerine düz fiil kullan ("analiz gerçekleştirdik" yerine "baktık").
7. **Dolgu soru yok.** Cevabı hemen verilecek retorik soruyla açma.

## Sayılar seste
| Ekranda | Seste |
|---|---|
| 2.000 | iki bin |
| 67.000 | altmış yedi bin |
| %47 | yüzde kırk yedi |
| 3,5 kat | üç buçuk kat |
| 19 TL/ay | ayda on dokuz lira |
| 14.30 | on dört otuz |
| 3. adım | üçüncü adım |
| v2 | versiyon iki |

Seslendirme çoğu zaman ek uyumunu ve nokta/virgül ayrımını yanlış okur. Seslendirme metninde sayıları yazıyla yaz; ekranda rakam kalabilir. Ekran ve ses metnini ayrı tut (`display` ve `spoken`).

## Kapanış cümleleri
- Lazım olunca bulmak için kaydet, yenisi için takip et.
- Bunu hâlâ elle yapan birine gönder.
- Yorumlara "şablon" yaz, dosyayı göndereyim.
- Kaydedin, işine yarayacak birine gönderin. ("siz" dili)

## Kanca kalıpları
1. [P] Bu videodaki her ___ ___ ile yapıldı.
2. [P] Kurgu programı açmadan bu videoyu yaptım.
3. [C] Çoğu kişi ___ kurar ama şu detayı atlar.
4. [C] Bu küçük ayar, sonucu sandığından fazla değiştiriyor.
5. [S] Keşke başlamadan önce biri bana bunu söyleseydi.
6. [F] ___ yapmana rağmen sonuç alamıyorsan önce şuraya bak.
7. [B] Daha çok paylaşmak tek başına hesabını büyütmez.
8. [R] Tek bir cümleyi değiştirince ne olduğunu göstereyim.
9. [N] ___ yerine kullanabileceğin üç ücretsiz araç.
10. [T] ___ konusunda çok iyi. Ama ___ hâlâ zayıf.

Kanca ilk cümledir ve açılış karesindeki büyük yazıdır. En çok on kelime; daha uzunsa kes.

## Yasak ifadeler
Senaryoda, ekran yazısında, altyazıda, kapakta ve paylaşım metninde kullanılmaz; benzer kalıplar da:
1. Asıl olay şu / Asıl olay bu
2. İşin asıl ilginç yanı
3. Kimse bunu konuşmuyor / Kimse bunun ne kadar büyük olduğunu fark etmedi
4. ... devri başladı / ... devri bitti
5. Oyun değişti
6. Kuralları baştan yazıyor
7. Çığır açan
8. Devrim niteliğinde
9. İnanılmaz / Akıl almaz
10. Sihir burada başlıyor
11. Bir düşünün...
12. Hazır mısınız?
13. Peki ya size ... desem?
14. İşte tam burada devreye giriyor
15. Yani artık ...
16. Tek kelimeyle ...
17. Gelin birlikte bakalım
18. Kemerlerinizi bağlayın
19. Günümüzün hızla değişen dünyasında
20. Sonuç olarak

Her dilde ayrıca çıkar: dolgu olarak kullanılan "X değil, Y" karşıtlığı; cevabı hemen verilecek soru; üst üste üç sıfat; göstermek yerine "şimdi göreceksiniz" demek.

Yerine yaz: somut bilgiyle başla (rakam, isim, ne yaptığı), kısa düz cümle kur, iddiayı ekranda göster.

## Yazım ve yazı tipi
- Ekran yazısında `ı İ ş Ş ğ Ğ ç Ç ö Ö ü Ü` karakterlerinin yazı tipinde bulunduğunu denetle (`qa.md`, X4).
- Büyük harfe çevirirken `i` harfi `İ` olmalı: sayfada `lang="tr"`, kodda `toLocaleUpperCase("tr")`.
