import json
from collections.abc import Callable, Iterator

import requests

from src import config

TIMEOUT = 300


def health() -> bool:
    try:
        return requests.get(f"{config.LLM_SERVER_URL}/health", timeout=2).status_code == 200
    except requests.RequestException:
        return False


def count_tokens(metin: str) -> int:
    yanit = requests.post(f"{config.LLM_SERVER_URL}/tokenize", json={"content": metin, "add_special": True}, timeout=30)
    yanit.raise_for_status()
    return len(yanit.json()["tokens"])


def build_payload(prompt: str, max_tokens: int, temperature: float, stop: list[str], stream: bool) -> dict:
    return {
        "prompt": prompt,
        "n_predict": max_tokens,
        "temperature": temperature,
        "top_p": 0.9,
        # Bilge'nin generation_config'indeki repetition_penalty 1.1 GGUF'a taşınır ve sunucuda varsayılan olur.
        # RAG'de kaynaktan birebir alıntı istenir; tekrar cezası alıntıyı bozar (kodlar, sayılar ve adlar değişir).
        # Test setinde cezalı 33/90, cezasız 60/90 doğru.
        "repeat_penalty": 1.0,
        "stop": stop,
        "stream": stream,
        "cache_prompt": True,
        "n_probs": 1,
    }


def read_probs(veri: dict) -> list[tuple[str, float]]:
    return [(t["token"], t["logprob"]) for t in veri.get("completion_probabilities", [])]


def read_stats(veri: dict) -> dict:
    return {
        "durma": veri.get("stop_type", ""),
        "prompt_token": veri["timings"]["prompt_n"],
        "uretilen_token": veri["timings"]["predicted_n"],
        "prompt_hiz": veri["timings"]["prompt_per_second"],
        "uretim_hiz": veri["timings"]["predicted_per_second"],
    }


def generate(prompt: str, max_tokens: int = 512, temperature: float = 0.1, stop: list[str] | None = None) -> dict:
    yanit = requests.post(f"{config.LLM_SERVER_URL}/completion", json=build_payload(prompt, max_tokens, temperature, stop or [], False),
                          timeout=TIMEOUT)
    yanit.raise_for_status()
    veri = yanit.json()

    return {"metin": veri["content"].strip(), "olasiliklar": read_probs(veri), **read_stats(veri)}


def generate_stream(prompt: str, max_tokens: int = 512, temperature: float = 0.1, stop: list[str] | None = None, on_done: Callable[[dict], None] | None = None) -> Iterator[str]:
    with requests.post(f"{config.LLM_SERVER_URL}/completion", json=build_payload(prompt, max_tokens, temperature, stop or [], True), stream=True, timeout=TIMEOUT) as yanit:
        yanit.raise_for_status()
        olasiliklar = []
        for satir in yanit.iter_lines():
            if not satir.startswith(b"data: "):
                continue
            veri = json.loads(satir[len(b"data: "):])
            olasiliklar += read_probs(veri)
            if veri.get("content"):
                yield veri["content"]
            if veri.get("stop"):
                if on_done:
                    on_done({"olasiliklar": olasiliklar, **read_stats(veri)})
                break