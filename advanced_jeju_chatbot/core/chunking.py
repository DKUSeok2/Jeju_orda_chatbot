"""
스마트 청킹 시스템 - JSON 구조 고려 및 의미 단위 청킹
"""

import json
import re
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path

from langchain.text_splitter import RecursiveCharacterTextSplitter
from loguru import logger

from utils.config import config


@dataclass
class ChunkMetadata:
    """청크 메타데이터"""
    source_file: str
    category: str
    item_id: str
    chunk_id: str
    name: str
    address: str
    phone: str
    tags: List[str]
    original_index: int


@dataclass
class DocumentChunk:
    """문서 청크"""
    content: str
    metadata: ChunkMetadata
    
    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        return {
            "content": self.content,
            "metadata": {
                "source_file": self.metadata.source_file,
                "category": self.metadata.category,
                "item_id": self.metadata.item_id,
                "chunk_id": self.metadata.chunk_id,
                "name": self.metadata.name,
                "address": self.metadata.address,
                "phone": self.metadata.phone,
                "tags": self.metadata.tags,
                "original_index": self.metadata.original_index
            }
        }


class SmartChunker:
    """고급 스마트 청킹 시스템"""
    
    def __init__(self):
        """초기화"""
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.chunk_size,
            chunk_overlap=config.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", ". ", "! ", "? ", " ", ""]
        )
        
        # 카테고리별 필드 매핑
        self.field_mappings = {
            "food": {
                "name_field": "이름",
                "address_field": "주소", 
                "phone_field": "전화번호",
                "description_field": "소개",
                "tags_field": "태그"
            },
            "hotel": {
                "name_field": "이름",
                "address_field": "주소",
                "phone_field": "전화번호", 
                "description_field": "소개",
                "tags_field": "태그"
            },
            "tour": {
                "name_field": "이름",
                "address_field": "주소",
                "phone_field": "전화번호",
                "description_field": "소개",
                "tags_field": "태그"
            },
            "event": {
                "name_field": "이름",
                "address_field": "주소",
                "phone_field": "전화번호",
                "description_field": "소개", 
                "tags_field": "태그"
            }
        }
        
        logger.info("스마트 청킹 시스템 초기화 완료")
    
    def load_json_data(self, file_path: Path) -> Tuple[List[Dict], str]:
        """JSON 파일 로드 및 카테고리 추출"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 파일명에서 카테고리 추출
            filename = file_path.stem
            if "food" in filename:
                category = "food"
            elif "hotel" in filename:
                category = "hotel" 
            elif "tour" in filename:
                category = "tour"
            elif "event" in filename:
                category = "event"
            else:
                category = "general"
            
            logger.info(f"JSON 데이터 로드: {file_path.name}, {len(data)}개 항목, 카테고리: {category}")
            return data, category
            
        except Exception as e:
            logger.error(f"JSON 파일 로드 실패 {file_path}: {e}")
            raise
    
    def extract_item_info(self, item: Dict, category: str) -> Dict[str, Any]:
        """항목에서 기본 정보 추출"""
        mapping = self.field_mappings.get(category, self.field_mappings["food"])
        
        # 안전한 필드 추출
        def safe_get(field_name: str) -> str:
            value = item.get(field_name, "")
            return str(value) if value else ""
        
        name = safe_get(mapping["name_field"])
        address = safe_get(mapping["address_field"])
        phone = safe_get(mapping["phone_field"])
        description = safe_get(mapping["description_field"])
        tags_raw = safe_get(mapping["tags_field"])
        
        # 태그 처리
        tags = []
        if tags_raw:
            # 쉼표, 세미콜론, 슬래시 등으로 분리
            tag_separators = [",", ";", "/", "|"]
            tags_str = tags_raw
            for sep in tag_separators:
                tags_str = tags_str.replace(sep, ",")
            
            tags = [tag.strip() for tag in tags_str.split(",") if tag.strip()]
        
        return {
            "name": name,
            "address": address,
            "phone": phone,
            "description": description,
            "tags": tags
        }
    
    def create_structured_content(self, item: Dict, category: str, item_info: Dict) -> str:
        """구조화된 콘텐츠 생성"""
        lines = []
        
        # 기본 정보
        if item_info["name"]:
            lines.append(f"상호명: {item_info['name']}")
        
        if item_info["address"]:
            lines.append(f"주소: {item_info['address']}")
        
        if item_info["phone"]:
            lines.append(f"전화번호: {item_info['phone']}")
        
        # 카테고리 정보
        lines.append(f"카테고리: {self._get_category_korean(category)}")
        
        # 태그 정보
        if item_info["tags"]:
            lines.append(f"태그: {', '.join(item_info['tags'])}")
        
        # 설명 정보
        if item_info["description"]:
            lines.append(f"\n상세 정보:")
            lines.append(item_info["description"])
        
        # 추가 필드들 (카테고리별 특수 정보)
        additional_fields = self._extract_additional_fields(item, category)
        if additional_fields:
            lines.append("\n추가 정보:")
            lines.extend(additional_fields)
        
        return "\n".join(lines)
    
    def _get_category_korean(self, category: str) -> str:
        """카테고리 한글명 반환"""
        mapping = {
            "food": "맛집/음식점",
            "hotel": "숙박/호텔",
            "tour": "관광지",
            "event": "이벤트/축제"
        }
        return mapping.get(category, category)
    
    def _extract_additional_fields(self, item: Dict, category: str) -> List[str]:
        """카테고리별 추가 필드 추출"""
        additional = []
        
        # 공통 추가 필드들
        common_fields = ["운영시간", "휴무일", "주차", "입장료", "이용료", "홈페이지"]
        
        for field in common_fields:
            if field in item and item[field]:
                additional.append(f"{field}: {item[field]}")
        
        # 카테고리별 특수 필드들
        if category == "food":
            food_fields = ["메뉴", "대표메뉴", "가격대", "좌석수"]
            for field in food_fields:
                if field in item and item[field]:
                    additional.append(f"{field}: {item[field]}")
        
        elif category == "hotel":
            hotel_fields = ["객실수", "체크인", "체크아웃", "편의시설"]
            for field in hotel_fields:
                if field in item and item[field]:
                    additional.append(f"{field}: {item[field]}")
        
        elif category == "tour":
            tour_fields = ["관람시간", "추천계절", "난이도", "교통편"]
            for field in tour_fields:
                if field in item and item[field]:
                    additional.append(f"{field}: {item[field]}")
        
        return additional
    
    def create_semantic_chunks(self, content: str, max_chunk_size: Optional[int] = None) -> List[str]:
        """의미 기반 청킹"""
        if not content:
            return []
        
        # 청크 크기 설정
        chunk_size = max_chunk_size or config.chunk_size
        
        # 내용이 청크 크기보다 작으면 그대로 반환
        if len(content) <= chunk_size:
            return [content]
        
        # RecursiveCharacterTextSplitter로 분할
        chunks = self.text_splitter.split_text(content)
        
        # 너무 작은 청크들은 합치기
        merged_chunks = []
        current_chunk = ""
        
        for chunk in chunks:
            if len(current_chunk) + len(chunk) <= chunk_size:
                current_chunk += "\n" + chunk if current_chunk else chunk
            else:
                if current_chunk:
                    merged_chunks.append(current_chunk)
                current_chunk = chunk
        
        if current_chunk:
            merged_chunks.append(current_chunk)
        
        # 최소 크기 이상인 청크만 반환
        return [chunk for chunk in merged_chunks if len(chunk) >= config.min_chunk_size]
    
    def process_json_file(self, file_path: Path) -> List[DocumentChunk]:
        """JSON 파일을 처리하여 청크 생성"""
        logger.info(f"JSON 파일 처리 시작: {file_path.name}")
        
        # 데이터 로드
        data, category = self.load_json_data(file_path)
        
        all_chunks = []
        
        for idx, item in enumerate(data):
            try:
                # 기본 정보 추출
                item_info = self.extract_item_info(item, category)
                
                # 구조화된 콘텐츠 생성
                content = self.create_structured_content(item, category, item_info)
                
                # 의미 기반 청킹
                text_chunks = self.create_semantic_chunks(content)
                
                # DocumentChunk 객체 생성
                for chunk_idx, chunk_content in enumerate(text_chunks):
                    chunk_metadata = ChunkMetadata(
                        source_file=file_path.name,
                        category=category,
                        item_id=f"{category}_{idx}",
                        chunk_id=f"{category}_{idx}_{chunk_idx}",
                        name=item_info["name"],
                        address=item_info["address"],
                        phone=item_info["phone"],
                        tags=item_info["tags"],
                        original_index=idx
                    )
                    
                    all_chunks.append(DocumentChunk(
                        content=chunk_content,
                        metadata=chunk_metadata
                    ))
                
            except Exception as e:
                logger.warning(f"항목 처리 실패 (인덱스 {idx}): {e}")
                continue
        
        logger.info(f"청킹 완료: {file_path.name}, {len(all_chunks)}개 청크 생성")
        return all_chunks
    
    def process_all_data(self, data_dir: Path) -> List[DocumentChunk]:
        """모든 JSON 파일 처리"""
        logger.info(f"데이터 디렉토리 처리 시작: {data_dir}")
        
        all_chunks = []
        json_files = list(data_dir.glob("*.json"))
        
        if not json_files:
            logger.warning(f"JSON 파일을 찾을 수 없습니다: {data_dir}")
            return []
        
        for json_file in json_files:
            try:
                chunks = self.process_json_file(json_file)
                all_chunks.extend(chunks)
            except Exception as e:
                logger.error(f"파일 처리 실패 {json_file}: {e}")
                continue
        
        logger.info(f"전체 처리 완료: {len(json_files)}개 파일, {len(all_chunks)}개 청크")
        return all_chunks
    
    def save_processed_chunks(self, chunks: List[DocumentChunk], output_file: Path):
        """처리된 청크를 JSON으로 저장"""
        try:
            chunks_data = [chunk.to_dict() for chunk in chunks]
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(chunks_data, f, ensure_ascii=False, indent=2)
            
            logger.info(f"청크 데이터 저장 완료: {output_file}")
            
        except Exception as e:
            logger.error(f"청크 데이터 저장 실패: {e}")
            raise
    
    def get_chunk_statistics(self, chunks: List[DocumentChunk]) -> Dict[str, Any]:
        """청크 통계 정보 반환"""
        if not chunks:
            return {}
        
        # 카테고리별 통계
        category_stats = {}
        total_chars = 0
        chunk_sizes = []
        
        for chunk in chunks:
            category = chunk.metadata.category
            content_length = len(chunk.content)
            
            if category not in category_stats:
                category_stats[category] = {"count": 0, "total_chars": 0}
            
            category_stats[category]["count"] += 1
            category_stats[category]["total_chars"] += content_length
            
            total_chars += content_length
            chunk_sizes.append(content_length)
        
        # 평균, 최소, 최대 크기
        avg_size = sum(chunk_sizes) / len(chunk_sizes)
        min_size = min(chunk_sizes)
        max_size = max(chunk_sizes)
        
        return {
            "total_chunks": len(chunks),
            "total_characters": total_chars,
            "average_chunk_size": round(avg_size, 2),
            "min_chunk_size": min_size,
            "max_chunk_size": max_size,
            "category_stats": category_stats
        } 