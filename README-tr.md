# turkish-property-search — Türkiye'de ev ararken başlık fiyatına değil, toplam bedele bak

Türkiye'de ev alırken ya da kiralarken yapılan en pahalı karşılaştırma
için deterministik bir **Agent Skill**: Sahibinden, Emlakjet ve
Hepsiemlak'ta arayın, sonra dürüst hesabı skille bırakın — her ilanı
tek şekle sokar, m² fiyatına göre (net bazda) sıralar, işlemin toplam
bedelini çıkarır ve kapora ödemeden önce on tuzak kalıbını (TPS-01..
TPS-10) işaretler.

Model çağrısı yok. İndirme yok. API anahtarı yok. Yalnız Python 3.8+
standart kütüphane.

> **English version:** [README.md](README.md)

## Sorun

```
Alıcı 20 sekme açar:              Agent (tahminle) başlıkları sıralar:
  Kadıköy 3+1 — 12.500.000 TL      1. Şişli 2+1 — 1 TL        ← yem fiyat
  Şişli 2+1   — 1 TL                2. Bodrum villa — $185.000 ← TL fiyat yok
  Bodrum villa — $185.000          3. Kadıköy 3+1 — 12.500.000 TL
  Avcılar 2+1 — 4.800.000 TL
    (yalnız brüt m², kat irtifakı, iskân yok)

turkish-property-search ile:
$ python3 scripts/turkish_property.py compare listings.json
1. 643 TL/m² (net) — Beşiktaş 2+1 kiralık (Sahibinden)
...
— kıyaslanamaz (yem fiyat): Şişli 2+1 · (TL fiyat yok): Bodrum villa

$ python3 scripts/turkish_property.py cost buy kadikoy.json --dask 15000
TOPLAM: 13.315.000 TL (fiyatın %6.5 üzerinde)   ← tapu harcı + bedel + KDV + DASK

$ python3 scripts/turkish_property.py check uskudar.json
✗ [TPS-04] depozito 120.000 TL — aylık kiranın 4.0 katı. TBK m.342: en fazla 3 aylık kira.
```

Başlık fiyatı, işin en küçük parçasıdır. 12.500.000 TL'lik daire,
tapu harcı (%4), alıcı hizmet bedeli (%2 + %20 KDV) ve DASK eklenince
13.300.000 TL olur — 30.000 TL kira + 120.000 TL depozito istenen
sözleşmede ise depozito, yasal tavanın 30.000 TL üzerindedir; daha
sözleşme imzalanmadan.

## Ne yapar?

- **Tek şekle sokar** — Türkçe para ("1.250.000 TL", "3,5 milyon TL",
  "$185.000"), oda ("3+1", "stüdyo"), brüt/net m², aidat, depozito,
  hizmet bedeli, tapu türü, EİDS ve iskân.
- **Karşılaştırır** — m² fiyatına göre sıralar, önce net baz; yalnız
  brüt veren ilan ayrı sıralanır (m² fiyatı olduğundan ucuz görünür);
  yem fiyat ve döviz fiyat "kıyaslanamaz" sayılır, asla sıralanmaz.
- **Toplam bedeli çıkarır** — alım: fiyat + tapu harcı %4 + alıcı
  bedeli %2 + %20 KDV + DASK + diğer. Kiralama: yasal depozito tavanı
  ile istenen depozito yan yana, ilk gün ödenecek tutar, ilk yıl
  toplamı, aylık devam (kira + aidat).
- **On tuzağı denetler (TPS-01..TPS-10)** — yem fiyat, döviz fiyat,
  EİDS yokluğu, 3 aylık kirayı aşan depozito (TBK m.342), tavanı aşan
  hizmet bedeli (satışta toplam %4 / kirada bir aylık, KDV hariç),
  riskli tapu (kat irtifakı, hisseli), iskân yokluğu, yalnız brüt m²,
  belirtilmemiş aidat, kümeye göre m² fiyatı aykırılığı.
- **MCP sunucusu** — aynı beş araç (`normalize_listing`,
  `check_listing`, `compare_listings`, `total_cost`, `search_guide`)
  her MCP istemcisi için, stdio üzerinden.

## Kurulum

### Claude Code

```bash
cp -r skills/turkish-property-search ~/.claude/skills/
python3 ~/.claude/skills/turkish-property-search/scripts/turkish_property.py check --help
```

### Claude.ai

`dist/turkish-property-search-skill.zip` dosyasını Claude.ai'da skill
olarak yükleyin — kod çalışmaz, SKILL.md ve referanslar skildir.

### Cursor

`cursor/turkish-property-search.mdc` dosyasını `.cursor/rules/`
klasörüne kopyalayın (ayrıntı: `cursor/README.md`). Windsurf, Cline ve
Continue için aynı içerik düz kural dosyası olarak çalışır — rehber
`cursor/README.md` içindedir.

## Kullanım

```bash
# 1. bulduklarınızı tek şekle sokun (JSON girdi: bir ilan ya da liste)
python3 scripts/turkish_property.py normalize listings.json [--json]

# 2. bir ilanı denetleyin (TPS-10 için --comparables ile küme verin)
python3 scripts/turkish_property.py check listing.json [--comparables listings.json] [--json]

# 3. kümeyi sıralayın
python3 scripts/turkish_property.py compare listings.json [--json]

# 4. toplam bedeli çıkarın
python3 scripts/turkish_property.py cost buy  listing.json [--dask N] [--extras N] [--json]
python3 scripts/turkish_property.py cost rent listing.json [--json]
```

Çıkış kodları: `0` = temiz / tamam · `1` = bulgu var (check) ·
`2` = kullanım hatası. Girdi şekli ve çalışılmış örnekler:
`skills/turkish-property-search/references/examples.md`.

## Boşluk — dürüstçe

Bu skill, tarafları dolu bir şeridin **alıcı tarafıdır**:

| Proje | Ne yapar? | Farkı |
|---|---|---|
| [redirhan/emlak-ilan](https://github.com/redirhan/emlak-ilan) ★0 | **Satıcı tarafı:** üç portal için ilan metni + Instagram reels planı + EİDS uyum denetimi (42 kural) | Aynı portallar, ters iş — o ilanı yazar, bu ilanı karşılaştırır |
| [bthnbdk/turkce-ai-skillleri](https://github.com/bthnbdk/turkce-ai-skillleri) ★1 | HepsiEmlak **yeni ilan takipçileri** (ev + arsa) + kira getirisi analizi | Takip ve getiri hesabı, tek portal — portallar arası karşılaştırma, toplam bedel motoru ve tuzak denetimi yok |
| [egesnr/turkey-house-buy-vs-rent-skill](https://github.com/egesnr/turkey-house-buy-vs-rent-skill) ★0 | Almak mı kiralamak mı — finans motoru | Tek karar (al/kirala), arama + karşılaştırma iş akışı değil |
| **bu skill** | Portallar arası arama iş akışı + normalleştirici + toplam bedel motoru + TPS-01..TPS-10 denetimi | Alıcı tarafı; deterministik araç ve testlerle |

Canlı Emlakjet verisi, yazarın `emlakjet-mcp` sunucusundan gelir
(Türkiye MCP koleksiyonu); Sahibinden ve Hepsiemlak'ın açık API'si
yok, tarayıcıda aranır ve buraya yapıştırılır. Oranlar Kasım 2026'da
Türk hukuk kaynaklarından doğrulandı (bkz.
`skills/turkish-property-search/references/cost-rules.md`) — işlem
öncesi yeniden doğrulayın. **Hukuki görüş ya da değerleme değildir.**

## Testler

```bash
python3 -m unittest discover -s tests -v
# 73 test: 61 motor/CLI + 12 MCP uçtan uca (gerçek stdio sunucusu)
```

## Yol haritası

- Sahibinden / Hepsiemlak arama bağlayıcıları — ancak kararlı bir açık
  yol çıkarsa (bugün yok — giriş isteyen sayfalar kazınmaz).
- Kira artış hesaplayıcı (TÜFE 12 aylık ortalama, TBK m.344), `cost`
  alt komutu olarak.
- İl/ilçe m² fiyatı referans tabloları — ancak lisanslı veri kaynağı
  bulunursa; motor piyasa fiyatını asla uydurmaz.
- İngilizce ilan girdisi (İngilizce arayan yabancı alıcılar için).

## Lisans

MIT — bkz. [LICENSE](LICENSE).
