"""
고급 제주도 챗봇 FastAPI 서버
"""

import sys
import uuid
from pathlib import Path
from contextlib import asynccontextmanager
from typing import List
from datetime import datetime

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
import uvicorn

# 프로젝트 루트를 Python 경로에 추가
sys.path.append(str(Path(__file__).parent.parent))

from services import RAGService
from utils.config import config
from utils.logger import logger
from api.schemas import (
    ChatRequest, ChatResponse, HealthStatus, ServiceStats,
    SearchRequest, SearchResponse, ErrorResponse
)

# RAG 서비스 전역 인스턴스
rag_service = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """애플리케이션 생명주기 관리"""
    global rag_service
    
    # 시작 시
    logger.info("🚀 고급 제주도 챗봇 API 서버 시작")
    
    try:
        rag_service = RAGService()
        logger.info("✅ RAG 서비스 초기화 완료")
    except Exception as e:
        logger.error(f"❌ RAG 서비스 초기화 실패: {e}")
        rag_service = None
    
    yield
    
    # 종료 시
    logger.info("⏹️ 고급 제주도 챗봇 API 서버 종료")


# FastAPI 앱 생성
app = FastAPI(
    title="고급 제주도 여행 챗봇 API",
    description="LangChain과 ChromaDB를 활용한 고성능 RAG 기반 제주도 여행 상담 챗봇",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 프로덕션에서는 제한 필요
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_rag_service() -> RAGService:
    """RAG 서비스 의존성"""
    if rag_service is None:
        raise HTTPException(
            status_code=503,
            detail="RAG 서비스를 사용할 수 없습니다. 서버 로그를 확인해주세요."
        )
    return rag_service


@app.get("/", include_in_schema=False)
async def root():
    """루트 경로 - API 문서로 리다이렉트"""
    return RedirectResponse(url="/docs")


@app.post("/chat", response_model=ChatResponse, tags=["Chat"])
async def chat_endpoint(
    request: ChatRequest,
    service: RAGService = Depends(get_rag_service)
):
    """
    제주도 여행 챗봇과 대화
    
    - **query**: 사용자 질문 (필수)
    - **search_type**: 검색 타입 (similarity, mmr, hybrid)
    - **top_k**: 검색 결과 개수 (1-20)
    - **filters**: 검색 필터 (카테고리, 지역 등)
    """
    try:
        logger.info(f"💬 채팅 요청: {request.query}")
        
        response = service.search_and_generate(
            query=request.query,
            search_type=request.search_type,
            top_k=request.top_k,
            filters=request.filters
        )
        
        # 응답 변환
        chat_response = ChatResponse(
            answer=response.answer,
            sources=[
                {
                    "name": source["name"],
                    "category": source["category"],
                    "address": source["address"],
                    "phone": source["phone"],
                    "tags": source["tags"],
                    "score": source["score"],
                    "rank": source["rank"]
                }
                for source in response.sources
            ],
            search_query=response.search_query,
            processing_time=response.processing_time,
            confidence_score=response.confidence_score,
            timestamp=response.timestamp
        )
        
        logger.info(f"✅ 채팅 응답 완료: {response.processing_time:.2f}초")
        return chat_response
        
    except Exception as e:
        logger.error(f"❌ 채팅 처리 실패: {e}")
        raise HTTPException(
            status_code=500,
            detail="채팅 처리 중 오류가 발생했습니다."
        )


@app.post("/search", response_model=SearchResponse, tags=["Search"])
async def search_endpoint(
    request: SearchRequest,
    service: RAGService = Depends(get_rag_service)
):
    """
    벡터 검색 (생성 없이 검색만)
    
    - **query**: 검색 쿼리
    - **search_type**: 검색 타입
    - **top_k**: 결과 개수
    - **filters**: 검색 필터
    """
    try:
        from core.retriever import SearchQuery
        
        logger.info(f"🔍 검색 요청: {request.query}")
        
        search_query = SearchQuery(
            text=request.query,
            filters=request.filters,
            top_k=request.top_k,
            search_type=request.search_type
        )
        
        import time
        start_time = time.time()
        
        search_results = service.retriever.search(search_query)
        
        processing_time = time.time() - start_time
        
        # 응답 변환
        results = [
            {
                "content": result.content,
                "metadata": result.metadata,
                "score": result.score,
                "rank": result.rank
            }
            for result in search_results
        ]
        
        search_response = SearchResponse(
            results=results,
            total_results=len(results),
            processing_time=processing_time,
            search_query=request.query
        )
        
        logger.info(f"✅ 검색 완료: {len(results)}개 결과, {processing_time:.2f}초")
        return search_response
        
    except Exception as e:
        logger.error(f"❌ 검색 실패: {e}")
        raise HTTPException(
            status_code=500,
            detail="검색 처리 중 오류가 발생했습니다."
        )


@app.get("/health", response_model=HealthStatus, tags=["System"])
async def health_check(service: RAGService = Depends(get_rag_service)):
    """서비스 상태 확인"""
    try:
        health_status = service.health_check()
        return HealthStatus(**health_status)
    except Exception as e:
        logger.error(f"❌ 상태 확인 실패: {e}")
        raise HTTPException(
            status_code=500,
            detail="상태 확인 중 오류가 발생했습니다."
        )


@app.get("/stats", response_model=ServiceStats, tags=["System"])
async def get_service_stats(service: RAGService = Depends(get_rag_service)):
    """서비스 통계 정보"""
    try:
        stats = service.get_service_stats()
        return ServiceStats(**stats)
    except Exception as e:
        logger.error(f"❌ 통계 조회 실패: {e}")
        raise HTTPException(
            status_code=500,
            detail="통계 조회 중 오류가 발생했습니다."
        )


@app.post("/search", response_model=SearchResponse, tags=["Search"])
async def async_search_endpoint(
    request: SearchRequest,
    service: RAGService = Depends(get_rag_service)
):
    """
    비동기 검색 전용 엔드포인트 (LLM 생성 없이 검색만)
    
    - **query**: 검색 질문 (필수)
    - **search_type**: 검색 타입 (similarity, mmr, hybrid)
    - **top_k**: 검색 결과 개수 (1-20)
    - **filters**: 검색 필터 (카테고리, 지역 등)
    """
    try:
        import time
        start_time = time.time()
        
        logger.info(f"🔍 비동기 검색 요청: {request.query}")
        
        sources = await service.async_search_only(
            query=request.query,
            search_type=request.search_type,
            top_k=request.top_k,
            filters=request.filters
        )
        
        processing_time = time.time() - start_time
        
        return SearchResponse(
            sources=sources,
            query=request.query,
            processing_time=processing_time,
            total_results=len(sources),
            timestamp=datetime.now().isoformat()
        )
        
    except Exception as e:
        logger.error(f"비동기 검색 중 오류: {e}")
        raise HTTPException(status_code=500, detail=f"검색 처리 중 오류가 발생했습니다: {str(e)}")

@app.post("/test/async", tags=["Test"])
async def test_async_processing():
    """
    비동기 처리 성능 테스트 엔드포인트
    
    4개의 동일한 검색을 동시에 실행하여 병렬 처리 성능을 측정합니다.
    """
    try:
        import time
        import asyncio
        
        # 테스트용 쿼리들
        test_queries = [
            "제주도 호텔 추천",
            "제주도 관광지 추천", 
            "제주도 맛집 추천",
            "제주도 이벤트 추천"
        ]
        
        # 순차 처리 테스트
        print("🔄 순차 처리 테스트 시작...")
        sequential_start = time.time()
        
        sequential_results = []
        for i, query in enumerate(test_queries):
            start = time.time()
            sources = await rag_service.async_search_only(query, top_k=3)
            duration = time.time() - start
            sequential_results.append({
                "query": query,
                "results": len(sources),
                "duration": duration
            })
            print(f"  순차 {i+1}: {duration:.2f}초")
        
        sequential_total = time.time() - sequential_start
        print(f"📊 순차 처리 총 시간: {sequential_total:.2f}초")
        
        # 병렬 처리 테스트
        print("⚡ 병렬 처리 테스트 시작...")
        parallel_start = time.time()
        
        # 각 검색의 시작 시간을 기록하기 위한 래퍼 함수
        async def timed_search(query: str, index: int):
            start = time.time()
            result = await rag_service.async_search_only(query, top_k=3)
            duration = time.time() - start
            print(f"  병렬 {index+1}: {duration:.2f}초")
            return result, duration
        
        # 모든 검색을 동시에 실행
        tasks = []
        for i, query in enumerate(test_queries):
            task = asyncio.create_task(timed_search(query, i))
            tasks.append(task)
        
        parallel_results_with_time = await asyncio.gather(*tasks, return_exceptions=True)
        parallel_total = time.time() - parallel_start
        print(f"⚡ 병렬 처리 총 시간: {parallel_total:.2f}초")
        
        # 병렬 결과 정리
        parallel_results = []
        for i, (query, result_with_time) in enumerate(zip(test_queries, parallel_results_with_time)):
            if isinstance(result_with_time, Exception):
                parallel_results.append({
                    "query": query,
                    "results": 0,
                    "error": str(result_with_time)
                })
            else:
                sources, duration = result_with_time
                parallel_results.append({
                    "query": query,
                    "results": len(sources),
                    "duration": duration
                })
        
        # 성능 향상 계산
        speedup = ((sequential_total - parallel_total) / sequential_total * 100) if sequential_total > 0 else 0
        time_saved = sequential_total - parallel_total
        
        print(f"🎯 성능 향상: {speedup:.1f}% (시간 절약: {time_saved:.2f}초)")
        
        return {
            "test_type": "async_processing_performance",
            "sequential": {
                "total_time": sequential_total,
                "results": sequential_results
            },
            "parallel": {
                "total_time": parallel_total,
                "results": parallel_results
            },
            "performance": {
                "speedup_percentage": speedup,
                "time_saved": sequential_total - parallel_total,
                "efficiency_ratio": sequential_total / parallel_total if parallel_total > 0 else 0
            },
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"비동기 테스트 중 오류: {e}")
        raise HTTPException(status_code=500, detail=f"테스트 중 오류가 발생했습니다: {str(e)}")

@app.post("/search/batch", tags=["Search"])
async def batch_search_endpoint(
    queries: List[str],
    search_type: str = "similarity",
    top_k: int = 5,
    service: RAGService = Depends(get_rag_service)
):
    """
    배치 검색 엔드포인트 (네트워크 오버헤드 최소화)
    
    한 번의 HTTP 요청으로 여러 검색을 동시 처리
    """
    try:
        import time
        start_time = time.time()
        
        logger.info(f"🔄 배치 검색 요청: {len(queries)}개 쿼리")
        
        # 모든 검색을 병렬로 실행
        tasks = []
        for query in queries:
            task = asyncio.create_task(
                service.async_search_only(query, search_type=search_type, top_k=top_k)
            )
            tasks.append(task)
        
        # 병렬 실행
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        processing_time = time.time() - start_time
        
        # 결과 정리
        batch_results = []
        for i, (query, result) in enumerate(zip(queries, results)):
            if isinstance(result, Exception):
                batch_results.append({
                    "query": query,
                    "sources": [],
                    "error": str(result)
                })
            else:
                batch_results.append({
                    "query": query,
                    "sources": result,
                    "total_results": len(result)
                })
        
        return {
            "results": batch_results,
            "processing_time": processing_time,
            "total_queries": len(queries),
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"배치 검색 중 오류: {e}")
        raise HTTPException(status_code=500, detail=f"배치 검색 처리 중 오류가 발생했습니다: {str(e)}")

@app.post("/chat/batch", response_model=List[ChatResponse], tags=["Chat"])
async def batch_chat_endpoint(
    queries: List[str],
    service: RAGService = Depends(get_rag_service)
):
    """
    배치 채팅 (여러 질문을 한 번에 처리)
    
    - **queries**: 질문 목록 (최대 10개)
    """
    if len(queries) > 10:
        raise HTTPException(
            status_code=400,
            detail="배치 처리는 최대 10개 질문까지 지원합니다."
        )
    
    try:
        logger.info(f"📦 배치 채팅 요청: {len(queries)}개 질문")
        
        responses = service.batch_search_and_generate(queries)
        
        # 응답 변환
        chat_responses = []
        for response in responses:
            chat_response = ChatResponse(
                answer=response.answer,
                sources=[
                    {
                        "name": source["name"],
                        "category": source["category"],
                        "address": source["address"],
                        "phone": source["phone"],
                        "tags": source["tags"],
                        "score": source["score"],
                        "rank": source["rank"]
                    }
                    for source in response.sources
                ],
                search_query=response.search_query,
                processing_time=response.processing_time,
                confidence_score=response.confidence_score,
                timestamp=response.timestamp
            )
            chat_responses.append(chat_response)
        
        logger.info(f"✅ 배치 채팅 완료: {len(chat_responses)}개 응답")
        return chat_responses
        
    except Exception as e:
        logger.error(f"❌ 배치 채팅 실패: {e}")
        raise HTTPException(
            status_code=500,
            detail="배치 채팅 처리 중 오류가 발생했습니다."
        )


# 에러 핸들러
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """전역 예외 처리"""
    request_id = str(uuid.uuid4())
    logger.error(f"❌ 예상치 못한 오류 [{request_id}]: {exc}")
    
    return HTTPException(
        status_code=500,
        detail={
            "error": "내부 서버 오류가 발생했습니다.",
            "request_id": request_id
        }
    )


if __name__ == "__main__":
    # RAG 서비스는 8002 포트로 실행
    host = "0.0.0.0"
    port = 8002
    
    logger.info(f"🌍 RAG 서버 시작: http://{host}:{port}")
    logger.info(f"📚 API 문서: http://{host}:{port}/docs")
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=True,
        log_level="info"
    ) 