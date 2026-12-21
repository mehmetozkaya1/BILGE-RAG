import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent # src\config.py
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
MEVZUAT_DIR = DATA_DIR / "mevzuat"
IC_BELGE_DIR = DATA_DIR / "ic_belgeler"
PROCESSED_DIR = DATA_DIR / "processed"

INDEX_DIR = ROOT / "index"
CHROMA_DIR = INDEX_DIR / "chroma"
BM25_PATH = INDEX_DIR / "bm25.pkl"
COLLECTION = "okk_belgeler"
LLM_SERVER_URL = "http://127.0.0.1:8080"

LLM_CTX = 6144
# Arama modeli işlemcide çalışırken kullanacağı çekirdek sayısı (laptop ısısı için düşük tutuldu)
CPU_THREADS = int(os.getenv("BILGE_CPU_THREADS", "2"))
LOG_DIR = ROOT / "logs"

MEVZUAT_ADLARI = {
    "657_devlet_memurlari_kanunu": ("657 sayılı Devlet Memurları Kanunu", "657 s. DMK"),
    "hastalik_raporlari_ve_refakat_izni_yonetmeligi": (
        "Hastalık Raporları ile Hastalık ve Refakat İzni Yönetmeliği", "Hastalık ve Refakat İzni Yön."),
    "6245_harcirah_kanunu": ("6245 sayılı Harcırah Kanunu", "6245 s. Harcırah K."),
    "resmi_yazisma_yonetmeligi": (
        "Resmî Yazışmalarda Uygulanacak Usul ve Esaslar Hakkında Yönetmelik", "Resmî Yazışma Yön."),
    "etik_davranis_ilkeleri_yonetmeligi": (
        "Kamu Görevlileri Etik Davranış İlkeleri ile Başvuru Usul ve Esasları Hakkında Yönetmelik",
        "Etik Davranış İlkeleri Yön."),
    "4982_bilgi_edinme_hakki_kanunu": ("4982 sayılı Bilgi Edinme Hakkı Kanunu", "4982 s. Bilgi Edinme K."),
    "3071_dilekce_hakki_kanunu": ("3071 sayılı Dilekçe Hakkının Kullanılmasına Dair Kanun", "3071 s. Dilekçe K."),
    "6698_kvkk": ("6698 sayılı Kişisel Verilerin Korunması Kanunu", "6698 s. KVKK"),
    "4734_kamu_ihale_kanunu": ("4734 sayılı Kamu İhale Kanunu", "4734 s. KİK"),
    "5018_kamu_mali_yonetimi_ve_kontrol_kanunu": (
        "5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu", "5018 s. KMYKK"),
}

LLM_HF_ID = "BILGEM-AI/Bilge-9B-base" 
EMBED_HF_ID = "BILGEM-AI/Bilge-embedding-1B"
EMBED_REVISION = "fe80faa4a8fbf0844916e9e6933da7984f9ec229"