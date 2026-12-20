"""Eğitim korpusunun indeksini kurar: ÖKA belgeleri + mevzuat (test setinin altın maddeleri çıkarılmış).

Kullanım: python -m src.sft.build_train_index
"""
import json

from src.sft import paths  # yolları yönlendirir; ilk src import'u bu olmalı
from src import config
from src.index import build_index
from src.ingest import chunker, md_ic


def held_out_articles() -> set[tuple[str, str]]:
    """Test setindeki altın parçaların (belge, konum) çiftleri: maddenin tüm parçaları dışarıda kalır."""
    cikar = set()
    with open(paths.TEST_SETI, encoding="utf-8") as f:
        for satir in f:
            for grup in json.loads(satir)["kaynaklar"]:
                for cid in grup:
                    belge, konum, _ = cid.split("|")
                    cikar.add((belge, konum))
    return cikar


def main():
    md_ic.main()
    chunker.main()
    yol = config.PROCESSED_DIR / "chunks.jsonl"
    with open(yol, encoding="utf-8") as f:
        parcalar = [json.loads(satir) for satir in f]
    cikar = held_out_articles()
    kalan = [p for p in parcalar
             if (p["belge"], p["konum"]) not in cikar and not p["belge"].startswith("OKK-")]
    print(f"Parça: {len(parcalar)} -> altın maddeler çıkarıldı: {len(kalan)} "
          f"(ÖKA: {sum(p['belge'].startswith('OKA-') for p in kalan)}, "
          f"mevzuat: {sum(p['katman'] == 'mevzuat' for p in kalan)})")
    with open(yol, "w", encoding="utf-8") as f:
        for p in kalan:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    build_index.main()


if __name__ == "__main__":
    main()
