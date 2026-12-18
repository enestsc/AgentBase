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

## Proje yönetimi

**Güncellemeler → Proje yönetimi** bölümünde Codex ve Claude için ortak
dosyaların durumunu, kayıtlı projeleri ve yeni bulunan kurulumları görürsün.
Bu liste son 24 saatte konuştuğun projelerden bağımsızdır.

1. **Yeni bulundu** satırında **Güncellemelere ekle** ile projeyi kaydet.
   Kayıt yalnızca güncellemelerin kapsamını belirler.
2. **Yerel dosya** sayısını kontrol et. İki araçlı standart bir kurulumda
   42 beceri dosyası, 38 araç tanımı ve 19 rol metni bulunur.
   **Globale geç** özeti gösterir. **Yedekle ve geç** ile temizliği onayla.
3. **Global beceriler ve ajanlar** görünen projede ayrı kopya gerekmez.
   Projenin talimatları, politikası, ayarları, hafızası ve görevleri kalır.
   Sonraki güncellemeler bu düzene uyar. Son işlemi geri almak için
   **Güncellemeler** görünümünde **Son güncellemeyi geri al** seçeneğini kullan.

Tarama salt okunur. Kayıtlı konumlara ek olarak kullanıcı klasöründe
`Desktop`, `Documents`, `Projects`, `source/repos`, `repos`, `code` ve `dev`
altında üç düzey, toplam 1.000 girdi ve 64 keşif ile sınırlıdır. Bağlantılar,
gizli alt dizinler, bağımlılıklar, ek Git çalışma kopyaları ve depo içindeki
alt dizinler atlanır. Geçerli, dolu bir AgentBase kurulum kaydı gerekir.
Özel konumları CLI ile kaydet. Aynı isimli projelerde işlemi proje kökünde yap.

Geçişten önce diğer bilgisayarlarda da global kurulumu hazırla ve eski
sürüme sabitlenmiş CLI, test ve otomasyonları kontrol et. Git izlenen
kopyaları silinmiş gösterebilir. Global tanımlarda modeli araç seçer.
`model_policy=role` tercihi görev özetinde öneri olarak iletilir.
Doğrudan çağrıda belirli bir modeli zorunlu kılmak için bağımsız kurulumu koru.
Desteklenen kullanıcı dizinlerinin dışında ayarlı sağlayıcılarda geçiş durur.
Yerel kopyaların içeriği hem kurulum kaydıyla hem de paketle eşleşmelidir.
Bir uyumsuzluk varsa önce `agentbase doctor` ve `agentbase update --dry-run`
sonucunu incele. Toplu güncelleme paylaşımı kendiliğinden başlatmaz.

```powershell
agentbase projects
agentbase --project "PROJE_YOLU" projects --share --dry-run
agentbase --project "PROJE_YOLU" projects --share
```

Önizleme sayısına güncellenen kurulum kaydı da dahildir. Yönetilen
başlatıcıyla yeni projeler varsayılan olarak ortak dosyaları kullanır.
`agentbase init --standalone` ve bağımsız Python kurulumları proje içi
kopyalar oluşturur.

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
