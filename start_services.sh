#!/bin/bash

# 제주도 여행 챗봇 서비스 시작 스크립트

echo "🚀 제주도 여행 챗봇 시스템 시작 중..."

# 터미널 창을 여러개 띄워서 각 서비스 실행

# 1. RAG 서비스 시작 (8002 포트)
echo "📚 RAG 서비스 시작 중... (포트 8002)"
osascript -e 'tell app "Terminal" to do script "cd '"$(pwd)"'/advanced_jeju_chatbot && python api/main.py"'

# 잠시 대기
sleep 3

# 2. 챗봇 서비스 시작 (8001 포트)
echo "🤖 챗봇 서비스 시작 중... (포트 8001)"
osascript -e 'tell app "Terminal" to do script "cd '"$(pwd)"'/simple_jeju_chatbot && python smart_chatbot.py"'

# 잠시 대기
sleep 3

# 3. Backend API 서버 시작 (8000 포트)
echo "🔧 Backend API 서버 시작 중... (포트 8000)"
osascript -e 'tell app "Terminal" to do script "cd '"$(pwd)"'/backend && python main.py"'

# 잠시 대기
sleep 3

# 4. Flutter 앱 실행
echo "📱 Flutter 앱 시작 중..."
osascript -e 'tell app "Terminal" to do script "cd '"$(pwd)"'/orda_app && flutter run"'

echo ""
echo "✅ 모든 서비스가 시작되었습니다!"
echo ""
echo "🌐 서비스 접근 URL:"
echo "  - RAG API: http://localhost:8002/docs"
echo "  - 챗봇 API: http://localhost:8001/health"
echo "  - Backend API: http://localhost:8000/docs"
echo "  - Flutter 앱: 시뮬레이터에서 실행됨"
echo ""
echo "⚠️  주의사항:"
echo "  1. 각 서비스의 .env 파일에 API 키가 설정되어 있어야 합니다"
echo "  2. PostgreSQL 데이터베이스가 실행 중이어야 합니다"
echo "  3. 서비스 시작 순서: RAG → 챗봇 → Backend → Flutter"
echo ""