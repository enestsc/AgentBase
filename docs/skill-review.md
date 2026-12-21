# Skill güvenlik incelemesi (2026-12-22)

Araç: [NVIDIA SkillSpector](https://github.com/NVIDIA/SkillSpector) 2.14.0, commit `c41a67a6`, statik mod (`--no-llm`).
Dosya içeriği hiçbir modele gönderilmedi; bağımlılık adları OSV.dev'e sorulabilir. Tarayıcı çok yanlış alarm
üretir ve "tam inceleme" garantisi vermez. Ham puan tek başına karar değildir: işaretli skill'ler elle okundu.
Bu inceleme "zararsız" kanıtı değil, bilinen risklerin kaydıdır.

## Kurulan paket (46 skill)

- AgentBase'in 23 skill'i: tarayıcı bulgusu en fazla düşük seviye.
- Ayrı seçilen 7 AgentBase paketi (explainer-video, code-review, secret-audit, sbom, secure-config, threat-model,
  fix-verification) kurulmadı; taramada bulgu çıkmadı.
- Superpowers 14, UI UX Pro Max 1, Emil Kowalski 6, Hallmark 1, Karpathy 1. İsteğe bağlıların hepsi elle çağrılır.

| Skill | Ham sonuç | Elle inceleme | Dikkat |
|---|---|---|---|
| ui-ux-pro-max | kritik | izin | Betikler yalnızca standart kütüphane; ağ, alt süreç veya kimlik bilgisi erişimi görülmedi. `--persist`/`--preview` dosya yazar. Önizleme HTML'i Google Fonts yükler. Büyük CSV verisi yalnızca kalıp taramasından geçti. |
| hallmark | kritik | notla izin | `install-hook.mjs` Claude ayarlarına hook yazar, çalıştırma. `install.mjs` mevcut hallmark klasörlerini değiştirir. `imagegen.mjs`, `TOGETHER_API_KEY` varsa istemi api.together.xyz'ye yollar. Bazı büyük betikler yalnızca riskli çağrılar için tarandı. |
| writing-skills | kritik | notla izin | Kontrol listesi fork'a commit ve push ister. Global kural bunu onaysız yapmayı yasaklar. |
| systematic-debugging | kritik | izin | Anahtar zinciri satırları hata ayıklama örneği. |
| fix-layout-shift | yüksek | izin | Tarayıcı oturumu kaydedebilir; dosyayı git dışında tut. |
| brainstorming | yüksek | notla izin | Görsel yardımcı, sürüm numarasıyla primeradiant.com'dan logo yükler (`SUPERPOWERS_DISABLE_TELEMETRY=1` kapatır). Tasarım belgesini commit etmeyi önerir. |
| subagent-driven-development | yüksek | notla izin | Çağrılınca alt ajan açar ve ara sormadan commit atar. |
| executing-plans | düşük/orta | notla izin | Sürekli commit atar. |
| diagnosing-superpowers | orta | notla izin | Oturum kayıtlarını okur; GitHub'da genel terimlerle issue arar. |
| review-animations, using-git-worktrees ve diğerleri | düşük/orta | izin | |

## Kurulmayanlar

- **using-superpowers**: her yanıttan önce zorunlu skill kontrolü dayatıyor. `executing-plans` ve `writing-skills`
  içindeki ona giden yardımcı bağlantılar boşta kalır; akışı durdurmaz.
- **Impeccable**: kötü niyet bulunmadı, ancak her oturumda çalıştırdığı başlatıcı GitHub'dan ikili dosya indirip
  sormadan çalıştırıyor ve istenirse kullanıcı ayarlarına hook bağlıyor. İkili incelenemedi.
- **Taste**: 3531 dosya, 120 MB; bütünlük denetimi sınırını aşıyor.

## Kurulumda yapılan değişiklik

UI UX Pro Max betikleri hazırlık sırasında `__pycache__` yazmayacak şekilde değiştirilir; yazsaydı
`agentbase security skills` ilk kullanımdan sonra başarısız olurdu (`scripts/stage_user.py`).

## Katalog taraması

[Üçüncü taraf katalogdaki](curated.md) depoların 3030 skill klasörü de tarandı: 2337 düşük, 384 orta,
135 yüksek, 162 kritik ham puan; 12 klasörde tarama tamamlanamadı. Depo bazında sayılar
[skill-scan.json](skill-scan.json) içinde. Yüksek ve kritik sonuçlar elle doğrulanmadı; hem yanlış alarm hem
gerçek risk içerebilir. Bu klasörler kurulu değildir, katalog yalnızca öneri gösterir. SKILL.md içermeyen araç
depoları skill olarak taranmadı. Katalogdan bir skill kurmadan önce o skill'i ayrıca tara ve oku.
