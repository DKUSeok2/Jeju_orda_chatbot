"""
RAG 서비스 - LangChain 기반 검색 증강 생성
"""

from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import asyncio
from concurrent.futures import ThreadPoolExecutor

from langchain_upstage import ChatUpstage
from langchain.schema import HumanMessage, SystemMessage
from loguru import logger

from core import EmbeddingManager, HybridRetriever
from core.retriever import SearchQuery, SearchResult
from utils.config import config


@dataclass
class RAGResponse:
    """RAG 응답 데이터 클래스"""
    answer: str
    sources: List[Dict[str, Any]]
    search_query: str
    processing_time: float
    confidence_score: float
    timestamp: str


class RAGService:
    """고급 RAG (Retrieval-Augmented Generation) 서비스"""
    
    def __init__(self):
        """초기화"""
        self.embedding_manager = EmbeddingManager()
        self.retriever = HybridRetriever(self.embedding_manager)
        
        # Upstage Solar Pro 모델 초기화
        self.llm = ChatUpstage(
            api_key=config.upstage_api_key,
            model=config.chat_model,
            temperature=0.7
        )
        
        # 비동기 처리를 위한 스레드 풀 생성
        self.executor = ThreadPoolExecutor(max_workers=4)
        
        # 벡터 DB 연결
        try:
            self.retriever.get_collection()
            logger.info("벡터 데이터베이스 연결 성공")
        except Exception as e:
            logger.warning(f"벡터 데이터베이스 연결 실패: {e}")
            logger.info("데이터 처리가 필요할 수 있습니다.")
        
        logger.info("RAG 서비스 초기화 완료")
    
    async def async_search_only(
        self,
        query: str,
        search_type: str = "similarity",
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """비동기 검색 전용 메서드 (LLM 생성 없이 검색만)"""
        
        def _sync_search():
            """동기 검색 로직"""
            try:
                # 쿼리 향상
                enhanced_query = self._enhance_query(query)
                
                # 검색 실행
                search_query = SearchQuery(
                    text=enhanced_query,
                    filters=filters or {},
                    top_k=top_k,
                    search_type=search_type
                )
                
                search_results = self.retriever.search(search_query)
                
                # 검색 결과를 딕셔너리 형태로 변환
                sources = []
                for result in search_results:
                    source = {
                        "content": result.content,
                        "metadata": result.metadata,
                        "score": result.score,
                        "name": result.metadata.get("name", ""),
                        "address": result.metadata.get("address", ""),
                        "category": result.metadata.get("category", "")
                    }
                    sources.append(source)
                
                return sources
                
            except Exception as e:
                logger.error(f"검색 중 오류 발생: {e}")
                return []
        
        # 스레드 풀에서 동기 검색 실행
        loop = asyncio.get_event_loop()
        sources = await loop.run_in_executor(self.executor, _sync_search)
        
        return sources
    
    def _create_system_prompt(self) -> str:
        """시스템 프롬프트 생성"""
        return """당신은 제주도 여행 전문 상담사입니다. 

역할:
- 제주도 여행에 관한 정확하고 유용한 정보를 제공합니다
- 사용자의 질문에 대해 검색된 정보를 바탕으로 답변합니다
- 친근하고 자연스러운 톤으로 대화합니다

답변 규칙:
1. 검색된 정보를 바탕으로만 답변하세요
2. 정확한 정보(이름, 주소, 전화번호)를 포함하세요
3. 사용자의 상황과 선호도를 고려하세요
4. 추가 질문이나 대안을 제시하세요
5. 이모지를 적절히 사용하여 친근감을 표현하세요

정보가 부족한 경우:
- "검색된 정보로는..." 라고 시작하세요
- 일반적인 제주도 여행 팁을 제공하세요
- 더 구체적인 질문을 유도하세요"""
    
    def _create_context_from_sources(self, sources: List[SearchResult]) -> str:
        """검색 결과로부터 컨텍스트 생성"""
        if not sources:
            return "검색된 정보가 없습니다."
        
        context_parts = []
        
        for i, source in enumerate(sources, 1):
            metadata = source.metadata
            
            context_part = f"""
[정보 {i}]
이름: {metadata.get('name', 'N/A')}
주소: {metadata.get('address', 'N/A')}
전화번호: {metadata.get('phone', 'N/A')}
카테고리: {metadata.get('category', 'N/A')}
태그: {', '.join(metadata.get('tags', []))}
상세정보: {source.content[:500]}...
신뢰도: {source.score:.2f}
"""
            context_parts.append(context_part.strip())
        
        return "\n\n".join(context_parts)
    
    def _enhance_query(self, query: str) -> str:
        """쿼리 개선 (동의어 확장, 오타 수정 등)"""
        # 간단한 동의어 확장
        synonyms = {
            "맛집": ["맛집", "음식점", "식당", "레스토랑"],
            "숙박": ["숙박", "호텔", "펜션", "리조트", "숙소"],
            "관광": ["관광", "여행지", "명소", "볼거리"],
            "체험": ["체험", "액티비티", "활동"],
            "카페": ["카페", "커피숍", "디저트"],
            "바다": ["바다", "해변", "해수욕장", "오션뷰"],
            "산": ["산", "한라산", "오름", "등산"]
        }
        
        enhanced_query = query
        for key, values in synonyms.items():
            if key in query:
                enhanced_query += " " + " ".join(values)
        
        return enhanced_query
    
    def _calculate_confidence_score(self, sources: List[SearchResult], query: str) -> float:
        """응답 신뢰도 점수 계산"""
        if not sources:
            return 0.0
        
        # 검색 결과 품질 기반 점수
        avg_search_score = sum(source.score for source in sources) / len(sources)
        
        # 결과 개수 기반 점수 (더 많은 결과 = 더 높은 신뢰도)
        count_score = min(len(sources) / 5, 1.0)  # 최대 5개까지 고려
        
        # 메타데이터 완성도 점수
        metadata_scores = []
        for source in sources:
            metadata = source.metadata
            completeness = sum([
                bool(metadata.get('name')),
                bool(metadata.get('address')),
                bool(metadata.get('phone')),
                bool(metadata.get('tags'))
            ]) / 4
            metadata_scores.append(completeness)
        
        avg_metadata_score = sum(metadata_scores) / len(metadata_scores)
        
        # 최종 신뢰도 점수 (가중 평균)
        confidence = (
            avg_search_score * 0.5 +
            count_score * 0.2 +
            avg_metadata_score * 0.3
        )
        
        return min(confidence, 1.0)
    
    def _post_process_answer(self, answer: str, sources: List[SearchResult]) -> str:
        """답변 후처리"""
        # 연락처 정보 추가
        if sources:
            contact_info = []
            for source in sources[:3]:  # 상위 3개만
                metadata = source.metadata
                name = metadata.get('name', '')
                phone = metadata.get('phone', '')
                
                if name and phone:
                    contact_info.append(f"📞 {name}: {phone}")
            
            if contact_info:
                answer += "\n\n" + "\n".join(contact_info)
        
        return answer
    
    def search_and_generate(self, 
                           query: str,
                           search_type: str = "mmr",
                           top_k: int = 5,
                           filters: Dict[str, Any] = None) -> RAGResponse:
        """
        검색 및 생성 통합 실행
        
        Args:
            query: 사용자 질문
            search_type: 검색 타입 (similarity, mmr, hybrid)
            top_k: 검색 결과 개수
            filters: 검색 필터
            
        Returns:
            RAG 응답
        """
        start_time = datetime.now()
        
        logger.info(f"RAG 처리 시작: {query}")
        
        try:
            # 쿼리 개선
            enhanced_query = self._enhance_query(query)
            
            # 검색 실행
            search_query = SearchQuery(
                text=enhanced_query,
                filters=filters or {},
                top_k=top_k,
                search_type=search_type
            )
            
            search_results = self.retriever.search(search_query)
            
            if not search_results:
                logger.warning("검색 결과가 없습니다.")
                return RAGResponse(
                    answer="죄송합니다. 해당 질문에 대한 정보를 찾을 수 없습니다. 다른 방식으로 질문해주시거나 더 구체적인 정보를 제공해주세요. 🙏",
                    sources=[],
                    search_query=query,
                    processing_time=0.0,
                    confidence_score=0.0,
                    timestamp=datetime.now().isoformat()
                )
            
            # 컨텍스트 생성
            context = self._create_context_from_sources(search_results)
            
            # 프롬프트 생성
            system_prompt = self._create_system_prompt()
            user_prompt = f"""
사용자 질문: {query}

검색된 정보:
{context}

위 정보를 바탕으로 사용자의 질문에 대해 정확하고 유용한 답변을 제공해주세요.
답변은 자연스럽고 친근한 대화체로 작성하고, 구체적인 정보(이름, 주소, 전화번호)를 포함해주세요.
"""
            
            # LLM 실행
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt)
            ]
            
            response = self.llm.invoke(messages)
            answer = response.content
            
            # 답변 후처리
            final_answer = self._post_process_answer(answer, search_results)
            
            # 신뢰도 점수 계산
            confidence_score = self._calculate_confidence_score(search_results, query)
            
            # 처리 시간 계산
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # 소스 정보 정리
            sources = []
            for result in search_results:
                # tags 필드 처리 (문자열인 경우 리스트로 변환)
                tags_value = result.metadata.get('tags', [])
                if isinstance(tags_value, str):
                    tags = [tag.strip() for tag in tags_value.split(',') if tag.strip()]
                elif isinstance(tags_value, list):
                    tags = tags_value
                else:
                    tags = []
                
                sources.append({
                    "name": result.metadata.get('name', 'N/A'),
                    "category": result.metadata.get('category', 'N/A'),
                    "address": result.metadata.get('address', 'N/A'),
                    "phone": result.metadata.get('phone', 'N/A'),
                    "tags": tags,
                    "score": result.score,
                    "rank": result.rank
                })
            
            rag_response = RAGResponse(
                answer=final_answer,
                sources=sources,
                search_query=query,
                processing_time=processing_time,
                confidence_score=confidence_score,
                timestamp=datetime.now().isoformat()
            )
            
            logger.info(f"RAG 처리 완료: {processing_time:.2f}초, 신뢰도: {confidence_score:.2f}")
            return rag_response
            
        except Exception as e:
            logger.error(f"RAG 처리 실패: {e}")
            
            return RAGResponse(
                answer="죄송합니다. 답변 생성 중 오류가 발생했습니다. 잠시 후 다시 시도해주세요. 🙏",
                sources=[],
                search_query=query,
                processing_time=0.0,
                confidence_score=0.0,
                timestamp=datetime.now().isoformat()
            )
    
    def batch_search_and_generate(self, queries: List[str]) -> List[RAGResponse]:
        """배치 처리"""
        logger.info(f"배치 RAG 처리 시작: {len(queries)}개 질문")
        
        responses = []
        for i, query in enumerate(queries, 1):
            logger.info(f"배치 처리 {i}/{len(queries)}: {query}")
            
            response = self.search_and_generate(query)
            responses.append(response)
        
        logger.info("배치 RAG 처리 완료")
        return responses
    
    def get_service_stats(self) -> Dict[str, Any]:
        """서비스 통계 정보"""
        try:
            retriever_stats = self.retriever.get_collection_stats()
            embedding_cache = self.embedding_manager.get_cache_info()
            
            return {
                "vector_db": retriever_stats,
                "embedding_cache": embedding_cache,
                "llm_model": config.chat_model,
                "embedding_model": config.embedding_model,
                "status": "healthy"
            }
        except Exception as e:
            logger.error(f"서비스 통계 조회 실패: {e}")
            return {"status": "error", "error": str(e)}
    
    def health_check(self) -> Dict[str, Any]:
        """서비스 상태 확인"""
        health_status = {
            "service": "RAG Service",
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "components": {}
        }
        
        # 벡터 DB 상태 확인
        try:
            if self.retriever.collection:
                count = self.retriever.collection.count()
                health_status["components"]["vector_db"] = {
                    "status": "healthy",
                    "document_count": count
                }
            else:
                health_status["components"]["vector_db"] = {
                    "status": "disconnected"
                }
        except Exception as e:
            health_status["components"]["vector_db"] = {
                "status": "error",
                "error": str(e)
            }
        
        # LLM 상태 확인
        try:
            # 간단한 테스트 쿼리
            test_response = self.llm.invoke([HumanMessage(content="안녕하세요")])
            health_status["components"]["llm"] = {
                "status": "healthy",
                "model": config.chat_model
            }
        except Exception as e:
            health_status["components"]["llm"] = {
                "status": "error",
                "error": str(e)
            }
            health_status["status"] = "degraded"
        
        # 임베딩 모델 상태 확인
        try:
            test_embedding = self.embedding_manager.embed_query("테스트")
            health_status["components"]["embedding"] = {
                "status": "healthy",
                "model": config.embedding_model,
                "dimension": len(test_embedding)
            }
        except Exception as e:
            health_status["components"]["embedding"] = {
                "status": "error", 
                "error": str(e)
            }
            health_status["status"] = "degraded"
        
        return health_status 