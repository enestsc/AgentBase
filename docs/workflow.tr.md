# Codex veya Claude Code ile ilk görev planı

[English](workflow.md) · [Devir şeması](handoffs.md)

Küçük bir düzeltmeyi ana ajan doğrudan yapabilir. Bu örnekte üç görev birbirini
besliyor. Önce `/health` sözleşmesi hazırlanıyor, sonra uç nokta uygulanıyor ve
son olarak davranış test ediliyor.

## 1. Projeyi hazırla

AgentBase'i kurduktan sonra deneme projesinin köküne geç. Projede `README.md`
ve örnek bir `src/` dizini olsun. Depodaki [görev planını](../examples/tasks.example.json)
`plan.json` adıyla kopyala. Kendi projen için dosya yollarını, çıktıları ve
kabul ölçütlerini düzenle. [Devir örneğini](../examples/handoff.example.json)
`handoff.json` için şablon olarak kullan.

```sh
agentbase init --provider both --model-policy host --dry-run
agentbase init --provider both --model-policy host
agentbase doctor
agentbase tasks validate --file plan.json
agentbase tasks import --file plan.json
agentbase tasks ready --explain
```

Tek sağlayıcı istiyorsan `both` yerine `codex` veya `claude` seç. Kurulu projede
`init` adımlarını atla ve gerekirse önce `agentbase update --dry-run` çalıştır.
`host` model ve efor alanlarını boşta bırakır. Rol önerileri için `role` kullan.
İçe aktarma yalnızca boş bir plana, bekleyen ve henüz kanıt taşımayan görevleri ekler.

## 2. İlk görevi üstlen

```sh
agentbase tasks brief api-design
agentbase tasks start api-design --context README.md
```

`brief` önizleme yapar. `start`, bağımlılıkları, mevcut görevleri ve kapasiteyi
denetler. Uygun `pending` veya `ready` görevini tek yazımda `running` durumuna
getirir. Komutu sen çalıştırdıysan ana ajana tekrar çalıştırmasını söyleme.
Sohbette şu isteği kullanabilirsin.

> api-design görevini üstlendim. Mevcut özeti ve kabul ölçütlerini kullan.
> Uygunsa agentbase-architect rolüyle sözleşmeyi öner. Dosya değiştirme.
> Kontrol ettiğin noktaları ve doğrulayamadıklarını görev devri JSON'unda bildir.

Araç ajan başlatmaz. Rolü sağlayıcıda kullanamıyorsan ana oturum
`.agentbase/roles/architect.md` talimatlarını uygulayabilir. Yeni bir oturumda
`agentbase memory handoff` ve `agentbase tasks brief api-design` ile devam et.

Dosya içeriği yalnızca açıkça verilen `--context` yollarından gelir. Her dosya
için seçeneği tekrarla. Kapsamın yazımına ve büyük küçük harflere uy.
Yalnızca paylaşılabilir içeriği seç. Yol filtreleri dosya içindeki sırları bulamaz.
Dosya okunamazsa, kapsam dışındaysa veya özet bütçeye sığmazsa görev başlatılmaz.
Önceki görevlerin ayrıntıları sığmazsa `omitted` alanı görünür.
Eksik bilgiyi `agentbase tasks show --id api-design` gibi tekil sorgularla al.

## 3. Kontrol et ve sonraki göreve geç

Şablondaki `not-run` alanı bir kontrolün yapılmadığını gösterir. Öneriyi incele.
Ana ajan kabul edilen sözleşmeyi `docs/health-contract.md` dosyasına kaydetsin.
Devir dosyasına gerçek gözlemleri yaz. Aşağıdaki kanıt metnini yalnızca ilgili
kontrolü gerçekten yaptıysan kullan.

```sh
agentbase tasks validate-handoff --file handoff.json
agentbase tasks transition api-design review --handoff-file handoff.json
agentbase tasks transition api-design completed --evidence "Sözleşmede istek, yanıt ve hata durumlarını doğruladım"
agentbase tasks start api-impl --context docs/health-contract.md
```

`api-impl` ve `api-tests` için de ayrı devirler hazırla. Her birini inceleyip
kendi kanıtıyla tamamla. Uygulama bitince test görevini
`agentbase tasks start api-tests --context src/api/health.py` ile üstlen.
Kontrol başarısızsa `review` durumundan `running` durumuna dön ve yeniden
doğrula. Eksik girdi varsa `agentbase tasks transition api-impl blocked --reason "Sözleşme eksik"`
ile nedeni kaydet. Engel kalkınca önce `pending` durumuna al, ardından `start` kullan.

## 4. Planı arşivle

Üç görev de tamamlanınca aşağıdaki önizlemeyi incele. Arşivlemek istediğinde
ikinci ve üçüncü komutu çalıştır.

```sh
agentbase tasks archive --dry-run
agentbase tasks archive
agentbase memory sync
```

Arşiv, planın özgün baytlarını ve tüm devirleri `.agentbase/archive/tasks-<sha256>.json`
içinde saklar. Etkin görev listesi boşalır. Aynı içerik yeniden arşivlenirse
mevcut kopya kullanılır. Farklı içerik varsa işlem durur. Proje belleği korunur.
`uninstall --purge` arşivleri de kaldırır.
