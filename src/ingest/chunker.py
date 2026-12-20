import json
import re
import statistics
from collections import Counter

from transformers import AutoTokenizer

from src import config

MAX_TOKEN = 600 # bir parçanın (başlık satırı dahil) en fazla token sayısı
tokenizer = AutoTokenizer.from_pretrained(config.LLM_HF_ID)

LISTE_BASI = r"(?:\(\d+\)|\(?[a-zçğıöşü]\)|[A-ZÇĞİÖŞÜ]\)|\d+\s*[.)-]\s|-\s)"
DEGISIKLIK_NOTU = re.compile(r"\((?:Değişik|Ek|Mülga|İptal|Yeniden)[^:()]{0,40}:[^()]*\)\s*")
MADDE_BASI = re.compile(r"^(?:(?:Ek|EK)[ \t]+)?(?:(?:Geçici|GEÇİCİ)[ \t]+)?(?:Madde|MADDE)\s+\d+\s*[–—-]\s*")
TUR_ETIKETI = {"asil": "Madde", "ek": "Ek Madde", "gecici": "Geçici Madde", "ek_gecici": "Ek Geçici Madde"}


def count_token(text: str) -> int:
    return len(tokenizer(text, add_special_tokens = False)["input_ids"])


def join_lines(metin: str) -> str:
    """PDF'in satır kırılımlarını kaldırır; paragraf, fıkra ve bent başlarını korur."""
    paragraflar = []
    for p in re.split(r"\n\s*\n", metin):
        p = re.sub(rf"\n(?!{LISTE_BASI})", " ", p.strip())
        paragraflar.append(p)
    return "\n".join(p for p in paragraflar if p)


def clean_legislation(metin: str) -> tuple[str, str]:
    """Dönüş: (gösterim metni, temiz metin). Temiz metinde madde başı ve değişiklik notları yoktur."""
    gosterim = join_lines(metin)
    temiz = MADDE_BASI.sub("", gosterim)
    temiz = DEGISIKLIK_NOTU.sub("", temiz)
    temiz = re.sub(r"[ \t]{2,}", " ", temiz)
    temiz = "\n".join(s.strip() for s in temiz.split("\n") if s.strip())
    return gosterim, temiz


def split_sentences(satir: str) -> list[str]:
    return [c for c in re.split(r"(?<=[.;:])\s+(?=[A-ZÇĞİÖŞÜ(])", satir) if c]


def split_to_budget(metin: str, baslik_satiri: str) -> list[str]:
    """Metni satır (paragraf/fıkra) sınırlarından, gerekirse cümlelerden bölerek token sınırına sığdırır."""
    butce = MAX_TOKEN - count_token(baslik_satiri) - 12  # "(devam 2/3)" eki için pay
    if count_token(metin) <= butce:
        return [metin]

    satirlar = metin.split("\n")
    tablo_basi = satirlar[:2] if satirlar[0].startswith("|") else []  # tablo bölünürse başlığı tekrarla
    birimler = []
    for s in satirlar[len(tablo_basi):]:
        birimler.extend([s] if count_token(s) <= butce else split_sentences(s))

    parcalar, mevcut = [], list(tablo_basi)
    for b in birimler:
        aday = "\n".join(mevcut + [b])
        if mevcut[len(tablo_basi):] and count_token(aday) > butce:
            parcalar.append("\n".join(mevcut))
            mevcut = list(tablo_basi)
        mevcut.append(b)
    parcalar.append("\n".join(mevcut))
    return parcalar


def build_chunks(ortak: dict, baslik_satiri: str, temiz: str, gosterim: str) -> list[dict]:
    """Bir madde/bölümden bir veya daha fazla parça kaydı üretir."""
    if len(temiz.strip()) < 5:  # yalnızca notlardan oluşan madde (ör. Anayasa Mahkemesince iptal edilmiş)
        return []
    parcalar = split_to_budget(temiz, baslik_satiri)
    n = len(parcalar)
    sonuc = []
    for i, p in enumerate(parcalar, 1):
        bas = baslik_satiri + (f" (devam {i}/{n})" if n > 1 else "")
        metin = f"{bas}\n{p}"
        sonuc.append({
            **ortak,
            "chunk_id": f"{ortak['belge']}|{ortak['konum']}|{i}",
            "parca_no": i,
            "parca_sayisi": n,
            "metin": metin,                           # embedding'e ve modele giden metin
            "gosterim": gosterim if i == 1 else "",   # arayüzde gösterilecek tam metin (yalnız ilk parçada)
            "token": count_token(metin),
        })
    return sonuc


def legislation_chunks(kayit: dict) -> list[dict]:
    konum = f"{TUR_ETIKETI[kayit['tur']]} {kayit['no']}"
    baslik_satiri = f"{kayit['belge_adi']} – {konum}" + (f" ({kayit['baslik']})" if kayit["baslik"] else "")
    gosterim, temiz = clean_legislation(kayit["metin"])
    ortak = {"katman": "mevzuat", "belge": kayit["belge"], "belge_adi": kayit["belge_adi"],
             "kisa_ad": kayit["kisa_ad"], "konum": konum, "baslik": kayit["baslik"],
             "sayfa": kayit["sayfa"], "revizyon": "", "yururluk": "", "ust_baslik": ""}
    return build_chunks(ortak, baslik_satiri, temiz, gosterim)


def internal_doc_chunks(kayit: dict) -> list[dict]:
    no = kayit["bolum_no"]
    konum = no if no.startswith(("Madde", "S")) else f"Bölüm {no}"
    baslik_satiri = (f"Örnek Kamu Kurumu {kayit['belge_adi']} ({kayit['belge_no']}, Rev.{kayit['revizyon']}, "
                     f"{kayit['yururluk']}) – {konum}: {kayit['baslik']}")
    ortak = {"katman": "ic", "belge": kayit["belge"], "belge_adi": kayit["belge_adi"],
             "kisa_ad": kayit["belge_no"], "konum": konum, "baslik": kayit["baslik"],
             "sayfa": 0, "revizyon": kayit["revizyon"], "yururluk": kayit["yururluk"],
             "ust_baslik": kayit["ust_baslik"]}
    return build_chunks(ortak, baslik_satiri, kayit["metin"], kayit["metin"])


def read_jsonl(yol):
    with open(yol, encoding="utf-8") as f:
        return [json.loads(satir) for satir in f]


def main():
    maddeler = read_jsonl(config.PROCESSED_DIR / "mevzuat_maddeler.jsonl")
    bolumler = read_jsonl(config.PROCESSED_DIR / "ic_bolumler.jsonl")

    parcalar = []
    for m in maddeler:
        if not m["mulga"]:
            parcalar.extend(legislation_chunks(m))
    for b in bolumler:
        parcalar.extend(internal_doc_chunks(b))

    cikti = config.PROCESSED_DIR / "chunks.jsonl"
    with open(cikti, "w", encoding="utf-8") as f:
        for p in parcalar:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")


    tokenlar = sorted(p["token"] for p in parcalar)
    print(f"Parça: {len(parcalar)}  {dict(Counter(p['katman'] for p in parcalar))}")
    print(f"Token: medyan {statistics.median(tokenlar):.0f} | %95 {tokenlar[int(len(tokenlar) * .95)]} | "
          f"en büyük {tokenlar[-1]} | toplam {sum(tokenlar):,}")
    bolunen = Counter(p["chunk_id"].rsplit("|", 1)[0] for p in parcalar if p["parca_sayisi"] > 1)
    print(f"Bölünen birim: {len(bolunen)} (en çok: {bolunen.most_common(3)})")
    tekrar = [k for k, c in Counter(p["chunk_id"] for p in parcalar).items() if c > 1]
    print(f"Sınırı aşan: {sum(t > MAX_TOKEN for t in tokenlar)} | tekrar eden id: {tekrar or '-'}")
    print(f"Kalan değişiklik notu: {sum(bool(DEGISIKLIK_NOTU.search(p['metin'])) for p in parcalar)}")
    print(f"-> {cikti}")


if __name__ == "__main__":
    main()