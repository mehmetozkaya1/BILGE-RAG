import time

import requests

from src import config
from src.llm import client

PROMPT = "Türkiye'nin başkenti Ankara'dır. Türkiye'nin en kalabalık şehri"

def main():
    if not client.health():
        print(f"Sunucuya ulaşılamadı: {config.LLM_SERVER_URL} (scripts\\start_server.bat açık mı?)")
        return

    ayarlar = requests.get(f"{config.LLM_SERVER_URL}/props", timeout=5).json()
    print(f"Sunucu hazır | bağlam: {ayarlar['default_generation_settings']['n_ctx']} token | " f"BOS: {ayarlar['bos_token']} | EOS: {ayarlar['eos_token']}")
    print(f"Prompt token sayısı (BOS dahil): {client.count_tokens(PROMPT)}\n")

    t0 = time.time()
    sonuc = client.generate(PROMPT, max_tokens=40, temperature=0.0, stop=["\n"])
    print(f"Tamamlama: {PROMPT}{sonuc['metin'] if sonuc['metin'][:1] in ',.;' else ' ' + sonuc['metin']}")
    print(f"  {sonuc['uretilen_token']} token, {sonuc['uretim_hiz']:.1f} t/s | durma: {sonuc['durma']} | " f"{time.time() - t0:.1f} sn\n")

    print("Akış (stream): ", end="", flush=True)
    for parca in client.generate_stream(PROMPT, max_tokens=40, temperature=0.0, stop=["\n"]):
        print(parca, end="", flush=True)
    print()


if __name__ == "__main__":
    main()