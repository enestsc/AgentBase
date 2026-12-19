# AgentBase çalışma odası

[English](office.md)

Çalışma odası Codex ve Claude Code etkinliğini gösterir. İsteğe bağlıdır.
Ajan başlatmaz, durdurmaz veya görevlendirmez.

## Tüm projeleri izle

```sh
agentbase office --all-projects --session-names
```

[Ofis](http://127.0.0.1:8765/) tek sekmede çalışır. Sol panelde proje, Codex veya
Claude ve oturum seç. Sağlayıcı adına tıkladığında o projenin ilgili sağlayıcıdaki
tüm oturumlarını görürsün. Sohbet adına tıkladığında yalnızca o konuşmanın
ekibi görünür. Soldaki küçük oklar listeyi açıp kapatır. Üstteki geri oku seni
sırayla sağlayıcı, proje ve tüm projeler görünümüne döndürür.

**Tüm projeler** görünümünde taçlı masanın etiketinde proje ve sağlayıcı
yazar. Aynı projede aynı sağlayıcının birden fazla ana ajanı çalışıyorsa
etiketler **Atlas · Codex 1** ve **Atlas · Codex 2** şeklinde ayrılır.
Masayı seçince altta sohbetin adını görebilirsin.

Alt ajanın adının altındaki **↳** işareti, oturumun ana ajanını gösterir.
Bir masayı seçtiğinde aynı oturumun görünür masaları vurgulanır. Alt çubukta
proje, sağlayıcı ve sohbet adını görürsün. **Ana ajana git** düğmesi başka
sayfada olsa da ana ajanın masasına gider. Turu bitmişse düğme son durumu
gösterir ve geçmişteki kaydı açar. Ana ajan kaydı yoksa ofis bir eşleşme
tahmin etmez. Bu bağ, iç içe görevlerde de oturumun ana ajanına gider.

Etkin her konuşmanın çalışan ana ajanı taçlı bir masada görünür. Sohbetin adı
başlıkta kalır. Tek başına çalışan ana ajan toplamda bir kişi sayılır. İki alt ajan
da çalışıyorsa toplam üç olur. Ana ajanın turu biterse yalnızca çalışmaya devam
eden alt ajanlar sayılır. Bir oturumu seçtiğinde ana ajanın son durumunu da görürsün.
Elle veya kancayla bildirilen çalışanlar ayrıca kendi bildirimlerine göre gösterilir.
Seçili sohbetin canlı ajanları sol panelde ve dar ekranda odanın altında görünür.
**Tamamlananlar** satırını açarak önceki turları inceleyebilirsin. Bekleyen, eski
veya belirsiz sinyaller de varsa bu bölüm **Masada olmayanlar** adını alır.
Bir kayda tıklamak çalışma geçmişini açar. Büyük ekiplerde oklar masa grupları
arasında geçiş yapar. Listeden bir çalışanı seçmek onun masasına gider.
Aramada Türkçe karakterleri ve ajan adlarını kullanabilirsin.

**Son işlem** seçili ajanın son gözlenen araç türünü ve işlem saatini gösterir.
Örneğin dosya okuma, terminal komutu veya alt ajan çağrısı görebilirsin.
Dar ekranda ayrıntı masaların altındadır. Bu bilgi bir işlemin amacını,
başarısını veya hâlâ sürdüğünü kanıtlamaz. Tanınmayan araçlar **Araç çağrısı**
olarak görünür. Komutlar, araç girdileri, çıktılar ve sohbet içeriği iletilmez.
Önceki turun işlemi yeni tura taşınmaz. Claude için son geçerli olayda araç
bilgisi yoksa yalnızca durum gösterilir.

**Beceriler → Canlı** seçili ajanın son beş dakikadaki beceri çağrılarını,
başarılı dosya okumalarını, okuma isteklerini ve açık bildirimlerini ayırır.
Masaüstünde Codex ana ve alt ajanlarının okuma olayları otomatik eşleşir.
Yalnız bilinen katalog
adları eşleştirilir. Tüketim tablosu seçili görünümle sınırlıdır.
[Beceri sinyalleri, güvenlik incelemesi ve ölçümlerin sınırları](insights.tr.md).

Dar ekranda paneli sol üstteki simgeyle aç. Daha fazla masa varsa oklarla ilerle.
Sağ üstten gündüz ve gece temaları arasında geçiş yapabilir, animasyonu duraklatabilir
ve tam ekrana geçebilirsin. Tema tercihi tarayıcıda saklanır. Tarayıcı tam ekrana
izin vermezse ofis pencereyi doldurur. Çıkmak için aynı simgeyi veya Esc tuşunu kullan.

Pano son 24 saatte sağlayıcı başına en fazla 200 aday okur. Codex’te açık tur,
Claude Code’da bitişi gözlenmemiş son etkinlik sayılır. Beş dakika sinyal gelmezse
kayıt etkin sayılmaz. Açık tur bir onay bekliyor olabilir. Bir sağlayıcı okunamazsa
diğeri çalışmaya devam eder. Sağlayıcıların özel dosya biçimleri değişebilir.

Codex için yerel durum dizini ve oturum dosyalarındaki son tur işaretleri,
Claude için ana ve alt oturum günlüklerinin son 512 KiB bölümü kullanılır.
Kök oturumun çalışma dizini esas alınır. Bilinen `.workspace` ve
`.claude/worktrees` alt klasörleri proje kökünde birleştirilir.
`--session-names` kayıtlı görünen adları yerel porttan sunar. Eksik veya
şüpheli adlar için saat gösterilir. Gizlilik filtresi her sırrı tanıyamaz.
Mesajlar başlık olarak kullanılmaz. Ham kimlikler ve tam dizinler gönderilmez.

Tek konuşma için `--current-codex` kullanılabilir. Bunu `--all-projects` ile
birleştirmek başlatan konuşmanın durumunu, açıkça bağlanmış görev
etiketlerini ve dosya adlarını da gösterir. Genel başlatıcı bu seçeneği kullanmaz.

## Odayı aç

AgentBase kurulu bir terminalde projenin köküne geç ve sunucuyu başlat.

```sh
agentbase office
```

Terminalde yazan adresi tarayıcıda aç. Varsayılan adres
[http://127.0.0.1:8765/](http://127.0.0.1:8765/). Başka bir klasörden çalışırken
`agentbase --project "PROJE_YOLU" office --port 8766` kullan. `--port 0`
işletim sisteminden boş bir port ister. Terminali açık bırak.

Ayrıntılar için masaya veya ekip listesindeki ajana tıkla.
**Animasyonu durdur** yalnızca animasyonu duraklatır.
Pano yaklaşık iki saniyede bir güncellenir.

Yeni başlangıç bildirimi gelen ajan masaya döner.

## Geçerli Codex oturumunu izle

İsteğe bağlı bu komutu **ana Codex oturumundan** çalıştır. `CODEX_THREAD_ID`
tanımlı olmalı ve proje kökü oturumun çalışma diziniyle eşleşmeli.

```sh
agentbase office --current-codex
```

Bu modda **Bu oturum · Codex** kapsamı sabittir. Sunucu yalnızca komutu
çalıştıran oturumun ve aynı projedeki alt oturumlarının tur bilgilerini,
bu oturumlara bağlanmış bildirimleri ve dosya etiketlerini iletir. En fazla
200 kayıt gösterilir. Proje bildirimleri, kanca grupları veya görev planı
için sunucuyu `agentbase office` ile yeniden başlat veya bu komutu başka
bir portta ayrıca çalıştır.

Tur başladığında ajan çalışıyor görünür. Araç veya onay bekliyor olabilir. Tur bitince
ana oturum yeni mesaj bekler, alt ajan masadan ayrılır. İptal edilen turlar
ve arşivlenen oturumlar durmuş görünür. Yeniden çağrılan alt ajan yeni tur
başlangıcı algılanınca geri döner. Başka bir ana oturumu izlemek için
panoyu o oturumdan yeniden başlat.

Göreve kısa bir etiket vermek için komutu **çalışanın kendi Codex turunda** gönder.

```sh
agentbase office signal --provider codex --this-thread --id ui-1 --role "Ön yüz" --state working --task "Klavye kontrolü" --file src/menu.tsx
```

`--this-thread` bildirimi komutu çalıştıran oturuma bağlar. Açık tur sırasında
gönderilen `working` etiketi gözlenen durumu değiştirmeden görevi açıklar.
Yeniden çağrıldığında etiketi tekrar gönder. Bu görünümde dosya adları elle bildirilir.

Bu seçenek Codex'in değişebilen iç biçimlerine bağlıdır. Office, `CODEX_HOME`
(varsayılan `~/.codex`) altındaki `state_5.sqlite` dosyasını salt okunur açar.
İlk okumada son tur işareti için dosyayı 256 KiB parçalarla geriye doğru
tarar. Çok uzun turlarda 8 MiB sınırını geçebilir. İşaret yoksa dosyanın
başına kadar gidebilir. Sonraki kontrollerde dosya kimliğini, boyutunu ve
değişiklik zamanını kullanır. Dosya uzadığında kısa bir tutarlılık kontrolü
yapar ve son tamamlanmış satırdan devam eder. Yarım satırlar tamamlanana
kadar hesaba katılmaz. Tek bir kaydı doğrulama sınırı 8 MiB'dir.

Önbellek yalnızca bellekte tutulur. Mesaj içerikleri ve komutlar panoya
veya Office kaydına aktarılmaz. Geçerli bir başlangıç olmadan yeni bir
zaman sinyali ajanı çalışıyor göstermez. İşaret bulunamazsa, biçim değişirse
veya verilere erişilemezse durum belirsiz kalabilir.
**Tüm projeler** görünümü Claude Code'un yerel kayıtlarını
kancasız okur. Tek projeye bildirim göndermek için isteğe bağlı kancalar vardır.

## İlk bildirimi gönder

Yeni bir terminalde aynı proje kökünden çalıştır. Elle bildirim için
`agentbase init` gerekmez. İlk kayıt `.agentbase/office.json` dosyasını oluşturur.

```sh
agentbase office signal --provider codex --id ui-1 --role "Ön yüz" --state working --task "Mobil menüde klavye kontrolü"
agentbase office signal --provider codex --id ui-1 --role "Ön yüz" --state done --task "Klavye kontrolü tamamlandı"
```

Komutları ilgili aşamada gönder. Claude Code için `--provider claude` kullan.
Elle bildirim bir çalışanı temsil eder. Aynı sağlayıcı, kaynak, varsa
oturum ve kimlik için son bildirim geçerlidir. Farklı çalışanlara ayrı kimlikler ver.
Kimlikte en fazla 64 harf, rakam, nokta, alt çizgi veya kısa çizgi kullan.
Rol 64, görev etiketi 160 karakterle sınırlıdır. İstersen bildirime
`--file src/menu.tsx` ekleyebilirsin. **Dosyalar** sekmesinde bu yol
elle bildirilen bir çalışma dosyası olarak görünür.

| Durum | Anlamı |
|---|---|
| `working` | Çalışma bildirildi. Beş dakika yeni bildirim gelmezse **Sinyal eski** görünür. |
| `review` | Sonuç incelemede. |
| `blocked` | İlerleme bir engele takıldı. |
| `idle` | Ajan bekliyor. |
| `done` | Gönderen işin bittiğini bildirdi. |
| `stopped` | Oturum için durma bildirimi geldi. |

## Otomatik alt ajan bildirimlerini aç

Önce projede `agentbase init` ile kurulum yapılmış veya yukarıdaki gibi bir
bildirim kaydedilmiş olmalı. Aşağıdaki komutlar yalnızca ayar taslağı yazdırır.

```sh
agentbase office hooks --provider codex
agentbase office hooks --provider claude
```

Desteklenen düzenleme olaylarında dosya adını da almak istiyorsan yukarıdaki
komuta `--with-edits` ekle. Oluşturulan ek `PostToolUse` kancası Codex
`apply_patch` veya Claude Code `Edit` ve `Write` olaylarındaki tanınan,
proje içi kaynak yollarını işler. Dosya içeriklerini veya komutları saklamaz.
Gizli dizinler, yaygın sır yolları ve desteklenmeyen uzantılar atlanır.
Adı hassas dosyalarla çalışırken bu özelliği kapalı tut.
Kaynak oturum ve ajan kimliği yoksa **Kimlik yok** görünür.
Araç olayı yazımın başarılı olduğunu kanıtlamaz. Terminal veya harici
editörlerden gelen değişiklikler kendiliğinden tanımlanmaz.

1. Kullandığın sağlayıcının çıktısını incele. Komutun çalışacağı ortamda
   güvenilir `agentbase` yürütülebilir dosyasına erişilebildiğini doğrula.
   Çalışma dizini değişebiliyorsa her olayın komutunda `agentbase`
   ile `office` arasına `--project "PROJE_YOLU"` ekle. JSON içindeki çift
   tırnakları ve ters eğik çizgileri uygun şekilde kaçır.
2. [Codex kanca belgelerine](https://learn.chatgpt.com/docs/hooks) göre
   güvenilen projenin `.codex/hooks.json` dosyasına Codex ayarlarını birleştir.
   Codex'te yeni veya değişmiş kancaları inceleyip güvendiğin tanımları onayla.
3. [Claude Code kanca belgelerine](https://code.claude.com/docs/en/hooks) göre
   projeye özel kişisel ayarlar için `.claude/settings.local.json` kullan.
   Yönetici ilkeleri özel kancaları kısıtlayabilir. Her iki sağlayıcıda da var
   olan ayarları ve kancaları koru. Aynı komutu iki kez ekleme.
4. Yeni bir oturumda izinli bir alt ajan çalışması sırasında **Hareketler**
   listesini kontrol et. Kanca çalışmıyorsa proje yolunu, komutu ve sağlayıcının
   izinlerini kontrol et. Gerekirse elle bildirim kullan.

Sağlayıcı `SubagentStart` ve `SubagentStop` olaylarını ilettiğinde
`agentbase office hook` bunları sırasıyla `working` ve `stopped` olarak kaydeder.
Kanca görev etiketi olarak olay adını kaydeder. Yeniden çağrılan çalışanın
görünmesi için yeni bir başlangıç olayı gerekir. Kancalar sürekli sinyal göndermez.

Proje modunda filtreler görünen kayıtları değiştirir. Erişim yetkisini değiştirmez.

**Bağlı** ibaresi panonun sunucuya bağlanabildiğini gösterir. Proje modunda **Görev planı**
`.agentbase/tasks.json` içindeki görevleri gösterir. Bir görevin üstlenilmesi
oturumun çalıştığını kanıtlamaz. Kancalar ve elle bildirimler görev durumunu
değiştirmez. Durma bildirimi başarı veya kabul anlamına gelmez.

## Gizlilik ve kapatma

Sunucu yalnızca `127.0.0.1` adresinde dinler. Ayrı oturum açma denetimi yoktur.
Bu makinedeki başka hesaplar ve işlemler de panoya erişebilir. Portu paylaşma
veya dışarı yönlendirme. Pano proje adını ve etiketleri gösterir. Proje modunda
görev açıklamalarının ilk 160 karakteri de görünür. Bu alanlara sır, kişisel veri,
komut çıktısı veya istem metni koyma.

AgentBase kancası ham oturum ve ajan kimliklerini birlikte özetleyip ilk 12
onaltılık karakteri kullanır. İstemleri, konuşma dökümlerini, araç girdilerini
ve model yanıtlarını saklamaz. Sağlayıcının kendi kayıt ilkesi ayrıdır.
`.agentbase/office.json` son 200 bildirimi ve 200 oturuma kadar son durumu saklar.
Pano son 20 olayı ve en fazla 20 dosya bildirimini listeler.
Yerel kayıt dosyasını sürüm kontrolü dışında tut.

Sunucu terminalinde **Ctrl+C** ile odayı kapat. Sekmeyi kapatmak sunucuyu
durdurmaz. Kancalar sunucudan bağımsız olarak kayıt yazabilir. Otomatik kaydı
durdurmak için eklediğin AgentBase kancalarını sağlayıcı ayarlarından kaldır.
Önceden yazılan yerel geçmiş korunur.
