# Veri Seti: Örnek Kamu Kurumu – Personel ve İdari İşler

Bu klasör, RAG sisteminin bilgi kaynağı olan belgeleri içerir. Belgeler iki katmandan oluşur.

> Bu README bilgi amaçlıdır; indeksleme sırasında `data/` altındaki `README.md` dosyası **hariç tutulmalıdır**.

## Klasör Yapısı

```
data/
├── README.md        (bu dosya; indekslenmez)
├── mevzuat/         Katman 1: gerçek, kamuya açık mevzuat (mevzuat.gov.tr'den indirildi)
├── ic_belgeler/     Katman 2: kurgusal kurum içi belgeler (Markdown)
├── eval/            dondurulmuş test seti (indekslenmez, eğitimde kullanılmaz)
└── egitim/          ince ayar denemesinin verisi (RAG indeksine girmez)
```

## Katman 1 – Mevzuat (`data/mevzuat/`)

Kaynak: https://www.mevzuat.gov.tr (resmî kaynak). Yayımlanmış kanun, yönetmelik ve genelgeler 5846 sayılı FSEK md. 31 kapsamında serbestçe çoğaltılabilir.

**İndirme tarihi: 20.12.2026** (tüm belgeler PDF olarak, aynı gün indirildi). Mevzuat sonradan değişebileceği için sistemin cevapları bu tarihteki metinlere dayanır.

| Dosya Adı | Belge | Sayfa | Madde başlığı* |
|---|---|---|---|
| `657_devlet_memurlari_kanunu.pdf` | 657 sayılı Devlet Memurları Kanunu | 213 | 273 |
| `hastalik_raporlari_ve_refakat_izni_yonetmeligi.pdf` | Devlet Memurlarına Verilecek Hastalık Raporları ile Hastalık ve Refakat İzninin Kullanımına İlişkin Usul ve Esaslar Hakkında Yönetmelik | 5 | 14 |
| `6245_harcirah_kanunu.pdf` | 6245 sayılı Harcırah Kanunu | 34 | 66 |
| `resmi_yazisma_yonetmeligi.pdf` | Resmî Yazışmalarda Uygulanacak Usul ve Esaslar Hakkında Yönetmelik | 18 | 39 |
| `etik_davranis_ilkeleri_yonetmeligi.pdf` | Kamu Görevlileri Etik Davranış İlkeleri ile Başvuru Usul ve Esasları Hakkında Yönetmelik (RG 13/4/2005, 25785) | 6 | 42 |
| `4982_bilgi_edinme_hakki_kanunu.pdf` | 4982 sayılı Bilgi Edinme Hakkı Kanunu | 8 | 33 |
| `3071_dilekce_hakki_kanunu.pdf` | 3071 sayılı Dilekçe Hakkının Kullanılmasına Dair Kanun | 3 | 11 |
| `6698_kvkk.pdf` | 6698 sayılı Kişisel Verilerin Korunması Kanunu | 21 | 33 |
| `4734_kamu_ihale_kanunu.pdf` | 4734 sayılı Kamu İhale Kanunu | 82 | 82 |
| `5018_kamu_mali_yonetimi_ve_kontrol_kanunu.pdf` | 5018 sayılı Kamu Mali Yönetimi ve Kontrol Kanunu | 69 | 86 |

\* Satır başındaki "Madde N" / "MADDE N" kalıbının sayısıdır (ek ve geçici maddeler ile mülga maddeler dahil); kesin madde sayısı ayrıştırma sonrasında netleşecektir.

### PDF yapısına ilişkin notlar (ayrıştırma için)

- Tüm PDF'lerde metin katmanı vardır (OCR gerekmez); Türkçe karakterler doğru çıkarılmaktadır.
- **Dipnotlar** (değişiklik geçmişi) sayfa sonlarında yer alır ve madde metnini bölebilir (örn. 657 md. 102'nin başlığı ile metni arasına dipnotlar girer). Dipnotlar ve dipnot numaraları font boyutuyla ayırt edilebilir: gövde metni **12 pt**, dipnotlar **10–11 pt**, dipnot numaraları **≤ 8 pt**.
- Madde başlığı biçimleri belgeler arasında farklıdır: `Madde 1 –`, `Madde 1-`, `MADDE 1-`, `MADDE 1 –`. Madde adı (örn. "Yıllık izin:") madde numarasından önceki satırdadır.
- Metin içinde `(Değişik: 31/7/1970 - 1327/46 md.)` gibi değişiklik notları bulunur. 657'de 75 adet mülga madde vardır.

## Katman 2 – Kurgusal İç Belgeler (`data/ic_belgeler/`)

**Bu belgeler tamamen kurgusaldır.** "Örnek Kamu Kurumu (ÖKK)" gerçek bir kurum değildir; birim adları, dahili numaralar, form kodları, tarihler ve tutarlar demo amacıyla uydurulmuştur. E-posta adresleri, gerçek bir alan adına denk gelmemesi için ayrılmış `.example` uzantısını kullanır. Belgeler mevzuata atıf yaptığında, mevzuat hükümlerini değiştirmeyecek şekilde yazılmıştır.

| Belge No | Belge | Revizyon / Yürürlük |
|---|---|---|
| ÖKK-GN-01 | Teşkilat ve İletişim Rehberi | Rev.3 – 02.01.2026 |
| ÖKK-YN-01 | Uzaktan ve Esnek Çalışma Yönergesi | Rev.2 – 01.09.2026 |
| ÖKK-YN-02 | Hizmet Aracı Tahsis ve Kullanım Yönergesi | Rev.1 – 15.03.2026 |
| ÖKK-YN-03 | Taşınır Zimmet ve İade Yönergesi | Rev.1 – 01.04.2026 |
| ÖKK-YN-04 | Hizmet İçi Eğitim ve Seminer Katılım Esasları | Rev.1 – 20.02.2026 |
| ÖKK-YN-05 | Yemekhane, Personel Servisi ve Sosyal Tesis Kullanım Esasları | Rev.1 – 01.10.2026 |
| ÖKK-YN-06 | Yurt İçi Geçici Görevlendirme ve Yolluk Uygulama Esasları | Rev.2 – 01.07.2026 |
| ÖKK-PL-01 | Bilgi Güvenliği Politikası | Rev.4 – 10.06.2026 |
| ÖKK-PR-01 | İzin Talep ve Onay Prosedürü | Rev.2 – 05.01.2026 |
| ÖKK-PR-02 | Evrak ve EBYS Kullanım Prosedürü | Rev.3 – 12.05.2026 |
| ÖKK-SSS-01 | Kurum İçi Sıkça Sorulan Sorular | Rev.5 – 15.11.2026 |

### Değerlendirme için bilinçli olarak eklenen özellikler

- **Kurum içi bilgi:** Dahili numaralar, form kodları, süreler ve tutarlar modelin önceden bilemeyeceği bilgilerdir. Bu sayede RAG'li ve RAG'siz cevaplar arasındaki fark açıkça ölçülebilir.
- **Belgeler arası atıflar (çok adımlı sorular):** Örneğin "Eğitime kurum aracıyla gideceğim, ne yapmalıyım?" sorusu YN-04, YN-02 ve YN-06'nın birlikte okunmasını gerektirir.
- **Revizyon değişiklikleri:** YN-01'de uzaktan çalışma süresi haftada 1 günden 2 güne çıkarılmıştır; YN-06'da yolluk bildirimi süresi 15 iş gününden 10 iş gününe indirilmiştir. Bu, modelin güncel hükmü eski hükümden ayırt edip edemediğini sınar.
- **Benzer ama farklı süreler:** "24 saat", "bir saat", "iki iş günü", "beş iş günü" gibi birbirine karıştırılabilecek süreler farklı belgelerde farklı işlemler için tanımlanmıştır.
- **Mevzuata atıf:** İç belgeler bazı konularda (izin süreleri, harcırah tutarları, bilgi edinme süreleri) Katman 1'deki mevzuata yönlendirir; bu da iki katmanın birlikte kullanılmasını gerektirir.
- **Cevabı olmayan sorular:** Belgelerde yer almayan konular (örneğin spor salonu, otopark ücreti, fazla mesai ücreti) modelin "belgelerde bulunamadı" demeyi öğrenip öğrenmediğini sınamak için kullanılabilir.

## Eğitim Verisi (`data/egitim/`)

Yayınlanmayan QLoRA ince ayar denemesinin verisidir; sonuçlar için ana [README](../README.md#ince-ayar-denemesi-yayınlanmadı) dosyasına bakın. Bu klasör RAG indeksine girmez.

| Dosya | İçerik |
|---|---|
| `oka_bilgi_karti.json` | İkinci kurgusal kurum "Örnek Kalkınma Ajansı (ÖKA)" için olgu kartı: birimler, dahili numaralar, sistemler, form kodları, belge kuralları. |
| `oka_belgeler/` | Bilgi kartından üretilmiş 10 kurgusal ÖKA iç belgesi (yönerge, prosedür, politika, rehber). |
| `sft/train.jsonl`, `sft/val.jsonl` | ChatML biçiminde 466 eğitim ve 31 doğrulama örneği (`messages`: system, user, assistant). |
| `sft/tam_kayitlar.jsonl` | Üretimin bütün denemeleri: soru, bağlam parçaları, öğretmen çıktısı, elenme gerekçesi (`sorunlar`, `dogrulama`). |

- **Üretim:** ÖKA belgeleri ve soru-cevaplar yerel Qwen3.5-9B (Apache 2.0) ile üretildi. Bağlamlar, gerçek arama hattıyla (hibrit arama, ilk 6) kuruldu.
- **Ret örnekleri:** Doğru maddenin bütün parçaları bağlamdan çıkarılarak hazırlandı.
- **Süzgeçler:**
  - alıntı atıf verilen kaynakta birebir geçmeli,
  - cevaptaki sayılar kaynakta (veya soruda) bulunmalı,
  - atıf cevabın sonunda olmalı,
  - öğretmen model cevabı kaynakla bir kez daha karşılaştırır.
- **Sızıntı önlemi:** Test setinin altın maddeleri ve ÖKK iç belgeleri eğitim korpusundan tamamen çıkarıldı. Test sorularına anlamca çok yakın (kosinüs ≥ 0,90) soru bulunmadı.
- **Dağılım:** Eğitim setinde 227 resmî, 171 günlük dil, 68 ret örneği var.
