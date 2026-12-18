# Ürüne özgü arayüz tasarımı ve inceleme

Codex ve Claude Code aynı üç beceriyi kullanır. Ana ajan işi küçükse doğrudan
yapar. Ayrı bir tasarım incelemesi istendiğinde uygulamayı yapan kişi ile
inceleyenin görevini ayırır.

| İhtiyaç | Rol | Beceri |
|---|---|---|
| Ekranın görsel düzenini kurmak veya yenilemek | `frontend-engineer` | `agentbase-frontend-design` |
| Hareketi, geri bildirimi ve kesintileri tasarlamak | `frontend-engineer` | `agentbase-interaction-design` |
| Görünümü ve davranış kanıtlarını salt okunur incelemek | `design-reviewer` | `agentbase-visual-review` |

Yeni sürümü kurduktan sonra mevcut projede `agentbase update --dry-run`
ile önizle. Değişiklikleri inceledikten sonra `agentbase update` çalıştır.
`agentbase skills` ile kataloğu kontrol et.

## Örnek görev — canlı ajan odası

> Ekranı açınca hangi görev benden karar bekliyor anlayabilmeliyim. Ofis
> görünümünü koru. Telefonda uzun Türkçe görev adlarıyla dene. Bir ajanı
> seçtiğimde liste yenilense bile aynı ajanın ayrıntılarını göster.

İlk taslakta aynı durumu iki düzenle karşılaştır. Ekip arkadaşını bulmak
öncelikliyse sabit masalar mekânsal hafızayı destekler. Hızlı müdahale
öncelikliyse bekleyen kararları listenin başında göster. Ofis ile listeyi
aynı kimlik üzerinden eşleştir. Masa konumlarını her güncellemede değiştirme.
Dar ekranda sahneyi küçültürken görev metnini de küçültmek yerine, seçili
görevin açıklamasını sahnenin altında okunabilir boyutta tut.

### Örnek kabul kontrolleri

1. Klavyeyle bir ajan seç. Yeni görev geldiğinde liste sırası değişsin.
   Odak ve ayrıntı aynı ajanı izlemeli.
2. Açık görev varken veri akışını test ortamında durdur. Son gözlem zamanı
   görünmeli, hareket durmalı ve bağlantının koptuğu yazmalı. Görevin sonucu
   yalnızca yeni bir kayıtla değişmeli.
3. Hareket azaltma tercihi açıkken görev durumunu renge veya animasyona
   ihtiyaç duymadan okuyabilmelisin. Yeni veri geldiğinde ekran okuyucu
   değişmeyen satırları tekrar duyurmamalı.
4. 360 ve 1440 piksel genişlikte, ardından düzenin değiştiği eşikte aynı
   uzun görev adıyla bak. Öncelikli eylem görünür ve erişilebilir kalmalı.

## İnceleme nasıl istenir?

> Ekteki iki ekran görüntüsünü ve etkileşim kaydını incele. Dosya değiştirme.
> Önce görevi tamamlamayı engelleyen sorunları bildir. Her bulgu için hangi
> görünümde ne olduğunu, etkisini ve düzeltmeyi nasıl sınayacağımı yaz.

Örnek bir bulgu şöyle olabilir.

> 360 piksel genişlikte seçili ajanın adı iki satıra inince yeniden bağlan
> düğmesi sabit alt çubuğun arkasında kalıyor. Durum satırının yüksekliğini
> içeriğe göre ayarla. Aynı adla ve büyütülmüş metinle düğmenin görünür
> kaldığını ve klavyeyle etkinleştirilebildiğini kontrol et.

Bu senaryo örnek veridir. Ekran görüntüsü tek başına odak geçişini veya
bağlantı kesildiğinde ne olduğunu kanıtlamaz. İnceleyen ajan erişemediği
kontrolleri görev devrinde gerekçesiyle birlikte `not-run` olarak bildirir.
Zorunlu bir kabul ölçütü doğrulanamıyorsa bunu `failures` listesine de
ekler. Böylece geçen başka bir kontrol görevin yanlışlıkla kapanmasına yetmez.

## Tasarım kaynakları

[Hallmark](https://github.com/Nutlope/hallmark) yeniden tasarımda içeriğin ve
işlevlerin korunmasını, [Emil Kowalski’nin becerileri](https://github.com/emilkowalski/skills)
hareketin amacına göre ayarlanmasını, [Vercel’in arayüz incelemesi](https://github.com/vercel-labs/agent-skills)
erişilebilirlik ve kullanılabilirlik kontrollerini ele alır. Bu üç AgentBase
becerisi projeye özgü yazıldı ve dış eklenti kurmayı gerektirmez.
