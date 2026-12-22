# Changelog

[Keep a Changelog](https://keepachangelog.com/) biçimi, [SemVer](https://semver.org/) sürümleme.

## [Unreleased]

### Fixed
- Claude oturumunda arka plan komutu ya da alt ajan sürerken ana ajan artık masada "Arka planda iş sürüyor" olarak kalıyor. Bitişi yazılmamış iş iki saat sonra unutulur.
- Raporunu `SubagentHandback` ile veren Claude alt ajanları artık "çalışıyor/sinyal eski" yerine bitti görünüyor.
- Canlı ofiste ajanların kısa süre kaybolup geri gelmesi: tüm projeler görünümünde kilitli Codex veritabanı, erişimi anlık reddedilen dosya veya klasör ve tek geç yanıt artık son okumayı silmiyor (en çok 15 saniye korunur).
- Windows'ta Codex masaüstü uygulamasının `codex.exe` dosyası (WindowsApps altında, sürüme göre değişen yol) bulunuyor; Codex kalan limit kartı artık Windows'ta da çalışıyor. macOS yolları korundu.
- Claude Code'da kullanıcı turu elle durdurulunca (`[Request interrupted by user]`) sohbet beş dakika boyunca çalışıyor görünmüyor; Tur durdu olarak işaretleniyor.
- Codex masaüstünde ana ve alt ajanların başarılı beceri dosyası okumaları artık oturum ve tur kimliğiyle otomatik eşleşiyor.

### Added
- Global talimat artık içerik, SEO, tasarım, video, sunum gibi işlerin başında "şunlar var, kullanalım mı?" diye sormayı ister; kurulu olanlar `ready` olarak bildirilir. Türkçe ekli ve günlük ifadeler de eşleşir.
- İsteğe bağlı pakete UI UX Pro Max eklendi; `using-superpowers` çıkarıldı. Tarama ve inceleme sonuçları `docs/skill-review.md` içinde.
- Üçüncü taraf skill ve araç kataloğu (60 kayıt: sabit commit, lisans, ücret, risk notu). `recommend` yanıtında `external` önerileri ve `library --catalog` listesi. Hiçbir şey otomatik kurulmaz.
- `agentbase-skill-scout` ve `agentbase-search-visibility` (SEO, AEO, GEO) becerileri.
- Kataloğu görselleştiren `docs/skill-atlas.html`; `python scripts/build_atlas.py` ile yeniden üretilir.
- Tüm projeler görünümünde Claude alt ajanlarının türü (ör. general-purpose) ve, `--session-names` açıkken, görev başlığı; Claude'un yazdığı `agent-*.meta.json` dosyasından okunur.
- Canlı ofiste ajan bazında beceri sinyalleri, sağlayıcının bildirdiği token ve maliyet değerleri.
- İki sağlayıcı için 23 ek becerinin yedekli seçim ayarı, yerel görev önerileri ve isteğe bağlı GitHub karşılaştırması.
- Git değişikliklerine bağlı güvenlik kanıtı denetimi ve tarayıcıda dar, geniş ve azaltılmış hareket ölçümleri.
- Ortak CLI sürüm kontrolü, Codex ve Claude için isteğe bağlı otomatik beceri ve uzman seçimi.
- Yeni sürümü etkinleştirmeden önce kayıtlı projelerin uyum denetimi ve Proje yönetiminde kısıtların gösterimi.
- Proje yönetimi ile yerel kurulum keşfi, açık kayıt ve yedekli global geçiş.
- Ortak rol ve becerileri doğrulayan `doctor`, proje bazında kalıcı kurulum düzeni ve görev özetinde model önerileri.

### Docs
- Codex ve Claude Code için [Türkçe](docs/workflow.tr.md) ve [İngilizce](docs/workflow.md) örnek iş akışı.
- 16 rol ve 7 skill için önce rapor/önerilen diff, ardından sahiplik, tetikleyici ve kanıt dili düzeltmeleri.
- `ROADMAP.md`: tamamlanan aşamalar ve kalan işlerin güncel durumu.

### Fixed
- Canlı ofis artık başlangıcı son 8 MiB dışında kalan Codex turlarında ana ve alt ajanların durumunu koruyor.
- Claude çalışma alt klasörleri ve Codex alt ajanları için proje gruplaması düzeltildi.
- İçe aktarılan görevlerde hazır kanıt reddedilir. Tamamlanma geçişi yeni `--evidence` ister.
- Görev planı, 4 MB okuma sınırını aşacaksa kaydedilmez. CLI çıktısı Windows borularında UTF-8 kullanır.
- Başlatılmamış projede explain/context/memory/tasks artık önce `agentbase init` ister; yan etki oluşturmaz.
- `local`: `http://127.0.0.1:0` artık sessizce 11434'e düşmüyor, reddediliyor; HTTP hata yanıtı kapatılıyor (ResourceWarning).

### Added
- Windows ofisinde isteğe bağlı güncelleme merkezi, kayıtlı projeler için toplu önizleme, hedef bazlı yedek ve geri alma. CLI üzerinden aynı akışa `agentbase upgrade` ile erişilebilir.
- Tek ekranda proje, sağlayıcı, adlandırılmış oturum ve ajan gezgini. Başlıklar `--session-names` ile açılır.
- 21 yerleşik beceri ve kullanıcı kurulumu için sürümü sabitlenmiş 23 isteğe bağlı beceri.
- `office --all-projects --current-codex` tüm projeleri ve bu konuşmanın ajanlarını tek ekranda gösterir. Canlı masalar ekran genişliğine göre dizilir. Uzman kataloğu ayrı bir bölümde yer alır.
- Ofiste klavyeyle aranabilen oturum ve uzman menüsü, büyütme, gündüz görünümü ve arayüz mantığı için çevrimdışı Node testleri.
- `office --all-projects` aynı kullanıcı hesabının son 24 saatlik Codex ve Claude Code kayıtlarını proje ve oturuma göre gösterir.
- Ofiste okunaklı masa adları, ekran boyutuna uyarlanan masalar, 19 rolün önizlemesi ve isteğe bağlı dosya bildirimleri.
- `office` ile yerel piksel ofis, sağlayıcı filtresi, görev görünümü ve isteğe bağlı Codex/Claude alt ajan bildirimleri.
- `office --current-codex` açık turları, bekleyen ana oturumu ve masadan ayrılan alt ajanları ayırır. Normal ofiste kanca bildirimleri oturuma göre süzülebilir.
- `orchestrate` ile arayüz, güvenlik ve hata düzeltme planları. 3 yeni uzman ve 9 yeni beceri.
- `security check` ve güvenlik doğrulayıcısının tamamlanmasında revizyon ve kontrol kimliği doğrulaması.
- `tasks brief`, `tasks start`, `tasks show --id` ve `tasks archive` ile sınırlı bağlam, görev üstlenme, tekil inceleme ve tamamlanan planı saklama.
- `tasks ready --explain` ile bekleme nedenleri. Öneriler en uzun bağımlılık zincirinden başlar. Oturum devri açık işleri öne alır.
- `init/update --model-policy host` ile model ve efor alanlarını sağlayıcıya bırakma. Varsayılan `role` davranışı korunur.
- CI içinde kurulu wheel paketiyle çevrimdışı Codex, Claude ve ortak kurulum kontrolleri.
- `tasks validate-handoff --file` ve `transition --handoff-file`: zorunlu devir alanları, görev kimliği/kapsam/bütçe kontrolü; review/tamamlanma kapısı ve yeniden çalışmada eski devrin iptali. Tarihî devirsiz tamamlanmalar uyarıyla okunur.
- Release hazırlığı, changelog ve PR özeti için üç skill (toplam 10); mevcut kurulumdan güvenli yükseltme testi.
- `memory list/prune/supersede`: açık kimlik seçimi, gerekçe, dry-run, geri alınabilir arşiv ve tutarlı v2 kanıt indeksi; kullanıcı/kimliksiz eski notlar korunur.
- Rol başına doğrulanmış Codex model/efor ve Claude Code model/effort alanları; resmî kaynak notları.
- `cli`, `explain`, `local`, `uninstall` ve örnek plan için testler (43 → 76 test).
- `agentbase uninstall [--dry-run] [--purge]`: yalnızca manifestteki yönetilen öğeleri geri alır; kullanıcının `AGENTS.md`/`CLAUDE.md` içeriği birebir korunur, yerel düzenlenmiş yönetilen dosya varsa durur.
- CI'a paket derleme + `twine check` işi; `v*` etiketiyle tetiklenen PyPI release iş akışı (trusted publishing).
- Politika: görev sonunda hangi rolün/ajanın kullanıldığı bildirilir, belgeler aynı değişiklikte güncellenir (Codex ve Claude için ortak).
- Geliştirme bağımlılıkları (`dev` extra), ruff yapılandırması ve CI lint işi.
- `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`.

## [0.1.0]

- İlk sürüm: Codex ve Claude Code için native adaptörler, görev DAG'ı, bütçeli bağlam, bellek ve isteğe bağlı yerel Ollama önerileri.
