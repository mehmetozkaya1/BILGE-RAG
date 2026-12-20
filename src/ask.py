import argparse

from src.llm import client
from src.rag.pipeline import RagPipeline


def print_answer(kayit: dict) -> None:
    print(f"\nCevap: {kayit['cevap']}\n")
    if kayit["kaynaklar"]:
        print("Kaynaklar:")
        for k in kayit["kaynaklar"]:
            isaret = "*" if k["atif"] else " "
            print(f" {isaret}[{k['no']}] {k['kisa_ad']} – {k['konum']} ({k['baslik']})")
    print(f"\n({kayit['sure_arama']} sn arama, {kayit['sure_uretim']} sn üretim)")


def main():
    parser = argparse.ArgumentParser(description="Örnek Kamu Kurumu asistanına soru sor")
    parser.add_argument("soru", nargs="?", help="Soru (verilmezse etkileşimli mod)")
    parser.add_argument("--no-rag", action="store_true", help="Belgeleri kullanmadan cevapla")
    args = parser.parse_args()

    if not client.health():
        print("Sunucuya ulaşılamadı (scripts\\start_server.bat açık mı?)")
        return

    pipeline = RagPipeline()
    if args.soru:
        print_answer(pipeline.answer(args.soru, use_rag=not args.no_rag))
        return

    print("Soru yazın (çıkmak için boş satır):")
    while soru := input("\n> ").strip():
        print_answer(pipeline.answer(soru, use_rag=not args.no_rag))


if __name__ == "__main__":
    main()