"""
임베딩 관리자 - 일관된 임베딩 모델 사용과 성능 최적화
"""

import hashlib
import json
from pathlib import Path
from typing import List, Optional, Union
from functools import lru_cache

from langchain_upstage import UpstageEmbeddings
from loguru import logger

from utils.config import config


class EmbeddingManager:
    """고급 임베딩 관리자"""
    
    def __init__(self, cache_dir: Optional[Path] = None):
        """
        Args:
            cache_dir: 임베딩 캐시 디렉토리
        """
        self.embedding_model = UpstageEmbeddings(
            api_key=config.upstage_api_key,
            model=config.embedding_model
        )
        
        self.cache_dir = cache_dir or (config.processed_data_path / "embedding_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"임베딩 모델 초기화: {config.embedding_model}")
        logger.info(f"캐시 디렉토리: {self.cache_dir}")
    
    def _get_cache_key(self, text: Union[str, List[str]]) -> str:
        """텍스트에 대한 캐시 키 생성"""
        if isinstance(text, list):
            content = json.dumps(text, sort_keys=True, ensure_ascii=False)
        else:
            content = text
            
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    def _load_from_cache(self, cache_key: str) -> Optional[List[List[float]]]:
        """캐시에서 임베딩 로드"""
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        if cache_file.exists():
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"캐시 로드 실패: {e}")
                
        return None
    
    def _save_to_cache(self, cache_key: str, embeddings: List[List[float]]):
        """임베딩을 캐시에 저장"""
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(embeddings, f)
        except Exception as e:
            logger.warning(f"캐시 저장 실패: {e}")
    
    def embed_documents(self, texts: List[str], use_cache: bool = True) -> List[List[float]]:
        """
        문서들을 임베딩
        
        Args:
            texts: 임베딩할 텍스트 리스트
            use_cache: 캐시 사용 여부
            
        Returns:
            임베딩 벡터 리스트
        """
        if not texts:
            return []
        
        # 캐시 확인
        if use_cache:
            cache_key = self._get_cache_key(texts)
            cached_embeddings = self._load_from_cache(cache_key)
            
            if cached_embeddings is not None:
                logger.info(f"캐시에서 임베딩 로드: {len(texts)}개 문서")
                return cached_embeddings
        
        # 배치 처리로 임베딩 생성
        logger.info(f"임베딩 생성 중: {len(texts)}개 문서")
        
        try:
            embeddings = self.embedding_model.embed_documents(texts)
            
            # 캐시에 저장
            if use_cache:
                self._save_to_cache(cache_key, embeddings)
            
            logger.info(f"임베딩 생성 완료: {len(embeddings)}개 벡터")
            return embeddings
            
        except Exception as e:
            logger.error(f"임베딩 생성 실패: {e}")
            raise
    
    def embed_query(self, text: str) -> List[float]:
        """
        쿼리 텍스트를 임베딩
        
        Args:
            text: 임베딩할 쿼리 텍스트
            
        Returns:
            임베딩 벡터
        """
        try:
            return self.embedding_model.embed_query(text)
        except Exception as e:
            logger.error(f"쿼리 임베딩 실패: {e}")
            raise
    
    @lru_cache(maxsize=1000)
    def embed_query_cached(self, text: str) -> tuple:
        """
        캐시된 쿼리 임베딩 (LRU 캐시 사용)
        
        Args:
            text: 임베딩할 쿼리 텍스트
            
        Returns:
            임베딩 벡터 (tuple로 변환하여 해시 가능하게 만듦)
        """
        embedding = self.embed_query(text)
        return tuple(embedding)
    
    def get_embedding_dimension(self) -> int:
        """임베딩 차원 반환"""
        try:
            # 테스트 임베딩으로 차원 확인
            test_embedding = self.embed_query("test")
            return len(test_embedding)
        except Exception as e:
            logger.error(f"임베딩 차원 확인 실패: {e}")
            # Solar-embedding-1-large의 기본 차원
            return 4096
    
    def clear_cache(self):
        """캐시 삭제"""
        import shutil
        
        if self.cache_dir.exists():
            shutil.rmtree(self.cache_dir)
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            logger.info("임베딩 캐시 삭제됨")
    
    def get_cache_info(self) -> dict:
        """캐시 정보 반환"""
        if not self.cache_dir.exists():
            return {"cache_files": 0, "cache_size": 0}
            
        cache_files = list(self.cache_dir.glob("*.json"))
        total_size = sum(f.stat().st_size for f in cache_files)
        
        return {
            "cache_files": len(cache_files),
            "cache_size": total_size,
            "cache_size_mb": round(total_size / (1024 * 1024), 2)
        } 