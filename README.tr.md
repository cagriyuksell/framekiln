# framekiln

Bir kodlama asistanının kısa dikey videoyu (Reels, Shorts, TikTok) **kodla**, fikirden bitmiş MP4'e kadar yapmasını sağlayan bir skill. Markanı ve yaptığın her düzeltmeyi hatırlayan bir defter tutar. İngilizce sürüm: [README.md](README.md).

## Adı
Kareler kodla kurulur ve fırında pişen kil gibi bitmiş videoya dönüşür (kiln: fırın). Ad, yararlandığı projelerden motionforge'dan esinlenir.

## Tek paragrafta
Asistana videonun ne için olduğunu söylersin. Skill asistana sabit bir çalışma düzeni verir: kısa bir brif ister, kancayı ve metni yazar, sesi hazırlayıp her kelimenin zamanını çıkarır, her sahneyi kodla kurar (HTML, canvas ya da 3B), çıktı alır, sonucu gerçek ölçümlerle denetler, dosyaları teslim eder ve öğrendiğini defterine yazar. Bir sonraki video o notlardan başlar; aynı düzeltmeyi tekrar tekrar söylemezsin.

## Bu bir motor mu?
Hayır. framekiln kendi başına hiçbir şey çizmez ya da render almaz. Asistan için yazılmış bir **çalışma yöntemidir**: adım adım talimatlar, kurallar, kontrol listeleri, defter şablonları ve birkaç küçük yardımcı betik.

Asıl çizimi zaten sahip olduğun ya da kuracağın araçlar yapar:

| İş | Skill'in kullandığı araç |
|---|---|
| Yazı, arayüz, grafik, tipografi animasyonu | HTML + GSAP, HyperFrames ile videoya çevrilir |
| Gerçek 3B nesneler | three.js |
| Elle çizilmiş ya da üretken görünüm | canvas |
| Kesme, birleştirme, ses, kendi çekimin | ffmpeg |

framekiln **her sahneye hangi motorun uyduğuna** karar verir, nedenini yazar ve sonucun denetimden geçmesini sağlar. Kamera değil, yönetmenin el kitabı gibi düşün.

## Kurunca ne elde edersin
**Sabit bir görünümden çok kolaylık ve güvenilirlik.**

- **Her video için bitmiş paket:** MP4 (varsayılan 9:16, 1080×1920, 30 fps), kapak görseli, altyazı dosyası, paylaşım metni ve künye; yanında bir QA raporu.
- **Adım atlamayan bir süreç:** her adımın bir "bitti ölçütü" var. "Güzel olmuş" bitiş sayılmaz; yazı taşması, okuma süresi, ses seviyesi ve zamanlama ölçülür.
- **Öğrenen bir defter:** her düzeltme bir ders olur. Aynı ders iki kez çıkınca kalıcı marka kuralına dönüşür. Beğendiğin sahneler yeniden kullanmak için saklanır.
- **Daha az gidip gelme:** yönetmen/yapımcı döngüsünde asistan kendi işini denetler (kontak sayfası, referansınla yan yana kare) ve düzeltir; sana gelmeden önce en çok 3 tur.
- **Dürüst finans içeriği:** her sayıda kaynak, uyarı cümlesi, getiri vaadi yok.

**Görsellik ne olacak?** Skill hazır bir ev stiliyle gelmez. Videoların marka notların ne diyorsa öyle görünür (renk, yazı tipi, ton, logo). Not yokken düz varsayılanları kullanır ve bunu söyler. Finans ve kripto için iki hazır stil rehberi var (`references/styles/`). Son kalite kullandığın asistana ve kurulu araçlara bağlıdır.

## Ne değildir
- Bir video düzenleme uygulaması ya da kendi kendine video çıkaran bir düğme değildir. Önemli kararları sen onaylarsın.
- Hazır animasyonlardan oluşan bir şablon paketi değildir.
- Yapay zekâ görsel ya da video üreticisi değildir. Sahneler kodla kurulur; gerçek logo ve ekranlar kullanılır, temsilî olan her şey teslimde listelenir.

## Kurman gerekenler

| Araç | Ne için | Gerekli mi |
|---|---|---|
| Skill dosyası okuyabilen, komut çalıştırabilen ve dosya yazabilen bir kodlama asistanı | Skill'in tamamını yürütür | **Evet** |
| ffmpeg | Birleştirme, ses, ses seviyesi, kontak sayfası; videonun kendisi bununla çıkar | Pratikte evet |
| Pillow'lu Python 3.9+ | Kontak sayfası, kapak güvenli alanı denetimi | Önerilir |
| faster-whisper | Konuşmadaki her kelimenin zamanı (altyazı, kelimeye oturan yazılar) | Ses varsa önerilir; modelini bir kez indirir |
| Playwright'lı Node | Yazı taşması ve okuma süresi denetimi | İsteğe bağlı |
| HyperFrames ([Apache-2.0](https://github.com/heygen-com/hyperframes)) | HTML sahneleri videoya çevirmek | HTML sahne için gerekli |
| Ücretli ses servisi anahtarı (ElevenLabs, OpenAI…) | Yapay seslendirme | **Hayır.** Sessiz, kendi kaydın ya da ücretsiz yerel ses de olur |

## Senin vereceğin bilgiler

**Bir kez, defterde (başta zorunlu değil).** İlk seferde asistan `notebook-template/tr/` şablonundan boş bir defter açmayı önerir. Marka sayfası zamanla dolar:
- kanal ya da marka adı, kime konuştuğun, tek cümleyle ne anlattığın;
- ton: resmî mi samimi mi, izleyiciye hitap, asla kullanılmayacak sözler, ne kadar şaka;
- renkler (zemin, yazı, vurgu, yasak renkler);
- yazı tipleri ve lisansları;
- logo ve tekrar eden öğeler (örneğin bir maskot).

Bunların hiçbiri başta gerekmez. Boş alan "henüz karar verilmedi" demektir; asistan düz bir varsayılan kullanır ve bunu söyler.

**Her video için (brif).** Beş satır. Asistan yalnız eksik olanı sorar; bir seferde en çok üç soru, her birinin yanında kendi tahmini:
1. **Amaç:** izleyen sonunda ne yapsın ya da ne bilsin.
2. **Kime:** hedef kitle.
3. **Platform ve biçim:** varsayılan 9:16, 1080×1920, 30 fps.
4. **Süre ve dil:** varsayılan 20–40 saniye.
5. **Kaynak bilgi:** notlar, bağlantılar, sayılar. Ekrana çıkan her sayı senden gelir ya da görünür bir kaynak taşır; asistan sayı uydurmaz.

## Nerede onay verirsin
1. **Kanca ve metin:** 2–3 kancadan birini seçer, metni onaylarsın.
2. **Ses:** sessiz, kendi kaydın, ücretsiz yerel ses ya da ücretli ses arasında seçersin.
3. **Maliyet:** ücretli seste sağlayıcıyı, karakter sayısını ve tahmini tutarı görürsün; sen "evet" demeden para harcanmaz. Tekrar çekim yeniden ücretlidir; denemeler de ücretli istektir.
4. **Son bakış:** videoyu izler, neyin değişeceğini söylersin. Her düzeltmen deftere ders olarak girer.

Asistan denetleyemediğini de söyler (miksi duyamaz; telefonda bir kez dinlemeni ister).

## Örnek bir oturum
> **Sen:** Bitcoin dominansının altcoinler için neden önemli olduğunu anlatan 30 saniyelik bir Reels yap.
>
> **Asistan:** Defteri okur. Tek soru sorar: "Kitle: yeni başlayanlar mı? (tahminim)". Üç kanca sunar, birini önerir.
>
> **Sen:** İkinci kancayı seçer, kendi ses kaydını kullanmayı seçersin.
>
> **Asistan:** Her kelimenin zamanını çıkarır, 6 sahne kurar (grafikler HTML'de, bir 3B coin three.js'te), çıktı alır, kendi kontak sayfasını denetler, iki yazı taşmasını düzeltir, ses seviyesini ölçer; MP4, kapak, altyazı ve uyarı cümlesi olan paylaşım metnini teslim eder, temsilî öğeleri listeler.
>
> **Sen:** "Sarı çok parlak."
>
> **Asistan:** Bunu ders olarak yazar. Bir sonraki videoda yine söylersen marka kuralı olur.

## Kurulum
- `SKILL.md` okuyan asistanlar: bu klasörü asistanın skill klasörüne kopyala.
- `AGENTS.md` okuyan asistanlar: onlara bu klasördeki `AGENTS.md` dosyasını göster; aynı dosyalara yönlendirir.
- `framekiln.config.example.json` dosyasını `framekiln.config.json` olarak kopyala, `notebook` alanına defter klasörünü yaz (ya da `FRAMEKILN_NOTEBOOK` ortam değişkenini ayarla). Biçim, boyut, kare hızı, ses seviyesi hedefi ve ücretli istek kuralı da orada değişir.
- Sonra asistanına "video yap" (ya da "framekiln") de.

## Depoda ne var
| Yol | İçeriği |
|---|---|
| `SKILL.md` | Yöntem: 0–8 arası adımlar, her birinin bitti ölçütü |
| `AGENTS.md` | `AGENTS.md` okuyan asistanlar için giriş |
| `references/` | Kanca (EN/TR), ses ve zamanlama, sahne ve motorlar, yönetmen döngüsü, QA, teslim, finans, stiller |
| `notebook-template/` | Boş defter sayfaları (Türkçesi `notebook-template/tr/`) |
| `tools/` | Kelime zamanlaması, kontak sayfası, kapak güvenli alanı, ses seviyesi, metin ve okuma denetimi, render yardımcısı |

### Defter
Skill geneldir; kişisel her şey senin klasöründe durur: Marka, Dersler, Sahne envanteri, Kütüphane, Referanslar, Araçlar, Açık işler ve her video için bir Kurgu notu. Asistan başlamadan önce defteri okur, bitince aynı turda yazar.
- Yalnız senin söylediğin ya da onayladığın şey kural olur; asistanın tahmini `(gözlem)` diye işaretlenir.
- İki kez çıkan ders `[kalıcı]` olur ve Marka'ya taşınır.
- Dosya adları defterin dizininde yazılıdır; kendi dilinde adlandırabilirsin.

### Yönetmen / yapımcı döngüsü
Biri yönetmendir: bitiş ölçütlü görevi yazar, sonucu sana sormadan denetler. Öbürü yapımcıdır: sahneleri kurar, çıktı alır. Eksikler numaralı revizyon listesiyle geri döner. En çok 3 tur; yine geçmezse durur ve nerede takıldığını sana söyler. Tek asistan iki rolü iki geçişte oynayabilir; denetim daha ucuz ve hızlı bir modelle yapılabilir. Bkz. `references/director-loop.md`.

## Güvenlik ve ücretli istek
Bu depoda anahtar yoktur; anahtarlar yalnız ortam değişkenlerinden okunur. Ücretli istek yalnız sen maliyeti görüp evet dedikten sonra yapılır. Ses klonlamak için konuşanın belgelenmiş rızası gerekir. Ayrıntı: [SECURITY.md](SECURITY.md).

## Lisans
MIT, bkz. [LICENSE](LICENSE). Bazı parçalar motionforge ve avenoxbeyin projelerinden uyarlanmıştır (ikisi de MIT); atıf ve tam metinler [THIRD_PARTY.md](THIRD_PARTY.md) içinde. HyperFrames yalnız harici araç olarak anılır.
