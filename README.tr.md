# AgentBase

**OpenAI Codex** ve **Claude Code** için sağlayıcıya özgü (native) yapay zekâ geliştirme iş akışları.
Tek kaynaklı roller, skill'ler ve politika; üretilen native adaptörler; deterministik koordinasyon
için bağımlılıksız küçük bir Python CLI. İngilizce: [README.md](README.md).

AgentBase bir çıkarım (inference) çerçevesi değildir; mevcut ajan çalışma zamanlarını kullanır.

## Canlı çalışma odası

`agentbase office --all-projects --session-names` komutunu bir kez çalıştır ve
[canlı ofisi](http://127.0.0.1:8765/) aç. Tek ekrandaki sol panelde **proje → sağlayıcı → oturum → ajan**
sırasını izle. Oturumun adı başlıkta, çalışan ajanların rolleri masalarda görünür.
Tamamlanan ajanları oturumu seçerek yan panelde ve geçmişte bulabilirsin. Masa sayısı
eşzamanlı çalışma sınırını belirlemez. Başlıkların aynı makinede görünmesini
istemiyorsan `--session-names` seçeneğini çıkar. Yerel portta ayrıca kimlik doğrulama yoktur.
[Ofis rehberi](docs/office.tr.md) proje, konuşma ve kanca seçeneklerini açıklar.

**Beceriler** panelinde ajanı seçerek son beceri sinyallerini ve bildirilen
tüketimi gör. **Güvenlik** proje değişikliklerinden kontrol listesi çıkarır.
**Tasarım** açık sayfayı ölçer. **Kaynaklar** ek becerilerin seçimini ve GitHub
sürümlerini yönetir. [Örnekler ve sınırlar](docs/insights.tr.md).

## İsteğe bağlı paketler ve abonelik kotası

Python 3.11+ ile bu dalın kökünde temiz kurulum ve ayrı önizlemeler
için aşağıdaki komutları kullan. Dry-run proje dosyalarını yazmaz.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
mkdir -p demo-codex demo-claude
agentbase --project demo-codex init --standalone --provider codex --pack explainer-video --pack sbom --dry-run
agentbase --project demo-claude init --standalone --provider claude --pack explainer-video --pack sbom --dry-run
```

Kurmak için seçtiğin komuttan `--dry-run` seçeneğini çıkar. [Örnek Ofis turunu](examples/explainer.py)
`python examples/explainer.py > tour.html` ile üret ve yerelde aç. Node gerekmez. [Paket listesi ve kaynaklar](docs/curated.md)
altı savunma becerisini, video ajanını ve kaldırma adımlarını açıklar.
`update --pack` seçimin tamamını değiştirir. Seçeneksiz güncelleme seçimi korur.

[Yerel eşleştirme](docs/curated.md#local-subscription-feed) sonrasında
`agentbase office --all-projects --quota both --refresh-codex` iki kartı gösterir ve
Codex ölçümünü dört dakikada bir yeniler. Codex için `agentbase office quota-read`, Claude Code için isteğe bağlı statusline
kullanılır. Kart son alınan 5 saatlik ve haftalık kalan yüzdeleri ve sıfırlama
saatini gösterir. Canlı değerler beş dakika sonra gizlenir. Elle aktarılan Claude Pro ekran ölçümleri ise beş dakika sonra eski olarak işaretlenir ve sıfırlanınca gizlenir. Oturum tokenları
kullanılmaz. Model çağrısı yapılmaz. Codex kendi hesap hizmetine bağlanabilir.
Office ölçümleri yalnızca bellekte tutar. Portu paylaşma. Hesap değiştirirken
Office'i durdurup yeni kanal oluştur. Statusline hesap kimliği bildirmez.

## Merkezi güncelleme

Windows kullanıcı kurulumunda **Güncellemeler → Tümünü güncelle** ile global
AgentBase'i, Codex ve Claude için yerleşik becerileri, rolleri ve kayıtlı
projeleri tek işlemde güncelle. Özel düzenlemesi olan kurulumlar atlanır.
Proje hafızası, görevler ve ayarlar korunur. İlk kurulum, eski proje kaydı ve
geri alma için [güncelleme rehberine](docs/updates.tr.md) bak.

**Güncellemeler → Proje yönetimi** kurulu projeleri bulur. **Globale geç**
seçeneği doğrulanmış yerel rol ve beceri kopyalarını yedekleyip kaldırır.
Yönetilen başlatıcıyla yeni projeler her aracın ortak kullanıcı kurulumunu
kullanır. Bağımsız dağıtım için `agentbase init --standalone` kullanılabilir.

`agentbase runtime` çalışan CLI sürümünü gösterir. `agentbase routing --enable --dry-run`
ile önizle, `agentbase routing --enable` ile yeni Codex ve Claude Code oturumlarında
işe uygun beceri ve uzman seçimini aç. Alt ajan kullanımı proje kurallarına ve araç
izinlerine bağlıdır. Yeni global sürüm etkinleşmeden önce tüm kayıtlı projeler denetlenir.

## Kaynaklar ve katkı sahipleri

21 yerleşik beceri ve 19 uzman rolü paketle gelir. [Kullanıcı kurulumuna](docs/user-setup.md)
isteğe bağlı 23 özgün beceri eklenebilir. Dış kaynakların kancaları otomatik kurulmaz.
Tam kurulumda `agentbase library --automatic --dry-run` ile önizle.
`agentbase library --automatic` iki sağlayıcıda otomatik seçime izin verir.
`agentbase library --manual` ile bu 23 beceriyi tekrar adıyla çağırmaya dönebilirsin.

| Özgün proje | AgentBase ile ilişkisi |
|---|---|
| [Jesse Vincent ve katkıcılar · Superpowers](https://github.com/obra/superpowers) | 15 özgün becerinin tamamı isteğe bağlı. Üç yerleşik [uyarlama](docs/superpowers.tr.md) hata ayıklama, test ve teslim doğrulamasını kapsar. |
| [Emil Kowalski · Skills](https://github.com/emilkowalski/skills) | Altı özgün tasarım, hareket ve performans becerisi seçildi. |
| [Nutlope · Hallmark](https://github.com/Nutlope/hallmark) | Özgün Hallmark becerisi ve yardımcı dosyaları. [Ürüne özgü tasarım](docs/design.tr.md) için ayrıca yerleşik inceleme becerileri bulunur. |
| [Multica · Andrej Karpathy Skills](https://github.com/multica-ai/andrej-karpathy-skills) | Özgün karpathy-guidelines becerisi. Yerleşik iş akışı kapsam, varsayım ve kanıt kontrollerini içerir. |
| [Cloudflare · Security Audit Skill](https://github.com/cloudflare/security-audit-skill) | Yöntem referansı. AgentBase’in kendi [savunma kontrolleri](docs/security-controls.md) ayrı inceleme, izole regresyon ve bağımsız doğrulamayı destekler. |
| [Trail of Bits · Skills](https://github.com/trailofbits/skills), [OpenSSF Scorecard](https://github.com/ossf/scorecard), [OWASP ASVS](https://github.com/OWASP/ASVS) | Değişiklik incelemesi, bağımlılık sürümlerini sabitleme ve kontrol gereksinimleri için başvuru kaynakları. Bu depolardan araç kurulmaz. |

Tam kullanıcı kurulumunu çevrimdışı denetlemek için `agentbase security skills --with-upstream`
çalıştır. Yalnızca yerleşik beceriler ve roller için bu seçeneği çıkar.
[Denetim kapsamı ve sınırları](docs/security-controls.md) hangi dosyaların kontrol edildiğini açıklar.

## Kurulum

Python 3.11+ gerekir. Çalışma zamanı bağımlılığı yoktur.

```bash
pip install git+https://github.com/enestsc/AgentBase.git
cd projeniz
agentbase init --provider both      # codex | claude | both
agentbase doctor
```

`init --dry-run` tüm değişiklikleri önceden gösterir. Mevcut `AGENTS.md` / `CLAUDE.md` içeriği
bayt bayt korunur; AgentBase yalnızca işaretli bir bloğa sahiptir. CLI'yi yükselttikten sonra
`agentbase update` çalıştırın; yerel olarak düzenlenmiş yönetilen dosyalar ezilmez.

Modeli ve eforu Codex veya Claude Code seçsin istiyorsanız ilk kurulumda
`agentbase init --model-policy host` kullanın. Mevcut projede önce
`agentbase update --model-policy host --dry-run` ile değişiklikleri inceleyin,
sonra `--dry-run` olmadan çalıştırın. Varsayılan rol ayarlarına dönmek için
`--model-policy role` kullanın. Tercih güncellemelerde korunur ve `doctor` çıktısında görünür.

İlk görevden arşivlemeye kadar [Codex ve Claude Code kullanım rehberi](docs/workflow.tr.md).

## Kurulan dosyalar

| Yol | Amaç |
|---|---|
| `AGENTS.md`, `CLAUDE.md` (işaretli blok) | Ortak talimatlar |
| `.codex/agents/agentbase-*.toml` | Codex özel ajanları |
| `.claude/agents/agentbase-*.md` | Claude Code alt ajanları |
| `.agents/skills/…`, `.claude/skills/…` | Kademeli yüklenen skill'ler |
| `.agentbase/` | Politika, roller, ayarlar, görev DAG'ı, bellek, manifest |

## Komutlar

Proje üzerinde `explain`, `context`, `memory` ve `tasks` için önce `agentbase init`
gerekir; eksikse anlaşılır hata verilir. `tasks validate --file` bağımsız çalışır.

```text
agentbase roles | skills            rolleri / skill'leri listeler
agentbase orchestrate frontend --goal "Sayfa mobilde kullanılabiliyor" --read spec.md --write src/ui
agentbase office                    isteğe bağlı yerel çalışma odasını açar
agentbase security check --file report.json --revision REV --require ID
agentbase security skills [--provider codex|claude|both] [--with-upstream]
agentbase uninstall [--dry-run] [--purge]   yönetilen dosya/blokları kaldırır; --purge .agentbase durumunu da siler
agentbase configure --mode sequential|safe-parallel
agentbase context ...              bütçeli dosya getirme (tahmini boyut)
agentbase explain [--write]        kanıta dayalı yapı haritası (model çağrısı yok)
agentbase tasks ...                görev DAG'ını doğrula / planla / durum geçişi
agentbase tasks ready --explain    önerilen görevleri ve bekleme nedenlerini gösterir
agentbase tasks brief ID           görev özetini durumu değiştirmeden gösterir
agentbase tasks start ID           görevi üstlenir ve ajana verilecek özeti döndürür
agentbase tasks show --id ID       tek görevi kayıtlı devriyle birlikte gösterir
agentbase tasks archive --dry-run  tamamlanmış planı arşivlemeden önce gösterir
agentbase tasks validate-handoff --file handoff.json   devir alanlarını ve yazma kapsamını doğrula
agentbase memory ...               kanıtlı notlar, senkronizasyon, devir teslim
agentbase memory list              kimlikleri ve düzenleme çakışmalarını gösterir
agentbase memory prune --id ID --reason "çözüldü" --dry-run
agentbase memory supersede --id ID --reason "değişti" --text "yeni not" --evidence src/app.py:1 --dry-run
agentbase local ...                isteğe bağlı yerel Ollama önerileri (dosya değiştirmez)
```

## Örnek oturum

```bash
agentbase init --provider both --dry-run   # önizleme, hiçbir şey yazmaz
agentbase init --provider both
agentbase doctor                           # çevrimdışı tanılama
agentbase tasks import --file examples/tasks.example.json
agentbase tasks ready --explain            # görevleri önerir, ajan başlatmaz
agentbase tasks start api-design           # görevi üstlen, özeti mimara ilet
agentbase tasks validate-handoff --file handoff.json  # gerçek gözlemlerle hazırla; examples/handoff.example.json
agentbase tasks transition api-design review --handoff-file handoff.json
agentbase tasks transition api-design completed --evidence "docs/health-contract.md kabul edildi"
agentbase memory handoff                   # kısa, kanıtlı devir teslim
agentbase uninstall --dry-run              # temiz kaldırma önizlemesi
```

`tasks.example.json` test paketinde doğrulanır; şemayla her zaman uyumludur. Ana ajan her görev
sonunda hangi rolün/ajanın ne yaptığını (veya neden kullanılmadığını) bildirir.

Bellek bakımı yalnızca açıkça seçilen, değiştirilmemiş kimlikli notları işler; eski metni
ve kanıtını arşivler. Önizlemeyi inceledikten sonra `--dry-run` kaldırılır. Elle yazılmış
ve kimliksiz eski notlar korunur. Arşivler aktif bellek bütçesine girmez, diskte kalır.
Kanıt indeksi yeni not veya bakım yazımında v2'ye yükselir.

`handoff.json`, [örnekten](examples/handoff.example.json) gerçek gözlemlerle hazırlanır.
[Devir şeması](docs/handoffs.md): review için devir; tamamlanma için başarılı gözlem,
çözülmemiş hata olmaması ve son adımda yeni `--evidence` kanıtı gerekir. Araç kimlik/alan/kapsam/bütçeyi
doğrular, kontrolleri çalıştırmaz. Yeniden çalışma eski devri geçersiz kılar;
devirsiz eski completed görevler okunur ama uyarıyla gösterilir.

## Kim neyi zorlar?

Roller sağlayıcıya göre model/efor önerisi içerir: basit okuyucular Luna/Haiku +
low, mimar/güvenlik Sol/Opus + high. [Alanlar ve kaynaklar](docs/provider-models.md).
[Prompt denetimi ve önerilen diff](docs/prompt-audit.md), sahiplik/salt okuma
sınırlarını ve yedi skill'in tetikleyici düzeltmelerini açıklar; gerçek model oturumu denenmedi.

Ana oturum şef ajan olarak 19 uzman rolü ve 21 beceriyi yönetir.
`agentbase orchestrate` komutu `frontend`, `security` ve `fix` akışları için
görev planı üretir. Hedefi ve dosya kapsamını belirt. Planı inceleyip
`--apply` ile içe aktar. Komut kendi başına ajan başlatmaz.

- [Arayüz becerileri](docs/design.tr.md) gerçek içeriğe göre düzen, hareket ve bağımsız görsel incelemeyi kapsar.
- [Güvenlik](docs/security-controls.md) inceleme, izole test ve bağımsız doğrulamayı ayırır.
- [Superpowers](docs/superpowers.tr.md) uyarlamaları test odaklı geliştirme, kök neden analizi ve teslimden önce doğrulama sağlar.

`agentbase-prepare-release`, `agentbase-changelog`
ve `agentbase-pr-summary`, sürüm hazırlığı, değişiklik notu ve PR taslağı üretir;
uzak yayınlama için yetki gerekir. Mevcut projede önce `agentbase update --dry-run`,
incelemeden sonra `agentbase update` çalıştırılır.

1. **AgentBase aracı (deterministik):** DAG doğrulama, geçiş kuralları, dosya sahiplik çakışmaları,
   yol kısıtlama, hash takipli dosyalar, atomik yazma, bağlam bütçeleri.
2. **Ana ajan politikası (yalnızca talimat):** ne zaman devredileceği, kapsam disiplini, otomatik
   commit/yapay zekâ imzası yok.
3. **Sağlayıcı çalışma zamanı:** gerçek alt ajan yürütme, sandbox ve izinler. AgentBase bunları
   kontrol ettiğini iddia etmez.

Varsayılan yürütme sıralıdır (eşzamanlılık 1). `safe-parallel` isteğe bağlıdır; yalnızca uyumlu
okuyucuları paralel çalıştırır, yazıcılar sıraya alınır.
Önce en uzun bağımlılık zincirinin başındaki görev önerilir. Zincir uzunluğu görev
sayısıyla ölçülür. Eşitlikte görev kimliği belirleyicidir. Bu sıralama süre tahmini yapmaz.

Lisans: MIT.
