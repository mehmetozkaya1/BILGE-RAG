"""Cevap başına güvenilirlik skoru (0-100): cevap, atıf verdiği kaynaktan ne kadar doğrulanabiliyor?

Ölçütler (ağırlıklı ortalama; ölçülemeyen ölçüt hesaba katılmaz):
  doğrulama  modelin alıntısı, atıf verilen madde metninde geçiyor mu
  ilgi       sorunun kelimeleri alıntıda / atıf verilen maddede var mı
  dayanak    cevabın kelimeleri alıntıdan / maddeden mi geliyor
  eminlik    model cevabı yazarken kararlı mı (token olasılıkları)
Sayı kontrolü çarpandır: cevaptaki sayı atıf verilen maddede yoksa skor düşer.
Skor doğruluk garantisi değildir; cevabın kaynakla örtüşmesini ölçer.
"""
import math
import re
from difflib import SequenceMatcher

from src.index.text_norm import bm25_tokens, turkish_lower
from src.rag.prompt import RET_CEVAP

ESIK_YUKSEK = 70
ESIK_ORTA = 45
AGIRLIKLAR = {"dogrulama": 0.35, "ilgi": 0.15, "dayanak": 0.25, "eminlik": 0.15}
SAYI_TABANI = 0.55          # cevaptaki sayıların hiçbiri kaynakta yoksa skorun %55'i kalır
SAYISIZ_CARPANI = 0.7       # soru sayı/süre soruyor ama cevapta sayı yok
CEKINCE_CARPANI = 0.85
SINIR_CARPANI = 0.9
ATIFSIZ_TAVAN = 0.4

HARFLER = "abcdefghij"
ATIF_RE = re.compile(r"\[\d+\]")
CEKINCE_RE = re.compile(r"kesin (bir )?(cevap|bilgi)|mümkün değil|genellikle|muhtemelen|olabilir|sanırım|"
                        r"bazı durumlarda|belirtilmemiş|açık değil|net değil", re.IGNORECASE)
SAYI_SORUSU_RE = re.compile(r"\bkaç|ne kadar|sınır|süre|miktar|tutar|oran", re.IGNORECASE)
# Miktar olmayan sayılar kontrol dışı: belge/form kodları (ÖKK-PR-01, TZ-04, GOÖ3) ve madde göndermeleri
KOD_RE = re.compile(r"\w+-\s?\d+|\b[A-ZÇĞİÖŞÜ]{2,}\s?\d+")
MADDE_RE = re.compile(r"\d+\s*\.?\s*['’]?\s*(?:inci|ıncı|üncü|uncu|nci|ncı|ncü|ncu)?\s*madde\w*|madde\s*\d+",
                      re.IGNORECASE)
RET_RE = re.compile(r"bulunm(uyor|amaktadır)|yer almıyor|bahsedilm", re.IGNORECASE)
SAYI_KELIMELERI = {"iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
                   "on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70,
                   "seksen": 80, "doksan": 90, "yüz": 100}


def clip(x: float) -> float:
    return max(0.0, min(1.0, x))


def squash(metin: str) -> str:
    # Model alıntıda boşluk ve noktalama atlayabiliyor: yalnız harf ve rakam karşılaştır
    return re.sub(r"\W", "", turkish_lower(metin))


def quote_support(alinti: str, kaynak: str) -> float | None:
    a = squash(ATIF_RE.sub("", alinti))
    if len(a) < 8:
        return None
    bloklar = SequenceMatcher(None, a, squash(kaynak), autojunk=False).get_matching_blocks()
    return sum(b.size for b in bloklar if b.size >= 5) / len(a)


def content_words(metin: str) -> list[str]:
    return [t for t in bm25_tokens(ATIF_RE.sub("", metin)) if not t.isdigit()]


def word_share(metin: str, kaynak: str) -> float | None:
    kelimeler = content_words(metin)
    if not kelimeler:
        return None
    izinli = set(content_words(kaynak))
    return sum(t in izinli for t in kelimeler) / len(kelimeler)


def answer_numbers(cevap: str) -> list[str]:
    cevap = MADDE_RE.sub(" ", KOD_RE.sub(" ", ATIF_RE.sub("", cevap)))
    sayilar = re.findall(r"\d+", cevap)
    sayilar += [k for k in re.findall(r"\w+", turkish_lower(cevap)) if k in SAYI_KELIMELERI and k != "on"]
    return list(dict.fromkeys(sayilar))


def number_in(sayi: str, kaynak: str) -> bool:
    kaynak = turkish_lower(kaynak)
    rakamlar = set(re.findall(r"\d+", kaynak))
    kelimeler = set(re.findall(r"\w+", kaynak))
    if sayi.isdigit():
        return sayi in rakamlar or any(k in kelimeler for k, v in SAYI_KELIMELERI.items() if str(v) == sayi)
    return sayi in kelimeler or str(SAYI_KELIMELERI[sayi]) in rakamlar


def certainty(olasiliklar: list[tuple[str, float]]) -> float | None:
    # Yalnız "Cevap:" sonrasındaki tokenlar: olasılığı en az %50 olanların payı
    metin, cevap_lp = "", []
    for token, logprob in olasiliklar:
        if "Cevap:" in metin:
            cevap_lp.append(logprob)
        metin += token
    lp = cevap_lp or [logprob for _, logprob in olasiliklar]
    if not lp:
        return None
    return sum(math.exp(x) >= 0.5 for x in lp) / len(lp)


def letters(nolar) -> str:
    return ", ".join(f"({HARFLER[n - 1]})" for n in nolar)


def source_text(parca: dict) -> str:
    # Kanun numarası ve madde no çoğu zaman metinde değil, belgenin adında/konumunda geçer
    ust = " ".join(str(parca.get(k, "")) for k in ("belge_adi", "kisa_ad", "konum", "baslik"))
    return ust + "\n" + parca["metin"]


def number_notes(eksik: list[str], parcalar: list[dict], atiflar: list[int]) -> str:
    liste = ", ".join(f"“{s}”" for s in eksik)
    cumle = f"Cevaptaki {liste} atıf verilen maddede geçmiyor"
    baskasinda = [any(no not in atiflar and number_in(s, source_text(p)) for no, p in enumerate(parcalar, 1))
                  for s in eksik]
    if all(baskasinda):
        return cumle + "; getirilen başka bir belgede geçiyor, atıf yanlış maddeye yapılmış olabilir."
    if not any(baskasinda):
        return cumle + " ve getirilen hiçbir belgede yok."
    return cumle + "."


def level_of(puan: int) -> tuple[str, str]:
    if puan >= ESIK_YUKSEK:
        return "yuksek", "Yüksek"
    if puan >= ESIK_ORTA:
        return "orta", "Orta"
    return "dusuk", "Düşük"


def percent(x: float | None) -> int | None:
    return None if x is None else round(100 * x)


def score_answer(soru: str, cevap: str, alinti: str, atiflar: list[int], parcalar: list[dict],
                 olasiliklar: list[tuple[str, float]], durma: str) -> dict:
    if cevap == RET_CEVAP or RET_RE.search(cevap):
        return {"puan": None, "seviye": "yok", "etiket": "Kaynakta yok", "olcutler": [],
                "notlar": ["Model, bulunan belgelerde bu sorunun cevabı olmadığını söyledi."]}

    alinti = "" if alinti in ("", "Yok") else alinti
    secilen = [parcalar[i - 1] for i in atiflar] or parcalar[:1]
    kaynak = "\n".join(source_text(p) for p in secilen)

    ham = {
        "dogrulama": quote_support(alinti, kaynak) if alinti else None,
        "ilgi": word_share(soru, kaynak),
        "dayanak": word_share(cevap, kaynak + "\n" + soru),
        "eminlik": certainty(olasiliklar),
    }
    olcekli = {
        "dogrulama": lambda v: clip((v - 0.3) / 0.6),
        "ilgi": lambda v: clip(v / 0.8),
        "dayanak": lambda v: clip((v - 0.2) / 0.6),
        "eminlik": lambda v: clip(v / 0.8),
    }
    degerler = {k: olcekli[k](v) for k, v in ham.items() if v is not None}
    p = sum(AGIRLIKLAR[k] * v for k, v in degerler.items()) / sum(AGIRLIKLAR[k] for k in degerler)

    notlar = []
    sayilar = answer_numbers(cevap)
    sayi_payi = None
    if sayilar:
        eksik = [s for s in sayilar if not number_in(s, kaynak)]
        sayi_payi = 1 - len(eksik) / len(sayilar)
        p *= SAYI_TABANI + (1 - SAYI_TABANI) * sayi_payi
        if eksik:
            notlar.append(number_notes(eksik, parcalar, atiflar))
    elif SAYI_SORUSU_RE.search(soru):
        p *= SAYISIZ_CARPANI
        notlar.append("Soru bir sayı ya da süre soruyor, cevapta sayı yok.")

    if alinti and ham["dogrulama"] is not None and ham["dogrulama"] < 0.5:
        eslesmeler = [(quote_support(alinti, source_text(parca)) or 0.0, no) for no, parca in enumerate(parcalar, 1)]
        oran, no = max(eslesmeler)
        if oran >= 0.8 and no not in atiflar:
            notlar.append(f"Alıntı {letters([no])} belgesinden alınmış, ama cevap başka belgeye atıf yapıyor.")
        else:
            notlar.append("Alıntı, atıf verilen madde metniyle tam örtüşmüyor.")
    if ham["dogrulama"] is None:
        notlar.append("Model alıntı yapmadı; cevap doğrudan madde metniyle karşılaştırıldı.")
    if ham["dayanak"] is not None and ham["dayanak"] < 0.45:
        notlar.append("Cevaptaki ifadelerin çoğu atıf verilen maddede geçmiyor.")
    if ham["ilgi"] is not None and ham["ilgi"] < 0.4:
        notlar.append("Atıf verilen madde, sorudaki kavramların çoğunu içermiyor.")
    if ham["eminlik"] is not None and ham["eminlik"] < 0.3:
        notlar.append("Model cevabı yazarken kararsızdı.")
    if CEKINCE_RE.search(cevap):
        p *= CEKINCE_CARPANI
        notlar.append("Cevapta çekinceli ifade var.")
    if durma == "limit":
        p *= SINIR_CARPANI
        notlar.append("Cevap uzunluk sınırında kesildi.")
    if not atiflar:
        p = min(p, ATIFSIZ_TAVAN)
        notlar.append("Cevapta geçerli bir kaynak atfı yok.")

    puan = round(100 * p)
    seviye, etiket = level_of(puan)
    return {
        "puan": puan,
        "seviye": seviye,
        "etiket": etiket,
        "olcutler": [
            {"ad": "Alıntı maddede geçiyor", "deger": percent(ham["dogrulama"]), "bos": "alıntı yok"},
            {"ad": "Sayılar kaynakla tutuyor", "deger": percent(sayi_payi), "bos": "cevapta sayı yok"},
            {"ad": "Cevap kaynağa dayanıyor", "deger": percent(ham["dayanak"]), "bos": "ölçülemedi"},
            {"ad": "Kaynak soruyla ilgili", "deger": percent(ham["ilgi"]), "bos": "ölçülemedi"},
            {"ad": "Model eminliği", "deger": percent(ham["eminlik"]), "bos": "ölçülemedi"},
        ],
        "notlar": notlar,
    }


def unverifiable() -> dict:
    return {"puan": None, "seviye": "belgesiz", "etiket": "Doğrulanamaz", "olcutler": [],
            "notlar": ["Belgesiz modda cevap hiçbir kurum belgesine dayanmıyor."]}
