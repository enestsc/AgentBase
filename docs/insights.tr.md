# Beceri takibi ve güvenlik

[Canlı ofiste](http://127.0.0.1:8765/) **Beceriler** düğmesini aç.
Bir masayı seçip alttaki beceri düğmesine basarsan o ajanın ayrıntılarına gidersin.
Yönetilen kullanıcı kurulumu, **Güvenlik** ve **Kaynaklar** işlemlerini de açar.

## Canlı

| Gösterge | Anlamı |
| --- | --- |
| Çağrıldı | Sağlayıcı, katalogdaki bir beceriyi çağırdığını bildirdi. |
| Dosya okundu | Codex masaüstü, bu ajanın açık turunda bilinen bir SKILL.md okuma komutunun başarıyla tamamlandığını kaydetti. Talimatların uygulanması ayrıca doğrulanır. |
| Okuma isteği | Bilinen bir SKILL.md için tek dosyalık bir okuma isteği gözlendi. Okumanın başarılı olduğu veya talimatın uygulandığı kesinleşmez. |
| Ajan bildirdi | Codex ajanı, kendi turunda yüklediği beceriyi açıkça bildirdi. |
| Rol önerisi | Rol tanımındaki öneri. Kullanım sayılmaz. |
| Kısmi | Bazı ajanlar veya kayıtlar ölçülemedi. |
| Bildirilmedi | Sağlayıcıdan kullanılabilir değer gelmedi. |

Sinyaller en çok beş dakika ve yalnız açık turda görünür. Claude için Skill ve Read,
Codex için tanınan beceri ve dosya olayları ile sınırlı tek dosya komutları okunur.
Sohbet metninden beceri tahmini yapılmaz. Özel kayıt biçimleri değişebilir.
Sinyal yoksa hangi becerinin kullanıldığını bilemeyiz.

Ana ajan ve alt ajanlar kendi oturum ve tur kimlikleriyle izlenir. Normal kullanımda
bildirim komutu gerekmez. Masaüstünde doğrudan PowerShell Get-Content ve kabukta
cat okumaları desteklenir. Çıkış kodu sıfır olmayan işlemler, karma komutlar ve
tanınmayan yollar başarılı okuma sayılmaz. Kısa bir tur kapandığında sinyal de kaybolur.

Yalnız elle bildirim istendiğinde Codex, gerçekten yüklediği beceriyi kendi CODEX_THREAD_ID değeri
varken `agentbase office skill agentbase-visual-review` gibi bildirebilir.
Bu komut ajan oluşturmaz ve durumu çalışıyor olarak değiştirmez.
`~/.agentbase-updates/skill-signals.json` en fazla 256 bildirim tutar.
Sağlayıcı, kısaltılmış oturum özeti, beceri adı ve zaman kaydedilir.
Süresi geçen kayıtlar sonraki bildirimde ayıklanır. Bu dosya kimlik doğrulamaz.
Claude alt ajanları için sağlayıcının kendi olayları kullanılır.

### Tüketim

Ajan, oturum, proje ve görünüm satırları geçerli filtredeki verileri toplar.
Codex'te aynı konuşmanın son birikimli token değeri alınır. Bu değer 24 saatten
önceki kullanımını da içerebilir. Claude'da sınırlı günlük bölümündeki benzersiz
mesajlar sayılır. Tutar yalnız sağlayıcı ABD doları cinsinden bildirdiğinde görünür.
Fatura veya kesin günlük harcama için sağlayıcı kayıtlarını kullan. Pano model çağırmaz.
Beceri açıklamaları, yüklenen talimatlar ve alt ajan çalışmaları model bağlamı tüketebilir.

## Seçim ve kaynaklar

```sh
agentbase library
agentbase library --automatic --dry-run
agentbase library --automatic
agentbase security skills --with-upstream
agentbase recommend --provider codex --goal "yetki kontrolü"
agentbase recommend --provider claude --goal "arayüz animasyonu"
```

İlk kurulumda 21 yerleşik beceri ve 19 uzman rolü vardır. [Tam kurulum](user-setup.md)
15 Superpowers, 6 Emil Kowalski, Hallmark ve Karpathy Guidelines ekler.
**Kaynaklar → Otomatik seçimi aç → Yedekle ve uygula** her sağlayıcının 23 seçim
ayarını doğrulanmış biçime getirir. Eksik veya değiştirilmiş dosyalar geçişi durdurur.
`agentbase library --manual` ek becerileri adıyla çağırma moduna döndürür.
Ortak yönlendirme `agentbase routing --enable` ile ayrıca yönetilir.
Yeni oturumlar güncel talimatları okur. Seçimi model ve yerel kurallar belirler.
Bir beceriyi açmak komut, yazma, alt ajan veya yayınlama izni vermez.

`recommend` kısa hedefi Türkçe ve İngilizce anahtar sözcüklerle eşleştirir.
Yerel dosya adlarından teknoloji ipuçlarını, kurulum envanterini ve açık
kısıtları kontrol eder. Öneri sunar, çalıştırma başlatmaz. Hedefe sır koyma.
`agentbase library --online` veya **GitHub’ı denetle** dört sabit kaynağı ve
Cloudflare yöntem referansını kontrol eder. İstekler proje verisi taşımaz.
Fark varsa karşılaştırma bağlantısı ve alınabildiğinde ilk dosya adları gösterilir.
Yeni kod çalıştırılmaz. Kaynak değişiklikleri lisans, araç izinleri ve testleriyle
incelendikten sonra yeni bir pakete alınabilir.

## Güvenlik

**Güvenlik → İncele** kayıtlı yerel Git projesini HEAD ile karşılaştırır.
Kullanıcı arayüzüne kontrol başlıkları, örnekler ve değişiklik sayısı döner.
Değişen yollar kontrol seçimine yardım eder. Bunlar otomatik zafiyet bulgusu değildir.
Yetkilendirme, gizlilik, ayarlar, bağımlılıklar, otomasyon, arayüz ve veri
bütünlüğü başlıklarında izinli ve reddedilen davranışlar için öneriler bulunur.

```sh
agentbase security review --base HEAD
agentbase security review --base HEAD --template > ../review.json
agentbase security review --base HEAD --report ../review.json
```

Şablonu çalışma ağacının dışında tut. Gerçek inceleme, izole test ve bağımsız
doğrulama yapan üç ayrı kişinin veya ajanın kayıtlarını gir. Bu adımlar
tamamlanmadıysa onay verme. Denetim kural metnini, gerekli kontrolleri ve
içerik özetini karşılaştırır. Kimlikleri doğrulayamaz, testleri çalıştırmaz.
[Kanıt kuralları](security-controls.md) ve [örnek yaklaşım](https://github.com/cloudflare/security-audit-skill).

Git indeksi, takip edilen çalışma dosyaları ve yok sayılmamış yeni dosyalar
kapsama girer. Yerel dosyalar ham baytlarla karşılaştırılır. Satır sonu
farkları görünebilir. Birden fazla kök, bağlı çalışma ağacı, sembolik bağlantı,
alt modül, birleşim çakışması veya sınır aşımı incelemeyi engelleyebilir.
Üst sınırlar 16.000 yol, dosya başına 24 MiB, toplam 192 MiB ve her Git
listesi için 4 MB. İnceleme yalnız yetkili olduğun yerel depolar içindir.

## Tasarım

**Tasarım → Yeniden ölç** açık ofisi kontrol eder. Taşma, dil, başlık,
kimlikler, kontrol adları, görseller, hedef boyutu, sekme sırası ve
azaltılmış hareket için hızlı uyarıları gösterir. Başka bir yerel uygulamada
`agentbase design --script` çıktısını güvendiğin tarayıcı testinde çalıştır.
Ölçüm sırasında sayfadan yalnız sayılar, hareket tercihi ve uyarı adetleri döner.
Her ölçümün sonucunu JSON olarak kaydet.

```sh
agentbase design --file mobile.json --file desktop.json
```

En az bir görüntü 420 piksel veya daha dar, biri 1024 piksel veya daha geniş
olmalı. En az bir ölçümde azaltılmış hareket açık olmalı. Klavye akışını,
kontrastı, ürün kimliğini ve boş, yüklenen, hatalı durumları ayrıca değerlendir.
[Ürüne özgü tasarım](design.tr.md), [Web Quality Skills](https://github.com/addyosmani/web-quality-skills)
ve [Anthropic Frontend Design](https://github.com/anthropics/skills/tree/main/skills/frontend-design)
başvuru kaynaklarıdır.
