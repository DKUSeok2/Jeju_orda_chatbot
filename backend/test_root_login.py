#!/usr/bin/env python3
"""
루트 계정 로그인 테스트 스크립트
"""

from sqlalchemy.orm import Session
from database import SessionLocal
from utils.auth import authenticate_user, create_access_token
import models

def test_root_login():
    """루트 계정 로그인 테스트"""
    
    db: Session = SessionLocal()
    
    try:
        print("🔍 루트 계정 로그인 테스트 시작...")
        
        # 루트 계정 로그인 시도
        root_email = "root@orda.com"
        root_password = "root123!"
        
        print(f"📧 이메일: {root_email}")
        print(f"🔑 비밀번호: {root_password}")
        
        # 인증 테스트
        user = authenticate_user(db, root_email, root_password)
        
        if user:
            print("✅ 로그인 인증 성공!")
            print(f"👤 사용자 ID: {user.id}")
            print(f"📧 이메일: {user.email}")
            print(f"👤 닉네임: {user.nickname}")
            print(f"🔧 관리자: {'✅' if user.is_admin else '❌'}")
            print(f"🔄 활성화: {'✅' if user.is_active else '❌'}")
            
            # JWT 토큰 생성 테스트
            access_token = create_access_token(data={"sub": user.email})
            print(f"🎫 JWT 토큰 생성 성공: {access_token[:50]}...")
            
        else:
            print("❌ 로그인 인증 실패!")
    
    except Exception as e:
        print(f"❌ 테스트 실패: {e}")
    
    finally:
        db.close()

if __name__ == "__main__":
    test_root_login()