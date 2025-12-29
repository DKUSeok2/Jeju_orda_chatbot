"""
API 스키마 정의
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime


class ChatRequest(BaseModel):
    """채팅 요청 스키마"""
    query: str = Field(..., description="사용자 질문", min_length=1, max_length=1000)
    search_type: str = Field("mmr", description="검색 타입 (similarity, mmr, hybrid)")
    top_k: int = Field(5, description="검색 결과 개수", ge=1, le=20)
    filters: Dict[str, Any] = Field(default_factory=dict, description="검색 필터")


class SourceInfo(BaseModel):
    """소스 정보 스키마"""
    name: str = Field(..., description="장소명")
    category: str = Field(..., description="카테고리")
    address: str = Field(..., description="주소")
    phone: str = Field(..., description="전화번호")
    tags: List[str] = Field(default_factory=list, description="태그")
    score: float = Field(..., description="유사도 점수", ge=0, le=1)
    rank: int = Field(..., description="순위", ge=1)


class ChatResponse(BaseModel):
    """채팅 응답 스키마"""
    answer: str = Field(..., description="답변")
    sources: List[SourceInfo] = Field(..., description="검색된 소스")
    search_query: str = Field(..., description="검색 쿼리")
    processing_time: float = Field(..., description="처리 시간(초)")
    confidence_score: float = Field(..., description="신뢰도 점수", ge=0, le=1)
    timestamp: str = Field(..., description="응답 생성 시간")


class HealthStatus(BaseModel):
    """서비스 상태 스키마"""
    service: str = Field(..., description="서비스명")
    status: str = Field(..., description="서비스 상태")
    timestamp: str = Field(..., description="확인 시간")
    components: Dict[str, Any] = Field(..., description="컴포넌트 상태")


class ServiceStats(BaseModel):
    """서비스 통계 스키마"""
    vector_db: Dict[str, Any] = Field(..., description="벡터 DB 통계")
    embedding_cache: Dict[str, Any] = Field(..., description="임베딩 캐시 정보")
    llm_model: str = Field(..., description="사용 중인 LLM 모델")
    embedding_model: str = Field(..., description="사용 중인 임베딩 모델")
    status: str = Field(..., description="서비스 상태")


class SearchRequest(BaseModel):
    """검색 요청 스키마"""
    query: str = Field(..., description="검색 쿼리", min_length=1)
    search_type: str = Field("mmr", description="검색 타입")
    top_k: int = Field(5, description="결과 개수", ge=1, le=50)
    filters: Dict[str, Any] = Field(default_factory=dict, description="필터")


class SearchResult(BaseModel):
    """검색 결과 스키마"""
    content: str = Field(..., description="문서 내용")
    metadata: Dict[str, Any] = Field(..., description="메타데이터")
    score: float = Field(..., description="유사도 점수")
    rank: int = Field(..., description="순위")


class SearchResponse(BaseModel):
    """검색 응답 스키마"""
    results: List[SearchResult] = Field(..., description="검색 결과")
    total_results: int = Field(..., description="총 결과 개수")
    processing_time: float = Field(..., description="처리 시간")
    search_query: str = Field(..., description="검색 쿼리")


class ErrorResponse(BaseModel):
    """에러 응답 스키마"""
    error: str = Field(..., description="에러 메시지")
    detail: Optional[str] = Field(None, description="상세 정보")
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    request_id: Optional[str] = Field(None, description="요청 ID") 