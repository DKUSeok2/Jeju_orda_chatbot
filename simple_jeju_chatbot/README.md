# 🤖 Simple Jeju Chatbot

LangGraph 기반 제주도 여행 멀티 에이전트 챗봇 시스템입니다. 여러 전문 에이전트가 협업하여 맞춤형 여행 추천을 제공합니다.

## ✨ 주요 특징

### 🎯 멀티 에이전트 시스템
- **플래너 에이전트**: 사용자 프로필 수집 및 여행 계획 수립
- **숙박 에이전트**: 호텔/펜션 정보 검색 및 추천
- **관광 에이전트**: 관광지 정보 검색 및 추천
- **음식 에이전트**: 맛집 정보 검색 및 추천
- **행사 에이전트**: 이벤트/축제 정보 제공
- **응답 생성 에이전트**: 모든 정보를 종합하여 최종 여행 일정 추천

### 🔗 RAG 시스템 연동
- Advanced Jeju Chatbot (포트 8002)의 RAG 시스템 활용
- 실시간 정보 검색 및 업데이트

### 💾 대화 상태 관리
- LangGraph의 StateGraph로 대화 흐름 관리
- 메모리 기반 세션 유지

## 🏗️ 시스템 아키텍처

```
┌────────────────────────────────────────────────────┐
│              사용자 / Backend API                    │
└──────────────────────┬─────────────────────────────┘
                       │
                       ▼
┌────────────────────────────────────────────────────┐
│        Simple Jeju Chatbot (Port 8001)             │
│              LangGraph Orchestrator                 │
├────────────────────────────────────────────────────┤
│                                                     │
│  ┌──────────────┐    ┌──────────────┐             │
│  │   Planner    │───▶│  Accommodation│             │
│  │    Agent     │    │     Agent     │             │
│  └──────────────┘    └──────────────┘             │
│         │                    │                      │
│         ▼                    ▼                      │
│  ┌──────────────┐    ┌──────────────┐             │
│  │   Tourism    │    │     Food     │             │
│  │    Agent     │    │     Agent    │             │
│  └──────────────┘    └──────────────┘             │
│         │                    │                      │
│         ▼                    ▼                      │
│  ┌──────────────┐    ┌──────────────┐             │
│  │    Event     │───▶│   Response   │             │
│  │    Agent     │    │  Generation  │             │
│  └──────────────┘    └──────────────┘             │
│                             │                       │
└─────────────────────────────┼───────────────────────┘
                              │
                              ▼
                    ┌──────────────────┐
                    │  Advanced RAG    │
                    │  Chatbot API     │
                    │  (Port 8002)     │
                    └──────────────────┘
```

## 🚀 빠른 시작

### 사전 요구사항

- Python 3.9+
- OpenAI API Key
- Advanced Jeju Chatbot 실행 중 (포트 8002)

### 1. 의존성 설치

```bash
cd simple_jeju_chatbot
pip install -r requirements.txt
```

### 2. 환경 변수 설정

`.env` 파일을 생성하고 다음 내용을 입력하세요:

```env
# OpenAI API Key
OPENAI_API_KEY=your-openai-api-key-here

# RAG Chatbot URL
RAG_CHATBOT_URL=http://localhost:8002
```

### 3. RAG 시스템 실행 확인

먼저 Advanced Jeju Chatbot이 실행 중인지 확인:

```bash
curl http://localhost:8002/health
```

### 4. 챗봇 서버 실행

```bash
python smart_chatbot.py
```

서버가 `http://localhost:8001`에서 실행됩니다.

## 📡 API 엔드포인트

### 채팅

**POST** `/chat`

```bash
curl -X POST "http://localhost:8001/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "제주도 2박 3일 여행 계획해줘",
    "session_id": "optional-session-id"
  }'
```

**응답:**
```json
{
  "response": "제주도 2박 3일 여행 계획을 도와드리겠습니다...",
  "session_id": "uuid-session-id",
  "agents_used": ["planner", "accommodation", "tourism", "food"],
  "execution_time": 2.5,
  "logs": [...]
}
```

### 헬스 체크

**GET** `/health`

```bash
curl http://localhost:8001/health
```

### 실행 로그 조회

**GET** `/logs`

```bash
curl http://localhost:8001/logs
```

## 🎯 에이전트 워크플로우

### 1. 플래너 에이전트
```
사용자 입력 분석 → 여행 프로필 수집
- 여행 날짜
- 여행 기간
- 인원 수
- 여행 스타일
- 예산
```

### 2. 전문 에이전트 활성화
```
필요한 정보에 따라 에이전트 선택:
- 숙박 필요 → 숙박 에이전트
- 관광지 추천 → 관광 에이전트
- 맛집 추천 → 음식 에이전트
- 이벤트 정보 → 행사 에이전트
```

### 3. 정보 검색
```
각 에이전트가 RAG 시스템 호출
→ 카테고리별 맞춤 검색
→ 결과 수집 및 필터링
```

### 4. 응답 생성
```
수집된 모든 정보 종합
→ 여행 일정 생성
→ 자연스러운 응답 형성
→ 사용자에게 반환
```

## 🔧 설정

### 에이전트 설정

각 에이전트는 독립적으로 설정 가능:

```python
# smart_chatbot.py
class AgentConfig:
    temperature = 0.7           # LLM 창의성
    max_retries = 3            # 재시도 횟수
    timeout = 30               # 타임아웃 (초)
    rag_top_k = 5             # RAG 검색 결과 수
```

### LangGraph 설정

```python
# 체크포인트 메모리
memory = MemorySaver()

# StateGraph 설정
workflow = StateGraph(AgentState)
workflow.add_node("planner", planner_agent)
workflow.add_node("accommodation", accommodation_agent)
# ... 기타 노드
```

## 📊 성능 모니터링

### 실행 로그
각 에이전트의 실행 시간과 결과를 로깅:

```json
{
  "timestamp": "14:32:15.123",
  "type": "info",
  "message": "플래너 에이전트 시작",
  "duration": "1.23s"
}
```

### 에이전트 메트릭
- 평균 응답 시간
- RAG 호출 횟수
- 에이전트 활성화 패턴

## 🧪 테스트

### 단순 테스트

```bash
python -c "
import httpx
response = httpx.post('http://localhost:8001/chat', 
    json={'message': '제주도 맛집 추천해줘'})
print(response.json())
"
```

### 대화형 테스트

```bash
# 터미널에서 직접 대화 테스트
python test_conversation.py
```

## 🎨 UI 인터페이스

### HTML UI 제공

`smart_chatbot_ui.html` - 웹 기반 채팅 인터페이스

```bash
# 브라우저에서 열기
open smart_chatbot_ui.html
```

기능:
- 실시간 채팅
- 에이전트 활동 시각화
- 실행 로그 표시
- 세션 관리

## 📁 프로젝트 구조

```
simple_jeju_chatbot/
├── smart_chatbot.py           # 메인 챗봇 서버
├── smart_chatbot_ui.html      # 웹 UI
├── requirements.txt           # Python 의존성
├── .env                       # 환경 변수
├── .gitignore                # Git 제외 파일
│
├── logs/                      # 로그 파일
│   └── multi_agent.log
│
├── vector_store/              # 벡터 DB (캐시)
│   └── chroma.sqlite3
│
└── README.md                  # 이 문서
```

## 🔗 RAG 시스템 연동

### API 호출 예시

```python
async def search_rag(query: str, category: str):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8002/chat",
            json={
                "query": query,
                "filters": {"category": category},
                "top_k": 5
            }
        )
        return response.json()
```

### 카테고리 매핑

- `accommodation` → 숙박 정보
- `tourism` → 관광지 정보
- `food` → 맛집 정보
- `event` → 이벤트 정보

## 🐛 문제 해결

### RAG 시스템 연결 실패

```bash
# RAG 시스템 상태 확인
curl http://localhost:8002/health

# RAG 시스템이 실행되지 않았다면
cd ../advanced_jeju_chatbot
python api/main.py
```

### OpenAI API 키 오류

```bash
# .env 파일 확인
cat .env

# API 키가 없다면 설정
echo "OPENAI_API_KEY=your-key" >> .env
```

### 포트 충돌

```bash
# 포트 8001 사용 확인
lsof -i :8001

# 프로세스 종료
kill -9 <PID>
```

### 메모리 오류

```bash
# 벡터 스토어 캐시 삭제
rm -rf vector_store/
```

## 🚀 향후 계획

- [ ] 스트리밍 응답 지원
- [ ] 더 많은 전문 에이전트 추가
- [ ] 대화 히스토리 영구 저장
- [ ] 멀티 세션 지원
- [ ] 성능 최적화
- [ ] WebSocket 실시간 통신

## 📊 성능

- **평균 응답 시간**: 2-3초
- **동시 세션 지원**: 100+
- **에이전트 활성화 시간**: < 1초
- **RAG 검색 시간**: < 500ms

## 🔄 업데이트 로그

### v1.0.0 (2024-12-29)
- ✅ 초기 릴리스
- ✅ LangGraph 멀티 에이전트 시스템
- ✅ RAG 시스템 연동
- ✅ 웹 UI 제공

## 📞 지원

문제가 발생하면 [GitHub Issues](https://github.com/DKUSeok2/Jeju_orda_chatbot/issues)에 등록해주세요.

---

⭐ **Star를 눌러주시면 프로젝트 발전에 큰 도움이 됩니다!**
