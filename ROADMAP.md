# Yol haritası ve ilerleme

Son güncelleme 2026-12-18 · Son sürüm 0.1.0 (Alpha)

## Yayın bekleyen geliştirmeler

- İsteğe bağlı canlı piksel ofis, Codex ve Claude Code alt ajan olayları, görevlerden bağımsız durum bildirimleri.
- Ana oturumun kullanabileceği üç plan şablonu, 19 uzman rolü ve 21 yerleşik beceri.
- Proje ve sağlayıcı altında adlandırılmış oturumlar, bağlı ajanlar ve tek ekranda açılır proje paneli.
- Kullanıcı kurulumunda 15 özgün Superpowers becerisi dahil 23 isteğe bağlı beceri.
- Bağımsız görsel değerlendirme, izole savunma testleri ve güvenlik kanıtı denetimi.
- Superpowers v7.1.0 kaynaklı üç uyarlama. MIT lisansı paket ve kurulumla dağıtılır.
- Codex ve Claude Code için görev özeti, tek adımda görev üstlenme ve kapsam denetimli dosya ekleme.
- Bağımlılık zinciri uzunluğuna göre görev önerileri, bekleme nedenleri ve oturum devrinde açık işlere öncelik.
- Sağlayıcıya model seçimini bırakabilen `host` ayarı ve eski kurulumlar için `role` varsayılanı.
- Tamamlanmış planı devir ve kanıtlarıyla arşivleme. Yeni görevlerin eski kanıtlarla tamamlanmasını önleyen kontroller.
- [Türkçe](docs/workflow.tr.md) ve [İngilizce](docs/workflow.md) kullanım rehberleri.
- Kurulu wheel paketini üç sağlayıcı seçimiyle çevrimdışı sınayan `scripts/check_wheel.py`.

## Tamamlananlar

| Aşama | İçerik | Durum |
|---|---|---|
| P1 | `dev` bağımlılıkları, ruff, CI lint işi, CHANGELOG / CONTRIBUTING / SECURITY | ✅ |
| P2 | `cli`, `explain`, `local` testleri; 43 → 76 test; port 0 ve HTTPError düzeltmeleri | ✅ |
| P3 | CI'da paket derleme + `twine check`; `v*` etiketli release iş akışı | ✅ (PyPI yayını yapılmadı) |
| P4 | `agentbase uninstall [--dry-run] [--purge]`, `examples/tasks.example.json`, README örnek oturum (EN/TR) | ✅ |

Yerel doğrulama (2026-11-10): Windows / Python 3.14.4 üzerinde 101 test çalıştı,
100 başarılı, 1 atlandı (symlink izni yok); `python -m ruff check src tests` temiz.
Linux/macOS CI, Python 3.11 ve gerçek sağlayıcı ajan oturumları bu çalışmada denenmedi.
Skill Creator `quick_validate.py`, ortamda `yaml` bulunmadığı için çalışmadı;
bağımlılık kurulmadı. Katalog/üretim/yükseltme kontrolleri unittest ile yapıldı.

## Kalan işler

| # | İş | Durum | Not |
|---|---|---|---|
| 1 | Dalı GitHub'a gönderip PR aç | ✅ Tamamlandı | [PR #1](https://github.com/enestsc/AgentBase/pull/1) main dalına birleştirildi |
| 2 | PyPI trusted publisher tanımla, `v*` etiketi at | ⏳ Bekliyor | Hesap işlemi kullanıcıda; tanımlanana kadar publish işi çalışmaz |
| 3 | Başlatılmamış projede anlaşılır hata | ✅ Tamamlandı | Dört komut grubunda init yönlendirmesi ve yan etkisizlik testi; harici plan doğrulaması bağımsız |
| 4 | Symlink testini Linux/macOS CI'da doğrula | ⏳ CI'a bağlı | Windows'ta atlanıyor |
| 5 | Yavaş testleri bul ve hızlandır | 💤 Düşük öncelik | Süit 8–27 sn arasında değişiyor |
| 6 | `docs/` altında baştan sona kullanım rehberi (TR/EN) | ✅ Tamamlandı | İlk kurulumdan arşivlemeye kadar örnek plan |
| 7 | Gerçek bir projede Codex/Claude Code ile uçtan uca deneme | ⏳ Doğrulanmadı | Araç mantığı test edildi; ajanların gerçekten rol seçimi yapması denenmedi |

## Yeni öneriler (2026-11-10, video notları + kod incelemesi)

Kaynak: "Bana 27 Dakika Verin, Size Claude'u Profesyonelce Kullanmayı Öğreteyim" videosu. Not: video içeriği
(transkript) araçla okunamadı; aşağıdaki video bağlantıları kullanıcının yapıştırdığı özetten alındı,
kod gözlemleri ise depodan doğrulandı.

| # | İş | Öncelik | Dayanak (kodda doğrulanan) |
|---|---|---|---|
| 8 | Rol başına model/efor ayarı | ✅ Tamamlandı | Resmî şemalar ve modeller kontrol edildi; docs/provider-models.md; gerçek sağlayıcı oturumu doğrulanmadı |
| 9 | Bellek bakımı: `memory prune/supersede` komutları | ✅ Tamamlandı | Kimlikli seçim, gerekçe, dry-run, arşiv ve kanıt indeksi birlikte yazılır; elle yazılmış/kimliksiz eski notlar korunur |
| 10 | Rol/skill prompt kalitesi denetimi | ✅ Tamamlandı | docs/prompt-audit.md raporu ve önerilen diff önce kaydedildi; 16 rol/7 skill incelendi, düzeltmeler uygulandı; model oturumu denenmedi |
| 11 | Skill kataloğunu genişlet: release, changelog, PR özeti | ✅ Tamamlandı | Ön plan paylaşıldı; 3 skill ve rol yönlendirmeleri eklendi (toplam 10); yükseltme testi |
| 12 | Görev devrinde rol çıktısı şablonu | ✅ Tamamlandı | Ön plan paylaşıldı; JSON doğrulama, review/tamamlanma kapısı, kapsam/bütçe kontrolü ve eski devrin iptali; tarihî devirsiz tamamlanmalar uyarılır |
| — | Cowork / masaüstü otomasyonu | Kapsam dışı | AgentBase'in çekirdeğiyle ilgisiz |

Model/efor kaynağı: [resmî belgelerle kontrol edilen öneriler](docs/provider-models.md).
Önceki video özetindeki fiyat/model iddiaları doğrulanmış kaynak sayılmaz; önerilerden çıkarıldı.

## Bilinen sınırlar

- Alt ajan yürütme, izin ve sandbox sağlayıcı çalışma zamanındadır; AgentBase bunları denetlemez.
- "Görev sonunda kullanılan ajanı bildir" kuralı bir talimattır, araç zorlamaz.
