# Güvenlik kontrolleri ve bağımsız doğrulama

Bu akış, tanımlı bir savunma gereksinimini izole bir test ortamında doğrular.
Kapsamı belirlerken [OWASP ASVS](https://github.com/OWASP/ASVS) gibi bir
gereksinim kataloğu kullanılabilir. [Cloudflare security-audit-skill](https://github.com/cloudflare/security-audit-skill)
incelemesi, bağımsız kanıt ve makinece okunabilir sonuç yaklaşımına ilham verdi.
AgentBase bu depodan çalıştırılabilir araç veya istem yüklemez.

## Kullanıcı kurulumunu denetle

```sh
agentbase security skills --provider both --with-upstream
```

Bu komut her sağlayıcı için 21 yerleşik beceriyi, 19 rolü ve 23 isteğe bağlı
beceriyi kurulu paketteki [SHA-256 listesiyle](../src/agentbase/assets/skill-lock.json)
karşılaştırır. `--with-upstream` seçeneğini çıkarırsan yalnızca yerleşik seti denetler.
Varsayılan kullanıcı klasörlerinde beklenen becerilerin altındaki yardımcı dosyalar,
lisanslar ve etkinleştirme ayarları da karşılaştırılır. Diğer becerilere dokunulmaz.
Komut ağ bağlantısı kurmaz, beceri kodu çalıştırmaz ve dosya içeriğini rapora yazmaz.

Eksik (`missing`), farklı (`changed`) veya güvenle okunamayan (`unsafe_or_unreadable`)
bir kayıt çıkış kodunu 1 yapar. Bu durumda kullanmadan önce değişikliği güvenilir
sürümle karşılaştır. Eşleşme, kodun davranışını, izinleri veya paketin kaynağını
doğrulamaz. Yerel sunucu yalnızca 127.0.0.1 üzerinden dinler. Aynı bilgisayardaki
programlar oturum açmadan erişebilir. Paylaşılan bilgisayarda adları açmadan önce
[görünürlük kapsamını](office.tr.md) kontrol et.

Değişiklik incelemesinde [Trail of Bits](https://github.com/trailofbits/skills)
ve sürüm sabitlemede [OpenSSF Scorecard](https://github.com/ossf/scorecard)
başvuru kaynaklarıdır. Güncelleme öncesinde kaynak sürümünü, lisansı, kancaları,
yardımcı betikleri ve izin farklarını incele. Kapsam dışında kalanları ayrıca kaydet.

## Şef ajanın görevi

Ana oturum, testten önce yetkili kapsamı, beklenen davranışı, kontrol kimliklerini
ve incelenecek sürümü belirler. Örneğin sentetik bir okurun tercih kaydını
değiştirmesi reddedilmeli ve önceki değer korunmalıdır. Sentetik düzenleyicinin
izinli değişikliği başarılı olmalıdır. Gerçek kimlik bilgileri ve canlı hedefler
kullanılmaz.

```sh
agentbase orchestrate security --goal "PREFS-01 izin matrisini doğrula" --read src/preferences.py --write tests/test_preferences.py
```

Öneriyi incele. Yalnızca izole test dosyalarını yazma kapsamına al. Plan uygunsa
aynı komuta `--apply` ekle. `agentbase tasks ready --explain` ile sırayı izle.
Her rolün ayrı bir gerçek uygulayıcısı olmalıdır. Bağımsız inceleme mümkün
değilse doğrulama beklemede kalır.

| Rol | İş | Çıktı |
|---|---|---|
| `security-reviewer` | Tanımlı kural ve yetkiyi okur | Beklenen davranış ile gözlem |
| `security-test-engineer` | Yalnızca yerel, sentetik olumlu ve olumsuz testleri yürütür | Sonuç ve durum değişikliği |
| `security-verifier` | Kanıtın kapsama ve sürüme uygunluğunu bağımsız okur | Her kontrol için ayrı karar |

Her rol normal [görev devrini](handoffs.md) döndürür. Ana oturum ayrıca
[rapor şablonunu](../examples/security.example.json) gerçek gözlemlerle doldurur.
Şablondaki `inconclusive` değerleri bilinçli olarak kabulü engeller. Gözlem yoksa
başarı kaydetme. Raporu ve görev devirlerini gizli verilerden arındır.

## Son kabul

```sh
agentbase security check --file report.json --revision REV --require PREFS-01
agentbase tasks transition security-verifier review --handoff-file verification.json
agentbase tasks transition security-verifier completed --security-file report.json --revision REV --require PREFS-01 --evidence "Gözlenen sonucu buraya yaz"
```

`REV` yerine güvenilir bir kaynaktan belirlenen sürüm kimliğini kullan.
Beklenen her kontrol için `--require` seçeneğini tekrarla. Gerekli kontrolleri
ve sürümü yalnızca rapordan kopyalama. Araç onaylı kapsamın tamamını kendiliğinden
bilemez. `security check` geçerli kanıtta 0, açık engelde 1, biçim hatasında 2
döndürür. Son görev geçişi eksik seçenek veya engelde durur ve önceki görev
durumunu korur. Kabulde raporun normalleştirilmiş JSON özeti kaydedilir.

Bu kontrol bildirilen kanıtın tutarlılığını ölçer. Gerçek kimliği, testin
çalıştığını veya ürünün genel güvenliğini kanıtlamaz. Canlı sistem taraması,
istismar ve kimlik bilgisi denemeleri kapsam dışıdır.

## English quick reference

Preview the security plan above, limiting writes to isolated tests. Use three
distinct actors to inspect a known control, run synthetic regression checks and
independently verify the redacted evidence. The primary session records the
[separate report](../examples/security.example.json). Pin the expected revision
and repeat `--require` for every pre-agreed control. The verifier's completion
also needs a normal handoff, fresh evidence and the same report arguments.
Checks verify declared records only. They never run commands from the report.
