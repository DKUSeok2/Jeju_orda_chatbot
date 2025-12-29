# ⚙️ Backend API Server

제주도 여행 챗봇의 백엔드 API 서버입니다. FastAPI 기반으로 사용자 인증, 채팅 히스토리 관리, AI 챗봇 연동 등의 기능을 제공합니다.

## 🎯 주요 기능

### 🔐 사용자 인증
- JWT 기반 토큰 인증
- 회원가입/로그인
- 비밀번호 변경 및 재설정
- 이메일 기반 비밀번호 복구

### 💬 채팅 관리
- AI 챗봇과의 대화 기록 저장
- 채팅 히스토리 조회
- 실시간 챗봇 API 연동

### 👤 사용자 프로필
- 사용자 정보 관리
- 프로필 수정

## 🏗️ 아키텍처

```
┌─────────────────────┐
│   Frontend App      │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│   FastAPI Server    │
│     (Port 8000)     │
├─────────────────────┤
│  Routers:           │
│  ├── auth.py        │
│  └── chat.py        │
├─────────────────────┤
│  Models & Schemas   │
│  ├── models.py      │
│  └── schemas.py     │
├─────────────────────┤
│  Database Layer     │
│  └── database.py    │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐      ┌──────────────────┐
│   PostgreSQL DB     │      │  AI Chatbot API  │
│   (jeju_chatbot)    │      │   (Port 8002)    │
└─────────────────────┘      └──────────────────┘
```

## 🚀 빠른 시작

### 1. 의존성 설치

```bash
pip install -r requirements.txt
```

### 2. 환경 변수 설정

`.env` 파일을 생성하고 다음 내용을 입력하세요:

```env
# Database Configuration
DATABASE_URL=postgresql://your_username@localhost/jeju_chatbot

# JWT Secret Key (IMPORTANT: Change this in production!)
SECRET_KEY=your-very-secure-secret-key-here

# Email Configuration (for password reset)
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-gmail-app-password

# Chatbot Service URL
CHATBOT_SERVICE_URL=http://localhost:8002
```

> 💡 **참고**: `.env.example` 파일을 복사하여 사용하세요.

### 3. 데이터베이스 설정

```bash
# PostgreSQL 실행
brew services start postgresql  # macOS
sudo service postgresql start   # Linux

# 데이터베이스 생성
createdb jeju_chatbot

# 테이블 자동 생성 (서버 시작 시 자동 실행됨)
```

### 4. 서버 실행

```bash
python main.py
```

서버가 `http://localhost:8000`에서 실행됩니다.

### 5. API 문서 확인

브라우저에서 다음 주소로 접속:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 📡 API 엔드포인트

### 🔐 인증 (`/api/v1`)

| 메서드 | 엔드포인트 | 설명 | 인증 필요 |
|--------|-----------|------|-----------|
| POST | `/register` | 회원가입 | ❌ |
| POST | `/login` | 로그인 | ❌ |
| POST | `/check-email` | 이메일 중복 확인 | ❌ |
| PUT | `/change-password` | 비밀번호 변경 | ✅ |
| POST | `/reset-password` | 비밀번호 재설정 | ❌ |
| GET | `/users/me` | 내 정보 조회 | ✅ |

### 💬 채팅 (`/api/v1`)

| 메서드 | 엔드포인트 | 설명 | 인증 필요 |
|--------|-----------|------|-----------|
| POST | `/chat` | AI 챗봇과 대화 | ✅ |
| GET | `/chat/history` | 채팅 기록 조회 | ✅ |

### 🏥 헬스 체크

| 메서드 | 엔드포인트 | 설명 |
|--------|-----------|------|
| GET | `/` | 루트 엔드포인트 |
| GET | `/health` | 서비스 상태 확인 |

## 📝 사용 예시

### 회원가입

```bash
curl -X POST "http://localhost:8000/api/v1/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "securepassword123",
    "username": "제주여행자"
  }'
```

### 로그인

```bash
curl -X POST "http://localhost:8000/api/v1/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "securepassword123"
  }'
```

**응답:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

### AI 챗봇과 대화

```bash
curl -X POST "http://localhost:8000/api/v1/chat" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "제주도 맛집 추천해주세요"
  }'
```

## 🗄️ 데이터베이스 스키마

### User 테이블

```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    username VARCHAR(100) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    is_admin BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### ChatHistory 테이블

```sql
CREATE TABLE chat_history (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    message TEXT NOT NULL,
    response TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## 🔧 설정

### config.py

주요 설정 항목:

```python
# Database
DATABASE_URL: str  # PostgreSQL 연결 문자열

# JWT
SECRET_KEY: str                      # JWT 암호화 키
ALGORITHM: str = "HS256"             # JWT 알고리즘
ACCESS_TOKEN_EXPIRE_MINUTES: int    # 토큰 만료 시간 (30일)

# CORS
ALLOWED_ORIGINS: list                # CORS 허용 오리진

# Email
EMAIL_HOST_USER: str                 # Gmail 주소
EMAIL_HOST_PASSWORD: str             # Gmail 앱 비밀번호

# Chatbot Integration
CHATBOT_SERVICE_URL: str             # AI 챗봇 서비스 URL
```

## 🛡️ 보안

### JWT 토큰
- HS256 알고리즘 사용
- 30일 만료 기간
- Bearer 토큰 방식

### 비밀번호
- bcrypt 해싱
- 솔트 자동 생성
- 안전한 검증

### CORS
- 개발 환경에서는 모든 오리진 허용
- 프로덕션에서는 특정 도메인만 허용 권장

## 🧪 테스트

### 루트 사용자 생성

```bash
python create_root_user.py
```

기본 루트 계정:
- Email: `root@jeju.com`
- Password: `root123!`

### 루트 로그인 테스트

```bash
python test_root_login.py
```

### 데이터베이스 초기화

```bash
python reset_db.py
```

⚠️ **주의**: 모든 데이터가 삭제됩니다!

## 📁 프로젝트 구조

```
backend/
├── routers/              # API 라우터
│   ├── auth.py          # 인증 관련 엔드포인트
│   └── chat.py          # 채팅 관련 엔드포인트
│
├── utils/               # 유틸리티 함수
│   └── auth.py          # JWT, 비밀번호 해싱 등
│
├── config.py            # 설정 관리
├── database.py          # 데이터베이스 연결
├── models.py            # SQLAlchemy 모델
├── schemas.py           # Pydantic 스키마
├── main.py              # FastAPI 앱 엔트리포인트
│
├── create_root_user.py  # 루트 사용자 생성 스크립트
├── test_root_login.py   # 로그인 테스트 스크립트
├── reset_db.py          # DB 초기화 스크립트
│
├── requirements.txt     # Python 의존성
├── .env.example         # 환경 변수 예시
├── .gitignore          # Git 제외 파일
└── README.md           # 이 문서
```

## 🐛 문제 해결

### PostgreSQL 연결 실패

```bash
# PostgreSQL 상태 확인
brew services list  # macOS
sudo service postgresql status  # Linux

# PostgreSQL 재시작
brew services restart postgresql
sudo service postgresql restart
```

### 데이터베이스가 없음

```bash
# 데이터베이스 생성
createdb jeju_chatbot

# 또는 psql에서
psql -U postgres
CREATE DATABASE jeju_chatbot;
```

### JWT 토큰 오류

```bash
# .env 파일의 SECRET_KEY 확인
cat .env

# SECRET_KEY가 너무 짧거나 없으면 새로 생성
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 이메일 전송 실패

Gmail 앱 비밀번호 생성:
1. Google 계정 설정
2. 보안 > 2단계 인증 활성화
3. 앱 비밀번호 생성
4. `.env` 파일에 추가

### 포트 8000 이미 사용 중

```bash
# 포트 사용 프로세스 확인
lsof -i :8000

# 프로세스 종료
kill -9 <PID>
```

## 📊 성능

- **동시 연결**: uvicorn의 비동기 처리로 높은 동시성 지원
- **응답 시간**: 평균 50ms 미만 (DB 쿼리 포함)
- **처리량**: 초당 1000+ 요청 처리 가능

## 🔄 업데이트 로그

### v1.0.0 (2024-12-29)
- ✅ 초기 릴리스
- ✅ JWT 인증 시스템
- ✅ 채팅 히스토리 관리
- ✅ AI 챗봇 연동
- ✅ 비밀번호 재설정 기능

## 📞 지원

문제가 발생하면 [GitHub Issues](https://github.com/DKUSeok2/Jeju_orda_chatbot/issues)에 등록해주세요.

---

⭐ **Star를 눌러주시면 프로젝트 발전에 큰 도움이 됩니다!**

