#!/usr/bin/env python3
"""
고급 제주도 챗봇 데이터 설정 스크립트
"""

import sys
import argparse
from pathlib import Path

# 프로젝트 루트를 Python 경로에 추가
sys.path.append(str(Path(__file__).parent))

from services import DataProcessor
from utils.logger import logger


def main():
    """메인 함수"""
    parser = argparse.ArgumentParser(description="제주도 챗봇 데이터 설정")
    parser.add_argument(
        "--force-reprocess", 
        action="store_true",
        help="기존 처리된 데이터를 무시하고 재처리"
    )
    parser.add_argument(
        "--validate-only",
        action="store_true", 
        help="데이터 검증만 실행"
    )
    parser.add_argument(
        "--clear-cache",
        action="store_true",
        help="모든 캐시 삭제"
    )
    
    args = parser.parse_args()
    
    logger.info("🌴 고급 제주도 챗봇 데이터 설정 시작")
    logger.info("=" * 60)
    
    try:
        # 데이터 처리기 초기화
        processor = DataProcessor()
        
        # 캐시 삭제 옵션
        if args.clear_cache:
            logger.info("🗑️ 캐시 삭제 중...")
            processor.clear_all_cache()
            logger.info("✅ 캐시 삭제 완료")
            return
        
        # 데이터 검증만 실행
        if args.validate_only:
            logger.info("🔍 데이터 품질 검증 실행")
            validation_results = processor.validate_data_quality()
            
            if validation_results.get("error"):
                logger.error(f"검증 실패: {validation_results['error']}")
                return
            
            logger.info(f"✅ 데이터 품질: {validation_results['quality_score']}%")
            return
        
        # 전체 파이프라인 실행
        logger.info("🚀 전체 데이터 처리 파이프라인 실행")
        
        success = processor.full_pipeline(
            force_reprocess=args.force_reprocess
        )
        
        if success:
            logger.info("🎉 데이터 설정 완료!")
            
            # 최종 검증
            logger.info("📋 최종 데이터 품질 검증...")
            validation_results = processor.validate_data_quality()
            
            if not validation_results.get("error"):
                logger.info(f"✅ 최종 데이터 품질: {validation_results['quality_score']}%")
                
                # 캐시 정보 출력
                cache_info = processor.get_cache_info()
                logger.info(f"💾 임베딩 캐시: {cache_info['embedding_cache']['cache_files']}개 파일")
            
            logger.info("=" * 60)
            logger.info("🎯 다음 단계:")
            logger.info("1. python test_rag.py - RAG 서비스 테스트")
            logger.info("2. python api/main.py - API 서버 실행")
            logger.info("=" * 60)
            
        else:
            logger.error("❌ 데이터 설정 실패")
            sys.exit(1)
    
    except KeyboardInterrupt:
        logger.info("\n⏹️ 사용자에 의해 중단됨")
        sys.exit(0)
    
    except Exception as e:
        logger.error(f"❌ 예상치 못한 오류: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main() 