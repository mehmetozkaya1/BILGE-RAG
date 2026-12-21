import pickle

import chromadb
import torch
from sentence_transformers import SentenceTransformer

from src import config
from src.index.text_norm import bm25_tokens

TOP_K = 6
CANDIDATES = 20
RRF_K = 60


class Retriever:
    def __init__(self, device: str = "cpu"):
        if device == "cpu":
            # Sorgu gömme küçük bir iş; sınırsız bırakılınca torch tüm çekirdekleri meşgul edip işlemciyi ısıtıyor
            torch.set_num_threads(config.CPU_THREADS)
        self.model = SentenceTransformer(config.EMBED_HF_ID, revision=config.EMBED_REVISION, device=device, trust_remote_code=True, model_kwargs={"dtype": torch.bfloat16})
        self.koleksiyon = chromadb.PersistentClient(path=str(config.CHROMA_DIR)).get_collection(config.COLLECTION)
        with open(config.BM25_PATH, "rb") as f:
            veri = pickle.load(f)
        self.bm25, self.bm25_ids = veri["bm25"], veri["ids"]

    def dense_search(self, soru: str, k: int = CANDIDATES) -> list[str]:
        vektor = self.model.encode_query(soru, normalize_embeddings=True)
        return self.koleksiyon.query(query_embeddings=[vektor.tolist()], n_results=k)["ids"][0]

    def bm25_search(self, soru: str, k: int = CANDIDATES) -> list[str]:
        puanlar = self.bm25.get_scores(bm25_tokens(soru))
        sirali = sorted(range(len(puanlar)), key=lambda i: puanlar[i], reverse=True)[:k]
        return [self.bm25_ids[i] for i in sirali if puanlar[i] > 0]

    def search(self, soru: str, k: int = TOP_K) -> list[dict]:
        puan: dict[str, float] = {}
        for liste in (self.dense_search(soru), self.bm25_search(soru)):
            for sira, chunk_id in enumerate(liste, 1):
                puan[chunk_id] = puan.get(chunk_id, 0.0) + 1 / (RRF_K + sira)
        secilen = sorted(puan, key=puan.get, reverse=True)[:k]

        kayit = self.koleksiyon.get(ids=secilen, include=["documents", "metadatas"])
        bilgi = {i: (d, m) for i, d, m in zip(kayit["ids"], kayit["documents"], kayit["metadatas"])}
        return [{"chunk_id": i, "puan": round(puan[i], 4), "metin": bilgi[i][0], **bilgi[i][1]}
                for i in secilen]