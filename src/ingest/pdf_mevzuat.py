import bisect
import json
import re
import unicodedata

from collections import Counter
from dataclasses import asdict, dataclass

import fitz

from src import config

EK_BOLUM_RE = re.compile(r"^.*(?:İŞLENEMEYEN|EK VE DEĞİŞİKLİK GETİREN|YÜRÜRLÜĞE GİRİŞ TARİH)", re.M)
MADDE_RE = re.compile(
    r"^(?P<tur>(?:(?:Ek|EK)[ \t]+(?:Geçici|GEÇİCİ)|Ek|EK|Geçici|GEÇİCİ)[ \t]+)?"
    r"(?:Madde|MADDE)\s+(?P<no>\d+)\s*[–—-]",
    re.M,
)
YURUTME_RE = re.compile(r"hükümlerini\s[^.]{0,120}?(?:yürütür|memurdur)\.")


@dataclass
class Madde:
    belge: str # dosya adı kökü, ör. "657_devlet_memurlari_kanunu"
    tur: str # "asil" | "ek" | "gecici" | "ek_gecici"
    no: int
    baslik: str # madde adı, ör. "Yıllık izin"
    metin: str # temizlenmiş madde metni
    sayfa: int # maddenin başladığı sayfa
    mulga: bool


def body_font_size(doc: fitz.Document) -> float:
    """Belgede en çok karakterin yazıldığı font boyutu = gövde metni."""
    sayac = Counter()
    for sayfa in doc:
        for blok in sayfa.get_text("dict")["blocks"]:
            for satir in blok.get("lines", []):
                for span in satir["spans"]:
                    sayac[round(span["size"], 1)] += len(span["text"].strip())

    return sayac.most_common(1)[0][0]


def page_text(sayfa: fitz.Page, min_boyut: float) -> str:
    """Sayfadan yalnızca gövde boyutundaki yazıları alır; dipnotlar ve dipnot numaraları düşer."""
    satirlar = []
    for blok in sayfa.get_text("dict")["blocks"]:
        for satir in blok.get("lines", []):
            yazi = "".join(s["text"] for s in satir["spans"] if s["size"] >= min_boyut)
            if yazi.strip():
                satirlar.append(yazi)
        satirlar.append("")  # blok sonu = paragraf sınırı

    return "\n".join(satirlar)


def clean_text(metin: str) -> str:
    metin = unicodedata.normalize("NFC", metin)
    metin = metin.replace("\u00a0", " ")
    metin = re.sub(r"(\w)-\n(\w)", r"\1\2", metin) # satır sonu tiresi: "Karar-\nname" -> "Kararname"
    metin = re.sub(r"[ \t]+", " ", metin) # çoklu boşluk
    metin = re.sub(r" *\n *", "\n", metin) # satır başı/sonu boşlukları
    metin = re.sub(r"\n{3,}", "\n\n", metin) # en fazla bir boş satır

    return metin.strip()


def document_text(doc: fitz.Document) -> tuple[str, list[int]]:
    """Tüm belgenin temiz metni ve her sayfanın metin içindeki başlangıç konumu."""
    min_boyut = body_font_size(doc) - 0.5
    sayfalar = [clean_text(page_text(s, min_boyut)) + "\n\n" for s in doc]
    baslangiclar, konum = [], 0
    for s in sayfalar:
        baslangiclar.append(konum)
        konum += len(s)

    metin = "".join(sayfalar)

    if m := EK_BOLUM_RE.search(metin):
        metin = metin[:m.start()]

    return metin, baslangiclar


def article_type(on_ek: str | None) -> str:
    on_ek = (on_ek or "").strip().lower()
    if not on_ek:
        return "asil"
    if on_ek.startswith("ek") and "ge" in on_ek:
        return "ek_gecici"
    return "ek" if on_ek.startswith("ek") else "gecici"


def looks_like_heading(satir: str) -> bool:
    """Madde adı veya bölüm başlığı olabilecek kısa bir satır mı?"""
    s = satir.strip()
    return (
        0 < len(s) <= 80
        and not s.endswith((".", ";", ","))
        and not s[0].islower()
        and not re.match(r"^(\(|[a-zçğıöşü]\)|\d+[.)]|-)", s)
    )


def split_trailing_heading(parca: str) -> tuple[str, str]:
    """Bir maddenin sonuna yapışmış başlık satırlarını ayırır."""
    satirlar = parca.rstrip().split("\n")
    basliklar = []
    while len(satirlar) > 1 and len(basliklar) < 4 and looks_like_heading(satirlar[-1]):
        basliklar.insert(0, satirlar.pop().strip())
    if not basliklar:
        return parca.rstrip(), ""

    onceki = satirlar[-1].rstrip()
    if onceki and not onceki.endswith((".", ":", ")", ";")):
        return parca.rstrip(), ""
    madde_adi = basliklar[-1].rstrip(":").strip()
    if re.search(r"(KISIM|BÖLÜM)$", madde_adi): # "İKİNCİ BÖLÜM" madde adı değildir
        madde_adi = ""
    return "\n".join(satirlar).rstrip(), madde_adi


def is_repealed(metin: str) -> bool:
    """Madde tamamen yürürlükten kalkmış mı? (Başlık ve parantezli notlar çıkınca metin kalmıyorsa)"""
    govde = MADDE_RE.sub("", metin, count=1)
    sade = re.sub(r"\([^)]*\)", "", govde).strip()
    return "Mülga" in govde[:300] and len(sade) < 15


def split_articles(belge: str, metin: str, sayfa_baslangiclari: list[int]) -> list[Madde]:
    eslesmeler = list(MADDE_RE.finditer(metin))
    maddeler = []
    baslik = ""
    for i, m in enumerate(eslesmeler):
        bitis = eslesmeler[i + 1].start() if i + 1 < len(eslesmeler) else len(metin)
        govde, sonraki_baslik = split_trailing_heading(metin[m.start():bitis])
        if y := YURUTME_RE.search(govde):
            govde, sonraki_baslik = govde[:y.end()], ""
        maddeler.append(Madde(
            belge=belge,
            tur=article_type(m.group("tur")),
            no=int(m.group("no")),
            baslik=baslik,
            metin=govde,
            sayfa=bisect.bisect_right(sayfa_baslangiclari, m.start()),
            mulga=is_repealed(govde),
        ))
        baslik = sonraki_baslik
    return maddeler


def parse_pdf(yol) -> tuple[dict, list[Madde]]:
    doc = fitz.open(yol)
    metin, sayfa_baslangiclari = document_text(doc)
    ad, kisa_ad = config.MEVZUAT_ADLARI.get(yol.stem, (yol.stem, yol.stem))
    bilgi = {"belge": yol.stem, "ad": ad, "kisa_ad": kisa_ad, "sayfa": len(doc)}
    return bilgi, split_articles(yol.stem, metin, sayfa_baslangiclari)


def numbering_issues(maddeler: list[Madde]) -> dict:
    """Her madde türünde atlanan veya tekrarlanan numaraları bulur."""
    sorunlar = {}
    for tur in ("asil", "ek", "gecici", "ek_gecici"):
        nolar = [m.no for m in maddeler if m.tur == tur]
        if not nolar:
            continue
        eksik = sorted(set(range(1, max(nolar) + 1)) - set(nolar))
        tekrar = sorted(n for n, adet in Counter(nolar).items() if adet > 1)
        if eksik or tekrar:
            sorunlar[tur] = {"eksik": eksik, "tekrar": tekrar}
    return sorunlar


def main():
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    cikti = config.PROCESSED_DIR / "mevzuat_maddeler.jsonl"
    toplam = 0
    with open(cikti, "w", encoding="utf-8") as f:
        for yol in sorted(config.MEVZUAT_DIR.glob("*.pdf")):
            bilgi, maddeler = parse_pdf(yol)
            sayim = Counter(m.tur for m in maddeler)
            mulga = sum(m.mulga for m in maddeler)
            print(f"{bilgi['kisa_ad']:30} {bilgi['sayfa']:3} sayfa | asıl {sayim['asil']:3}  ek {sayim['ek']:2}  "
                  f"geçici {sayim['gecici']:2}  ek geçici {sayim['ek_gecici']:2} | mülga {mulga:3} | "
                  f"sorun: {numbering_issues(maddeler) or '-'}")
            for m in maddeler:
                kayit = {**asdict(m), "belge_adi": bilgi["ad"], "kisa_ad": bilgi["kisa_ad"]}
                f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
            toplam += len(maddeler)
    print(f"\nToplam {toplam} madde -> {cikti}")


if __name__ == "__main__":
    main()