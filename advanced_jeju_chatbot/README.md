# 🌴 고급 제주도 여행 챗봇

최신 RAG(Retrieval-Augmented Generation) 기술을 활용한 고성능 제주도 여행 상담 챗봇입니다.

## ✨ 주요 특징

### 🚀 성능 최적화
- **Upstage Solar Pro**: 고품질 대화 생성
- **Upstage Solar Embedding**: 일관된 임베딩 모델 사용
- **MMR 알고리즘**: 다양성 있는 검색 결과
- **하이브리드 검색**: 벡터 + 키워드 검색
- **스마트 캐싱**: 임베딩 및 쿼리 결과 캐싱

### 🧠 고급 기능
- **의미 기반 청킹**: JSON 구조를 고려한 스마트 청킹
- **쿼리 확장**: 동의어 및 유사어 자동 확장
- **카테고리 부스팅**: 쿼리 의도에 따른 결과 재랭킹
- **신뢰도 평가**: 응답 품질 자동 평가
- **배치 처리**: 여러 질문 동시 처리

### 📊 데이터
- **맛집**: 12,476개 항목
- **숙박**: 7,170개 항목  
- **관광지**: 9,186개 항목
- **이벤트**: 1,568개 항목

## 🏗️ 시스템 아키텍처

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   FastAPI       │    │   RAG Service    │    │   ChromaDB      │
│   Web Server    │ -> │   (LangChain)    │ -> │   Vector Store  │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌──────────────────┐
                       │  Upstage Models  │
                       │  - Solar Pro     │
                       │  - Solar Embed   │
                       └──────────────────┘
```

## 🔧 설치 및 설정

### 1. 환경 설정

```bash
# 프로젝트 클론
git clone <repository-url>
cd advanced_jeju_chatbot

# 가상환경 생성 (선택사항)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 또는
venv\Scripts\activate  # Windows

# 패키지 설치
pip install -r requirements.txt
```

### 2. API 키 설정

```bash
# .env 파일 생성
echo "UPSTAGE_API_KEY=your_upstage_api_key_here" > .env
```

### 3. 데이터 처리

```bash
# 전체 데이터 처리 파이프라인 실행
python setup_data.py

# 강제 재처리 (기존 데이터 무시)
python setup_data.py --force-reprocess

# 데이터 품질 검증만
python setup_data.py --validate-only

# 캐시 삭제
python setup_data.py --clear-cache
```

## 🧪 테스트

### 1. RAG 서비스 테스트

```bash
# 종합 테스트 실행
python test_rag.py

# 대화형 테스트
python test_rag.py --interactive
```

### 2. API 서버 실행

```bash
# API 서버 시작
python api/main.py

# 또는
cd api && python main.py
```

서버 실행 후 브라우저에서 `http://localhost:8002/docs` 접속하여 API 문서 확인

## 📡 API 사용법

### 1. 기본 채팅

```bash
curl -X POST "http://localhost:8002/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "제주도 맛집 추천해주세요",
    "search_type": "mmr",
    "top_k": 5
  }'
```

### 2. 필터링 검색

```bash
curl -X POST "http://localhost:8002/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "바다 근처 숙박",
    "filters": {"category": "hotel"},
    "top_k": 3
  }'
```

### 3. 배치 처리

```bash
curl -X POST "http://localhost:8002/chat/batch" \
  -H "Content-Type: application/json" \
  -d '[
    "제주도 맛집 추천해주세요",
    "한라산 등산 코스 알려주세요",
    "가족 여행지 추천해주세요"
  ]'
```

## 📋 API 엔드포인트

| 엔드포인트 | 메서드 | 설명 |
|-----------|-------|------|
| `/chat` | POST | 기본 채팅 |
| `/chat/batch` | POST | 배치 채팅 |
| `/search` | POST | 벡터 검색 |
| `/health` | GET | 서비스 상태 |
| `/stats` | GET | 서비스 통계 |
| `/docs` | GET | API 문서 |

## ⚙️ 설정 옵션

### `utils/config.py`에서 설정 가능한 항목들:

```python
# 청킹 설정
CHUNK_SIZE = 1000          # 청크 크기
CHUNK_OVERLAP = 200        # 청크 겹침
MIN_CHUNK_SIZE = 100       # 최소 청크 크기

# 검색 설정  
DEFAULT_TOP_K = 10         # 기본 검색 결과 수
MMR_DIVERSITY_SCORE = 0.3  # MMR 다양성 점수
SEARCH_TYPE = "mmr"        # 기본 검색 타입

# API 설정
API_HOST = "0.0.0.0"       # 서버 호스트
API_PORT = 8002            # 서버 포트
```

## 🔍 검색 타입 비교

| 타입 | 특징 | 사용 시기 |
|------|------|----------|
| `similarity` | 순수 의미 유사도 | 정확한 매칭이 필요할 때 |
| `mmr` | 관련성 + 다양성 | 다양한 옵션을 원할 때 (기본값) |
| `hybrid` | 벡터 + 키워드 | 종합적인 검색이 필요할 때 |

## 📊 성능 모니터링

### 1. 서비스 상태 확인
```bash
curl http://localhost:8002/health
```

### 2. 성능 통계 조회
```bash
curl http://localhost:8002/stats
```

### 3. 로그 모니터링
```bash
# 실시간 로그 확인
tail -f data/logs/chatbot.log

# 에러 로그 필터링
grep "ERROR" data/logs/chatbot.log
```

## 🚀 성능 최적화 팁

### 1. 임베딩 캐싱
- 동일한 텍스트의 재임베딩 방지
- 디스크 기반 영구 캐싱
- 캐시 히트율 모니터링

### 2. 청킹 전략
- 의미 단위 분할로 검색 품질 향상
- 메타데이터 활용으로 필터링 성능 개선
- 적절한 청크 크기로 처리 속도 최적화

### 3. 검색 최적화
- MMR로 다양성 확보
- 카테고리 부스팅으로 정확도 향상
- 쿼리 확장으로 재현율 개선

## 🐛 문제 해결

### 1. 벡터 DB 연결 실패
```bash
# 데이터 재처리
python setup_data.py --force-reprocess
```

### 2. 임베딩 오류  
```bash
# API 키 확인
echo $UPSTAGE_API_KEY

# 캐시 삭제 후 재시도
python setup_data.py --clear-cache
```

### 3. 메모리 부족
```bash
# 청킹 크기 조정
# config.py에서 CHUNK_SIZE를 500으로 변경
```

## 📈 확장 계획

### 1. LangGraph 전환
- Multi-Agent 시스템으로 업그레이드
- 복잡한 대화 플로우 지원
- 메모리 및 개인화 기능 추가

### 2. 실시간 데이터 연동
- 제주도 관광공사 API 연동
- 실시간 날씨/교통 정보
- 이벤트 및 축제 정보 업데이트

### 3. 다국어 지원
- 영어/중국어/일본어 지원
- 다국어 임베딩 모델 적용
- 언어별 최적화된 프롬프트

## 📞 지원 및 문의

- **이슈 리포트**: GitHub Issues
- **기능 요청**: GitHub Discussions  
- **문서**: `/docs` 엔드포인트 참조

---

⭐ **Star**를 눌러주시면 프로젝트 발전에 큰 도움이 됩니다! 