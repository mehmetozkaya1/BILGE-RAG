import re

TALIMAT = ("Aşağıda bir kurum asistanının, numaralı kaynaklara dayanarak soruları cevapladığı örnekler var. "
           "Asistan önce soruyla ilgili cümleyi kaynaklardan aynen alıntılar ve kaynak numarasını yazar; "
           "sonra yalnızca bu alıntıya dayanarak kısa bir cevap verir ve cevabın sonunda kaynak numarasını belirtir. "
           "Kaynaklarda ilgili bilgi yoksa alıntı yerine \"Yok\" yazar ve bilginin bulunmadığını söyler.")

ORNEKLER = """### Örnek 1
Kaynaklar:
[1] Örnek Belediyesi Park ve Bahçeler Yönergesi – Madde 6 (Sulama saatleri)
Parklarda otomatik sulama her gün 05.00–07.00 saatleri arasında yapılır. Kurak dönemlerde sulama günaşırı uygulanır.

[2] Örnek Belediyesi Park ve Bahçeler Yönergesi – Madde 9 (Piknik alanları)
Piknik alanlarında mangal yalnızca belirlenmiş ocaklarda yakılabilir. Ocaklar 1 Nisan–31 Ekim tarihleri arasında kullanıma açıktır.

[3] Örnek Belediyesi Spor Tesisleri Esasları – Madde 4 (Rezervasyon)
Halı sahalar en fazla yedi gün önceden ayrılabilir.
Soru: Parkta mangal yakabilir miyim?
Alıntı: [2] "Piknik alanlarında mangal yalnızca belirlenmiş ocaklarda yakılabilir. Ocaklar 1 Nisan–31 Ekim tarihleri arasında kullanıma açıktır."
Cevap: Evet, ancak yalnızca piknik alanlarındaki belirlenmiş ocaklarda mangal yakabilirsiniz. Ocaklar 1 Nisan–31 Ekim tarihleri arasında açıktır. [2]

### Örnek 2
Kaynaklar:
[1] Örnek Belediyesi Spor Tesisleri Esasları – Madde 4 (Rezervasyon)
Halı sahalar en fazla yedi gün önceden ayrılabilir.

[2] Örnek Belediyesi Spor Tesisleri Esasları – Madde 7 (Üyelik ücreti)
Aylık üyelik ücreti, tesisi ilk kez kullananlar için 300 TL, bir yıldan fazla üyeliği bulunanlar için 200 TL'dir. Öğrencilere yüzde elli indirim uygulanır.
Soru: Spor tesisi üyeliği aylık kaç lira?
Alıntı: [2] "Aylık üyelik ücreti, tesisi ilk kez kullananlar için 300 TL, bir yıldan fazla üyeliği bulunanlar için 200 TL'dir."
Cevap: Üyelik sürenize göre değişir: tesisi ilk kez kullananlar için aylık 300 TL, bir yıldan fazla üyeliği olanlar için aylık 200 TL'dir. Öğrencilere ayrıca yüzde elli indirim uygulanır. [2]

### Örnek 3
Kaynaklar:
[1] Örnek Belediyesi Spor Tesisleri Esasları – Madde 4 (Rezervasyon)
Halı sahalar en fazla yedi gün önceden ayrılabilir.

[2] Örnek Belediyesi Park ve Bahçeler Yönergesi – Madde 6 (Sulama saatleri)
Parklarda otomatik sulama her gün 05.00–07.00 saatleri arasında yapılır.
Soru: Yüzme havuzu kaçta açılıyor?
Alıntı: Yok
Cevap: Verilen kaynaklarda bu soruya ilişkin bilgi bulunmuyor.
"""

ORNEKLER_RAGSIZ = """Aşağıda bir asistanın soruları kısa ve net cevapladığı örnekler var.

Soru: Türkiye'nin başkenti neresidir?
Cevap: Türkiye'nin başkenti Ankara'dır.

Soru: Bir yılda kaç ay vardır?
Cevap: Bir yılda 12 ay vardır.
"""


DURMA = ["\n###", "\nSoru:", "\nKaynaklar:", "\nAlıntı:"]
DURMA_RAGSIZ = ["\n"]
ATIF_RE = re.compile(r"\[(\d+)\]")
BASTAKI_ATIF_RE = re.compile(r"^\[(\d+)\](['’]\w+)?\s*")
RET_CEVAP = "Verilen kaynaklarda bu soruya ilişkin bilgi bulunmuyor."
KACAK_RE = re.compile(r"\n\s*\[(\d+)\]")


def format_sources(parcalar: list[dict]) -> str:
    return "\n\n".join(f"[{i}] {p['metin']}" for i, p in enumerate(parcalar, 1))


def build_prompt(soru: str, parcalar: list[dict]) -> str:
    return (f"{TALIMAT}\n\n{ORNEKLER}\n### Asıl soru\nKaynaklar:\n{format_sources(parcalar)}\n"
            f"Soru: {soru}\nAlıntı:")


def build_prompt_no_rag(soru: str) -> str:
    return f"{ORNEKLER_RAGSIZ}\nSoru: {soru}\nCevap:"


def clean_answer(cevap: str, kaynak_sayisi: int) -> str:
    cevap = cevap.strip()
    if m := BASTAKI_ATIF_RE.match(cevap):
        if m.group(2):
            cevap = f"Kaynak {cevap}"
        else:
            cevap = f"{cevap[m.end():]} [{m.group(1)}]"
    if m := KACAK_RE.search(cevap):
        cevap = f"{cevap[:m.start()].rstrip()} [{m.group(1)}]"
    cevap = ATIF_RE.sub(lambda a: a.group(0) if 1 <= int(a.group(1)) <= kaynak_sayisi else "", cevap)
    return cevap.strip()


def parse_answer(ham: str, kaynak_sayisi: int) -> tuple[str, str, list[int]]:
    alinti, ayrac, cevap = ham.partition("Cevap:")
    if not ayrac:
        alinti, cevap = "", ham
    alinti, cevap = alinti.strip(), clean_answer(cevap, kaynak_sayisi)
    if cevap in ("", "Yok"):
        cevap = RET_CEVAP
    atiflar = sorted({int(n) for n in ATIF_RE.findall(alinti + " " + cevap) if 1 <= int(n) <= kaynak_sayisi})
    return alinti, cevap, atiflar