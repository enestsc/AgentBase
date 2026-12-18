# Güncelleme merkezi

[Ofisi aç](http://127.0.0.1:8765/) ve sağ üstteki **Güncellemeler** düğmesini
seç. Telefonda aşağı ok simgesini kullan. **Tümünü güncelle** tek tıkla global
kurulum ve kayıtlı projeler için işlemi başlatır. Sonuçları aynı panelde görürsün.
Dairesel ok ile yeniden denetleyebilirsin.

## Neler güncellenir?

- Global kurulum, Windows başlatıcısının kullandığı AgentBase uygulamasını ve
  Codex ile Claude Code için yerleşik beceri ve rolleri kapsar. Yeni uygulama
  sürümünde ofis yeniden başlar. Açık sohbetlerin yeni becerileri görmesi için
  yeni oturum gerekebilir.
- Projelerde AgentBase'in yönettiği dosyalar ve `AGENTS.md`, `CLAUDE.md`
  içindeki işaretli bloklar değişebilir. Kendi kurallarını bu blokların dışında
  tut. Hafıza, görevler, arşiv, model tercihi, yapılandırma ve proje kaynakları
  güncellemenin kapsamı dışındadır.
- İsteğe bağlı üçüncü taraf becerileri, Python ortamı, sabit başlatıcı ve
  AgentBase kaynak deposu ayrı kalır. Güncelleme proje adına commit veya push yapmaz.

## Proje kaydı

[Windows kullanıcı kurulumunda](user-setup.md#central-updates) güncelleme
merkezi açıldıktan sonra yönetilen komutla yapılan yeni `agentbase init`
kurulumları otomatik kaydolur. Eski bir projeyi yalnızca bir kez kaydet.
Proje kökünde `agentbase upgrade --register` çalıştır. Kaydı kaldırmak için
`agentbase upgrade --unregister` kullan. Dosyalar değişmez. Başka bir dizinden
`agentbase --project "PROJE_YOLU" upgrade --register` da kullanılabilir.

Kayıt, ofisteki son 24 saat listesinden bağımsızdır. Bir konuşmanın açılması,
bir klasörü güncelleme hedefi yapmaz. Aynı projenin geçici Git çalışma
kopyalarını ayrıca kaydetmen gerekmez.

## Güncelleme ve geri alma

```powershell
agentbase upgrade --all-projects --dry-run
agentbase upgrade --all-projects
agentbase upgrade --rollback
```

İlk komut önizleme yapar. İkincisi günceller. Üçüncüsü yalnızca son güncellemeyi
geri almak istediğinde kullanılır. Panelde yeniden denetleyip **Son güncellemeyi
geri al** ile yedek tarihini ve kapsamını görebilirsin. **Geri al** işlemi
onaylar. Sonradan değiştirdiğin bir dosya varsa o kurulum korunur.

Çakışma, eksik dosya veya yazma kilidi olan proje atlanır. İlgili proje kökünde
`agentbase update --dry-run` ve `agentbase doctor` ile ayrıntıları incele.
Global dosya denetimi için `agentbase security skills` kullan. Başarılı her hedef
ayrı yedeklenir. Yedek ve kayıtlar kullanıcı klasöründeki
`.agentbase-updates` altında tutulur. Yedekler özel talimat içerebilir.
Elektrik kesintisi gibi bir durumda yarım kalmış işlem ve `.pending` yedeği
bulunabilir. Önce ilgili dosyaları denetle.

## Sürüm kaynağı

GitHub kanalı etkinse panel açıldığında ve yeniden denetlendiğinde GitHub'a
sürüm sorgusu gönderilir. Proje adları, konumları veya dosya içerikleri
gönderilmez. `--offline` kurulu sürümü kullanır. GitHub'a ulaşılamadığında
panel de kurulu sürümle eşitleme sunar.

Çevrimiçi kanal, enestsc/AgentBase deposuna ve GitHub'a güvenir.
Yeni sürüm için main dalının başarılı test kaydı, sürüm geçmişi ve indirilen
paketin Git dosya kimlikleri denetlenir. Ayrı bir yayıncı imzası yoktur.
Yeni kod yalnızca güncelleme başlatıldığında kullanıcı haklarıyla çalışır.
Windows'ta işlem istekleri aynı kullanıcı hesabı ve yerel tarayıcı kaynağıyla
sınırlıdır. Aynı kullanıcı hesabıyla çalışan diğer uygulamalar güvenilir kabul
edilir. Ofisi ağ üzerinden paylaşma.
