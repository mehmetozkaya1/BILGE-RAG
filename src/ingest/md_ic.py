import json
import re
from collections import Counter
from dataclasses import asdict, dataclass

from src import config

@dataclass
class Bolum:
    belge: str 
    belge_no: str 
    belge_adi: str    
    revizyon: str
    yururluk: str   
    ust_baslik: str  
    bolum_no: str  
    baslik: str
    metin: str

MADDE_BASI = re.compile(r"^\*\*(?P<no>Madde \d+) – (?P<baslik>.+?)\*\*\s*$")
NUMARALI_BASLIK = re.compile(r"^## (?P<no>\d+)\. (?P<baslik>.+?)\s*$")
SSS_BASI = re.compile(r"^\*\*(?P<no>S\d+)\. (?P<baslik>.+?)\*\*\s*$")
GRUP_BASLIGI = re.compile(r"^## (?P<baslik>.+?)\s*$")
TABLO_SATIRI = re.compile(r"^\|\s*(?P<anahtar>[^|]+?)\s*\|\s*(?P<deger>[^|]+?)\s*\|\s*$")


def strip_bold(metin: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", metin)


def read_header(satirlar: list[str]) -> dict:
    """Başlık (#) satırlarından belge adını, ilk tablodan belge bilgilerini okur."""
    basliklar = [s[2:].strip() for s in satirlar if s.startswith("# ")]
    bilgi = {"belge_adi": basliklar[-1] if basliklar else ""}
    for s in satirlar:
        if s.startswith("## "):
            break
        if m := TABLO_SATIRI.match(s):
            bilgi[m.group("anahtar")] = m.group("deger")
    return bilgi


def parse_markdown(yol) -> list[Bolum]:
    satirlar = yol.read_text(encoding="utf-8").splitlines()
    bilgi = read_header(satirlar)

    bolumler, grup, aktif, govde = [], "", None, []

    def close_section():
        if aktif:
            metin = strip_bold("\n".join(govde)).strip()
            bolumler.append(Bolum(
                belge=yol.stem,
                belge_no=bilgi.get("Belge No", yol.stem),
                belge_adi=bilgi["belge_adi"],
                revizyon=bilgi.get("Revizyon", ""),
                yururluk=bilgi.get("Yürürlük Tarihi") or bilgi.get("Güncelleme Tarihi", ""),
                ust_baslik=grup,
                bolum_no=aktif["no"],
                baslik=aktif["baslik"],
                metin=metin,
            ))

    for satir in satirlar:
        m = MADDE_BASI.match(satir) or NUMARALI_BASLIK.match(satir) or SSS_BASI.match(satir)
        if m:
            close_section()
            aktif, govde = m.groupdict(), []
        elif g := GRUP_BASLIGI.match(satir):
            close_section()
            grup, aktif, govde = g.group("baslik"), None, []
        elif aktif:
            govde.append(satir)
    close_section()

    return bolumler


def main():
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    cikti = config.PROCESSED_DIR / "ic_bolumler.jsonl"
    toplam = 0
    with open(cikti, "w", encoding="utf-8") as f:
        for yol in sorted(config.IC_BELGE_DIR.glob("*.md")):
            bolumler = parse_markdown(yol)
            bos = [b.bolum_no for b in bolumler if not b.metin]
            tekrar = [n for n, c in Counter(b.bolum_no for b in bolumler).items() if c > 1]
            b0 = bolumler[0]
            print(f"{b0.belge_no:11} Rev.{b0.revizyon:2} {b0.yururluk:10} | {len(bolumler):2} bölüm "
                  f"({bolumler[0].bolum_no} … {bolumler[-1].bolum_no}) | boş: {bos or '-'} | tekrar: {tekrar or '-'}")
            for b in bolumler:
                f.write(json.dumps(asdict(b), ensure_ascii=False) + "\n")
            toplam += len(bolumler)
    print(f"\nToplam {toplam} bölüm -> {cikti}")


if __name__ == "__main__":
    main()