"""
고급 제주도 챗봇 설정 파일
"""

import os
from pathlib import Path
from typing import Optional

# 프로젝트 루트 디렉토리
PROJECT_ROOT = Path(__file__).parent.parent

# API 키 설정
UPSTAGE_API_KEY = os.getenv("UPSTAGE_API_KEY", "up_4jNjJPTU6IcWX6Vf7cjbykxMMl0Bv")

# 모델 설정
EMBEDDING_MODEL = "solar-embedding-1-large"
CHAT_MODEL = "solar-pro"

# ChromaDB 설정
CHROMA_DB_PATH = PROJECT_ROOT / "data" / "vector_store"
COLLECTION_NAME = "jeju_travel_optimized"

# 청킹 설정
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
MIN_CHUNK_SIZE = 100

# 검색 설정
DEFAULT_TOP_K = 10
MMR_DIVERSITY_SCORE = 0.3
SEARCH_TYPE = "mmr"  # similarity, mmr, similarity_score_threshold

# 데이터 경로
RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_PATH = PROJECT_ROOT / "data" / "processed"

# 로깅 설정
LOG_LEVEL = "INFO"
LOG_FILE = PROJECT_ROOT / "logs" / "chatbot.log"

# FastAPI 설정
API_HOST = "0.0.0.0"
API_PORT = 8002
API_RELOAD = True

class Config:
    """설정 클래스"""
    
    # API Keys
    upstage_api_key: str = UPSTAGE_API_KEY
    
    # Models
    embedding_model: str = EMBEDDING_MODEL
    chat_model: str = CHAT_MODEL
    
    # Database
    chroma_db_path: Path = CHROMA_DB_PATH
    collection_name: str = COLLECTION_NAME
    
    # Chunking
    chunk_size: int = CHUNK_SIZE
    chunk_overlap: int = CHUNK_OVERLAP
    min_chunk_size: int = MIN_CHUNK_SIZE
    
    # Search
    top_k: int = DEFAULT_TOP_K
    mmr_diversity: float = MMR_DIVERSITY_SCORE
    search_type: str = SEARCH_TYPE
    
    # Paths
    raw_data_path: Path = RAW_DATA_PATH
    processed_data_path: Path = PROCESSED_DATA_PATH
    
    # Logging
    log_level: str = LOG_LEVEL
    
    # API Settings
    api_host: str = API_HOST
    api_port: int = API_PORT
    api_reload: bool = API_RELOAD
    
    def __post_init__(self):
        """디렉토리 생성"""
        self.chroma_db_path.mkdir(parents=True, exist_ok=True)
        self.processed_data_path.mkdir(parents=True, exist_ok=True)
        
        if hasattr(self, 'log_file'):
            self.log_file.parent.mkdir(parents=True, exist_ok=True)

# 전역 설정 인스턴스
config = Config() 