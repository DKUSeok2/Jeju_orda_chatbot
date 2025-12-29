# 🌴 Jeju Orda Chatbot

> 제주도 여행을 위한 AI 기반 스마트 여행 어시스턴트

제주도 여행 계획부터 실시간 정보 제공까지, 최신 AI 기술을 활용한 종합 여행 플랫폼입니다.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.9%2B-blue)](https://www.python.org/)
[![Flutter](https://img.shields.io/badge/Flutter-3.0%2B-blue)](https://flutter.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104%2B-green)](https://fastapi.tiangolo.com/)

## 📋 목차

- [주요 특징](#-주요-특징)
- [시스템 아키텍처](#️-시스템-아키텍처)
- [빠른 시작](#-빠른-시작)
- [프로젝트 구조](#-프로젝트-구조)
- [기술 스택](#-기술-스택)
- [API 문서](#-api-문서)
- [라이선스](#-라이선스)

## ✨ 주요 특징

### 🤖 AI 기반 여행 추천
- **RAG 시스템**: 30,000+ 제주도 여행 데이터 기반 정확한 정보 제공
- **Upstage Solar Pro**: 고품질 자연어 대화 생성
- **스마트 검색**: MMR 알고리즘으로 다양하고 관련성 높은 결과 제공

### 📱 크로스 플랫폼 모바일 앱
- **Flutter 기반**: iOS/Android 동시 지원
- **직관적 UI/UX**: 간편한 여행 계획 및 정보 검색
- **실시간 채팅**: AI 챗봇과 자연스러운 대화

### 🔐 안전한 사용자 관리
- **JWT 인증**: 안전한 사용자 세션 관리
- **PostgreSQL**: 안정적인 데이터 저장
- **비밀번호 재설정**: 이메일 기반 복구 시스템

### 📊 풍부한 여행 데이터
- 🍽️ **맛집**: 12,476개 장소
- 🏨 **숙박**: 7,170개 숙소
- 🎯 **관광지**: 9,186개 명소
- 🎉 **이벤트**: 1,568개 축제/행사

## 🏗️ 시스템 아키텍처

```
┌─────────────────────────────────────────────────────────┐
│                     사용자                                │
│                  (iOS / Android)                         │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
┌───────────────────────────────────────────────────────────┐
│                  Flutter Mobile App                        │
│                   (orda_app)                              │
│                   Port: Mobile                            │
└───────────────────────┬───────────────────────────────────┘
                        │
                        ▼
┌───────────────────────────────────────────────────────────┐
│                  Backend API Server                        │
│                    (FastAPI)                              │
│                   Port: 8000                              │
│  ┌─────────────┬──────────────┬─────────────────┐        │
│  │    Auth     │     Chat     │   User Profile  │        │
│  │  Endpoint   │   Endpoint   │    Endpoint     │        │
│  └──────┬──────┴──────┬───────┴────────┬────────┘        │
└─────────┼─────────────┼────────────────┼──────────────────┘
          │             │                │
          ▼             ▼                ▼
┌──────────────┐  ┌──────────────────────────────────┐
│ PostgreSQL   │  │    AI Chatbot Service            │
│   Database   │  │   (advanced_jeju_chatbot)        │
│              │  │        Port: 8002                │
│  • Users     │  │  ┌────────────────────────────┐  │
│  • Sessions  │  │  │   RAG System               │  │
│  • Chats     │  │  │  - Upstage Solar Pro       │  │
│              │  │  │  - Solar Embedding         │  │
│              │  │  │  - LangChain Framework     │  │
└──────────────┘  │  └─────────────┬──────────────┘  │
                  │                │                  │
                  │                ▼                  │
                  │  ┌────────────────────────────┐  │
                  │  │   ChromaDB Vector Store    │  │
                  │  │   30,000+ Documents        │  │
                  │  └────────────────────────────┘  │
                  └──────────────────────────────────┘
```

## 🚀 빠른 시작

### 사전 요구사항

- Python 3.9+
- Flutter 3.0+
- PostgreSQL 14+
- Upstage API Key ([발급받기](https://console.upstage.ai/))

### 1. 저장소 클론

```bash
git clone https://github.com/DKUSeok2/Jeju_orda_chatbot.git
cd Jeju_orda_chatbot
```

### 2. 환경 변수 설정

각 폴더에 `.env` 파일 생성:

**backend/.env**
```env
DATABASE_URL=postgresql://your_username@localhost/jeju_chatbot
SECRET_KEY=your-secure-secret-key
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-gmail-app-password
```

**advanced_jeju_chatbot/.env**
```env
UPSTAGE_API_KEY=your-upstage-api-key
```

### 3. 자동 실행 (권장)

```bash
chmod +x start_services.sh
./start_services.sh
```

이 스크립트는 다음을 순차적으로 실행합니다:
1. AI RAG Service (포트 8002)
2. Multi-Agent Chatbot (포트 8001)
3. Backend API Server (포트 8000)
4. Flutter Mobile App

### 4. 수동 실행

각 서비스를 별도 터미널에서 실행:

**터미널 1: AI RAG Service**
```bash
cd advanced_jeju_chatbot
pip install -r requirements.txt
python setup_data.py
python api/main.py
```

**터미널 2: Multi-Agent Chatbot**
```bash
cd simple_jeju_chatbot
pip install -r requirements.txt
python smart_chatbot.py
```

**터미널 3: Backend API**
```bash
cd backend
pip install -r requirements.txt
python main.py
```

**터미널 4: Flutter App**

**터미널 3: Flutter App**
```bash
cd orda_app
flutter pub get
flutter run
```

### 5. 접속 확인

- 🤖 **AI RAG API**: http://localhost:8002/docs
- 💬 **Multi-Agent Chatbot**: http://localhost:8001/health
- ⚙️ **Backend API**: http://localhost:8000/docs
- 📱 **Flutter App**: 시뮬레이터/에뮬레이터에서 실행

## 📁 프로젝트 구조

```
Jeju_orda_chatbot/
├── 📱 orda_app/                    # Flutter 모바일 앱
│   ├── lib/                        # Dart 소스 코드
│   ├── assets/                     # 이미지, 폰트 등
│   └── README.md
│
├── ⚙️ backend/                      # FastAPI 백엔드 서버
│   ├── routers/                    # API 라우터
│   │   ├── auth.py                 # 인증 엔드포인트
│   │   └── chat.py                 # 채팅 엔드포인트
│   ├── models.py                   # 데이터베이스 모델
│   ├── schemas.py                  # Pydantic 스키마
│   ├── config.py                   # 설정 관리
│   └── README.md
│
├── 🤖 advanced_jeju_chatbot/       # AI RAG 챗봇 시스템
│   ├── api/                        # FastAPI 서버
│   ├── core/                       # 핵심 RAG 로직
│   │   ├── chunking.py            # 문서 청킹
│   │   ├── embeddings.py          # 임베딩 생성
│   │   └── retriever.py           # 검색 시스템
│   ├── services/                   # 비즈니스 로직
│   ├── data/                       # 제주도 여행 데이터
│   │   ├── raw/                   # 원본 데이터
│   │   ├── processed/             # 처리된 데이터
│   │   └── vector_store/          # 벡터 DB
│   └── README.md
│
├── 💬 simple_jeju_chatbot/         # 멀티 에이전트 챗봇
│   ├── smart_chatbot.py           # LangGraph 에이전트
│   ├── smart_chatbot_ui.html      # 웹 UI
│   └── README.md
│
├── 🚀 start_services.sh            # 통합 실행 스크립트
├── 📝 README.md                    # 프로젝트 문서 (이 파일)
├── 🔒 .gitignore                   # Git 제외 파일
└── ⚖️ LICENSE                      # 라이선스 정보
```

## 🛠️ 기술 스택

### Frontend (Mobile)
- **Flutter** 3.0+ - 크로스 플랫폼 모바일 프레임워크
- **Dart** - Flutter 프로그래밍 언어
- **HTTP/Dio** - API 통신

### Backend (API Server)
- **FastAPI** - 고성능 Python 웹 프레임워크
- **SQLAlchemy** - ORM (Object-Relational Mapping)
- **PostgreSQL** - 관계형 데이터베이스
- **JWT** - 인증 토큰
- **Python-Jose** - JWT 암호화

### AI Chatbot (RAG System)
- **LangChain** - LLM 애플리케이션 프레임워크
- **Upstage Solar Pro** - 한국어 특화 LLM
- **Upstage Solar Embedding** - 임베딩 모델
- **ChromaDB** - 벡터 데이터베이스
- **FastAPI** - API 서버

### DevOps
- **Git** - 버전 관리
- **GitHub** - 소스 코드 호스팅
- **Shell Script** - 자동화 스크립트

## 📡 API 문서

### Backend API (포트 8000)

#### 인증
- `POST /api/v1/register` - 회원가입
- `POST /api/v1/login` - 로그인
- `PUT /api/v1/change-password` - 비밀번호 변경
- `POST /api/v1/reset-password` - 비밀번호 재설정

#### 채팅
- `POST /api/v1/chat` - AI 챗봇과 대화
- `GET /api/v1/chat/history` - 채팅 기록 조회

#### 사용자
- `GET /api/v1/users/me` - 내 정보 조회
- `PUT /api/v1/users/me` - 내 정보 수정

### AI Chatbot API (포트 8002)

#### 채팅
- `POST /chat` - 일반 질의응답
- `POST /chat/batch` - 배치 질의응답
- `POST /search` - 벡터 검색

#### 모니터링
- `GET /health` - 서비스 상태
- `GET /stats` - 성능 통계

자세한 API 스펙은 각 서비스 실행 후 `/docs` 엔드포인트에서 확인 가능합니다.

## 🎯 주요 기능

### 1. 스마트 여행 추천
- 사용자 선호도 기반 맞춤 추천
- 30,000+ 실제 제주도 데이터
- 카테고리별 필터링 (맛집, 숙박, 관광지, 이벤트)

### 2. 자연스러운 대화
- 한국어 특화 LLM (Upstage Solar Pro)
- 문맥 이해 및 연속 대화 지원
- 의도 파악 및 적절한 응답 생성

### 3. 정확한 정보 검색
- RAG (Retrieval-Augmented Generation) 기술
- 벡터 검색 + 키워드 검색 하이브리드
- MMR 알고리즘으로 다양성 확보

### 4. 사용자 관리
- 안전한 JWT 인증
- 채팅 히스토리 저장
- 프로필 관리

## 🧪 테스트

### Backend 테스트
```bash
cd backend
pytest
```

### AI Chatbot 테스트
```bash
cd advanced_jeju_chatbot
python test_rag.py
```

### Flutter 테스트
```bash
cd orda_app
flutter test
```

## 🐛 문제 해결

### PostgreSQL 연결 실패
```bash
# PostgreSQL 실행 확인
brew services list
brew services start postgresql

# 데이터베이스 생성
createdb jeju_chatbot
```

### API 키 오류
```bash
# .env 파일 확인
cat backend/.env
cat advanced_jeju_chatbot/.env
```

### 포트 충돌
```bash
# 포트 사용 확인
lsof -i :8000
lsof -i :8002

# 프로세스 종료
kill -9 <PID>
```

## 🚀 향후 계획

- [ ] WebSocket 실시간 채팅
- [ ] 여행 일정 자동 생성
- [ ] 실시간 날씨/교통 정보 연동
- [ ] 소셜 로그인 (카카오, 네이버)
- [ ] 다국어 지원 (영어, 중국어, 일본어)
- [ ] 리뷰 및 평점 시스템
- [ ] 지도 기반 장소 탐색
- [ ] 오프라인 모드 지원

## 👥 기여하기

이 프로젝트에 기여하고 싶으시다면:

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📄 라이선스

이 프로젝트는 MIT 라이선스 하에 배포됩니다. 자세한 내용은 [LICENSE](LICENSE) 파일을 참조하세요.

## 📞 문의

- **이메일**: ysoh20@naver.com
- **GitHub Issues**: [Issues 페이지](https://github.com/DKUSeok2/Jeju_orda_chatbot/issues)

## 🙏 감사의 말

- [Upstage](https://www.upstage.ai/) - Solar Pro LLM 및 Embedding 제공
- [Visit Jeju](https://www.visitjeju.net/) - 제주도 여행 데이터
- [LangChain](https://www.langchain.com/) - RAG 프레임워크

---

<div align="center">

**⭐ 이 프로젝트가 도움이 되셨다면 Star를 눌러주세요! ⭐**

Made with ❤️ for Jeju Island Travelers

[맨 위로 올라가기](#-jeju-orda-chatbot)

</div>

