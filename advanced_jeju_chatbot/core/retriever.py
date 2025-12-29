"""
하이브리드 검색 시스템 - MMR, 메타데이터 필터링, 재랭킹 지원
"""

import chromadb
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from core.embeddings import EmbeddingManager
from utils.config import config


@dataclass
class SearchResult:
    """검색 결과"""
    content: str
    metadata: Dict[str, Any]
    score: float
    rank: int


@dataclass 
class SearchQuery:
    """검색 쿼리"""
    text: str
    filters: Dict[str, Any] = None
    top_k: int = None
    search_type: str = None
    
    def __post_init__(self):
        if self.filters is None:
            self.filters = {}
        if self.top_k is None:
            self.top_k = config.top_k
        if self.search_type is None:
            self.search_type = config.search_type


class HybridRetriever:
    """고급 하이브리드 검색 시스템"""
    
    def __init__(self, embedding_manager: EmbeddingManager):
        """
        Args:
            embedding_manager: 임베딩 관리자
        """
        self.embedding_manager = embedding_manager
        self.chroma_client = chromadb.PersistentClient(path=str(config.chroma_db_path))
        self.collection = None
        
        logger.info("하이브리드 검색 시스템 초기화")
    
    def create_collection(self, collection_name: str = None) -> chromadb.Collection:
        """컬렉션 생성 또는 가져오기"""
        collection_name = collection_name or config.collection_name
        
        try:
            # 기존 컬렉션 삭제
            try:
                self.chroma_client.delete_collection(name=collection_name)
                logger.info(f"기존 컬렉션 삭제: {collection_name}")
            except Exception:
                pass
            
            # 새 컬렉션 생성
            self.collection = self.chroma_client.create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"}
            )
            
            logger.info(f"컬렉션 생성 완료: {collection_name}")
            return self.collection
            
        except Exception as e:
            logger.error(f"컬렉션 생성 실패: {e}")
            raise
    
    def get_collection(self, collection_name: str = None) -> chromadb.Collection:
        """기존 컬렉션 가져오기"""
        collection_name = collection_name or config.collection_name
        
        try:
            self.collection = self.chroma_client.get_collection(name=collection_name)
            logger.info(f"컬렉션 로드: {collection_name}")
            return self.collection
            
        except Exception as e:
            logger.error(f"컬렉션 로드 실패: {e}")
            raise
    
    def add_documents(self, chunks: List[Dict[str, Any]], batch_size: int = 100):
        """문서 추가"""
        if not self.collection:
            raise ValueError("컬렉션이 초기화되지 않았습니다.")
        
        logger.info(f"문서 추가 시작: {len(chunks)}개 청크")
        
        # 청크에서 데이터 추출
        documents = []
        metadatas = []
        ids = []
        
        for chunk in chunks:
            documents.append(chunk["content"])
            
            # 메타데이터 전처리 (리스트를 문자열로 변환)
            metadata = chunk["metadata"].copy()
            for key, value in metadata.items():
                if isinstance(value, list):
                    metadata[key] = ", ".join(str(v) for v in value)
            
            metadatas.append(metadata)
            ids.append(chunk["metadata"]["chunk_id"])
        
        # 임베딩 생성
        logger.info("임베딩 생성 중...")
        embeddings = self.embedding_manager.embed_documents(documents)
        
        # 배치로 추가
        for i in range(0, len(documents), batch_size):
            batch_docs = documents[i:i+batch_size]
            batch_metas = metadatas[i:i+batch_size]
            batch_ids = ids[i:i+batch_size]
            batch_embeddings = embeddings[i:i+batch_size]
            
            self.collection.add(
                embeddings=batch_embeddings,
                documents=batch_docs,
                metadatas=batch_metas,
                ids=batch_ids
            )
            
            logger.info(f"배치 {i//batch_size + 1} 추가 완료")
        
        logger.info(f"문서 추가 완료: {len(chunks)}개 청크")
    
    def _build_where_clause(self, filters: Dict[str, Any]) -> Dict[str, Any]:
        """필터를 ChromaDB where 절로 변환"""
        if not filters:
            return {}
        
        where_clause = {}
        
        for key, value in filters.items():
            if isinstance(value, list):
                # 리스트의 경우 $in 연산자 사용
                where_clause[key] = {"$in": value}
            elif isinstance(value, str):
                # 문자열의 경우 포함 검색
                where_clause[key] = {"$eq": value}
            else:
                where_clause[key] = {"$eq": value}
        
        return where_clause
    
    def similarity_search(self, query: SearchQuery) -> List[SearchResult]:
        """유사도 검색"""
        if not self.collection:
            raise ValueError("컬렉션이 초기화되지 않았습니다.")
        
        # 쿼리 임베딩 생성
        query_embedding = self.embedding_manager.embed_query(query.text)
        
        # 필터 처리
        where_clause = self._build_where_clause(query.filters)
        
        # 검색 실행
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=query.top_k,
            where=where_clause if where_clause else None,
            include=['documents', 'metadatas', 'distances']
        )
        
        # 결과 변환
        search_results = []
        for i, (doc, metadata, distance) in enumerate(zip(
            results['documents'][0],
            results['metadatas'][0], 
            results['distances'][0]
        )):
            # 거리를 유사도 점수로 변환 (코사인 거리 -> 유사도)
            similarity_score = 1 - distance
            
            search_results.append(SearchResult(
                content=doc,
                metadata=metadata,
                score=similarity_score,
                rank=i + 1
            ))
        
        return search_results
    
    def mmr_search(self, query: SearchQuery, diversity_score: float = None) -> List[SearchResult]:
        """MMR (Maximal Marginal Relevance) 검색"""
        if not self.collection:
            raise ValueError("컬렉션이 초기화되지 않았습니다.")
        
        diversity_score = diversity_score or config.mmr_diversity
        
        # 더 많은 후보 검색 (MMR을 위해)
        extended_query = SearchQuery(
            text=query.text,
            filters=query.filters,
            top_k=min(query.top_k * 3, 50),  # 3배 많이 검색
            search_type="similarity"
        )
        
        candidates = self.similarity_search(extended_query)
        
        if not candidates:
            return []
        
        # MMR 알고리즘 적용
        selected = []
        remaining = candidates.copy()
        
        # 첫 번째는 가장 관련성이 높은 것 선택
        selected.append(remaining.pop(0))
        
        # 나머지는 MMR 점수로 선택
        while len(selected) < query.top_k and remaining:
            best_idx = 0
            best_mmr_score = -1
            
            for i, candidate in enumerate(remaining):
                # 관련성 점수
                relevance_score = candidate.score
                
                # 다양성 점수 (이미 선택된 것들과의 유사도 최소화)
                max_similarity = max([
                    self._calculate_similarity(candidate.content, selected_doc.content)
                    for selected_doc in selected
                ]) if selected else 0
                
                # MMR 점수 계산
                mmr_score = (1 - diversity_score) * relevance_score - diversity_score * max_similarity
                
                if mmr_score > best_mmr_score:
                    best_mmr_score = mmr_score
                    best_idx = i
            
            selected.append(remaining.pop(best_idx))
        
        # 순위 재조정
        for i, result in enumerate(selected):
            result.rank = i + 1
        
        return selected
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """두 텍스트 간 유사도 계산"""
        try:
            # 간단한 Jaccard 유사도 사용
            words1 = set(text1.split())
            words2 = set(text2.split())
            
            intersection = words1.intersection(words2)
            union = words1.union(words2)
            
            return len(intersection) / len(union) if union else 0.0
            
        except Exception:
            return 0.0
    
    def hybrid_search(self, query: SearchQuery) -> List[SearchResult]:
        """하이브리드 검색 (벡터 + 키워드)"""
        # 벡터 검색
        vector_results = self.similarity_search(query)
        
        # 키워드 기반 필터링 (메타데이터 활용)
        keyword_filtered = self._keyword_filter(vector_results, query.text)
        
        # 카테고리 기반 부스팅
        boosted_results = self._apply_category_boosting(keyword_filtered, query)
        
        return boosted_results[:query.top_k]
    
    def _keyword_filter(self, results: List[SearchResult], query_text: str) -> List[SearchResult]:
        """키워드 기반 필터링"""
        query_keywords = set(query_text.lower().split())
        
        for result in results:
            # 메타데이터에서 키워드 매칭 점수 계산
            content_words = set(result.content.lower().split())
            name_words = set(result.metadata.get('name', '').lower().split())
            tags_words = set(' '.join(result.metadata.get('tags', [])).lower().split())
            
            # 키워드 매칭 점수
            content_match = len(query_keywords.intersection(content_words)) / len(query_keywords)
            name_match = len(query_keywords.intersection(name_words)) / len(query_keywords)
            tags_match = len(query_keywords.intersection(tags_words)) / len(query_keywords) if tags_words else 0
            
            # 가중 키워드 점수 (이름 매칭에 더 높은 가중치)
            keyword_score = (content_match * 0.4) + (name_match * 0.4) + (tags_match * 0.2)
            
            # 최종 점수에 키워드 점수 반영
            result.score = (result.score * 0.7) + (keyword_score * 0.3)
        
        # 점수순으로 재정렬
        results.sort(key=lambda x: x.score, reverse=True)
        
        return results
    
    def _apply_category_boosting(self, results: List[SearchResult], query: SearchQuery) -> List[SearchResult]:
        """카테고리 기반 점수 부스팅"""
        query_lower = query.text.lower()
        
        # 쿼리에서 카테고리 힌트 추출
        category_keywords = {
            "food": ["맛집", "음식", "식당", "레스토랑", "카페", "먹을곳"],
            "hotel": ["숙박", "호텔", "펜션", "리조트", "잠잘곳", "숙소"],
            "tour": ["관광", "여행지", "명소", "볼거리", "구경"],
            "event": ["이벤트", "축제", "행사", "체험"]
        }
        
        detected_categories = []
        for category, keywords in category_keywords.items():
            if any(keyword in query_lower for keyword in keywords):
                detected_categories.append(category)
        
        # 카테고리 매칭에 따른 부스팅
        for result in results:
            result_category = result.metadata.get('category', '')
            
            if detected_categories and result_category in detected_categories:
                result.score *= 1.2  # 20% 부스팅
        
        # 점수순으로 재정렬
        results.sort(key=lambda x: x.score, reverse=True)
        
        return results
    
    def search(self, query: Union[str, SearchQuery]) -> List[SearchResult]:
        """통합 검색 메소드"""
        if isinstance(query, str):
            query = SearchQuery(text=query)
        
        # 검색 유형에 따른 분기
        if query.search_type == "similarity":
            return self.similarity_search(query)
        elif query.search_type == "mmr":
            return self.mmr_search(query)
        elif query.search_type == "hybrid":
            return self.hybrid_search(query)
        else:
            # 기본값: MMR 검색
            return self.mmr_search(query)
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """컬렉션 통계 정보"""
        if not self.collection:
            return {}
        
        try:
            count_result = self.collection.count()
            
            # 카테고리별 통계
            categories = ["food", "hotel", "tour", "event"]
            category_stats = {}
            
            for category in categories:
                try:
                    category_count = self.collection.query(
                        query_texts=[""],
                        n_results=1,
                        where={"category": {"$eq": category}}
                    )
                    # 실제로는 count 기능이 제한적이므로 추정
                    category_stats[category] = "추정 불가"
                except Exception:
                    category_stats[category] = 0
            
            return {
                "total_documents": count_result,
                "collection_name": config.collection_name,
                "embedding_dimension": self.embedding_manager.get_embedding_dimension(),
                "category_stats": category_stats
            }
            
        except Exception as e:
            logger.error(f"통계 정보 조회 실패: {e}")
            return {"error": str(e)} 