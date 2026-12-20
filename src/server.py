import json
import threading
from pathlib import Path

import requests
import uvicorn
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.llm import client
from src.rag.pipeline import RagPipeline

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
KAYNAK_ALANLARI = ["chunk_id", "katman", "belge_adi", "kisa_ad", "konum", "baslik",
                   "sayfa", "revizyon", "yururluk", "gosterim"]

app = FastAPI(title="ÖKK Asistan", docs_url=None, redoc_url=None, openapi_url=None)
pipeline = RagPipeline()
kilit = threading.Lock()


class SoruIstegi(BaseModel):
    soru: str
    rag: bool = True


def list_documents() -> list[dict]:
    belgeler = {}
    for m in pipeline.retriever.koleksiyon.get(include=["metadatas"])["metadatas"]:
        belgeler.setdefault(m["belge"], {k: m[k] for k in ("katman", "belge_adi", "kisa_ad", "revizyon", "yururluk")})
    return sorted(belgeler.values(), key=lambda b: (b["katman"] != "mevzuat", b["kisa_ad"]))


BELGELER = list_documents()


def sse(olay: dict) -> str:
    return f"data: {json.dumps(olay, ensure_ascii=False)}\n\n"


def stream_answer(soru: str, use_rag: bool):
    with kilit:
        try:
            for olay in pipeline.answer_stream(soru, use_rag=use_rag):
                if olay["tur"] == "kaynaklar":
                    kaynaklar = [{k: p[k] for k in KAYNAK_ALANLARI} for p in olay["parcalar"]]
                    yield sse({"tur": "kaynaklar", "kaynaklar": kaynaklar})
                elif olay["tur"] == "parca":
                    yield sse({"tur": "parca", "ham": olay["ham"]})
                else:
                    yield sse({"tur": "bitti", "kayit": olay["kayit"]})
        except requests.RequestException:
            yield sse({"tur": "hata", "mesaj": "Dil modeli sunucusuna ulaşılamadı. "
                                               "scripts\\start_server.bat dosyasını çalıştırıp tekrar sorun."})


@app.get("/api/durum")
def status() -> dict:
    return {"model": client.health(), "belgeler": BELGELER}


@app.post("/api/sor")
def ask(istek: SoruIstegi) -> StreamingResponse:
    return StreamingResponse(stream_answer(istek.soru.strip(), istek.rag), media_type="text/event-stream")


app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=7860)
