"""
데이터 처리 서비스 - JSON 데이터 청킹, 벡터화, ChromaDB 저장
"""

import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import asdict

from loguru import logger

from core import EmbeddingManager, SmartChunker, HybridRetriever
from utils.config import config


class DataProcessor:
    """고급 데이터 처리 서비스"""
    
    def __init__(self):
        """초기화"""
        self.embedding_manager = EmbeddingManager()
        self.chunker = SmartChunker()
        self.retriever = HybridRetriever(self.embedding_manager)
        
        logger.info("데이터 처리 서비스 초기화 완료")
    
    def process_raw_data(self, 
                        input_dir: Path = None, 
                        output_file: Path = None,
                        save_chunks: bool = True) -> List[Dict[str, Any]]:
        """
        원본 데이터를 처리하여 청킹된 문서 생성
        
        Args:
            input_dir: 입력 데이터 디렉토리
            output_file: 처리된 청크 저장 파일
            save_chunks: 청크 데이터 저장 여부
            
        Returns:
            처리된 청크 리스트
        """
        input_dir = input_dir or config.raw_data_path
        output_file = output_file or (config.processed_data_path / "processed_chunks.json")
        
        logger.info(f"원본 데이터 처리 시작: {input_dir}")
        
        # 스마트 청킹 수행
        chunks = self.chunker.process_all_data(input_dir)
        
        if not chunks:
            logger.warning("처리된 청크가 없습니다.")
            return []
        
        # 청크 통계 출력
        stats = self.chunker.get_chunk_statistics(chunks)
        logger.info(f"청크 처리 통계: {stats}")
        
        # 청크 데이터 저장
        if save_chunks:
            self.chunker.save_processed_chunks(chunks, output_file)
        
        # 딕셔너리 형태로 변환하여 반환
        chunks_dict = [chunk.to_dict() for chunk in chunks]
        
        logger.info(f"데이터 처리 완료: {len(chunks_dict)}개 청크")
        return chunks_dict
    
    def load_processed_chunks(self, chunks_file: Path = None) -> List[Dict[str, Any]]:
        """
        처리된 청크 데이터 로드
        
        Args:
            chunks_file: 청크 데이터 파일
            
        Returns:
            청크 데이터 리스트
        """
        chunks_file = chunks_file or (config.processed_data_path / "processed_chunks.json")
        
        if not chunks_file.exists():
            logger.warning(f"청크 파일이 존재하지 않습니다: {chunks_file}")
            return []
        
        try:
            with open(chunks_file, 'r', encoding='utf-8') as f:
                chunks = json.load(f)
            
            logger.info(f"청크 데이터 로드 완료: {len(chunks)}개 청크")
            return chunks
            
        except Exception as e:
            logger.error(f"청크 데이터 로드 실패: {e}")
            raise
    
    def setup_vector_database(self, 
                             chunks: List[Dict[str, Any]] = None,
                             chunks_file: Path = None,
                             collection_name: str = None) -> bool:
        """
        벡터 데이터베이스 설정 및 데이터 추가
        
        Args:
            chunks: 청크 데이터 (제공되지 않으면 파일에서 로드)
            chunks_file: 청크 데이터 파일
            collection_name: 컬렉션 이름
            
        Returns:
            성공 여부
        """
        logger.info("벡터 데이터베이스 설정 시작")
        
        # 청크 데이터 준비
        if chunks is None:
            chunks = self.load_processed_chunks(chunks_file)
        
        if not chunks:
            logger.error("청크 데이터가 없습니다.")
            return False
        
        try:
            # 컬렉션 생성
            collection_name = collection_name or config.collection_name
            self.retriever.create_collection(collection_name)
            
            # 문서 추가
            self.retriever.add_documents(chunks)
            
            # 통계 정보 출력
            stats = self.retriever.get_collection_stats()
            logger.info(f"벡터 DB 설정 완료: {stats}")
            
            return True
            
        except Exception as e:
            logger.error(f"벡터 데이터베이스 설정 실패: {e}")
            return False
    
    def full_pipeline(self, 
                     input_dir: Path = None,
                     collection_name: str = None,
                     force_reprocess: bool = False) -> bool:
        """
        전체 데이터 처리 파이프라인 실행
        
        Args:
            input_dir: 입력 데이터 디렉토리
            collection_name: 컬렉션 이름
            force_reprocess: 강제 재처리 여부
            
        Returns:
            성공 여부
        """
        logger.info("🚀 전체 데이터 처리 파이프라인 시작")
        
        chunks_file = config.processed_data_path / "processed_chunks.json"
        
        # 기존 처리된 데이터 확인
        if not force_reprocess and chunks_file.exists():
            logger.info("기존 처리된 데이터 사용")
            chunks = self.load_processed_chunks(chunks_file)
        else:
            logger.info("원본 데이터 처리 시작")
            chunks = self.process_raw_data(input_dir)
        
        if not chunks:
            logger.error("처리할 데이터가 없습니다.")
            return False
        
        # 벡터 데이터베이스 설정
        success = self.setup_vector_database(chunks, collection_name=collection_name)
        
        if success:
            logger.info("✅ 전체 파이프라인 완료!")
            
            # 최종 통계 출력
            self._print_final_statistics(chunks)
        else:
            logger.error("❌ 파이프라인 실행 실패")
        
        return success
    
    def _print_final_statistics(self, chunks: List[Dict[str, Any]]):
        """최종 통계 정보 출력"""
        logger.info("=" * 60)
        logger.info("📊 최종 처리 통계")
        logger.info("=" * 60)
        
        # 카테고리별 통계
        category_stats = {}
        total_chars = 0
        
        for chunk in chunks:
            category = chunk["metadata"]["category"]
            content_length = len(chunk["content"])
            
            if category not in category_stats:
                category_stats[category] = {"count": 0, "chars": 0}
            
            category_stats[category]["count"] += 1
            category_stats[category]["chars"] += content_length
            total_chars += content_length
        
        # 출력
        logger.info(f"총 청크 수: {len(chunks):,}개")
        logger.info(f"총 문자 수: {total_chars:,}자")
        logger.info(f"평균 청크 크기: {total_chars // len(chunks):,}자")
        
        logger.info("\n📋 카테고리별 통계:")
        for category, stats in category_stats.items():
            korean_name = {
                "food": "🍽️ 맛집",
                "hotel": "🏨 숙박",
                "tour": "🏞️ 관광",
                "event": "🎉 이벤트"
            }.get(category, category)
            
            logger.info(f"  {korean_name}: {stats['count']:,}개 청크, {stats['chars']:,}자")
        
        logger.info("=" * 60)
    
    def validate_data_quality(self, chunks: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        데이터 품질 검증
        
        Args:
            chunks: 검증할 청크 데이터
            
        Returns:
            검증 결과
        """
        if chunks is None:
            chunks = self.load_processed_chunks()
        
        if not chunks:
            return {"error": "검증할 데이터가 없습니다."}
        
        logger.info("데이터 품질 검증 시작")
        
        validation_results = {
            "total_chunks": len(chunks),
            "valid_chunks": 0,
            "issues": [],
            "categories": {},
            "size_distribution": {
                "too_small": 0,
                "optimal": 0,
                "too_large": 0
            }
        }
        
        for i, chunk in enumerate(chunks):
            try:
                # 필수 필드 검증
                if not chunk.get("content"):
                    validation_results["issues"].append(f"청크 {i}: 내용이 비어있음")
                    continue
                
                metadata = chunk.get("metadata", {})
                if not metadata.get("name"):
                    validation_results["issues"].append(f"청크 {i}: 이름이 없음")
                
                if not metadata.get("category"):
                    validation_results["issues"].append(f"청크 {i}: 카테고리가 없음")
                
                # 크기 검증
                content_length = len(chunk["content"])
                if content_length < config.min_chunk_size:
                    validation_results["size_distribution"]["too_small"] += 1
                elif content_length > config.chunk_size * 1.5:
                    validation_results["size_distribution"]["too_large"] += 1
                else:
                    validation_results["size_distribution"]["optimal"] += 1
                
                # 카테고리별 통계
                category = metadata.get("category", "unknown")
                if category not in validation_results["categories"]:
                    validation_results["categories"][category] = 0
                validation_results["categories"][category] += 1
                
                validation_results["valid_chunks"] += 1
                
            except Exception as e:
                validation_results["issues"].append(f"청크 {i}: 처리 오류 - {str(e)}")
        
        # 품질 점수 계산
        quality_score = validation_results["valid_chunks"] / validation_results["total_chunks"]
        validation_results["quality_score"] = round(quality_score * 100, 2)
        
        logger.info(f"데이터 품질 검증 완료: {validation_results['quality_score']}% 품질")
        
        if validation_results["issues"]:
            logger.warning(f"발견된 이슈: {len(validation_results['issues'])}개")
            for issue in validation_results["issues"][:5]:  # 처음 5개만 출력
                logger.warning(f"  - {issue}")
        
        return validation_results
    
    def get_cache_info(self) -> Dict[str, Any]:
        """캐시 정보 조회"""
        embedding_cache = self.embedding_manager.get_cache_info()
        
        return {
            "embedding_cache": embedding_cache,
            "processed_data_path": str(config.processed_data_path),
            "vector_db_path": str(config.chroma_db_path)
        }
    
    def clear_all_cache(self):
        """모든 캐시 삭제"""
        logger.info("모든 캐시 삭제 시작")
        
        # 임베딩 캐시 삭제
        self.embedding_manager.clear_cache()
        
        # 처리된 데이터 삭제
        chunks_file = config.processed_data_path / "processed_chunks.json"
        if chunks_file.exists():
            chunks_file.unlink()
            logger.info("처리된 청크 데이터 삭제됨")
        
        logger.info("모든 캐시 삭제 완료") 