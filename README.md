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
4. **Üretim** (`src/rag/prompt.py`, `src/llm/client.py`): Model henüz bir *base* model olduğu için az örnekli (few-shot) bir tamamlama istemi kullanılır. Model önce kaynaktan ilgili cümleyi alıntılar (`Alıntı:`), ardından kısa bir cevap ve köşeli parantezli atıf (`[2]`) yazar. Cevap kaynaklarda yoksa ret cevabı verir.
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

## Değerlendirme

| Dosya | Amaç |
|---|---|
| `src/rag/check_rag.py` | 18 soruluk **geliştirme seti**. İstem ayarları bu setle yapılır. |
| `data/eval/test_seti.jsonl` | 90 soruluk **dondurulmuş test seti**. İstem ayarında ve eğitim verisinde kullanılmaz. |

Test setindeki soru türleri: doğrudan (18), sayı ve koşul (17), günlük dil (15), mevzuat (19), birden fazla kaynak gerektiren (7), revizyon tuzağı (4), cevabı belgelerde olmayan (10).

Her kayıtta şu alanlar bulunur:
- beklenen cevap,
- altın kaynak parçaları (`kaynaklar`; her grup karşılanmalı, grup içindekiler birbirinin yerine geçer),
- cevapta geçmesi gereken olgular (`olgular`).

Ölçülecek metrikler: arama isabeti (ilk 6), atıf doğruluğu, olgu doğruluğu, ret doğruluğu ve güven skorunun tutarlılığı.

Base modelle ilk ölçüm (geliştirme seti): 18 sorunun 12'sinde doğru cevap, 16'sında doğru atıf. Mevcut aramayla test setinde altın kaynakların tamamı, kaynaklı 80 sorunun 76'sında ilk 6 sonuç içinde geliyor.

## Proje yapısı

```
data/
  mevzuat/          gerçek mevzuat PDF'leri (indirme tarihi: data/README.md)
  ic_belgeler/      kurgusal ÖKK iç belgeleri (Markdown)
  eval/             dondurulmuş test seti
models/             GGUF dosyaları (depoda yok)
scripts/            llama-server başlatma betiği
src/
  ingest/           PDF ve Markdown ayrıştırma, parçalama
  index/            Chroma + BM25 indeksi
  llm/              llama-server istemcisi
  rag/              arama, istem, hat, güvenilirlik skoru, geliştirme kontrolü
  ask.py            komut satırı
  server.py         web sunucusu
web/                arayüz (HTML/CSS/JS)
```

## Yol haritası

- [x] Base model GGUF Q4_K_M, llama.cpp ile yerel çalıştırma
- [x] Senaryo verisi: gerçek mevzuat + kurgusal iç belgeler
- [x] Hibrit indeks ve RAG hattı, alıntı öncelikli istem
- [x] Web arayüzü ve güvenilirlik skoru
- [x] Dondurulmuş test seti
- [ ] Değerlendirme betiği ve base model ölçümü
- [ ] SFT verisi (ChatML): kaynağa dayalı cevap, atıf, ret, kurumsal üslup
- [ ] QLoRA ile ince ayar (8 GB VRAM)
- [ ] LoRA'nın GGUF'a çevrilmesi, `llama-server --lora` ile servis
- [ ] Base ve ince ayarlı modelin test setinde karşılaştırılması

## Lisans ve atıf

**Bilge ile geliştirilmiştir (Built with Bilge).** Bu proje, TÜBİTAK BİLGEM tarafından yayımlanan Bilge modellerini kullanır. Modeller [Bilge Community License 1.0](https://bilge.gov.tr/license) kapsamındadır. Proje TÜBİTAK veya BİLGEM tarafından onaylanmış ya da desteklenmiş değildir.

Mevzuat metinleri mevzuat.gov.tr kaynaklıdır. Kurgusal iç belgeler bu proje için yazılmıştır.
