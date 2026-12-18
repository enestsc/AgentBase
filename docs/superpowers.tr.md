# AgentBase içinde Superpowers

[Superpowers v7.1.0](https://github.com/obra/superpowers/tree/522986dabe61efd8bee711a6ffe30df679cf6195)
sürümünün üç becerisi AgentBase için uyarlanmıştır. İncelenen kaynak
`522986dabe61efd8bee711a6ffe30df679cf6195` revizyonudur.
[MIT lisansı](https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/LICENSE)
Jesse Vincent'a ait 2025 telif bildirimini içerir.

| Ne zaman kullanılır? | AgentBase becerisi | Kaynak |
|---|---|---|
| Bir hatanın nedeni belirsizse | `agentbase-systematic-debugging` | [Hata ayıklama](https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/systematic-debugging/SKILL.md) |
| Yeni davranışı veya hata düzeltmesini sınarken | `agentbase-test-driven-development` | [Test odaklı geliştirme](https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/test-driven-development/SKILL.md) |
| Çalışma teslim edilirken | `agentbase-verification-before-completion` | [Son doğrulama](https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/verification-before-completion/SKILL.md) |

Temel paket bu üç uyarlamayı içerir. [Kullanıcı kurulumu](user-setup.md) aynı
sürümdeki 15 özgün beceriyi destek dosyalarıyla birlikte hazırlayabilir.
Özgün beceriler adlarıyla çağrılır. Kurulum ayrı bir eklenti veya oturum
kancası kurmaz. Mevcut projede `agentbase update --dry-run` ile değişiklikleri
inceleyip `agentbase update` çalıştır. `agentbase skills` ile kataloğu kontrol et.
Codex ve Claude Code aynı yönergeleri kullanır.

[Karpathy gözlemlerinden derlenen ilkeler](https://github.com/multica-ai/andrej-karpathy-skills)
şu kararları destekler. Sonucu değiştiren belirsizlikleri belirt, gözlenebilir
bir kabul ölçütü seç, o ölçüt için yeterli en küçük değişikliği yap ve ilgisiz
düzenlemeleri dışarıda tut. Özgün `karpathy-guidelines` isteğe bağlı pakettedir.

Merkezî yönetim ana oturumda kalır. Salt okuma rolü deney önerir, yetkili
uygulayıcı kendi kapsamındaki dosyaları düzenler. Önceden yazılmış kod
korunur. Beceriler kendiliğinden commit, silme, yeni ajan başlatma veya
ortak görev durumunu değiştirme yetkisi vermez.

## Örnek kabul senaryosu

İki koltuklu bir etkinlikte üçüncü rezervasyonun da kabul edildiğini varsay.

1. **Hata ayıklama.** Aynı yerel test verisiyle ikinci ve üçüncü isteği
   karşılaştır. İlk yanlış sonucun kapasite hesabında mı yoksa kuyruğa
   aktarımda mı oluştuğunu gözlemlerle ayır.
2. **Test.** Üçüncü isteğin beklemeye alınmasını doğrulayan testi düzeltmeden
   önce çalıştır. Testin beklenen nedenle başarısız olduğunu gör. Yetki
   kapsamındaki düzeltmeyi yap. Aynı testi, iki geçerli rezervasyonu ve bir
   iptal sonrasında sıradaki kişinin yer almasını yeniden kontrol et.
3. **Teslim.** Son değişiklikten sonra ilgili testleri çalıştır. Yalnızca
   rezervasyon testleri çalıştıysa sonucu bu kapsamla bildir. Tüm paket
   çalıştırılmadıysa nedenini belirt. Ana ajan [görev devrini](handoffs.md)
   ve kabul ölçütlerini kontrol eder. Zorunlu bir kontrol eksikse görev açık kalır.

Bu senaryo beklenen davranışı tarif eder. Gerçek bir test raporunda her sonucu
o oturumun kendi gözlemleriyle doldur.
