"""Dondurulmuş test setinde RAG hattını değerlendirir.

Kullanım:
  python -m src.eval.evaluate --etiket base
  python -m src.eval.evaluate --etiket base --limit 5
  python -m src.eval.evaluate --etiket base-ragsiz --no-rag
"""
import argparse
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from src import config
from src.index.text_norm import turkish_lower
from src.llm import client
from src.rag.confidence import RET_RE
from src.rag.pipeline import RagPipeline

TEST_SETI = config.DATA_DIR / "eval" / "test_seti.jsonl"
CIKTI_DIR = config.LOG_DIR / "eval"
SEVIYELER = [("yuksek", "Yüksek"), ("orta", "Orta"), ("dusuk", "Düşük"), ("yok", "Kaynakta yok")]


def load_testset(yol: Path) -> list[dict]:
    with open(yol, encoding="utf-8") as f:
        return [json.loads(satir) for satir in f if satir.strip()]


def has_facts(cevap: str, gruplar: list[list[str]]) -> bool:
    metin = turkish_lower(cevap)
    return all(any(turkish_lower(s) in metin for s in grup) for grup in gruplar)


def is_refusal(cevap: str) -> bool:
    return bool(RET_RE.search(cevap))


def judge(test: dict, kayit: dict, use_rag: bool) -> dict:
    reddetti = is_refusal(kayit["cevap"])
    if test["tur"] == "cevapsiz":
        return {"cevapli": False, "reddetti": reddetti, "dogru": reddetti,
                "olgu": None, "arama": None, "atif": None}

    olgu = has_facts(kayit["cevap"], test["olgular"])
    sonuc = {"cevapli": True, "reddetti": reddetti, "dogru": olgu and not reddetti,
             "olgu": olgu, "arama": None, "atif": None}
    if use_rag:
        gosterilen = {k["chunk_id"] for k in kayit["kaynaklar"]}
        atif = {k["chunk_id"] for k in kayit["kaynaklar"] if k["atif"]}
        altin = {c for grup in test["kaynaklar"] for c in grup}
        sonuc["arama"] = all(gosterilen.intersection(grup) for grup in test["kaynaklar"])
        sonuc["atif"] = bool(atif & altin)
    return sonuc


def ratio(degerler: list) -> str:
    degerler = [d for d in degerler if d is not None]
    if not degerler:
        return "-"
    return f"{sum(degerler)}/{len(degerler)} (%{100 * sum(degerler) / len(degerler):.0f})"


def summarize(sonuclar: list[dict]) -> dict:
    cevapli = [s for s in sonuclar if s["cevapli"]]
    cevapsiz = [s for s in sonuclar if not s["cevapli"]]
    ozet = {
        "genel_dogru": ratio([s["dogru"] for s in sonuclar]),
        "olgu": ratio([s["olgu"] for s in cevapli]),
        "arama": ratio([s["arama"] for s in cevapli]),
        "atif": ratio([s["atif"] for s in cevapli]),
        "yanlis_ret": ratio([s["reddetti"] for s in cevapli]),
        "dogru_ret": ratio([s["reddetti"] for s in cevapsiz]),
        "arama_tamken_dogru": ratio([s["dogru"] for s in cevapli if s["arama"]]),
        "arama_eksikken_dogru": ratio([s["dogru"] for s in cevapli if s["arama"] is False]),
        "tur": {}, "guven": {},
    }
    turler = defaultdict(list)
    for s in sonuclar:
        turler[s["tur"]].append(s["dogru"])
    ozet["tur"] = {tur: ratio(d) for tur, d in turler.items()}
    for seviye, ad in SEVIYELER:
        ozet["guven"][ad] = ratio([s["dogru"] for s in sonuclar if s["seviye"] == seviye])
    return ozet


def print_summary(ozet: dict, etiket: str) -> None:
    print(f"\n=== {etiket} ===")
    print(f"Genel doğru          : {ozet['genel_dogru']}")
    print("Cevabı olan sorular")
    print(f"  olgu doğru         : {ozet['olgu']}")
    print(f"  arama (ilk 6)      : {ozet['arama']}")
    print(f"  doğru atıf         : {ozet['atif']}")
    print(f"  yanlış ret         : {ozet['yanlis_ret']}")
    print(f"  arama tamken doğru : {ozet['arama_tamken_dogru']}")
    print(f"  arama eksikken     : {ozet['arama_eksikken_dogru']}")
    print(f"Cevabı olmayanlarda doğru ret: {ozet['dogru_ret']}")
    print("Türe göre doğru")
    for tur, deger in ozet["tur"].items():
        print(f"  {tur:12} {deger}")
    print("Güven seviyesine göre doğru")
    for ad, deger in ozet["guven"].items():
        print(f"  {ad:12} {deger}")


def main():
    parser = argparse.ArgumentParser(description="Test setinde değerlendirme")
    parser.add_argument("--etiket", required=True, help="Çalıştırmanın adı, örn. base, sft-v1")
    parser.add_argument("--no-rag", action="store_true", help="Belgeleri kullanmadan cevapla")
    parser.add_argument("--limit", type=int, help="Yalnızca ilk N soru (deneme için)")
    parser.add_argument("--cikti", type=Path, default=CIKTI_DIR, help="Sonuç klasörü")
    args = parser.parse_args()

    if not client.health():
        print("Sunucuya ulaşılamadı (scripts\\start_server.bat açık mı?)")
        return

    use_rag = not args.no_rag
    testler = load_testset(TEST_SETI)[:args.limit]
    pipeline = RagPipeline()
    args.cikti.mkdir(parents=True, exist_ok=True)
    ad = f"{args.etiket}_{datetime.now():%Y%m%d-%H%M}"

    sonuclar = []
    with open(args.cikti / f"{ad}.jsonl", "w", encoding="utf-8") as f:
        for i, test in enumerate(testler, 1):
            kayit = pipeline.answer(test["soru"], use_rag=use_rag)
            sonuc = {"id": test["id"], "tur": test["tur"], **judge(test, kayit, use_rag),
                     "puan": kayit["guven"].get("puan"), "seviye": kayit["guven"]["seviye"],
                     "soru": test["soru"], "cevap": kayit["cevap"], "beklenen": test["beklenen"],
                     "alinti": kayit["alinti"],
                     "atiflar": [k["chunk_id"] for k in kayit["kaynaklar"] if k["atif"]],
                     "gosterilen": [k["chunk_id"] for k in kayit["kaynaklar"]]}
            sonuclar.append(sonuc)
            f.write(json.dumps(sonuc, ensure_ascii=False) + "\n")
            isaret = "✔" if sonuc["dogru"] else "✘"
            print(f"[{i}/{len(testler)}] {isaret} {test['id']} {test['soru'][:60]}")

    ozet = summarize(sonuclar)
    ozet.update({"etiket": args.etiket, "rag": use_rag, "soru_sayisi": len(sonuclar)})
    with open(args.cikti / f"{ad}.ozet.json", "w", encoding="utf-8") as f:
        json.dump(ozet, f, ensure_ascii=False, indent=2)
    print_summary(ozet, args.etiket)


if __name__ == "__main__":
    main()