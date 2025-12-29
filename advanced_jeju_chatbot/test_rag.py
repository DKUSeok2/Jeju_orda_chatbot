#!/usr/bin/env python3
"""
RAG 서비스 테스트 스크립트
"""

import sys
from pathlib import Path

# 프로젝트 루트를 Python 경로에 추가
sys.path.append(str(Path(__file__).parent))

from services import RAGService
from utils.logger import logger


def test_single_query(rag_service: RAGService, query: str):
    """단일 쿼리 테스트"""
    print(f"\n{'='*80}")
    print(f"🔍 질문: {query}")
    print('='*80)
    
    response = rag_service.search_and_generate(query)
    
    print(f"💬 답변:")
    print(response.answer)
    print(f"\n📊 메타정보:")
    print(f"- 처리 시간: {response.processing_time:.2f}초")
    print(f"- 신뢰도: {response.confidence_score:.2f}")
    print(f"- 검색된 소스: {len(response.sources)}개")
    
    if response.sources:
        print(f"\n📋 주요 소스:")
        for i, source in enumerate(response.sources[:3], 1):
            print(f"  {i}. {source['name']} (카테고리: {source['category']}, 점수: {source['score']:.2f})")


def run_comprehensive_test():
    """종합 테스트 실행"""
    logger.info("🧪 RAG 서비스 종합 테스트 시작")
    
    try:
        # RAG 서비스 초기화
        rag_service = RAGService()
        
        # 서비스 상태 확인
        logger.info("⚡ 서비스 상태 확인")
        health_status = rag_service.health_check()
        
        if health_status["status"] != "healthy":
            logger.warning(f"서비스 상태: {health_status['status']}")
            for component, status in health_status["components"].items():
                if status["status"] != "healthy":
                    logger.warning(f"  - {component}: {status}")
        else:
            logger.info("✅ 모든 서비스 컴포넌트 정상")
        
        # 테스트 쿼리들
        test_queries = [
            "제주도 맛집 추천해주세요",
            "성산일출봉 근처 숙박 시설 알려주세요", 
            "한라산 등산 코스 정보가 궁금해요",
            "가족과 함께 가기 좋은 제주도 여행지는 어디인가요?",
            "제주도 흑돼지 맛집 찾고 있어요",
            "바다 뷰가 좋은 카페 추천해주세요",
            "제주도 전통 시장 구경하고 싶어요",
            "아이들과 체험할 수 있는 곳 있나요?"
        ]
        
        logger.info(f"📝 {len(test_queries)}개 테스트 쿼리 실행")
        
        # 각 쿼리 테스트
        for query in test_queries:
            test_single_query(rag_service, query)
        
        # 배치 처리 테스트
        logger.info("\n🔄 배치 처리 테스트")
        batch_queries = test_queries[:3]
        batch_responses = rag_service.batch_search_and_generate(batch_queries)
        
        print(f"\n배치 처리 결과: {len(batch_responses)}개 응답 생성")
        
        # 성능 통계
        avg_processing_time = sum(r.processing_time for r in batch_responses) / len(batch_responses)
        avg_confidence = sum(r.confidence_score for r in batch_responses) / len(batch_responses)
        
        print(f"평균 처리 시간: {avg_processing_time:.2f}초")
        print(f"평균 신뢰도: {avg_confidence:.2f}")
        
        logger.info("✅ RAG 서비스 테스트 완료!")
        
    except Exception as e:
        logger.error(f"❌ 테스트 실패: {e}")
        sys.exit(1)


def interactive_test():
    """대화형 테스트"""
    logger.info("💬 대화형 RAG 테스트 시작")
    logger.info("'quit' 또는 'exit'를 입력하면 종료됩니다.")
    
    try:
        rag_service = RAGService()
        
        while True:
            print(f"\n{'='*50}")
            query = input("🤔 질문을 입력하세요: ").strip()
            
            if query.lower() in ['quit', 'exit', '종료']:
                break
            
            if not query:
                continue
            
            test_single_query(rag_service, query)
        
        logger.info("👋 대화형 테스트 종료")
    
    except KeyboardInterrupt:
        logger.info("\n👋 사용자에 의해 종료됨")
    except Exception as e:
        logger.error(f"❌ 테스트 실패: {e}")


def main():
    """메인 함수"""
    import argparse
    
    parser = argparse.ArgumentParser(description="RAG 서비스 테스트")
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="대화형 테스트 모드"
    )
    
    args = parser.parse_args()
    
    if args.interactive:
        interactive_test()
    else:
        run_comprehensive_test()


if __name__ == "__main__":
    main() 