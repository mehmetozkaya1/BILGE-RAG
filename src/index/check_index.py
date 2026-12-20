import pickle
import time

import chromadb
from sentence_transformers import SentenceTransformer

from src import config
from src.index.text_norm import bm25_tokens

TOP_K = 5

# (soru, doğru sayılan belgelerin ad başlangıçları)
SORULAR = [
    ("Yıllık izin süresi kaç gündür?", ("657_",)),
    ("Haftada kaç gün evden çalışabilirim?", ("OKK-YN-01", "OKK-SSS-01")),
    ("Refakat izni en fazla ne kadar süre verilebilir?", ("657_", "hastalik_")),
    ("Annem hastanede yatıyor, ona bakmak için işten izin alabilir miyim?", ("657_", "hastalik_")),
    ("Bebeğim doğdu, kaç gün izin hakkım var?", ("657_",)),
    ("Bilgi edinme başvurusuna kaç gün içinde cevap verilir?", ("4982_",)),
    ("Dilekçeye ne kadar sürede cevap verilmelidir?", ("3071_",)),
    ("EBYS'ye eklenebilecek dosya boyutu sınırı nedir?", ("OKK-PR-02",)),
    ("Kişisel veriler hangi durumlarda açık rıza olmadan işlenebilir?", ("6698_",)),
    ("Kamu görevlisi hediye kabul edebilir mi?", ("etik_",)),
    ("Resmî yazılarda tarih nasıl yazılır?", ("resmi_yazisma",)),
    ("Açık ihale usulü nedir?", ("4734_",)),
    ("Harcama yetkilisi kimdir?", ("5018_",)),
    ("Yurt içi geçici görevde gündelik nasıl hesaplanır?", ("6245_", "OKK-YN-06")),
    ("Görevden döndüm, yolluğumu nasıl alırım?", ("OKK-YN-06", "OKK-SSS-01")),
    ("Kurum dizüstü bilgisayarım çalındı, ne yapmalıyım?", ("OKK-PL-01", "OKK-YN-03", "OKK-SSS-01")),
    ("USB bellek kullanabilir miyim?", ("OKK-PL-01", "OKK-SSS-01")),
]


def load_indexes():
    model = SentenceTransformer(config.EMBED_HF_ID, device="cpu", trust_remote_code=True)
    koleksiyon = chromadb.PersistentClient(path=str(config.CHROMA_DIR)).get_collection(config.COLLECTION)
    with open(config.BM25_PATH, "rb") as f:
        bm25_veri = pickle.load(f)
    return model, koleksiyon, bm25_veri


def dense_search(model, koleksiyon, soru: str, k: int = TOP_K) -> list[str]:
    vektor = model.encode_query(soru, normalize_embeddings=True)
    sonuc = koleksiyon.query(query_embeddings=[vektor.tolist()], n_results=k)
    return sonuc["ids"][0]


def bm25_search(bm25_veri, soru: str, k: int = TOP_K) -> list[str]:
    puanlar = bm25_veri["bm25"].get_scores(bm25_tokens(soru))
    sirali = sorted(range(len(puanlar)), key=lambda i: puanlar[i], reverse=True)[:k]
    return [bm25_veri["ids"][i] for i in sirali]


def first_hit(idler: list[str], dogru: tuple[str, ...]) -> int:
    for sira, chunk_id in enumerate(idler, 1):
        if chunk_id.startswith(dogru):
            return sira
    return 0


def main():
    model, koleksiyon, bm25_veri = load_indexes()
    print(f"Chroma: {koleksiyon.count()} kayıt | BM25: {len(bm25_veri['ids'])} kayıt\n")

    isabet = {"dense": 0, "bm25": 0}
    sureler = []
    for soru, dogru in SORULAR:
        t0 = time.time()
        dense = dense_search(model, koleksiyon, soru)
        sureler.append(time.time() - t0)
        bm25 = bm25_search(bm25_veri, soru)

        d, b = first_hit(dense, dogru), first_hit(bm25, dogru)
        isabet["dense"] += d > 0
        isabet["bm25"] += b > 0
        print(f"{soru}\n  dense: {d or '-'} | {dense[0]}\n  bm25 : {b or '-'} | {bm25[0]}")

    n = len(SORULAR)
    print(f"\nİlk {TOP_K} içinde doğru belge -> dense: {isabet['dense']}/{n} | bm25: {isabet['bm25']}/{n}")
    print(f"Sorgu embedding süresi (CPU): ort. {1000 * sum(sureler[1:]) / (n - 1):.0f} ms")


if __name__ == "__main__":
    main()