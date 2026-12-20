import sys

from src.index.text_norm import turkish_lower
from src.llm import client
from src.rag.pipeline import RagPipeline

RET = ["bulunmuyor", "bulunmamaktadır", "yer almıyor", "yer almamaktadır", "bilgi yok",
       "bahsedilmiyor", "bahsedilmemektedir"]

TESTLER = [
    ("Yıllık izin süresi kaç gündür?", ("657_", "OKK-"), [["yirmi", "20"], ["otuz", "30"]]),
    ("Haftada kaç gün evden çalışabilirim?", ("OKK-",), [["iki", "2"]]),
    ("Refakat izni en fazla ne kadar süre verilebilir?", ("657_", "hastalik_", "OKK-"),
     [["altı ay", "6 ay", "üç ay", "3 ay"]]),
    ("Annem hastanede yatıyor, ona bakmak için işten izin alabilir miyim?", ("657_", "hastalik_", "OKK-"),
     [["refakat", "evet"]]),
    ("Bebeğim doğdu, kaç gün izin hakkım var?", ("657_",), [["on gün", "10 gün", "hafta"]]),
    ("Bilgi edinme başvurusuna kaç gün içinde cevap verilir?", ("4982_", "OKK-PR-02"),
     [["on beş", "onbeş", "15"]]),
    ("Dilekçeye ne kadar sürede cevap verilmelidir?", ("3071_", "OKK-PR-02"), [["otuz", "30"]]),
    ("EBYS'ye eklenebilecek dosya boyutu sınırı nedir?", ("OKK-PR-02",), [["20 mb", "yirmi"]]),
    ("Kişisel veriler hangi durumlarda açık rıza olmadan işlenebilir?", ("6698_",),
     [["kanunlarda", "sözleşme", "hukuki yükümlülü", "alenileştir"]]),
    ("Kamu görevlisi hediye kabul edebilir mi?", ("etik_", "657_"),
     [["alamaz", "almaması", "yasak", "edemez", "hayır"]]),
    ("Resmî yazılarda tarih nasıl yazılır?", ("resmi_yazisma",),
     [["gün, ay, yıl", "gün ay yıl", "01.09.2019", "iki haneli", "nokta"]]),
    ("Açık ihale usulü nedir?", ("4734_",), [["bütün istekli", "tüm istekli"]]),
    ("Harcama yetkilisi kimdir?", ("5018_",), [["en üst yönetici"]]),
    ("Görevden döndüm, yolluğumu nasıl alırım?", ("OKK-",), [["on iş günü", "10 iş günü"], ["gö-03"]]),
    ("Kurum dizüstü bilgisayarım çalındı, ne yapmalıyım?", ("OKK-",), [["4300", "some"]]),
    ("USB bellek kullanabilir miyim?", ("OKK-",), [["kullanılamaz", "kullanamaz", "hayır"], ["bg-03"]]),
    ("Kurumda fotokopi kartı nasıl alınır?", (), [RET]),
    ("Personel spor salonu hafta sonu kaçta açılıyor?", (), [RET]),
]


def has_facts(cevap: str, gruplar: list[list[str]]) -> bool:
    metin = turkish_lower(cevap)
    return all(any(turkish_lower(s) in metin for s in grup) for grup in gruplar)


def main():
    use_rag = "--no-rag" not in sys.argv
    if not client.health():
        print("Sunucuya ulaşılamadı (scripts\\start_server.bat açık mı?)")
        return

    pipeline = RagPipeline()
    dogru_cevap = dogru_atif = 0
    for soru, kaynaklar, gruplar in TESTLER:
        k = pipeline.answer(soru, use_rag=use_rag)
        cevap_ok = has_facts(k["cevap"], gruplar)
        atif = [s["chunk_id"] for s in k["kaynaklar"] if s["atif"]]
        atif_ok = (not atif) if not kaynaklar else any(a.startswith(kaynaklar) for a in atif)
        dogru_cevap += cevap_ok
        dogru_atif += atif_ok

        print(f"{'✔' if cevap_ok else '✘'} {soru}")
        print(f"  Cevap: {k['cevap']}")
        if use_rag:
            print(f"  Atıf : {'✔' if atif_ok else '✘'} {atif or '-'}")
        print(f"  [{k['prompt_token']} prompt tk, {k['uretilen_token']} tk, durma: {k['durma']} | " f"arama {k['sure_arama']} sn, üretim {k['sure_uretim']} sn]\n")

    n = len(TESTLER)
    print(f"Doğru cevap: {dogru_cevap}/{n}" + (f" | doğru atıf: {dogru_atif}/{n}" if use_rag else "")
          + f" | mod: {'RAG' if use_rag else 'RAG kapalı'}")


if __name__ == "__main__":
    main()