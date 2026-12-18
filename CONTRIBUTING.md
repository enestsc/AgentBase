# Contributing

## Geliştirme ortamı

Python 3.11+ gerekir. Çalışma zamanı bağımlılığı eklemeyin; yalnızca `dev` extra'sı geliştirme araçları içindir.

```bash
pip install -e ".[dev]"
ruff check src tests scripts
python -m unittest discover -s tests
```

Ofis arayüzünü değiştirirken Node.js 22 veya üzeriyle `node --check src/agentbase/assets/office.js`
ve `node --test tests/office-ui.test.cjs` çalıştırın. Bu testler için npm paketi gerekmez.
Arama, kimlik ve sayfalama mantığı otomatik sınanır. Tarayıcıda ayrıca oturum
seçimini, klavye odağını, dar ekranı ve bağlantı geri geldiğinde güncellemeyi kontrol edin.

Ekran görüntülü isteğe bağlı ofis testi, kurulu Chrome ve yalnızca test için
`playwright-core` kullanır. Proje kökünde PowerShell ile çalıştırabilirsiniz.

```powershell
npm.cmd install --prefix build/office-browser --ignore-scripts --no-save playwright-core@1.56.1
$env:NODE_PATH = (Resolve-Path 'build/office-browser/node_modules').Path
node tests/office-e2e.cjs
```

`OFFICE_BROWSER=msedge` ayarıyla Edge kullanılabilir. Test kendi geçici
sağlayıcı kayıtlarını okuyan bir yerel sunucu ve temiz bir tarayıcı profili
kullanır. Açık ofis sekmesine bağlanmaz. 0–120 ajan, iki proje, iki sağlayıcı,
filtreler, kopma ve yeniden bağlanma, geçmiş ve farklı ekran genişlikleri için
görüntüleri ve doğrulama sonuçlarını `build/office-evidence/` altına yazar.

Derlenmiş paketi sınamak için ayrı bir sanal ortama oluşturduğunuz wheel dosyasını
kurun ve o ortamdan `python scripts/check_wheel.py` çalıştırın. Betik geçici
projelerde üç kurulum biçimini ve görev yaşam döngüsünü kontrol eder.
Model çağrısı yapmaz.

## Kurallar

- `main`'e doğrudan değil, ayrı dal + PR ile çalışın.
- Commit mesajlarına AI imzası / co-author satırı eklemeyin (bkz. `src/agentbase/assets/policy.md`).
- Güvenlik/dosya yazma kararlarında "neden"i anlatan kısa yorum ekleyin.
- Yeni davranış için test ekleyin; dosya yazan kod `fs.py` içindeki atomik/confined yardımcıları kullanmalı.

## Bilinen atlanan test

`tests/test_install.py` içindeki symlink testi, işletim sistemi symlink oluşturmaya izin vermezse atlanır
(Windows'ta Geliştirici Modu veya yönetici hakkı olmadan). Linux/macOS CI'da çalışır.
