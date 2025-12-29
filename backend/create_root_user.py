#!/usr/bin/env python3
"""
루트 관리자 계정을 생성하는 스크립트
"""

from sqlalchemy.orm import Session
from database import SessionLocal, create_tables
from models import User
from utils.auth import get_password_hash
import models  # 모델을 import해야 Base.metadata에 등록됨

def create_root_user():
    """루트 관리자 계정 생성"""
    
    # 테이블이 없으면 생성
    create_tables()
    
    # 데이터베이스 세션 생성
    db: Session = SessionLocal()
    
    try:
        # 기존 루트 계정 확인
        existing_root = db.query(User).filter(User.email == "root@orda.com").first()
        if existing_root:
            print("⚠️  루트 계정이 이미 존재합니다.")
            print(f"📧 이메일: {existing_root.email}")
            print(f"👤 닉네임: {existing_root.nickname}")
            print(f"🔧 관리자: {'✅' if existing_root.is_admin else '❌'}")
            
            # 관리자 권한이 없으면 업데이트
            if not existing_root.is_admin:
                existing_root.is_admin = True
                db.commit()
                print("✅ 기존 root 계정에 관리자 권한을 부여했습니다!")
            
            return
        
        # 루트 계정 정보
        root_email = "root@orda.com"
        root_password = "root123!"  # 강력한 비밀번호로 변경 권장
        root_nickname = "관리자"
        
        # 비밀번호 해싱
        hashed_password = get_password_hash(root_password)
        
        # 루트 사용자 생성
        root_user = User(
            email=root_email,
            hashed_password=hashed_password,
            nickname=root_nickname,
            is_active=True,
            is_admin=True  # 관리자 권한 부여
        )
        
        # 데이터베이스에 추가
        db.add(root_user)
        db.commit()
        db.refresh(root_user)
        
        print("🎉 루트 관리자 계정이 성공적으로 생성되었습니다!")
        print(f"📧 이메일: {root_email}")
        print(f"🔑 비밀번호: {root_password}")
        print(f"👤 닉네임: {root_nickname}")
        print(f"🔧 관리자 권한: ✅")
        print(f"🆔 사용자 ID: {root_user.id}")
        print("\n⚠️  보안을 위해 첫 로그인 후 비밀번호를 변경하세요!")
        
    except Exception as e:
        print(f"❌ 루트 계정 생성 실패: {e}")
        db.rollback()
    
    finally:
        db.close()

def check_root_user():
    """루트 계정 확인"""
    db: Session = SessionLocal()
    
    try:
        root_user = db.query(User).filter(User.email == "root@orda.com").first()
        if root_user:
            print("🔍 루트 계정 정보:")
            print(f"📧 이메일: {root_user.email}")
            print(f"👤 닉네임: {root_user.nickname}")
            print(f"🔧 관리자: {'✅' if root_user.is_admin else '❌'}")
            print(f"🔄 활성화: {'✅' if root_user.is_active else '❌'}")
            print(f"📅 생성일: {root_user.created_at}")
            print(f"🆔 사용자 ID: {root_user.id}")
        else:
            print("❌ 루트 계정이 존재하지 않습니다.")
    
    except Exception as e:
        print(f"❌ 루트 계정 확인 실패: {e}")
    
    finally:
        db.close()

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "check":
        check_root_user()
    else:
        create_root_user()