import json
import pickle
import time

import chromadb
import torch
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from src import config
from src.index.text_norm import bm25_tokens

BATCH_SIZE = 8
META_ALANLARI = ["katman", "belge", "belge_adi", "kisa_ad", "konum", "baslik", "sayfa", "revizyon", "yururluk", "ust_baslik", "parca_no", "parca_sayisi", "gosterim", "token"]


def read_chunks() -> list[dict]:
    with open(config.PROCESSED_DIR / "chunks.jsonl", encoding="utf-8") as f:
        return [json.loads(satir) for satir in f]


def embed_documents(metinler: list[str]):
    model = SentenceTransformer(config.EMBED_HF_ID, revision=config.EMBED_REVISION, device="cuda", trust_remote_code=True, model_kwargs={"dtype": torch.bfloat16})
    vektorler = model.encode_document(metinler, batch_size=BATCH_SIZE, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=True)
    print(f"VRAM tepe: {torch.cuda.max_memory_allocated() / 2**30:.2f} GB")
    del model
    torch.cuda.empty_cache()

    return vektorler


def build_chroma(parcalar: list[dict], vektorler) -> int:
    client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    try:
        client.delete_collection(config.COLLECTION)
    except Exception:
        pass
    koleksiyon = client.create_collection(config.COLLECTION, embedding_function=None, configuration={"hnsw": {"space": "cosine"}})
    koleksiyon.add(
        ids=[p["chunk_id"] for p in parcalar],
        embeddings=vektorler.tolist(),
        documents=[p["metin"] for p in parcalar],
        metadatas=[{k: p[k] for k in META_ALANLARI} for p in parcalar],
    )

    return koleksiyon.count()


def build_bm25(parcalar: list[dict]) -> None:
    belgeler = [bm25_tokens(p["metin"]) for p in parcalar]
    bm25 = BM25Okapi(belgeler)
    with open(config.BM25_PATH, "wb") as f:
        pickle.dump({"ids": [p["chunk_id"] for p in parcalar], "bm25": bm25}, f)
    print(f"BM25: {len(belgeler)} belge, {len(bm25.idf)} farklı terim")


def main():
    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    parcalar = read_chunks()
    print(f"{len(parcalar)} parça okundu")

    t0 = time.time()
    vektorler = embed_documents([p["metin"] for p in parcalar])
    print(f"Embedding: {vektorler.shape} ({time.time() - t0:.0f} sn)")

    print(f"Chroma: {build_chroma(parcalar, vektorler)} kayıt -> {config.CHROMA_DIR}")
    build_bm25(parcalar)


if __name__ == "__main__":
    main()