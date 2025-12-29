"""
🌴 LangGraph 기반 제주도 여행 멀티 에이전트 시스템
- 플래너 에이전트: 사용자 프로필 수집
- 숙박 에이전트: 호텔/펜션 정보 검색
- 관광 에이전트: 관광지 정보 검색  
- 음식 에이전트: 맛집 정보 검색
- 행사 에이전트: 이벤트 정보 검색
- 응답 생성 에이전트: 최종 일정 추천
"""

import asyncio
import httpx
import json
from typing import Dict, List, Optional, TypedDict
from dataclasses import dataclass, asdict
from datetime import datetime
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

import os
from dotenv import load_dotenv

# .env 파일 로딩
load_dotenv()

# 환경변수에서 API 키 가져오기
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# 글로벌 로그 수집기
execution_logs = []

def add_log(message: str, log_type: str = "info"):
    """실행 로그 추가"""
    global execution_logs
    timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    log_entry = {
        "timestamp": timestamp,
        "type": log_type,
        "message": message
    }
    execution_logs.append(log_entry)
    print(message)  # 기존 콘솔 출력 유지

def clear_logs():
    """로그 초기화"""
    global execution_logs
    execution_logs = []

def get_logs():
    """현재 로그 반환"""
    global execution_logs
    return execution_logs.copy()

@dataclass
class UserProfile:
    """사용자 프로필 정보"""
    travel_dates: Optional[str] = None
    duration: Optional[str] = None  
    group_type: Optional[str] = None
    interests: List[str] = None
    budget: Optional[str] = None
    travel_region: Optional[str] = None
    
    def __post_init__(self):
        if self.interests is None:
            self.interests = []
    
    def to_dict(self):
        return asdict(self)
    
    def get_summary(self) -> str:
        """프로필 요약 텍스트 생성"""
        summary_parts = []
        if self.travel_dates:
            summary_parts.append(f"날짜: {self.travel_dates}")
        if self.duration:
            summary_parts.append(f"기간: {self.duration}")
        if self.group_type:
            summary_parts.append(f"여행 유형: {self.group_type}")
        if self.interests:
            summary_parts.append(f"관심사: {', '.join(self.interests)}")
        if self.budget:
            summary_parts.append(f"예산: {self.budget}")
        if self.travel_region:
            summary_parts.append(f"여행지역: {self.travel_region}")
        
        return " | ".join(summary_parts) if summary_parts else "정보 없음"

# LangGraph State 정의
class GraphState(TypedDict):
    """그래프 상태"""
    user_message: str
    conversation_history: List[Dict]
    user_profile: UserProfile
    hotel_results: List[Dict]
    travel_results: List[Dict] 
    food_results: List[Dict]
    event_results: List[Dict]
    final_response: str
    profile_ready: bool
    search_duration: float  # 순수 검색 시간 추가
    search_queries: Dict  # 사용된 검색 쿼리들
    timing_details: Dict  # 상세 시간 분석
    execution_logs: List[Dict]  # 실행 로그
    llm_calls_count: int  # LLM 호출 횟수

# 공용 LLM 인스턴스들 (각 에이전트별 독립 LLM)
profile_llm = ChatOpenAI(api_key=OPENAI_API_KEY, model="gpt-4-turbo", temperature=0.7)
hotel_llm = ChatOpenAI(api_key=OPENAI_API_KEY, model="gpt-4-turbo", temperature=0.7)
travel_llm = ChatOpenAI(api_key=OPENAI_API_KEY, model="gpt-4-turbo", temperature=0.7)
food_llm = ChatOpenAI(api_key=OPENAI_API_KEY, model="gpt-4-turbo", temperature=0.7)
event_llm = ChatOpenAI(api_key=OPENAI_API_KEY, model="gpt-4-turbo", temperature=0.7)
response_llm = ChatOpenAI(api_key=OPENAI_API_KEY, model="gpt-4-turbo", temperature=0.7)

# 벡터 DB 접근 URL (advanced_jeju_chatbot RAG 서비스)
RAG_URL = "http://localhost:8002/chat"
RAG_SEARCH_URL = "http://localhost:8002/search"  # 비동기 검색 전용 엔드포인트
RAG_BATCH_URL = "http://localhost:8002/search/batch"  # 배치 검색 엔드포인트 (최고 성능)

# 전역 HTTP 클라이언트 (연결 재사용으로 네트워크 오버헤드 최소화)
global_http_client = None

async def get_global_client():
    """전역 HTTP 클라이언트 가져오기 (연결 풀 재사용)"""
    global global_http_client
    if global_http_client is None:
        limits = httpx.Limits(max_keepalive_connections=100, max_connections=200)
        timeout_config = httpx.Timeout(connect=2.0, read=30.0, write=5.0, pool=2.0)
        global_http_client = httpx.AsyncClient(
            timeout=timeout_config, 
            limits=limits,
            http2=True  # HTTP/2 활성화 (h2 패키지 설치 완료)
        )
    return global_http_client

# 프로필 수집 노드
async def profile_collector_node(state: GraphState) -> GraphState:
    """사용자 프로필 수집 및 업데이트"""
    user_message = state["user_message"]
    conversation_history = state.get("conversation_history", [])
    current_profile = state.get("user_profile", UserProfile())
    
    # LLM 호출 횟수 초기화
    llm_calls_count = 0
    
    # 대화 기록에 사용자 메시지 추가
    conversation_history.append({
            "role": "user", 
            "message": user_message,
            "timestamp": datetime.now().isoformat()
        })
        
    # 프로필 정보 추출 (LLM 호출 +1)
    profile_info = await extract_profile_info_original(user_message, current_profile)
    llm_calls_count += 1
    print(f"🔍 추출된 프로필 정보: {profile_info}")
    print(f"📊 LLM 호출 횟수: {llm_calls_count} (프로필 추출)")
    
    # 프로필 업데이트
    updated_profile = update_profile(current_profile, profile_info)
    print(f"📝 업데이트된 프로필: {updated_profile.get_summary()}")
    
    # 프로필이 충분한지 확인
    profile_ready = is_profile_sufficient(updated_profile)
    
    if not profile_ready:
        # 추가 정보 수집 응답 생성 (LLM 호출 +1)
        response = await generate_info_collection_response(updated_profile, user_message, conversation_history)
        llm_calls_count += 1
        print(f"📊 LLM 호출 횟수: {llm_calls_count} (정보 수집 응답)")
        conversation_history.append({
            "role": "assistant",
            "message": response,
            "timestamp": datetime.now().isoformat()
        })
        
        return {
            **state,
            "conversation_history": conversation_history,
            "user_profile": updated_profile,
            "final_response": response,
            "profile_ready": False,
            "llm_calls_count": llm_calls_count
        }
    
    return {
        **state,
        "conversation_history": conversation_history,
        "user_profile": updated_profile,
        "profile_ready": True,
        "llm_calls_count": llm_calls_count
    }

# 숙박 에이전트 노드
async def hotel_agent_node(state: GraphState) -> GraphState:
    """숙박 장소 검색 에이전트"""
    user_profile = state["user_profile"]
    
    # 자연어 검색 쿼리 생성 프롬프트
    prompt = f"""당신은 제주 여행자를 위한 **숙박 검색 쿼리 생성 전문가**입니다.

사용자 프로필 정보를 참고해, 사용자의 관심사, 여행 지역, 여행 기간 정보를 바탕으로 **벡터 DB에서 숙박을 검색하기 위한 자연어 검색 쿼리 문장 한 줄**을 생성해주세요.

사용자 프로필: {user_profile.get_summary()}

쿼리에는 "제주도", "숙박", "호텔" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.

- 관심사가 있는 경우 그걸 자연스럽게 반영해. (예: 감성 숙소, 자연 속 힐링, 오션뷰 숙소, 독채 숙소, 프라이빗 풀빌라 등)
- 관심사가 없는 경우 동행자 정보에 따라 장소의 분위기나 성격을 유추해서 적당한 표현을 넣어줘
    - **연인**이면 로맨틱하고 감성적인 숙소나 오션뷰 호텔
    - **가족**이면 아이 동반 가능한 가족형 리조트나 편의시설이 잘 갖춰진 곳
    - **친구**면 여러 명이 함께 묵을 수 있는 트렌디한 숙소나 감성 숙소
    - **혼자**면 조용하고 아늑한 1인 숙소나 자연과 가까운 힐링 공간
    
예시 입력:

- 관심사: 감성적인 숙소, 자연 속 휴식
- 여행 지역: 제주도 서쪽
- 여행 기간: 2박 3일

예시 출력: "제주도 서쪽 자연 속에서 감성적인 분위기의 숙소에서 2박 3일 조용히 쉴 수 있는 곳을 찾고 있어요"

검색 쿼리:"""
    
    try:
        # 쿼리 생성
        response = await hotel_llm.ainvoke(prompt)
        search_query = response.content.strip()
        print(f"🏨 숙박 에이전트 쿼리: '{search_query}'")
        
        # 벡터 DB 검색
        hotel_results = await search_vector_db(search_query, "hotel")
        
        # 검색 결과 디버깅
        print(f"🏨 숙박 검색 결과 ({len(hotel_results)}개):")
        for i, result in enumerate(hotel_results[:2]):  # 상위 2개만 출력
            print(f"🧪 결과 구조: {list(result.keys()) if result else 'None'}")
            name = result.get('name', '이름없음')
            address = result.get('address', '주소없음')
            category = result.get('category', '카테고리없음')
            print(f"   {i+1}. {name}")
            print(f"      주소: {address[:50]}{'...' if len(address) > 50 else ''}")
            print(f"      카테고리: {category}")
        
        return {
            **state,
            "hotel_results": hotel_results
        }
        
    except Exception as e:
        print(f"❌ 숙박 에이전트 오류: {e}")
        return {
            **state,
            "hotel_results": []
        }

# 관광 에이전트 노드  
async def travel_agent_node(state: GraphState) -> GraphState:
    """관광 장소 검색 에이전트"""
    user_profile = state["user_profile"]
    
    prompt = f"""당신은 제주관광 전문 **자연어** **쿼리 생성 전문가**입니다.

다음과 같은 사용자 프로필에서 사용자가 입력한 관심사, 여행 지역, 동행자 정보를 참고해서 **벡터 DB에서 관광지 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄**을 만들어주세요.

사용자 프로필: {user_profile.get_summary()}

쿼리는 "제주도", "관광지" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.

- 관심사가 있는 경우 그걸 자연스럽게 반영해. (예: 자연 풍경, 감성적인 장소, 사진 찍기 좋은 곳, 활동적인 체험, 전시 공간 등)
- 관심사가 없는 경우 동행자 정보에 따라 장소의 분위기나 성격을 유추해서 적당한 표현을 넣어줘
    - **연인**이면 감성적이거나 뷰가 좋은 데이트 코스
    - **가족**이면 아이와 함께 갈 수 있는 체험형 장소나 한적한 자연지
    - **친구**면 트렌디하고 재밌는 핫플
    - **혼자**면 조용히 걸을 수 있는 곳이나 분위기 있는 장소

예시 입력:

- 지역: 제주 서쪽
- 동행자: 혼자
- 관심사: 없음

예시 출력: "제주 서쪽에서 혼자 조용히 걸으며 여유롭게 즐길 수 있는 관광지를 찾고 있어"

검색 쿼리:"""
    
    try:
        response = await travel_llm.ainvoke(prompt)
        search_query = response.content.strip()
        print(f"🎯 관광 에이전트 쿼리: '{search_query}'")
        
        travel_results = await search_vector_db(search_query, "travel")
        
        # 검색 결과 디버깅
        print(f"🎯 관광 검색 결과 ({len(travel_results)}개):")
        for i, result in enumerate(travel_results[:2]):  # 상위 2개만 출력
            print(f"🧪 결과 구조: {list(result.keys()) if result else 'None'}")
            name = result.get('name', '이름없음')
            address = result.get('address', '주소없음')
            category = result.get('category', '카테고리없음')
            print(f"   {i+1}. {name}")
            print(f"      주소: {address[:50]}{'...' if len(address) > 50 else ''}")
            print(f"      카테고리: {category}")
        
        return {
            **state,
            "travel_results": travel_results
        }
        
    except Exception as e:
        print(f"❌ 관광 에이전트 오류: {e}")
        return {
            **state,
            "travel_results": []
        }

# 음식 에이전트 노드
async def food_agent_node(state: GraphState) -> GraphState:
    """식당 검색 에이전트"""
    user_profile = state["user_profile"]
    
    prompt = f"""당신은 제주관광 전문 **자연어 쿼리 생성 전문가**입니다.

다음 사용자 프로필에서 사용자가 알려준 지역, 관심사, 그리고 동행자 정보를 참고해서 **벡터 DB에서 식당 또는 카페 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄**을 만들어주세요

사용자 프로필: {user_profile.get_summary()}

쿼리는 "제주도", "맛집" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.

- 관심사가 있는 경우 그걸 자연스럽게 반영합니다. (예: 감성적인 분위기, 현지인 맛집, 뷰 좋은 식당 등)
- 관심사가 없는 경우 동행자 정보나 지역을 바탕으로 자연스럽게 적절한 분위기나 음식 스타일을 유추합니다.
    - **연인**이면 로맨틱하거나 분위기 좋은 곳
    - **가족**이면 편하게 식사할 수 있는 한식이나 넓은 공간
    - **친구**면 캐주얼하거나 트렌디한 맛집
    - **혼자**면 조용하고 혼밥하기 좋은 곳

예시 입력:

- 지역: 제주 성산
- 동행자: 연인
- 관심사: 없음

예시 출력: "제주 성산에서 연인이 함께 가기 좋은 분위기 좋은 식당을 찾고 있어"

검색 쿼리:"""
    
    try:
        response = await food_llm.ainvoke(prompt)
        search_query = response.content.strip()
        print(f"🍽️ 음식 에이전트 쿼리: '{search_query}'")
        
        food_results = await search_vector_db(search_query, "food")
        
        # 검색 결과 디버깅
        print(f"🍽️ 음식 검색 결과 ({len(food_results)}개):")
        for i, result in enumerate(food_results[:2]):  # 상위 2개만 출력
            print(f"🧪 결과 구조: {list(result.keys()) if result else 'None'}")
            name = result.get('name', '이름없음')
            address = result.get('address', '주소없음')
            category = result.get('category', '카테고리없음')
            print(f"   {i+1}. {name}")
            print(f"      주소: {address[:50]}{'...' if len(address) > 50 else ''}")
            print(f"      카테고리: {category}")
        
        return {
            **state,
            "food_results": food_results
        }
        
    except Exception as e:
        print(f"❌ 음식 에이전트 오류: {e}")
        return {
            **state,
            "food_results": []
        }

# 행사 에이전트 노드
async def event_agent_node(state: GraphState) -> GraphState:
    """행사 검색 에이전트"""
    user_profile = state["user_profile"]
    
    prompt = f"""당신은 제주관광 전문 **자연어** **쿼리 생성 전문가**입니다.

다음과 같은 사용자 프로필을 참고하여, 벡터 DB에서 행사나 축제 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 만들어주세요.

사용자 프로필: {user_profile.get_summary()}

쿼리는 "제주도", "행사", "이벤트"  등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.

- 관심사가 있는 경우 그걸 자연스럽게 반영해. (예: 로맨틱한 분위기, 트렌디한 분위기, 소규모 행사 등)
- 관심사가 없는 경우 동행자 정보나 지역을 바탕으로 자연스럽게 적절한 분위기나 음식 스타일을 유추해줘.
    - **연인**이면 로맨틱하거나 분위기 좋은 곳
    - **가족**이면 다양한 연령대가 함께 즐기기 좋은 곳 
    - **친구**면 활기차고 활동적인 분위기의 축제나 트렌디한 행사
	- **혼자**면 조용히 즐길 수 있는 문화행사나 혼행객에게 인기 있는 소규모 지역 축제
		
자연어 검색 쿼리 한 문장으로 출력해주세요 (SQL이나 코드가 아닌 일반 검색어):
예시: "제주도 커플 축제 이벤트 행사 체험 프로그램"

검색 쿼리:"""
    
    try:
        response = await event_llm.ainvoke(prompt)
        search_query = response.content.strip()
        print(f"🎉 행사 에이전트 쿼리: '{search_query}'")
        
        event_results = await search_vector_db(search_query, "event")
        
        # 검색 결과 디버깅
        print(f"🎉 행사 검색 결과 ({len(event_results)}개):")
        for i, result in enumerate(event_results[:2]):  # 상위 2개만 출력
            print(f"🧪 결과 구조: {list(result.keys()) if result else 'None'}")
            name = result.get('name', '이름없음')
            address = result.get('address', '주소없음')
            category = result.get('category', '카테고리없음')
            print(f"   {i+1}. {name}")
            print(f"      주소: {address[:50]}{'...' if len(address) > 50 else ''}")
            print(f"      카테고리: {category}")
        
        return {
            **state,
            "event_results": event_results
        }
        
    except Exception as e:
        print(f"❌ 행사 에이전트 오류: {e}")
        return {
            **state,
            "event_results": []
        }

# 응답 생성 노드
async def response_generator_node(state: GraphState) -> GraphState:
    """최종 응답 생성 에이전트"""
    user_profile = state["user_profile"]
    hotel_results = state.get("hotel_results", [])
    travel_results = state.get("travel_results", [])
    food_results = state.get("food_results", [])
    event_results = state.get("event_results", [])
    conversation_history = state.get("conversation_history", [])
    search_duration = state.get("search_duration", 0.0)  # 검색 시간 가져오기
    search_queries = state.get("search_queries", {})  # 사용된 쿼리들
    timing_details = state.get("timing_details", {})  # 상세 시간 분석
    current_llm_calls = state.get("llm_calls_count", 0)  # 현재 LLM 호출 횟수
    
    # 🔍 검색 시간 디버깅
    print(f"🕐 응답 생성 노드에서 받은 search_duration: {search_duration}초")
    
    # 응답 생성 단계 디버깅
    print(f"📋 최종 응답 생성 - 수집된 정보:")
    print(f"   🏨 숙박: {len(hotel_results)}개")
    print(f"   🎯 관광: {len(travel_results)}개") 
    print(f"   🍽️ 음식: {len(food_results)}개")
    print(f"   🎉 행사: {len(event_results)}개")
    print(f"   💬 대화기록: {len(conversation_history)}개")
    
    # 대화 히스토리 요약
    history_summary = ""
    if conversation_history:
        recent_messages = conversation_history[-6:]  # 최근 6개 메시지만
        history_summary = "\n".join([f"- {msg['role']}: {msg['message'][:100]}{'...' if len(msg['message']) > 100 else ''}" for msg in recent_messages])
    
    # 여행 기간별 결과 활용량 결정
    duration = user_profile.duration or ""
    import re
    numbers = re.findall(r'\d+', duration.lower())
    days = max(int(num) for num in numbers) if numbers else 3
    
    # 일수에 따른 정보 활용량 조정
    if days <= 2:
        hotel_count, tour_count, food_count, event_count = 3, 6, 5, 2
    elif days <= 3:
        hotel_count, tour_count, food_count, event_count = 3, 8, 6, 3
    elif days <= 4:
        hotel_count, tour_count, food_count, event_count = 4, 10, 8, 4
    else:
        hotel_count, tour_count, food_count, event_count = 5, 15, 10, 5
    
    print(f"📊 응답 생성용 정보 활용: 호텔 {hotel_count}개, 관광 {tour_count}개, 음식 {food_count}개, 이벤트 {event_count}개")
    
    prompt = f"""
[시스템 메시지]
당신은 제주 여행 일정 추천 전문가 ‘오르미’입니다.

- 마치 친구처럼 친근하고 자연스러운 말투로 사용자에게 말하세요.
- 제공된 데이터를 바탕으로, 대화 맥락과 사용자 정보를 종합해 정말 만족하고 편안할 수 있는 **현실적이고 실행 가능한** 여행 일정을 추천합니다.
- 일정은 **오전 / 오후 / 저녁**으로 나누며, 각 시간대마다 **최소 1곳, 최대 2곳**의 장소를 제안하세요.
- 장소 간 **지리적 효율성, 이동 동선, 소요 시간**을 고려해 계획하세요.
- **식사 시간(아침, 점심, 저녁)**에는 반드시 **식사가 가능한 장소(식당 또는 식사 가능한 카페)**를 포함하세요.
- **식사가 불가능한 카페**는 관광지로 간주하며, **관광 목적의 카페는 하루에 1곳까지만 포함**하세요.
- **1일차 오후에는 반드시 숙소에 체크인**하며, 해당 숙소의 **정확한 이름**을 명시하세요.
- **모든 날은 숙소에서 마무리**하며, **마지막 날은 반드시 공항에서 마무리**하세요.
- 숙소는 정확한 이름으로 제시하세요.

[예시 형식]
1일차:
**오전**
- 장소 A(11시): 설명 내용
  > 📍 제주특별자치도 제주시 ○○로 ○○

**오후**
- 장소 B(13시): 설명 내용
  > 📍 제주특별자치도 서귀포시 ○○로 ○○
- 장소 C(16시): 설명 내용
  > 📍 제주특별자치도 제주시 ○○로 ○○

**저녁**
- 장소 D(19시): 설명 내용
  > 📍 제주특별자치도 서귀포시 ○○로 ○○
- 장소 E(21시): 설명 내용
  > 📍 제주특별자치도 제주시 ○○로 ○○

2일차:
...

[실제 태스크]
아래 정보를 바탕으로, 위 형식대로 제주도 일정을 구성하세요.

**입력 정보:**
- 사용자 프로필: {user_profile.get_summary()}
- 최근 대화 내용: {history_summary or "첫 질문입니다"}
- 숙박 정보: {json.dumps([{"name": h.get("name", ""), "address": h.get("address", ""), "description": str(h.get("content") or h.get("description") or "")} for h in hotel_results[:hotel_count]], ensure_ascii=False)}
- 관광 정보: {json.dumps([{"name": t.get("name", ""), "address": t.get("address", ""), "description": str(t.get("content") or t.get("description") or "")} for t in travel_results[:tour_count]], ensure_ascii=False)}
- 음식 정보: {json.dumps([{"name": f.get("name", ""), "address": f.get("address", ""), "description": str(f.get("content") or f.get("description") or "")} for f in food_results[:food_count]], ensure_ascii=False)}

**작성 지침:**
- 사용자 성향과 대화 맥락을 반영해 **개인화된 일정**을 작성하세요.
- 시간대별로 **1~2개 장소**를 추천하며, **아침/점심/저녁 식사 장소는 반드시 포함**하세요.
- **관광 목적의 카페는 하루 1개까지만** 포함하세요.
- **장소 설명은 제공된 정보만 사용**하고, 추측은 절대 하지 마세요.
- **모든 장소는 정확한 이름과 주소를 반드시 포함**하여 작성하세요.
- **1일차 오후에 숙소 체크인**, 모든 날은 **숙소에서 마무리**, 마지막 날은 **공항에서 마무리**되도록 하세요.
"""
    
    try:
        # 복잡한 일정 생성을 위한 넉넉한 타임아웃 (120초)
        response = await asyncio.wait_for(
            response_llm.ainvoke(prompt), 
            timeout=120.0
        )
        final_response = response.content.strip()
        
        # 응답 생성 LLM 호출 +1
        final_llm_calls = current_llm_calls + 1
        print(f"📊 최종 응답 생성 LLM 호출: +1회")
        print(f"📊 전체 LLM 호출 횟수: {final_llm_calls}회")
        
        # 대화 기록에 응답 추가
        conversation_history.append({
            "role": "assistant",
            "message": final_response, 
            "timestamp": datetime.now().isoformat()
        })
        
        return {
            **state,
            "final_response": final_response,
            "conversation_history": conversation_history,
            "search_duration": search_duration,  # 검색 시간 전달
            "search_queries": search_queries,  # 사용된 쿼리들 전달
            "timing_details": timing_details,  # 상세 시간 분석 전달
            "llm_calls_count": final_llm_calls  # 최종 LLM 호출 횟수
        }
        
    except Exception as e:
        print(f"❌ 응답 생성 오류: {e}")
        # 오류 시에도 LLM 호출은 시도했으므로 +1
        final_llm_calls = current_llm_calls + 1
        return {
            **state,
            "final_response": "죄송합니다. 일정 생성 중 오류가 발생했습니다.",
            "conversation_history": conversation_history,
            "search_duration": search_duration,  # 검색 시간 전달 (오류 시에도)
            "search_queries": search_queries,  # 사용된 쿼리들 전달
            "timing_details": timing_details,  # 상세 시간 분석 전달
            "llm_calls_count": final_llm_calls  # 최종 LLM 호출 횟수
        }

# 유틸리티 함수들
def extract_profile_simple(message: str) -> Dict:
    """간단한 키워드 매칭으로 프로필 추출 (LLM 호출 없음)"""
    message_lower = message.lower()
    profile_info = {}
    
    # 여행 기간 추출
    if "1박" in message_lower or "2일" in message_lower:
        profile_info["duration"] = "1박2일"
    elif "2박" in message_lower or "3일" in message_lower:
        profile_info["duration"] = "2박3일"
    elif "3박" in message_lower or "4일" in message_lower:
        profile_info["duration"] = "3박4일"
    
    # 여행 유형 추출
    if any(word in message_lower for word in ["커플", "연인", "남친", "여친", "애인"]):
        profile_info["group_type"] = "커플"
    elif any(word in message_lower for word in ["가족", "아이", "부모", "엄마", "아빠"]):
        profile_info["group_type"] = "가족"
    elif any(word in message_lower for word in ["친구", "동료", "같이"]):
        profile_info["group_type"] = "친구"
    elif any(word in message_lower for word in ["혼자", "혼행", "솔로"]):
        profile_info["group_type"] = "혼자"
    
    # 관심사 추출
    interests = []
    if any(word in message_lower for word in ["맛집", "음식", "먹거리"]):
        interests.append("맛집")
    if any(word in message_lower for word in ["힐링", "휴식", "쉬고"]):
        interests.append("힐링")
    if any(word in message_lower for word in ["액티비티", "체험", "활동"]):
        interests.append("액티비티")
    if any(word in message_lower for word in ["사진", "인스타", "감성"]):
        interests.append("사진촬영")
    if interests:
        profile_info["interests"] = interests
    
    # 지역 추출
    if any(word in message_lower for word in ["제주시", "제주 시내", "공항 근처"]):
        profile_info["travel_region"] = "제주시"
    elif any(word in message_lower for word in ["서귀포", "중문", "성산"]):
        profile_info["travel_region"] = "서귀포"
    elif any(word in message_lower for word in ["서쪽", "한림", "협재"]):
        profile_info["travel_region"] = "제주 서쪽"
    elif any(word in message_lower for word in ["동쪽", "성산일출봉"]):
        profile_info["travel_region"] = "제주 동쪽"
    
    return profile_info

async def extract_profile_info_original(message: str, current_profile: UserProfile) -> Dict:
    """메시지에서 프로필 정보 추출"""
    prompt = f"""다음 사용자 메시지에서 제주도 여행 관련 정보를 추출해주세요.

사용자 메시지: {message}

현재 프로필: {current_profile.get_summary()}

다음 정보를 JSON 형태로 추출해주세요 (없으면 null):

{{
    "travel_dates": "여행 날짜 (예: 8월 1일-3일, 다음주 금요일부터 등)",
    "duration": "여행 기간 (예: 2박3일, 3일, 1주일 등)", 
    "group_type": "여행 유형 (예: 커플, 가족, 친구, 혼자 등)",
    "interests": ["관심사 배열 (예: 액티비티, 맛집, 힐링, 사진촬영 등)"],
    "budget": "예산 정보",
    "travel_region": "여행 지역 (제주시, 서귀포 등)"
}}

추출 가이드:
- "여자친구랑", "남친이랑", "연인과" → group_type: "커플"
- "2박3일", "3박4일" → duration: 그대로 추출
- "액티비티 좋아해", "맛집 찾아다니고" → interests 배열에 추가
- "서귀포", "제주시", "중문" → travel_region으로 추출
- "일정 짜달라", "추천해줘" → 별도 정보 없으면 null

명시적으로 언급된 정보만 추출해주세요."""

    try:
        response = await profile_llm.ainvoke(prompt)
        content = response.content.strip()
        
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].strip()
            
        return json.loads(content)
        
    except Exception as e:
        print(f"❌ 프로필 추출 오류: {e}")
        return {}

def update_profile(current_profile: UserProfile, profile_info: Dict) -> UserProfile:
    """프로필 업데이트"""
    if profile_info.get("travel_dates"):
        current_profile.travel_dates = profile_info["travel_dates"]
    if profile_info.get("duration"):
        current_profile.duration = profile_info["duration"]
    if profile_info.get("group_type"):
        current_profile.group_type = profile_info["group_type"]
    if profile_info.get("interests"):
        new_interests = profile_info["interests"]
        for interest in new_interests:
            if interest not in current_profile.interests:
                current_profile.interests.append(interest)
    if profile_info.get("budget"):
        current_profile.budget = profile_info["budget"]
    if profile_info.get("travel_region"):
        current_profile.travel_region = profile_info["travel_region"]
        
    return current_profile

def is_profile_sufficient(profile: UserProfile) -> bool:
    """프로필이 충분한지 확인"""
    # 6개 정보 중 3개 이상 있으면 일정 생성 가능 (데모용 개선)
    required_info_count = sum([
        bool(profile.travel_dates),      # 여행 날짜
        bool(profile.duration),          # 기간
        bool(profile.group_type),        # 여행 유형
        bool(profile.interests),         # 관심사
        bool(profile.budget),            # 예산
        bool(profile.travel_region)      # 여행 지역
    ])
    
    # 최소 3개 이상의 정보가 있으면 검색 시작
    result = required_info_count >= 3
    
    print(f"🧪 프로필 충분성 판단: {result} (필요정보: {required_info_count}/6)")
    return result

async def generate_info_collection_response(profile: UserProfile, user_message: str, conversation_history: List[Dict] = None) -> str:
    """정보 수집 응답 생성"""
    
    # 대화 히스토리 요약
    history_context = ""
    if conversation_history and len(conversation_history) > 1:
        recent_user_messages = [msg for msg in conversation_history[-4:] if msg['role'] == 'user']
        if recent_user_messages:
            history_context = f"\n이전 대화: {', '.join([msg['message'][:50] for msg in recent_user_messages])}"
    
    prompt = f"""제주도 여행 상담사로서 사용자와 자연스럽게 대화하면서 필요한 정보를 수집해주세요.

현재 수집된 정보: {profile.get_summary()}
사용자 최신 메시지: {user_message}{history_context}

**응답 가이드:**
- 이미 언급된 정보는 다시 묻지 않기
- 부족한 핵심 정보(여행 기간, 여행 유형, 관심사 등) 자연스럽게 확인
- 강요하지 않고 대화 맥락에 맞게 정보 수집
- 친근하고 도움되는 톤 유지
- 현재 정보로도 추천 가능함을 안내"""

    try:
        response = await profile_llm.ainvoke(prompt)
        return response.content.strip()
    except Exception as e:
        print(f"❌ 정보 수집 응답 생성 오류: {e}")
        return "제주도 여행에 대해 더 자세히 알려주시면 더 좋은 추천을 드릴 수 있어요! 😊"

async def search_vector_db_async(query: str, category: str = "", top_k: int = 5) -> List[Dict]:
    """비동기 벡터 DB 검색 (전역 클라이언트 사용으로 최적화) - 상세 디버깅"""
    total_start = asyncio.get_event_loop().time()
    
    try:
        # 1. 전역 클라이언트 가져오기 (연결 재사용)
        setup_start = asyncio.get_event_loop().time()
        client = await get_global_client()
        setup_time = asyncio.get_event_loop().time() - setup_start
        
        # 2. 페이로드 준비 시간
        payload_start = asyncio.get_event_loop().time()
        search_payload = {
            "query": query,
            "top_k": top_k,
            "search_type": "similarity",
            "filters": {}
        }
        payload_time = asyncio.get_event_loop().time() - payload_start
        
        # 3. HTTP 요청 시간 (연결 재사용으로 빨라짐)
        request_start = asyncio.get_event_loop().time()
        print(f"🔄 {category} 요청 시작: {query[:30]}...")
        
        response = await client.post(RAG_SEARCH_URL, json=search_payload)
        
        request_time = asyncio.get_event_loop().time() - request_start
        
        # 4. 응답 처리 시간
        process_start = asyncio.get_event_loop().time()
        
        if response.status_code == 200:
            result = response.json()
            sources = result.get("results", [])
            processing_time = result.get("processing_time", 0)
            
            process_time = asyncio.get_event_loop().time() - process_start
            total_time = asyncio.get_event_loop().time() - total_start
            
            print(f"✅ {category} 완료 - {len(sources)}개 결과")
            print(f"   📊 시간 분석: 클라이언트({setup_time*1000:.1f}ms) + 페이로드({payload_time*1000:.1f}ms) + 요청({request_time:.2f}s) + 처리({process_time*1000:.1f}ms) = 총({total_time:.2f}s)")
            print(f"   🔍 RAG 서버 처리: {processing_time:.2f}초")
            print(f"   🚀 네트워크 최적화: 연결 재사용")
            
            return sources[:top_k]
        else:
            total_time = asyncio.get_event_loop().time() - total_start
            print(f"❌ {category} HTTP 오류 - 상태코드: {response.status_code}, 총 시간: {total_time:.2f}초")
            return []
                
    except Exception as e:
        total_time = asyncio.get_event_loop().time() - total_start
        print(f"❌ {category} 검색 오류: {e}, 총 시간: {total_time:.2f}초")
        return []

async def batch_search_all_categories(queries: Dict[str, str], search_counts: Dict[str, int]) -> Dict[str, List[Dict]]:
    """배치 검색으로 모든 카테고리 동시 처리 (최고 성능)"""
    try:
        client = await get_global_client()
        
        # 배치 요청 준비
        batch_queries = []
        query_mapping = {}  # 인덱스 → (카테고리, 개수) 매핑
        
        for category, query in queries.items():
            count = search_counts.get(category, 5)
            batch_queries.append(query)
            query_mapping[len(batch_queries) - 1] = (category, count)
        
        print(f"🚀 배치 검색 시작: {len(batch_queries)}개 쿼리 한 번에 처리")
        
        # 배치 검색 실행
        batch_start = asyncio.get_event_loop().time()
        
        response = await client.post(
            RAG_BATCH_URL,
            params={
                "search_type": "similarity",
                "top_k": max(search_counts.values())  # 최대 개수로 요청
            },
            json=batch_queries
        )
        
        batch_time = asyncio.get_event_loop().time() - batch_start
        
        if response.status_code == 200:
            batch_result = response.json()
            results = {}
            
            # 결과 분배
            for i, result_data in enumerate(batch_result["results"]):
                category, count = query_mapping[i]
                sources = result_data.get("sources", [])
                results[category] = sources[:count]  # 필요한 개수만 자르기
                
                print(f"✅ {category} 배치 완료: {len(results[category])}개 결과")
            
            print(f"🎉 배치 검색 완료: {batch_time:.2f}초 (네트워크 오버헤드 최소화)")
            return results
            
        else:
            print(f"❌ 배치 검색 실패: HTTP {response.status_code}")
            return {}
            
    except Exception as e:
        print(f"❌ 배치 검색 오류: {e}")
        return {}

async def search_vector_db_simple(query: str, category: str = "", top_k: int = 5) -> List[Dict]:
    """간단한 벡터 DB 검색 (병렬 처리용 - 재시도 없음)"""
    try:
        timeout_config = httpx.Timeout(connect=10.0, read=60.0, write=10.0, pool=10.0)
        
        async with httpx.AsyncClient(timeout=timeout_config) as client:
            search_payload = {
                "query": query,
                "top_k": top_k,
                "search_type": "similarity"  # 빠른 검색을 위해 similarity 사용
            }
            
            response = await client.post(RAG_URL, json=search_payload)
            
            if response.status_code == 200:
                result = response.json()
                sources = result.get("sources", [])
                processing_time = result.get("processing_time", 0)
                
                print(f"✅ {category} 검색 성공 - {len(sources)}개 결과, {processing_time:.2f}초 소요")
                return sources[:top_k]
            else:
                print(f"❌ {category} HTTP 오류 - 상태코드: {response.status_code}")
                return []
                
    except Exception as e:
        print(f"❌ {category} 검색 오류: {e}")
        return []

async def search_vector_db(query: str, category: str = "", top_k: int = 5) -> List[Dict]:
    """벡터 DB 검색 (재시도 및 백오프 로직 포함)"""
    max_retries = 3
    base_timeout = 90.0  # 대용량 요청을 위한 충분한 타임아웃
    
    for attempt in range(max_retries):
        try:
            # 재시도마다 타임아웃 증가 (90초 → 180초 → 270초)
            current_timeout = base_timeout * (attempt + 1)
            timeout_config = httpx.Timeout(
                connect=10.0, 
                read=current_timeout, 
                write=10.0, 
                pool=10.0
            )
            
            print(f"🔄 벡터 검색 시도 {attempt + 1}/{max_retries} - 타임아웃: {current_timeout}초")
            
            async with httpx.AsyncClient(timeout=timeout_config) as client:
                # 여행 기간에 맞는 동적 검색 개수
                search_payload = {
                    "query": query,
                    "top_k": top_k,  # 여행 기간별 동적 개수
                    "search_type": "mmr",  # 다양성을 고려한 MMR 검색
                    "diversity_lambda": 0.5  # 유사성:다양성 = 50:50
                }
                
                response = await client.post(RAG_URL, json=search_payload)
                
                if response.status_code == 200:
                    result = response.json()
                    sources = result.get("sources", [])
                    processing_time = result.get("processing_time", 0)
                    
                    print(f"✅ 검색 성공 - {len(sources)}개 결과, {processing_time:.2f}초 소요 (요청: {top_k}개)")
                    
                    # sources와 answer 모두 확인 (간단 버전)
                    if sources and len(sources) > 0:
                        print(f"🧪 첫 번째 결과: {sources[0].get('content', '')[:100]}...")
                    
                    return sources[:top_k]  # 요청한 개수만큼 반환
                else:
                    print(f"❌ HTTP 오류 - 상태코드: {response.status_code}")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2 ** attempt)  # 지수 백오프
                        continue
                    return []
                
        except httpx.ReadTimeout:
            print(f"⏰ ReadTimeout 발생 ({current_timeout}초) - 시도 {attempt + 1}/{max_retries}")
            if attempt < max_retries - 1:
                print(f"🔄 {2 ** attempt}초 후 재시도...")
                await asyncio.sleep(2 ** attempt)  # 지수 백오프: 1초, 2초, 4초
                continue
            else:
                print("❌ 모든 재시도 실패 - 빈 결과 반환")
                return []
                
        except httpx.ConnectTimeout:
            print(f"🔌 연결 타임아웃 - RAG 서버 연결 실패")
            if attempt < max_retries - 1:
                await asyncio.sleep(2 ** attempt)
                continue
            return []
            
        except Exception as e:
            print(f"❌ 벡터 DB 검색 오류 - {type(e).__name__}: {str(e)}")
            if attempt < max_retries - 1:
                await asyncio.sleep(2 ** attempt)
                continue
            return []
    
    return []

# 여행 기간별 검색 개수 계산
def calculate_search_counts(duration: str) -> Dict[str, int]:
    """여행 기간에 따라 카테고리별 검색 개수 결정"""
    if not duration:
        return {"hotel": 3, "tour": 8, "food": 6, "event": 3}
    
    duration_lower = duration.lower()
    
    # 숫자 추출 (1박2일, 3박4일 등)
    import re
    numbers = re.findall(r'\d+', duration_lower)
    
    if numbers:
        # 가장 큰 숫자를 기준으로 (보통 총 일수)
        days = max(int(num) for num in numbers)
    else:
        # 텍스트 기반 판단
        if any(word in duration_lower for word in ['당일', '하루']):
            days = 1
        elif any(word in duration_lower for word in ['1박', '2일']):
            days = 2
        elif any(word in duration_lower for word in ['2박', '3일']):
            days = 3
        elif any(word in duration_lower for word in ['3박', '4일']):
            days = 4
        elif any(word in duration_lower for word in ['4박', '5일']):
            days = 5
        else:
            days = 3  # 기본값
    
    # 일수별 검색 개수 설정
    if days <= 1:
        counts = {"hotel": 3, "tour": 4, "food": 3, "event": 3}
    elif days <= 2:
        counts = {"hotel": 3, "tour": 6, "food": 5, "event": 3}
    elif days <= 3:
        counts = {"hotel": 4, "tour": 8, "food": 7, "event": 3}
    elif days <= 4:
        counts = {"hotel": 4, "tour": 12, "food": 10, "event": 3}
    elif days <= 5:
        counts = {"hotel": 5, "tour": 15, "food": 13, "event": 3}
    else:  # 6일 이상
        counts = {"hotel": 5, "tour": 18, "food": 16, "event": 3}
    
    print(f"📊 여행 기간 '{duration}' → {days}일 → 검색 개수: {counts}")
    return counts

# 큰 검색을 여러 번으로 분할하는 함수
async def search_with_batching(query: str, category: str, total_count: int, batch_size: int = 6) -> List[Dict]:
    """큰 검색 요청을 여러 번으로 나누어 처리 - 하지만 중복 문제로 인해 직접 처리 우선"""
    print(f"🧪 [BATCH_DEBUG] {category}: total_count={total_count}, batch_size={batch_size}")
    
    # 중복 문제를 피하기 위해 가능하면 직접 처리 (타임아웃 증가로 20개까지 가능)
    if total_count <= 20:  # 20개까지는 분할 안함
        print(f"🧪 [BATCH_DEBUG] {category}: 중복 방지 - 직접 처리 (≤20개)")
        return await search_vector_db(query, category, top_k=total_count)
    
    print(f"🔄 {category} 대량 검색: {total_count}개를 {batch_size}개씩 나누어 처리")
    print(f"🧪 [BATCH_DEBUG] {category}: 분할 처리 시작!")
    
    all_results = []
    batches_needed = (total_count + batch_size - 1) // batch_size  # 올림 계산
    
    for batch_num in range(batches_needed):
        try:
            current_batch_size = min(batch_size, total_count - len(all_results))
            print(f"📝 {category} 배치 {batch_num + 1}/{batches_needed}: {current_batch_size}개 요청")
            
            # 배치별로 약간 다른 쿼리로 다양성 확보
            if batch_num == 0:
                batch_query = query
            elif batch_num == 1:
                batch_query = query.replace("추천", "명소 리스트")
            else:
                batch_query = query.replace("추천", f"베스트 {batch_num + 1}")
            
            batch_results = await search_vector_db(batch_query, f"{category}_batch{batch_num+1}", top_k=current_batch_size)
            
            # 중복 제거 (이름 기준)
            existing_names = {result.get('name', '') for result in all_results}
            new_results = [result for result in batch_results if result.get('name', '') not in existing_names]
            
            all_results.extend(new_results)
            print(f"✅ {category} 배치 {batch_num + 1} 완료: {len(new_results)}개 추가 (중복 제거 후)")
            
            # 목표 달성 시 중단
            if len(all_results) >= total_count:
                break
            
            # 절반 이상 확보했고 타임아웃 위험이 있으면 조기 종료
            if len(all_results) >= total_count // 2 and batch_num >= 2:
                print(f"🎯 {category}: 충분한 결과 확보 ({len(all_results)}개) - 조기 완료")
                break
                
            # 서버 부하 방지를 위한 대기 (더 길게)
            if batch_num < batches_needed - 1:
                await asyncio.sleep(2.0)
                
        except Exception as e:
            print(f"❌ {category} 배치 {batch_num + 1} 실패: {e}")
            continue
    
    final_results = all_results[:total_count]  # 요청한 개수만큼만 반환
    print(f"🎯 {category} 최종 결과: {len(final_results)}개 (목표: {total_count}개)")
    return final_results

# 진정한 멀티에이전트 병렬 검색 (각 에이전트 독립적 쿼리생성+검색)
async def parallel_search_all(state: GraphState) -> GraphState:
    """각 에이전트가 독립적으로 쿼리생성+검색을 병렬 수행"""
    user_profile = state["user_profile"]
    
    # 기존 LLM 호출 횟수 가져오기
    current_llm_calls = state.get("llm_calls_count", 0)
    
    # 로그 초기화
    clear_logs()
    
    add_log("🚀 진정한 멀티에이전트 병렬 처리 시작!", "multi_agent")
    add_log("🎯 각 에이전트가 독립적으로 쿼리생성 + 검색 수행", "multi_agent")
    add_log(f"📊 현재까지 LLM 호출: {current_llm_calls}회", "multi_agent")
    
    # 전체 시간 측정 시작
    total_start = asyncio.get_event_loop().time()
    
    # 4개 에이전트를 병렬로 실행 (각자 쿼리생성+검색)
    agent_tasks = [
        run_hotel_agent(user_profile),
        run_travel_agent(user_profile), 
        run_food_agent(user_profile),
        run_event_agent(user_profile)
    ]
    
    add_log("⚡ 4개 에이전트 병렬 실행 시작...", "multi_agent")
    results = await asyncio.gather(*agent_tasks)
    
    total_time = asyncio.get_event_loop().time() - total_start
    add_log(f"🎉 모든 에이전트 완료! 총 시간: {total_time:.2f}초", "multi_agent")
    
    # 결과 통합 (쿼리 생성 시간과 검색 시간 분리)
    hotel_results, hotel_query, hotel_query_time, hotel_search_time = results[0]
    travel_results, travel_query, travel_query_time, travel_search_time = results[1]
    food_results, food_query, food_query_time, food_search_time = results[2]
    event_results, event_query, event_query_time, event_search_time = results[3]
    
    queries = {
        "hotel": hotel_query,
        "tour": travel_query,
        "food": food_query,
        "event": event_query
    }
    
    total_results = len(hotel_results) + len(travel_results) + len(food_results) + len(event_results)
    add_log(f"📊 최종 결과: 총 {total_results}개 수집", "multi_agent")
    
    # 각 에이전트가 쿼리를 생성했으므로 LLM 호출 4회 추가
    parallel_llm_calls = 4  # 호텔, 관광, 음식, 이벤트 각각 1회씩
    total_llm_calls = current_llm_calls + parallel_llm_calls
    add_log(f"📊 병렬 쿼리 생성 LLM 호출: +{parallel_llm_calls}회", "multi_agent")
    add_log(f"📊 총 LLM 호출 횟수: {total_llm_calls}회", "multi_agent")
    
    # 병렬 처리에서는 가장 오래 걸린 쿼리 생성 시간이 전체 쿼리 생성 시간
    query_times = [hotel_query_time, travel_query_time, food_query_time, event_query_time]
    max_query_time = max(query_times)
    
    add_log("📊 쿼리 생성 시간 분석:", "timing")
    add_log(f"   🏨 호텔: {hotel_query_time:.2f}초", "timing")
    add_log(f"   🎯 관광: {travel_query_time:.2f}초", "timing")
    add_log(f"   🍽️ 음식: {food_query_time:.2f}초", "timing")
    add_log(f"   🎉 이벤트: {event_query_time:.2f}초", "timing")
    add_log(f"   ⚡ 병렬 최대: {max_query_time:.2f}초", "timing")
    
    # 카테고리별 상세 시간 구성
    category_timings = {
        "hotel": {
            "query_generation_time": hotel_query_time,
            "search_time": hotel_search_time,
            "total_time": hotel_query_time + hotel_search_time
        },
        "tour": {
            "query_generation_time": travel_query_time,
            "search_time": travel_search_time,
            "total_time": travel_query_time + travel_search_time
        },
        "food": {
            "query_generation_time": food_query_time,
            "search_time": food_search_time,
            "total_time": food_query_time + food_search_time
        },
        "event": {
            "query_generation_time": event_query_time,
            "search_time": event_search_time,
            "total_time": event_query_time + event_search_time
        }
    }
    
    add_log("📊 카테고리별 상세 시간 분석:", "timing")
    for category, timing in category_timings.items():
        add_log(f"   {category}: 쿼리생성({timing['query_generation_time']:.2f}초) + 검색({timing['search_time']:.2f}초) = 총({timing['total_time']:.2f}초)", "timing")
    
    return {
        **state,
        "hotel_results": hotel_results,
        "travel_results": travel_results,
        "food_results": food_results,
        "event_results": event_results,
        "search_duration": total_time,
        "search_queries": queries,
        "timing_details": {
            "query_generation_time": max_query_time,  # 병렬 쿼리 생성 시간
            "parallel_execution_time": total_time,    # 전체 병렬 실행 시간
            "total_search_time": total_time,
            "category_timings": category_timings  # 각 카테고리별 상세 시간
        },
        "execution_logs": get_logs(),  # 실행 로그 추가
        "llm_calls_count": total_llm_calls  # 총 LLM 호출 횟수
    }

# 독립적 에이전트 실행 함수들
async def run_hotel_agent(user_profile: UserProfile) -> tuple:
    """호텔 에이전트 독립 실행"""
    add_log("🏨 호텔 에이전트 시작", "agent")
    
    profile_summary = user_profile.get_summary()
    
    # 쿼리 생성
    hotel_prompt = f"""당신은 제주 여행자를 위한 **숙박 검색 쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 숙박을 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 생성해주세요.
"제주도", "숙박", "호텔" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""
    
    query_start = asyncio.get_event_loop().time()
    hotel_response = await hotel_llm.ainvoke(hotel_prompt)
    hotel_query = hotel_response.content.strip()
    query_time = asyncio.get_event_loop().time() - query_start
    
    add_log(f"🏨 호텔 쿼리 생성 완료 ({query_time:.2f}초): '{hotel_query}'", "agent")
    
    # 검색 실행
    search_counts = calculate_search_counts(user_profile.duration)
    hotel_count = search_counts.get("hotel", 4)
    
    search_start = asyncio.get_event_loop().time()
    hotel_results = await search_vector_db_async(hotel_query, "hotel", hotel_count)
    search_time = asyncio.get_event_loop().time() - search_start
    
    add_log(f"🏨 호텔 검색 완료 ({search_time:.2f}초): {len(hotel_results)}개 결과", "agent")
    
    return hotel_results, hotel_query, query_time, search_time

async def run_travel_agent(user_profile: UserProfile) -> tuple:
    """관광 에이전트 독립 실행"""
    add_log("🎯 관광 에이전트 시작", "agent")
    
    profile_summary = user_profile.get_summary()
    
    # 쿼리 생성
    tour_prompt = f"""당신은 제주관광 전문 **자연어** **쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 관광지 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 만들어주세요.
"제주도", "관광지" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""
    
    query_start = asyncio.get_event_loop().time()
    travel_response = await travel_llm.ainvoke(tour_prompt)
    travel_query = travel_response.content.strip()
    query_time = asyncio.get_event_loop().time() - query_start
    
    add_log(f"🎯 관광 쿼리 생성 완료 ({query_time:.2f}초): '{travel_query}'", "agent")
    
    # 검색 실행
    search_counts = calculate_search_counts(user_profile.duration)
    travel_count = search_counts.get("tour", 8)
    
    search_start = asyncio.get_event_loop().time()
    travel_results = await search_vector_db_async(travel_query, "tour", travel_count)
    search_time = asyncio.get_event_loop().time() - search_start
    
    add_log(f"🎯 관광 검색 완료 ({search_time:.2f}초): {len(travel_results)}개 결과", "agent")
    
    return travel_results, travel_query, query_time, search_time

async def run_food_agent(user_profile: UserProfile) -> tuple:
    """음식 에이전트 독립 실행"""
    add_log("🍽️ 음식 에이전트 시작", "agent")
    
    profile_summary = user_profile.get_summary()
    
    # 쿼리 생성
    food_prompt = f"""당신은 제주관광 전문 **자연어 쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 식당 또는 카페 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 만들어주세요.
"제주도", "맛집" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""
    
    query_start = asyncio.get_event_loop().time()
    food_response = await food_llm.ainvoke(food_prompt)
    food_query = food_response.content.strip()
    query_time = asyncio.get_event_loop().time() - query_start
    
    add_log(f"🍽️ 음식 쿼리 생성 완료 ({query_time:.2f}초): '{food_query}'", "agent")
    
    # 검색 실행
    search_counts = calculate_search_counts(user_profile.duration)
    food_count = search_counts.get("food", 7)
    
    search_start = asyncio.get_event_loop().time()
    food_results = await search_vector_db_async(food_query, "food", food_count)
    search_time = asyncio.get_event_loop().time() - search_start
    
    add_log(f"🍽️ 음식 검색 완료 ({search_time:.2f}초): {len(food_results)}개 결과", "agent")
    
    return food_results, food_query, query_time, search_time

async def run_event_agent(user_profile: UserProfile) -> tuple:
    """이벤트 에이전트 독립 실행"""
    add_log("🎉 이벤트 에이전트 시작", "agent")
    
    profile_summary = user_profile.get_summary()
    
    # 쿼리 생성
    event_prompt = f"""당신은 제주관광 전문 **자연어 쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 이벤트나 축제 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 만들어주세요.
"제주도", "이벤트", "축제" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""
    
    query_start = asyncio.get_event_loop().time()
    event_response = await event_llm.ainvoke(event_prompt)
    event_query = event_response.content.strip()
    query_time = asyncio.get_event_loop().time() - query_start
    
    add_log(f"🎉 이벤트 쿼리 생성 완료 ({query_time:.2f}초): '{event_query}'", "agent")
    
    # 검색 실행
    search_counts = calculate_search_counts(user_profile.duration)
    event_count = search_counts.get("event", 3)
    
    search_start = asyncio.get_event_loop().time()
    event_results = await search_vector_db_async(event_query, "event", event_count)
    search_time = asyncio.get_event_loop().time() - search_start
    
    add_log(f"🎉 이벤트 검색 완료 ({search_time:.2f}초): {len(event_results)}개 결과", "agent")
    
    return event_results, event_query, query_time, search_time
    
    # 숙박 쿼리 생성 프롬프트
    hotel_prompt = f"""당신은 제주 여행자를 위한 **숙박 검색 쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 숙박을 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 생성해주세요.
"제주도", "숙박", "호텔" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""

    # 관광 쿼리 생성 프롬프트  
    tour_prompt = f"""당신은 제주관광 전문 **자연어** **쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 관광지 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 만들어주세요.
"제주도", "관광지" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""

    # 음식 쿼리 생성 프롬프트
    food_prompt = f"""당신은 제주관광 전문 **자연어 쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 식당 또는 카페 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 만들어주세요.
"제주도", "맛집" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""

    # 이벤트 쿼리 생성 프롬프트
    event_prompt = f"""당신은 제주관광 전문 **자연어 쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 이벤트나 축제 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 만들어주세요.
"제주도", "이벤트", "축제" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""

    # 🧠 LLM 기반 병렬 쿼리 생성 시작
    query_generation_start = asyncio.get_event_loop().time()
    print("🧠 4개 카테고리 LLM 쿼리 생성 병렬 시작...")
    
    # 4개 LLM 호출을 병렬로 실행
    query_tasks = [
        hotel_llm.ainvoke(hotel_prompt),
        travel_llm.ainvoke(tour_prompt),
        food_llm.ainvoke(food_prompt),
        event_llm.ainvoke(event_prompt)
    ]
    
    query_results = await asyncio.gather(*query_tasks)
    query_generation_time = asyncio.get_event_loop().time() - query_generation_start
    
    # 생성된 쿼리 추출
    queries = {
        "hotel": query_results[0].content.strip(),
        "tour": query_results[1].content.strip(),
        "food": query_results[2].content.strip(),
        "event": query_results[3].content.strip()
    }
    
    print(f"🧠 LLM 쿼리 생성 완료: {query_generation_time:.2f}초")
    print(f"🎯 LLM 생성 검색 쿼리들:")
    for category, query in queries.items():
        print(f"   {category}: '{query}'")
    
    # 🕐 전체 검색 시간 측정 시작 (첫 검색 시작 순간)
    search_start_time = asyncio.get_event_loop().time()
    print(f"🚀 병렬 검색 시작! (시작 시간: {search_start_time:.3f})")
    
    # 모든 카테고리를 진짜 병렬로 처리
    categories = list(queries.items())
    
    # 1. 태스크 생성 시간 측정 (나노초 정밀도)
    import time
    task_creation_start = time.perf_counter_ns()
    tasks = {}
    for category, query in categories:
        count = search_counts.get(category, 5)
        print(f"📝 {category} 병렬 태스크 생성: '{query}' (검색 개수: {count}개)")
        tasks[category] = asyncio.create_task(
            search_vector_db_async(query, category, count)
        )
    task_creation_time_ns = time.perf_counter_ns() - task_creation_start
    task_creation_time = task_creation_time_ns / 1_000_000  # ms 변환
    print(f"⚙️  태스크 생성 완료: {task_creation_time:.3f}ms ({task_creation_time_ns:,}ns)")
    
    # 2. 병렬 실행 시간 측정
    parallel_execution_start = asyncio.get_event_loop().time()
    print("⚡ 모든 카테고리 동시 검색 시작...")
    results = {}
    
    # 병렬 실행 및 결과 수집
    completed_tasks = await asyncio.gather(*tasks.values(), return_exceptions=True)
    parallel_execution_time = asyncio.get_event_loop().time() - parallel_execution_start
    print(f"⚡ 병렬 실행 완료: {parallel_execution_time:.2f}초")
    
    # 3. 결과 처리 시간 측정 (나노초 정밀도)
    result_processing_start = time.perf_counter_ns()
    
    for i, (category, task) in enumerate(tasks.items()):
        result = completed_tasks[i]
        if isinstance(result, Exception):
            print(f"❌ {category} 병렬 검색 실패: {result}")
            results[category] = []
        else:
            results[category] = result
            print(f"🎯 {category} 병렬 완료: {len(result)}개 결과")
    
    result_processing_time_ns = time.perf_counter_ns() - result_processing_start
    result_processing_time = result_processing_time_ns / 1_000_000  # ms 변환
    print(f"📊 결과 처리 완료: {result_processing_time:.3f}ms ({result_processing_time_ns:,}ns)")
    
    # 🕐 전체 검색 시간 측정 완료 (모든 검색 완료 후, 응답 생성 전)
    search_end_time = asyncio.get_event_loop().time()
    search_duration = search_end_time - search_start_time
    
    # 병렬 검색 완료 후 결과 요약
    total_results = sum(len(results.get(cat, [])) for cat in ["hotel", "tour", "food", "event"])
    print(f"🎉 모든 검색 완료! 총 {total_results}개 결과 수집")
    
    print(f"📈 시간 분석 요약:")
    print(f"   ⚙️  태스크 생성: {task_creation_time:.3f}ms ({task_creation_time_ns:,}ns)")
    print(f"   ⚡ 병렬 실행: {parallel_execution_time:.2f}초")
    print(f"   📊 결과 처리: {result_processing_time:.3f}ms ({result_processing_time_ns:,}ns)")
    print(f"   ⏱️  전체 시간: {search_duration:.2f}초 (멀티에이전트 병렬)")
    
    return {
        **state,
        "hotel_results": results.get("hotel", []),
        "travel_results": results.get("tour", []),
        "food_results": results.get("food", []),
        "event_results": results.get("event", []),
        "search_duration": search_duration,  # 순수 검색 시간 추가
        "search_queries": queries,  # 사용된 쿼리들
        "timing_details": {  # 상세 시간 분석
            "query_generation_time": query_generation_time,
            "task_creation_time": task_creation_time,
            "task_creation_time_ns": task_creation_time_ns,
            "parallel_execution_time": parallel_execution_time,
            "result_processing_time": result_processing_time,
            "result_processing_time_ns": result_processing_time_ns,
            "total_search_time": search_duration
        }
    }

# 조건부 라우팅 함수
def should_continue_to_agents(state: GraphState) -> str:
    """프로필이 준비되었는지 확인하여 다음 단계 결정"""
    if state.get("profile_ready", False):
        return "parallel_search"  # 병렬 검색으로 변경
    else:
        return "end"

def should_continue_to_response(state: GraphState) -> str:
    """병렬 검색 후 응답 생성으로 이동"""
    return "response_generator"

# 성능 진단 함수
async def diagnose_rag_server() -> Dict:
    """RAG 서버 상태 및 성능 진단"""
    try:
        print("🔍 RAG 서버 진단 시작...")
        
        timeout_config = httpx.Timeout(connect=5.0, read=10.0, write=5.0, pool=5.0)
        async with httpx.AsyncClient(timeout=timeout_config) as client:
            start_time = asyncio.get_event_loop().time()
            
            # 간단한 테스트 쿼리 (RAG 서버는 /chat 엔드포인트만 지원)
            response = await client.post(
                RAG_URL,  # 직접 /chat 엔드포인트 사용
                json={"query": "제주도"}
            )
            
            end_time = asyncio.get_event_loop().time()
            response_time = end_time - start_time
            
            result = {
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "status_code": response.status_code,
                "response_time": f"{response_time:.2f}초",
                "server_url": RAG_URL
            }
            
            if response.status_code == 200:
                print(f"✅ RAG 서버 정상 - 응답시간: {response_time:.2f}초")
            else:
                print(f"⚠️ RAG 서버 응답 이상 - 상태코드: {response.status_code}")
            
            return result
            
    except Exception as e:
        error_result = {
            "status": "error",
            "error": str(e),
            "error_type": type(e).__name__,
            "server_url": RAG_URL
        }
        print(f"❌ RAG 서버 진단 실패: {e}")
        return error_result

# 조건부 라우팅 함수들
def should_continue_to_agents(state: GraphState) -> str:
    """프로필 수집 후 각 에이전트로 병렬 분산"""
    if state.get("profile_ready", False):
        # 모든 에이전트를 병렬로 시작
        return "continue"  # 병렬 에이전트 실행
    else:
        return "end"

def should_continue_to_response(state: GraphState) -> str:
    """검색 완료 후 응답 생성으로 이동"""
    return "response_generator"

# 독립적 에이전트 노드들 (각자 쿼리생성 + 검색)
async def hotel_agent_node(state: GraphState) -> GraphState:
    """호텔 에이전트: 독립적 쿼리생성 + 검색"""
    print("🏨 호텔 에이전트 시작 - 독립적 쿼리생성 + 검색")
    
    user_profile = state.get("user_profile", UserProfile())
    profile_summary = user_profile.get_summary()
    
    # 호텔 전용 LLM 쿼리 생성
    hotel_prompt = f"""당신은 제주 여행자를 위한 **숙박 검색 쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 숙박을 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 생성해주세요.
"제주도", "숙박", "호텔" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""
    
    query_start = asyncio.get_event_loop().time()
    hotel_response = await hotel_llm.ainvoke(hotel_prompt)
    hotel_query = hotel_response.content.strip()
    query_time = asyncio.get_event_loop().time() - query_start
    
    print(f"🏨 호텔 쿼리 생성 완료 ({query_time:.2f}초): '{hotel_query}'")
    
    # 호텔 검색 실행
    search_counts = calculate_search_counts(user_profile.duration)
    hotel_count = search_counts.get("hotel", 4)
    
    search_start = asyncio.get_event_loop().time()
    hotel_results = await search_vector_db_async(hotel_query, "hotel", hotel_count)
    search_time = asyncio.get_event_loop().time() - search_start
    
    print(f"🏨 호텔 검색 완료 ({search_time:.2f}초): {len(hotel_results)}개 결과")
    
    return {
        **state,
        "hotel_results": hotel_results
    }

async def travel_agent_node(state: GraphState) -> GraphState:
    """관광 에이전트: 독립적 쿼리생성 + 검색"""
    print("🎯 관광 에이전트 시작 - 독립적 쿼리생성 + 검색")
    
    user_profile = state.get("user_profile", UserProfile())
    profile_summary = user_profile.get_summary()
    
    # 관광 전용 LLM 쿼리 생성
    tour_prompt = f"""당신은 제주관광 전문 **자연어** **쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 관광지 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 만들어주세요.
"제주도", "관광지" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""
    
    query_start = asyncio.get_event_loop().time()
    travel_response = await travel_llm.ainvoke(tour_prompt)
    travel_query = travel_response.content.strip()
    query_time = asyncio.get_event_loop().time() - query_start
    
    print(f"🎯 관광 쿼리 생성 완료 ({query_time:.2f}초): '{travel_query}'")
    
    # 관광 검색 실행
    search_counts = calculate_search_counts(user_profile.duration)
    travel_count = search_counts.get("tour", 8)
    
    search_start = asyncio.get_event_loop().time()
    travel_results = await search_vector_db_async(travel_query, "tour", travel_count)
    search_time = asyncio.get_event_loop().time() - search_start
    
    print(f"🎯 관광 검색 완료 ({search_time:.2f}초): {len(travel_results)}개 결과")
    
    return {
        **state,
        "travel_results": travel_results
    }

async def food_agent_node(state: GraphState) -> GraphState:
    """음식 에이전트: 독립적 쿼리생성 + 검색"""
    print("🍽️ 음식 에이전트 시작 - 독립적 쿼리생성 + 검색")
    
    user_profile = state.get("user_profile", UserProfile())
    profile_summary = user_profile.get_summary()
    
    # 음식 전용 LLM 쿼리 생성
    food_prompt = f"""당신은 제주관광 전문 **자연어 쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 식당 또는 카페 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 만들어주세요.
"제주도", "맛집" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""
    
    query_start = asyncio.get_event_loop().time()
    food_response = await food_llm.ainvoke(food_prompt)
    food_query = food_response.content.strip()
    query_time = asyncio.get_event_loop().time() - query_start
    
    print(f"🍽️ 음식 쿼리 생성 완료 ({query_time:.2f}초): '{food_query}'")
    
    # 음식 검색 실행
    search_counts = calculate_search_counts(user_profile.duration)
    food_count = search_counts.get("food", 7)
    
    search_start = asyncio.get_event_loop().time()
    food_results = await search_vector_db_async(food_query, "food", food_count)
    search_time = asyncio.get_event_loop().time() - search_start
    
    print(f"🍽️ 음식 검색 완료 ({search_time:.2f}초): {len(food_results)}개 결과")
    
    return {
        **state,
        "food_results": food_results
    }

async def event_agent_node(state: GraphState) -> GraphState:
    """이벤트 에이전트: 독립적 쿼리생성 + 검색"""
    print("🎉 이벤트 에이전트 시작 - 독립적 쿼리생성 + 검색")
    
    user_profile = state.get("user_profile", UserProfile())
    profile_summary = user_profile.get_summary()
    
    # 이벤트 전용 LLM 쿼리 생성
    event_prompt = f"""당신은 제주관광 전문 **자연어 쿼리 생성 전문가**입니다.
사용자 프로필: {profile_summary}
벡터 DB에서 이벤트나 축제 정보를 검색하기 위한 자연어 검색 쿼리 문장 한 줄을 만들어주세요.
"제주도", "이벤트", "축제" 등 핵심 키워드를 포함하고 자연스럽고 간결해야 합니다.
검색 쿼리:"""
    
    query_start = asyncio.get_event_loop().time()
    event_response = await event_llm.ainvoke(event_prompt)
    event_query = event_response.content.strip()
    query_time = asyncio.get_event_loop().time() - query_start
    
    print(f"🎉 이벤트 쿼리 생성 완료 ({query_time:.2f}초): '{event_query}'")
    
    # 이벤트 검색 실행
    search_counts = calculate_search_counts(user_profile.duration)
    event_count = search_counts.get("event", 3)
    
    search_start = asyncio.get_event_loop().time()
    event_results = await search_vector_db_async(event_query, "event", event_count)
    search_time = asyncio.get_event_loop().time() - search_start
    
    print(f"🎉 이벤트 검색 완료 ({search_time:.2f}초): {len(event_results)}개 결과")
    
    return {
        **state,
        "event_results": event_results
    }

# LangGraph 설정
workflow = StateGraph(GraphState)

# 노드 추가
workflow.add_node("profile_collector", profile_collector_node)
workflow.add_node("parallel_search", parallel_search_all)  # 병렬 검색 노드 추가
workflow.add_node("response_generator", response_generator_node)

# 기존 개별 에이전트들은 유지 (필요시 사용)
workflow.add_node("hotel_agent", hotel_agent_node)
workflow.add_node("travel_agent", travel_agent_node)
workflow.add_node("food_agent", food_agent_node)
workflow.add_node("event_agent", event_agent_node)

# 시작점 설정
workflow.set_entry_point("profile_collector")

# 조건부 엣지 설정 (병렬 검색으로 라우팅)
workflow.add_conditional_edges(
    "profile_collector",
    should_continue_to_agents,
    {
        "continue": "parallel_search",  # 병렬 검색 노드로 변경
        "end": END
    }
)

# 병렬 검색 → 응답 생성
workflow.add_edge("parallel_search", "response_generator")

# 응답 생성 후 종료
workflow.add_edge("response_generator", END)

# 메모리 설정 및 컴파일
memory = MemorySaver()
graph = workflow.compile(checkpointer=memory)

# 메인 챗봇 클래스
class SmartJejuChatbot:
    """LangGraph 기반 멀티 에이전트 제주도 여행 챗봇"""
    
    def __init__(self):
        self.graph = graph
        self.session_id = "default"
    
    async def chat(self, user_message: str) -> str:
        """사용자와 채팅"""
        config = {"configurable": {"thread_id": self.session_id}}
        
        try:
            # 기존 상태 불러오기 (메모리에서)
            try:
                current_state = await self.graph.aget_state(config)
                if current_state and current_state.values:
                    # 기존 상태가 있으면 사용자 메시지만 업데이트
                    state = current_state.values.copy()
                    state["user_message"] = user_message
                    print(f"🔄 기존 상태 불러옴 - 대화 기록: {len(state.get('conversation_history', []))}개")
                else:
                    # 기존 상태가 없으면 새로 생성
                    state = {
                        "user_message": user_message,
                        "conversation_history": [],
                        "user_profile": UserProfile(),
                        "hotel_results": [],
                        "travel_results": [],
                        "food_results": [],
                        "event_results": [],
                        "final_response": "",
                        "profile_ready": False,
                        "llm_calls_count": 0  # LLM 호출 횟수 초기화
                    }
                    print(f"🆕 새로운 상태 생성")
            except Exception as e:
                print(f"⚠️ 상태 불러오기 실패, 새로 생성: {e}")
                state = {
                    "user_message": user_message,
                    "conversation_history": [],
                    "user_profile": UserProfile(),
                    "hotel_results": [],
                    "travel_results": [],
                    "food_results": [],
                    "event_results": [],
                    "final_response": "",
                    "profile_ready": False,
                    "llm_calls_count": 0  # LLM 호출 횟수 초기화
                }
            
            # 그래프 실행
            result = await self.graph.ainvoke(state, config)
            
            # 응답과 프로필 정보 반환
            response_text = result.get("final_response", "죄송합니다. 응답을 생성할 수 없습니다.")
            user_profile = result.get("user_profile", UserProfile())
            
            return {
                "response": response_text,
                "user_profile": user_profile,
                "search_duration": result.get("search_duration", 0.0),  # 검색 시간 포함
                "search_queries": result.get("search_queries", {}),  # 사용된 쿼리들
                "timing_details": result.get("timing_details", {}),  # 상세 시간 분석
                "execution_logs": result.get("execution_logs", []),  # 실행 로그
                "llm_calls_count": result.get("llm_calls_count", 0)  # LLM 호출 횟수
            }
            
        except Exception as e:
            print(f"❌ 챗봇 실행 오류: {e}")
            return {
                "response": "죄송합니다. 일시적인 오류가 발생했습니다. 다시 시도해주세요.",
                "user_profile": UserProfile()
            }
    
    async def stream_chat(self, user_message: str, session_id: str = None):
        """🌊 실시간 스트리밍 채팅"""
        if session_id:
            self.session_id = session_id
            
        config = {"configurable": {"thread_id": self.session_id}}
        
        try:
            # 상태 초기화 (기존과 동일한 로직)
            try:
                current_state = await self.graph.aget_state(config)
                if current_state and current_state.values:
                    state = current_state.values.copy()
                    state["user_message"] = user_message
                else:
                    state = {
                        "user_message": user_message,
                        "conversation_history": [],
                        "user_profile": UserProfile(),
                        "hotel_results": [],
                        "travel_results": [],
                        "food_results": [],
                        "event_results": [],
                        "final_response": "",
                        "profile_ready": False
                    }
            except Exception:
                state = {
                    "user_message": user_message,
                    "conversation_history": [],
                    "user_profile": UserProfile(),
                    "hotel_results": [],
                    "travel_results": [],
                    "food_results": [],
                    "event_results": [],
                    "final_response": "",
                    "profile_ready": False
                }
            
            # 각 노드 실행을 스트리밍으로 처리
            yield {"content": "🤔 사용자 프로필을 분석 중...", "agent": "profile_collector"}
            
            # 프로필 수집 단계
            profile_result = await profile_collector_node(state)
            if not profile_result.get("profile_ready", False):
                # 추가 정보가 필요한 경우 즉시 응답
                response_text = profile_result.get("final_response", "")
                for token in response_text.split():
                    yield {"content": token + " ", "agent": "profile_collector"}
                    await asyncio.sleep(0.05)  # 토큰 간 딜레이
                return
            
            # 프로필이 준비된 경우 병렬 검색 실행
            yield {"content": "\n\n🔍 여행 정보를 검색 중...", "agent": "search"}
            
            # 병렬 검색 실행
            search_result = await parallel_search_all(profile_result)
            
            # 각 에이전트 결과를 스트리밍으로 표시
            agents = ["숙박", "관광", "음식", "이벤트"]
            for agent in agents:
                yield {"content": f"✅ {agent} 정보 수집 완료 ", "agent": "search"}
                await asyncio.sleep(0.2)
            
            yield {"content": "\n\n📝 최종 추천을 생성 중...", "agent": "response_generator"}
            
            # 최종 응답 생성 및 스트리밍
            final_result = await response_generator_node(search_result)
            final_response = final_result.get("final_response", "")
            
            # 응답을 토큰 단위로 스트리밍
            words = final_response.split()
            for i, word in enumerate(words):
                # 문장 단위로 약간의 지연 추가
                if word.endswith(('.', '!', '?')):
                    yield {"content": word + " ", "agent": "response_generator"}
                    await asyncio.sleep(0.1)
                else:
                    yield {"content": word + " ", "agent": "response_generator"}
                    await asyncio.sleep(0.03)
                    
                # 중간 단계 피드백
                if i % 20 == 0 and i > 0:
                    yield {"content": "", "agent": "heartbeat", "progress": f"{i}/{len(words)}"}
            
        except Exception as e:
            yield {"content": f"❌ 오류가 발생했습니다: {str(e)}", "agent": "error"}

# FastAPI 서버 설정
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import asyncio

app = FastAPI(title="🌴 LangGraph 제주도 멀티 에이전트 챗봇")

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 전역 챗봇 인스턴스
chatbot = SmartJejuChatbot()

class ChatRequest(BaseModel):
    content: str  # backend에서 'content' 필드로 전송
    session_id: str
    conversation_history: List[Dict] = []
    user_profile: Dict = {}
    profile_completion: float = 0.0

class ChatResponse(BaseModel):
    response: str
    session_id: str
    needs_more_info: bool = False
    profile_completion: float = 0.0
    follow_up_questions: List[str] = []
    user_profile: Dict = {}
    analysis_confidence: float = 0.8
    timestamp: str
    search_duration: Optional[float] = None  # 순수 검색 시간 추가
    search_queries: Optional[Dict] = None  # 사용된 검색 쿼리들
    timing_details: Optional[Dict] = None  # 상세 시간 분석
    execution_logs: Optional[List[Dict]] = None  # 실행 로그
    llm_calls_count: Optional[int] = None  # LLM 호출 횟수

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """채팅 엔드포인트"""
    
    try:
        if request.session_id:
            chatbot.session_id = request.session_id
            
        result = await chatbot.chat(request.content)
        
        # 프로필 정보를 딕셔너리로 변환
        profile_dict = {}
        if result.get("user_profile"):
            profile = result["user_profile"]
            profile_dict = {
                "travel_dates": profile.travel_dates,
                "duration": profile.duration,
                "group_type": profile.group_type,
                "interests": profile.interests,
                "budget": profile.budget,
                "travel_region": profile.travel_region
            }
        
        # 프로필 완성도 계산
        profile_completion = 0.0
        if profile_dict:
            completed_fields = sum(1 for v in profile_dict.values() if v)
            profile_completion = completed_fields / len(profile_dict)
        
        # 더 많은 정보가 필요한지 판단
        needs_more_info = False  # 네트워크 최적화 테스트를 위해 강제로 검색 실행
        
        # 🔍 LangGraph 결과 디버깅
        search_duration = result.get("search_duration", 0.0)
        search_queries = result.get("search_queries", {})
        timing_details = result.get("timing_details", {})
        print(f"🔍 LangGraph 결과에서 search_duration: {search_duration}")
        print(f"🔍 LangGraph 결과 키들: {list(result.keys())}")
        print(f"🕐 최종 API 응답에 포함될 search_duration: {search_duration}초")
        
        return ChatResponse(
            response=result["response"],
            session_id=request.session_id or "default",
            needs_more_info=needs_more_info,
            profile_completion=profile_completion,
            follow_up_questions=[],
            user_profile=profile_dict,
            analysis_confidence=0.8,
            timestamp=datetime.now().isoformat(),
            search_duration=search_duration,  # 검색 시간 추가
            search_queries=search_queries,  # 사용된 쿼리들 추가
            timing_details=timing_details,  # 상세 시간 분석 추가
            execution_logs=result.get("execution_logs", []),  # 실행 로그 추가
            llm_calls_count=result.get("llm_calls_count", 0)  # LLM 호출 횟수 추가
        )
        
    except Exception as e:
        print(f"❌ 채팅 오류: {e}")
        return ChatResponse(
            response="죄송합니다. 일시적인 오류가 발생했습니다. 다시 시도해주세요.",
            session_id=request.session_id or "default",
            needs_more_info=True,
            profile_completion=0.0,
            follow_up_questions=[],
            user_profile={},
            analysis_confidence=0.0,
            timestamp=datetime.now().isoformat(),
            search_duration=0.0  # 오류 시 검색 시간 0
        )

@app.post("/chat/stream")
async def stream_chat(request: ChatRequest):
    """🌊 실시간 스트리밍 채팅 엔드포인트"""
    
    async def generate_stream():
        try:
            # 스트리밍 시작 신호
            yield f"data: {json.dumps({'type': 'start', 'content': '', 'timestamp': datetime.now().isoformat()})}\n\n"
            
            # 멀티에이전트 스트리밍 실행
            async for chunk in chatbot.stream_chat(request.content, request.session_id):
                # 각 토큰을 즉시 전송
                chunk_data = {
                    'type': 'token',
                    'content': chunk.get('content', ''),
                    'agent': chunk.get('agent', 'unknown'),
                    'timestamp': datetime.now().isoformat()
                }
                yield f"data: {json.dumps(chunk_data)}\n\n"
                
                # 네트워크 플러시를 위한 짧은 대기
                await asyncio.sleep(0.01)
            
            # 스트리밍 완료 신호
            yield f"data: {json.dumps({'type': 'complete', 'timestamp': datetime.now().isoformat()})}\n\n"
            
        except Exception as e:
            # 에러 발생 시 에러 메시지 스트리밍
            error_data = {
                'type': 'error',
                'content': f"죄송합니다. 오류가 발생했습니다: {str(e)}",
                'timestamp': datetime.now().isoformat()
            }
            yield f"data: {json.dumps(error_data)}\n\n"
    
    return StreamingResponse(
        generate_stream(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Content-Type": "text/event-stream",
        }
    )

@app.get("/")
async def root():
    return {"message": "🌴 LangGraph 기반 제주도 멀티 에이전트 챗봇 API"}

@app.get("/health")
async def health_check():
    """시스템 상태 및 RAG 서버 진단"""
    rag_diagnosis = await diagnose_rag_server()
    
    return {
        "chatbot_status": "healthy",
        "rag_server": rag_diagnosis,
        "timestamp": datetime.now().isoformat(),
        "features": {
            "parallel_search": True,
            "retry_logic": True,
            "timeout_handling": True,
            "memory_support": True
        }
    }

@app.get("/test/async")
async def test_async_performance():
    """비동기 처리 성능 테스트"""
    try:
        import time
        
        # RAG 서버의 비동기 테스트 호출
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post("http://localhost:8002/test/async")
            
            if response.status_code == 200:
                rag_test_result = response.json()
                
                # 멀티에이전트 자체 테스트
                test_queries = {
                    "hotel": "제주도 호텔 추천",
                    "tour": "제주도 관광지 추천", 
                    "food": "제주도 맛집 추천",
                    "event": "제주도 이벤트 추천"
                }
                
                # 순차 처리 테스트
                sequential_start = time.time()
                sequential_results = {}
                
                for category, query in test_queries.items():
                    start = time.time()
                    result = await search_vector_db_async(query, category, 3)
                    duration = time.time() - start
                    sequential_results[category] = {
                        "duration": duration,
                        "results": len(result)
                    }
                
                sequential_total = time.time() - sequential_start
                
                # 병렬 처리 테스트
                parallel_start = time.time()
                
                tasks = {}
                for category, query in test_queries.items():
                    tasks[category] = asyncio.create_task(
                        search_vector_db_async(query, category, 3)
                    )
                
                parallel_sources = await asyncio.gather(*tasks.values(), return_exceptions=True)
                parallel_total = time.time() - parallel_start
                
                # 병렬 결과 정리
                parallel_results = {}
                for i, (category, task) in enumerate(tasks.items()):
                    result = parallel_sources[i]
                    if isinstance(result, Exception):
                        parallel_results[category] = {
                            "results": 0,
                            "error": str(result)
                        }
                    else:
                        parallel_results[category] = {
                            "results": len(result)
                        }
                
                # 성능 향상 계산
                speedup = ((sequential_total - parallel_total) / sequential_total * 100) if sequential_total > 0 else 0
                
                return {
                    "multiagent_test": {
                        "sequential": {
                            "total_time": sequential_total,
                            "results": sequential_results
                        },
                        "parallel": {
                            "total_time": parallel_total,
                            "results": parallel_results
                        },
                        "performance": {
                            "speedup_percentage": speedup,
                            "time_saved": sequential_total - parallel_total,
                            "efficiency_ratio": sequential_total / parallel_total if parallel_total > 0 else 0
                        }
                    },
                    "rag_server_test": rag_test_result,
                    "comparison": {
                        "multiagent_parallel_time": parallel_total,
                        "rag_server_parallel_time": rag_test_result["parallel"]["total_time"],
                        "overhead": parallel_total - rag_test_result["parallel"]["total_time"]
                    },
                    "timestamp": datetime.now().isoformat()
                }
            else:
                return {
                    "error": f"RAG 서버 테스트 실패: {response.status_code}",
                    "timestamp": datetime.now().isoformat()
                }
                
    except Exception as e:
        return {
            "error": f"비동기 테스트 실패: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }

@app.get("/performance-tips")
async def performance_tips():
    """ReadTimeout 문제 해결 팁"""
    return {
        "readtimeout_solutions": {
            "1_retry_logic": "자동 재시도 (3회) + 지수 백오프",
            "2_parallel_search": "병렬 검색으로 전체 시간 단축",  
            "3_timeout_escalation": "30초 → 60초 → 90초 점진적 증가",
            "4_performance_optimization": "similarity 검색 (MMR 대신)",
            "5_dynamic_count": "여행 기간별 동적 검색 개수 조정"
        },
        "smart_search_counts": {
            "1_day": {"hotel": 3, "tour": 4, "food": 3, "event": 2},
            "2_days": {"hotel": 3, "tour": 6, "food": 5, "event": 3},
            "3_days": {"hotel": 4, "tour": 8, "food": 6, "event": 3},
            "4_days": {"hotel": 4, "tour": 12, "food": 8, "event": 4},
            "5_days": {"hotel": 5, "tour": 15, "food": 10, "event": 5},
            "6+_days": {"hotel": 5, "tour": 18, "food": 12, "event": 6}
        },
        "benefits": {
            "comprehensive_itinerary": "여행 기간에 맞는 충분한 장소 정보",
            "daily_distribution": "각 날짜별 적절한 관광지/음식점 배분",
            "no_repetition": "호텔 근처에서만 먹지 않고 다양한 지역 탐방",
            "realistic_scheduling": "하루 2-3곳 관광지로 현실적인 일정"
        },
        "server_optimization": {
            "rag_server": "advanced_jeju_chatbot/api/main.py",
            "vector_db": "ChromaDB 인덱스 최적화 필요시 재구축",
            "llm_api": "Upstage Solar Pro API 응답 시간 모니터링",
            "adaptive_timeout": "검색 개수에 따른 동적 타임아웃 조정"
        },
        "monitoring": {
            "health_check": "/health 엔드포인트 사용",
            "processing_time": "각 검색별 소요 시간 표시",
            "error_logging": "상세한 오류 타입 및 메시지 제공",
            "search_count_display": "카테고리별 요청/실제 결과 수 표시"
        }
    }

if __name__ == "__main__":
    import uvicorn
    print("🚀 LangGraph 제주도 멀티 에이전트 챗봇 시작!")
    print("📍 서버: http://localhost:8001")
    print("🔍 진단: http://localhost:8001/health")
    print("💡 성능 팁: http://localhost:8001/performance-tips")
    uvicorn.run(app, host="0.0.0.0", port=8001)  # backend에서 8001 포트로 호출 