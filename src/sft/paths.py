"""Eğitim verisi üretimi için src.config yollarını eğitim korpusuna yönlendirir.

Diğer src modüllerinden ÖNCE import edilmeli: indeksleme ve arama kodu yolları config üzerinden okur.
"""
import shutil

from src import config

GERCEK_PROCESSED = config.PROCESSED_DIR  # projenin asıl processed klasörü; mevzuat buradan alınır
EGITIM_DIR = config.DATA_DIR / "egitim"
TEST_SETI = config.DATA_DIR / "eval" / "test_seti.jsonl"
CIKTI_DIR = EGITIM_DIR / "sft"  # üretilen SFT verisi buraya yazılacak

config.IC_BELGE_DIR = EGITIM_DIR / "oka_belgeler"
config.PROCESSED_DIR = EGITIM_DIR / "processed"
config.INDEX_DIR = config.ROOT / "index" / "egitim"
config.CHROMA_DIR = config.INDEX_DIR / "chroma"
config.BM25_PATH = config.INDEX_DIR / "bm25.pkl"
config.LOG_DIR = config.ROOT / "logs" / "sft"
config.COLLECTION = "egitim_belgeler"

config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy(GERCEK_PROCESSED / "mevzuat_maddeler.jsonl", config.PROCESSED_DIR / "mevzuat_maddeler.jsonl")
