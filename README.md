# BILGE_RAG: Kurum İçi Personel Asistanı (yerel RAG demosu)

Bir kamu kurumunun Personel ve İdari İşler biriminde çalışan bir asistanı canlandıran, tamamen yerel çalışan Türkçe bir RAG (Retrieval-Augmented Generation) demosu. Personel günlük dille soru sorar ("Annem hastanede, refakat için kaç gün izin alabilirim?"). Sistem ilgili mevzuat maddelerini ve kurum içi belgeleri bulur, cevabı bu kaynaklara dayandırır, atıf yapar ve her cevap için bir güvenilirlik skoru gösterir.

- **Dil modeli:** [BILGEM-AI/Bilge-9B-base](https://huggingface.co/BILGEM-AI/Bilge-9B-base). GGUF Q4_K_M olarak nicemlenir ve llama.cpp ile çalıştırılır.
- **Gömme modeli:** [BILGEM-AI/Bilge-embedding-1B](https://huggingface.co/BILGEM-AI/Bilge-embedding-1B)
- **Donanım hedefi:** 8 GB VRAM'li tek bir dizüstü GPU (RTX 4060 Laptop). Dış API kullanılmaz; hiçbir veri makineden çıkmaz.

> **Kurgusal kurum uyarısı:** "Örnek Kamu Kurumu (ÖKK)" gerçek bir kurum değildir. `data/ic_belgeler/` altındaki iç belgeler (yönergeler, prosedürler, form kodları, dahili numaralar, tutarlar) demo amacıyla yazılmıştır. Mevzuat katmanı ise mevzuat.gov.tr'den alınan gerçek metinlerdir; ayrıntılar için [data/README.md](data/README.md) dosyasına bakın. Sistemin cevapları hukuki görüş yerine geçmez.

## Nasıl çalışır

```
Soru ──► Hibrit arama ──────────────► İstem ─────────► Bilge-9B ──────► Cevap + atıf
         (Chroma yoğun vektör           (kaynaklar,      (llama-server,   + güvenilirlik skoru
          + BM25, RRF ile birleştirme,   önce alıntı,     /completion)
          ilk 6 parça)                   sonra cevap)
```

1. **Belge okuma** (`src/ingest/`): Mevzuat PDF'leri madde madde, iç belgeler bölüm bölüm ayrıştırılır. Dipnotlar ve değişiklik notları ayıklanır. Uzun maddeler parçalara bölünür. Toplam 885 parça çıkar.
2. **İndeks** (`src/index/`): Her parça Bilge-embedding ile vektöre çevrilip Chroma'ya yazılır. Aynı parçalar için Türkçe küçük harfe çevirme ve 5 harflik kök kırpma uygulanmış bir BM25 indeksi de kurulur.
3. **Arama** (`src/rag/retriever.py`): Yoğun ve sözcük tabanlı sonuçlar Reciprocal Rank Fusion (k=60) ile birleştirilir.
4. **Üretim** (`src/rag/prompt.py`, `src/llm/client.py`): Bilge-9B bir *base* model olduğu için az örnekli (few-shot) bir tamamlama istemi kullanılır. Model önce kaynaktan ilgili cümleyi alıntılar (`Alıntı:`), ardından kısa bir cevap ve köşeli parantezli atıf (`[2]`) yazar. Cevap kaynaklarda yoksa ret cevabı verir. Çözümleme açgözlüdür (temperature 0) ve tekrar cezası kapalıdır (`repeat_penalty: 1.0`); nedeni için [Önemli bulgu](#önemli-bulgu-tekrar-cezası-alıntıyı-bozuyor) bölümüne bakın.
5. **Güvenilirlik skoru** (`src/rag/confidence.py`): Skor, cevabın kaynakla doğrulanabilirliğini ölçer. Kullanılan ölçütler:
   - alıntı atıf verilen maddede gerçekten geçiyor mu,
   - cevaptaki sayılar kaynakta var mı,
   - cevap kaynağa dayanıyor mu,
   - kaynak soruyla ilgili mi,
   - model ne kadar emin (token olasılıkları).

   Skor 0–100 arasıdır ve *Yüksek* (≥70), *Orta* (≥45), *Düşük* olarak gösterilir. 70'in altındaki her skor somut bir gerekçe notuyla gelir (örn. "Cevaptaki “15” atıf verilen maddede geçmiyor").
6. **Arayüz** (`src/server.py`, `web/`): FastAPI ve Server-Sent Events kullanılır. Cevaplar resmî yazı görünümünde akar. Yan panelde dayanak belgeler ve güven göstergesi yer alır.

## Kurulum

Komutlar Windows `cmd` içindir. Gerekenler: Python 3.10, CUDA destekli bir NVIDIA GPU, [llama.cpp](https://github.com/ggml-org/llama.cpp) (CUDA derlemesi; bu projede `C:\Tools\llama.cpp\bin` altında). Ayrıca Bilge modellerinin Hugging Face sayfasında lisans koşullarının kabul edilmiş olması gerekir.

```cmd
py -3.10 -m venv venv
venv\Scripts\pip install -r requirements.txt
```

Proje kökünde bir `.env` dosyası oluşturun ve Hugging Face erişim anahtarınızı yazın:

```
HF_TOKEN=hf_...
```

### 1. Dil modelini GGUF'a çevirme

Bilge-9B-base Hugging Face'ten indirilir. llama.cpp'nin dönüştürme betiğiyle GGUF'a çevrilir, ardından Q4_K_M olarak nicemlenir. Sonuç dosyası yaklaşık 5,5 GB tutar.

```cmd
python C:\Tools\llama.cpp\convert_hf_to_gguf.py <indirilen_model_klasoru> --outtype bf16 --outfile models\Bilge-9B-base-bf16.gguf
C:\Tools\llama.cpp\bin\llama-quantize.exe models\Bilge-9B-base-bf16.gguf models\Bilge-9B-base-Q4_K_M.gguf Q4_K_M
```

Ardından GGUF'a taşınan tekrar cezasını model dosyasında kapatın (gerekçe için [Önemli bulgu](#önemli-bulgu-tekrar-cezası-alıntıyı-bozuyor) bölümüne bakın):

```cmd
set PYTHONPATH=C:\Tools\llama.cpp\gguf-py
python C:\Tools\llama.cpp\gguf-py\gguf\scripts\gguf_set_metadata.py models\Bilge-9B-base-Q4_K_M.gguf general.sampling.penalty_repeat 1.0 --force
```

### 2. Belgeleri işleme ve indeksi kurma

Sırasıyla mevzuat ayrıştırma, iç belge ayrıştırma, parçalama ve indeksleme çalıştırılır. Ardından arama kontrolü yapılır:

```cmd
venv\Scripts\python -m src.ingest.pdf_mevzuat
venv\Scripts\python -m src.ingest.md_ic
venv\Scripts\python -m src.ingest.chunker
venv\Scripts\python -m src.index.build_index
venv\Scripts\python -m src.index.check_index
```

Ara çıktılar `data/processed/`, indeks `index/` klasörüne yazılır. İkisi de yeniden üretilebildiği için depoya eklenmez.

### 3. Çalıştırma

Birinci pencerede dil modeli sunucusunu başlatın (port 8080, 6144 token bağlam):

```cmd
scripts\start_server.bat
```

İkinci pencerede web arayüzünü başlatın ve tarayıcıda http://127.0.0.1:7860 adresini açın:

```cmd
venv\Scripts\python -m src.server
```

Komut satırından da soru sorabilirsiniz:

```cmd
venv\Scripts\python -m src.ask "Babalık izni kaç gün?"
venv\Scripts\python -m src.ask "Babalık izni kaç gün?" --no-rag
```

`--no-rag` bayrağı, belgeler olmadan modelin ne cevap verdiğini görmek içindir.

Arama modeli GPU'yu dil modeline bırakmak için işlemcide çalışır. Dizüstü bilgisayarı ısıtmaması için en fazla 2 çekirdek kullanır; bu sayı `BILGE_CPU_THREADS` ortam değişkeniyle değiştirilebilir. Bir soru tipik olarak ~2 sn arama ve ~1–2 sn üretim sürer.

## Değerlendirme

| Dosya | Amaç |
|---|---|
| `src/rag/check_rag.py` | 18 soruluk **geliştirme seti**. İstem ayarları bu setle yapılır. |
| `data/eval/test_seti.jsonl` | 90 soruluk **dondurulmuş test seti**. İstem ayarında ve eğitim verisinde kullanılmaz. |
| `src/eval/evaluate.py` | Test setini çalıştırır, her soruyu otomatik puanlar ve özet çıkarır. |

```cmd
venv\Scripts\python -m src.rag.check_rag
venv\Scripts\python -m src.eval.evaluate --etiket base
```

Test setindeki soru türleri: doğrudan (18), sayı ve koşul (17), günlük dil (15), mevzuat (19), birden fazla kaynak gerektiren (7), revizyon tuzağı (4), cevabı belgelerde olmayan (10).

Her kayıtta şu alanlar bulunur:
- beklenen cevap,
- altın kaynak parçaları (`kaynaklar`; her grup karşılanmalı, grup içindekiler birbirinin yerine geçer),
- cevapta geçmesi gereken olgular (`olgular`).

Bir cevap, beklenen olguları içeriyor ve reddetmiyorsa doğru sayılır. Cevabı olmayan sorularda ise doğru davranış reddetmektir. Puanlama anahtar kelimeye dayalıdır, bu yüzden birkaç soruluk farklar gürültü sayılmalıdır. Sonuçlar `logs/eval/` altına yazılır.

### Sonuçlar (Bilge-9B-base Q4_K_M + RAG)

Geliştirme seti: 18 sorunun **15**'inde doğru cevap, **17**'sinde doğru atıf.

Test seti:

| Ölçüt | Sonuç |
|---|---|
| **Genel doğru** | **60/90 (%67)** |
| Cevabı olan sorularda doğru olgu | 53/80 (%66) |
| Arama: altın kaynakların tamamı ilk 6'da | 76/80 (%95) |
| Doğru atıf | 52/80 (%65) |
| Cevap varken reddetme | 7/80 (%9) |
| Cevabı olmayan soruyu reddetme | 7/10 |

| Soru türü | Doğru |
|---|---|
| Sayı ve koşul | 15/17 |
| Doğrudan | 14/18 |
| Revizyon tuzağı | 3/4 |
| Mevzuat | 13/19 |
| Cevabı belgelerde olmayan | 7/10 |
| Günlük dil | 6/15 |
| Birden fazla kaynak | 2/7 |

Güvenilirlik skorunun seviyesine göre doğruluk:

| Seviye | Doğru |
|---|---|
| Yüksek (≥70) | 42/56 (%75) |
| Orta (45–69) | 3/5 |
| Düşük (<45) | 8/15 (%53) |
| Ret cevabı | 7/14 |

### Güçlü ve zayıf yönler

**İyi yaptıkları**
- Tek bir maddede yazan süre, sayı, tutar ve koşulları doğru buluyor ve aktarıyor (sayı sorularında 15/17).
- Arama güçlü: soruların %95'inde gereken bütün kaynaklar ilk 6 sonuçta geliyor. Hibrit arama, form kodu ve dahili numara gibi tam eşleşme gerektiren sorgularda da işe yarıyor.
- Revizyonla değişen hükümlerde çoğunlukla güncel hükmü veriyor.
- Her cevap atıflı ve alıntılı. Kullanıcı kaynağı yan panelde görüp doğrulayabiliyor.
- Tamamen yerel çalışıyor: 8 GB VRAM'li bir dizüstü yetiyor.

**Zayıf kaldıkları**
- **Günlük dil (6/15):** "Hizmet aracına eşimi bindirebilir miyim?" gibi sorularda kişinin durumunu kaynaktaki genel hükümle eşleştiremiyor. Ya "bilgi yok" diyor ya da yanlış maddeyi seçiyor.
- **Birden fazla kaynak (2/7):** Cevap iki-üç belgenin birlikte okunmasını gerektirdiğinde çoğunlukla yalnızca birini kullanıyor.
- **Uydurma riski:** Cevabı belgelerde olmayan 10 sorunun 3'ünde reddetmek yerine yakın bir bilgiyi cevap gibi verdi. Örneğin kurum cep telefonunun fatura limiti sorulduğunda, eğitim katılım ücretleri için tanımlı "yıllık 15.000 TL" limitini telefon limitiymiş gibi aktardı. Bu yüzden güvenilirlik skoru ve yan paneldeki kaynak kontrolü önemli.
- **Güvenilirlik skoru** doğrulanabilirliği ölçer, doğruluğu değil. Yüksek skorlu cevapların %75'i doğru, düşük skorluların ise hâlâ yarısı doğru. Skor, kullanıcıyı kaynağa bakmaya yönlendiren bir uyarı olarak düşünülmeli.
- Base model sohbet için eğitilmediğinden few-shot isteme bağımlı. İstem biçimindeki küçük değişiklikler sonucu etkileyebiliyor.

### Önemli bulgu: tekrar cezası alıntıyı bozuyor

Bilge-9B-base'in `generation_config.json` dosyasında `repetition_penalty: 1.1` bulunur. llama.cpp bu değeri GGUF'a taşır (`general.sampling.penalty_repeat`) ve `llama-server` her isteğe varsayılan olarak uygular. Hugging Face `generate()` de aynı ayarı kullanır.

RAG'de model kaynaktaki cümleyi birebir kopyalamalıdır. Tekrar cezası ise istemde geçen tokenları cezalandırdığı için tam da bu kopyalamayı bozar:
- form kodları ve adlar bozulur ("GOÖ 3"),
- sayılar yazıya ya da başka sayılara döner,
- `Alıntı:` etiketindeki iki nokta bile kaybolur.

Model doğru tokena ~%100 olasılık verdiği halde ceza bu tokenı eler. İstekte `repeat_penalty: 1.0` gönderilince test setindeki doğru cevap sayısı **33/90'dan 60/90'a** çıktı; başka hiçbir şey değişmedi. Bilge'yi llama.cpp ile RAG'de kullanacak herkes için bu ayarın açıkça kapatılmasını öneririm.

Bu projede ceza iki yerden kapatılır:
- **İstemci:** `src/llm/client.py` her istekte `repeat_penalty: 1.0` gönderir.
- **Model dosyası:** GGUF'taki `general.sampling.penalty_repeat` değeri 1.0 yapılır (kurulum adımı 1). Böylece llama-server'ın kendi web arayüzü gibi başka istemciler de cezasız çalışır.

Not: `llama-server --repeat-penalty 1.0` ve `--override-kv` bu sürümde GGUF'taki örnekleme varsayılanını ezmiyor. Sunucunun gerçekte hangi değeri kullandığı `/props` uç noktasından kontrol edilebilir.

### İnce ayar denemesi (yayınlanmadı)

Base modeli bir RAG asistanına dönüştürmek için QLoRA ile bir SFT denemesi yapıldı:

- **Veri:**
  - İkinci bir kurgusal kurum olan "Örnek Kalkınma Ajansı (ÖKA)" için 10 iç belge hazırlandı.
  - Bu belgeler ve mevzuat üzerinde, öğretmen model olarak yerel Qwen3.5-9B (Apache 2.0) ile soru, alıntı ve cevap örnekleri üretildi.
  - Örnekler otomatik süzgeçlerden geçirildi: alıntı kaynakta birebir geçmeli, sayılar kaynakta bulunmalı, öğretmen modelle ikinci bir kontrol yapıldı.
  - Sonuçta 497 örnek kaldı: 466 eğitim, 31 doğrulama; %15'i ret örneği.
  - Test setinin altın maddeleri ve ÖKK belgeleri eğitimden tamamen çıkarıldı.
- **Eğitim:** 4-bit NF4 gövde ve LoRA (r=16, tüm doğrusal katmanlar). Kayıp yalnızca cevap kısmında hesaplandı. 2 tur RTX 4060 Laptop'ta 58 dakika sürdü. Doğrulama kaybı 1,27'den 0,25'e indi.
- **Sonuç (aynı test seti, tekrar cezası kapalı):**

| Ölçüt | Base + few-shot | İnce ayarlı |
|---|---|---|
| Genel doğru | 60/90 | 59/90 |
| Doğru olgu | 53/80 | 49/80 |
| Doğru atıf | 52/80 | 61/80 |
| Cevap varken reddetme | 7/80 | 11/80 |
| Cevapsız soruyu reddetme | 7/10 | 10/10 |

İnce ayarlı model hiç uydurmadı ve daha isabetli atıf yaptı. Buna karşılık daha temkinliydi ve cevabı olan bazı soruları da reddetti. Toplam doğrulukta base modelden farkı olmadığı için yayınlanmadı. Üretilen eğitim verisi `data/egitim/` altında duruyor; ayrıntılar için [data/README.md](data/README.md) dosyasına bakın. Bu deneyde iyileştirme için açık kalan yollar:
- günlük dilde cevaplanabilir sorulardan daha fazla örnek,
- daha düşük ret oranı,
- birden fazla kaynak gerektiren örnekler,
- daha büyük veri.

## Proje yapısı

```
data/
  mevzuat/          gerçek mevzuat PDF'leri (indirme tarihi: data/README.md)
  ic_belgeler/      kurgusal ÖKK iç belgeleri (Markdown)
  eval/             dondurulmuş test seti
  egitim/           ince ayar denemesinin verisi (kurgusal ÖKA belgeleri, üretilen SFT örnekleri)
models/             GGUF dosyaları (depoda yok)
scripts/            llama-server başlatma betiği
src/
  ingest/           PDF ve Markdown ayrıştırma, parçalama
  index/            Chroma + BM25 indeksi
  llm/              llama-server istemcisi
  rag/              arama, istem, hat, güvenilirlik skoru, geliştirme kontrolü
  eval/             test seti değerlendirmesi
  ask.py            komut satırı
  server.py         web sunucusu
web/                arayüz (HTML/CSS/JS)
```

## Lisans ve atıf

**Bilge ile geliştirilmiştir (Built with Bilge).** Bu proje, TÜBİTAK BİLGEM tarafından yayımlanan Bilge modellerini kullanır. Modeller [Bilge Community License 1.0](https://bilge.gov.tr/license) kapsamındadır. Proje TÜBİTAK veya BİLGEM tarafından onaylanmış ya da desteklenmiş değildir.

Mevzuat metinleri mevzuat.gov.tr kaynaklıdır. Kurgusal iç belgeler bu proje için yazılmıştır. `data/egitim/` altındaki ÖKA belgeleri ve SFT örnekleri yerel [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) (Apache 2.0) ile üretilmiştir.
