import re

STEM_LEN = 5

STOPWORDS = {
    "ve", "veya", "ile", "ya", "da", "de", "ki", "mi", "mı", "mu", "mü",
    "bir", "bu", "şu", "o", "her", "için", "gibi", "kadar", "daha", "en",
    "olan", "olarak", "ise", "ancak", "ne", "nasıl", "hangi", "kaç", "midir",
    "mıdır", "nedir", "var", "yok", "göre", "üzere", "sonra", "önce",
}

TOKEN_RE = re.compile(r"\w+")


def turkish_lower(metin: str) -> str:
    return metin.replace("I", "ı").replace("İ", "i").lower()


def bm25_tokens(metin: str) -> list[str]:
    kelimeler = TOKEN_RE.findall(turkish_lower(metin))
    return [k[:STEM_LEN] for k in kelimeler
            if k not in STOPWORDS and (len(k) > 1 or k.isdigit())]
