import json
import time
from collections.abc import Iterator
from datetime import datetime

from src import config
from src.llm import client
from src.rag.confidence import score_answer, unverifiable
from src.rag.prompt import DURMA, DURMA_RAGSIZ, build_prompt, build_prompt_no_rag, parse_answer
from src.rag.retriever import Retriever

MAX_TOKENS = 300


def log_qa(kayit: dict) -> None:
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.LOG_DIR / "qa.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")


class RagPipeline:
    def __init__(self):
        self.retriever = Retriever()

    def fit_to_context(self, soru: str, parcalar: list[dict]) -> tuple[str, list[dict]]:
        prompt = build_prompt(soru, parcalar)
        while len(parcalar) > 1 and client.count_tokens(prompt) + MAX_TOKENS > config.LLM_CTX:
            parcalar = parcalar[:-1]
            prompt = build_prompt(soru, parcalar)
        return prompt, parcalar

    def prepare(self, soru: str, use_rag: bool) -> tuple[str, list[dict], list[str]]:
        if use_rag:
            prompt, parcalar = self.fit_to_context(soru, self.retriever.search(soru))
            return prompt, parcalar, DURMA
        return build_prompt_no_rag(soru), [], DURMA_RAGSIZ

    def finish(self, soru: str, use_rag: bool, ham: str, parcalar: list[dict], istatistik: dict,
               sure_arama: float, sure_uretim: float) -> dict:
        if use_rag:
            alinti, cevap, atiflar = parse_answer(ham, len(parcalar))
            guven = score_answer(soru, cevap, alinti, atiflar, parcalar,
                                 istatistik.get("olasiliklar", []), istatistik.get("durma", ""))
        else:
            alinti, cevap, atiflar = "", ham.strip(), []
            guven = unverifiable()

        kayit = {
            "zaman": datetime.now().isoformat(timespec="seconds"),
            "soru": soru,
            "rag": use_rag,
            "cevap": cevap,
            "alinti": alinti,
            "guven": guven,
            "kaynaklar": [{"no": i, "chunk_id": p["chunk_id"], "kisa_ad": p["kisa_ad"], "konum": p["konum"],
                           "baslik": p["baslik"], "puan": p["puan"], "atif": i in atiflar}
                          for i, p in enumerate(parcalar, 1)],
            "durma": istatistik.get("durma", ""),
            "prompt_token": istatistik.get("prompt_token", 0),
            "uretilen_token": istatistik.get("uretilen_token", 0),
            "sure_arama": round(sure_arama, 2),
            "sure_uretim": round(sure_uretim, 2),
        }
        log_qa(kayit)
        return kayit

    def answer(self, soru: str, use_rag: bool = True) -> dict:
        t0 = time.time()
        prompt, parcalar, durma = self.prepare(soru, use_rag)
        t1 = time.time()
        sonuc = client.generate(prompt, max_tokens=MAX_TOKENS, temperature=0.0, stop=durma)
        return self.finish(soru, use_rag, sonuc["metin"], parcalar, sonuc, t1 - t0, time.time() - t1)

    def answer_stream(self, soru: str, use_rag: bool = True) -> Iterator[dict]:
        t0 = time.time()
        prompt, parcalar, durma = self.prepare(soru, use_rag)
        t1 = time.time()
        yield {"tur": "kaynaklar", "parcalar": parcalar}

        ham, istatistik = "", {}
        for parca in client.generate_stream(prompt, max_tokens=MAX_TOKENS, temperature=0.0, stop=durma,
                                            on_done=istatistik.update):
            ham += parca
            yield {"tur": "parca", "ham": ham}

        kayit = self.finish(soru, use_rag, ham, parcalar, istatistik, t1 - t0, time.time() - t1)
        yield {"tur": "bitti", "kayit": kayit, "parcalar": parcalar}