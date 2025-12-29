from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import UserCreate, UserLogin, User as UserSchema, Token, MessageResponse, EmailCheckResponse, PasswordChange, PasswordResetRequest, PasswordResetResponse
from utils.auth import (
    authenticate_user, 
    create_access_token, 
    get_password_hash,
    get_user_by_email,
    get_current_active_user,
    verify_password,
    generate_temporary_password,
    send_password_reset_email
)
from config import settings

router = APIRouter(prefix="/auth", tags=["authentication"])
security = HTTPBearer()

@router.post("/register", response_model=UserSchema)
async def register_user(user_data: UserCreate, db: Session = Depends(get_db)):
    """
    회원가입 API
    """
    # Check if user already exists
    existing_user = get_user_by_email(db, email=user_data.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="이미 등록된 이메일입니다."
        )
    
    # Create new user
    hashed_password = get_password_hash(user_data.password)
    db_user = User(
        email=user_data.email,
        hashed_password=hashed_password,
        nickname=user_data.nickname,
        is_active=True
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    return db_user

@router.get("/check-email", response_model=EmailCheckResponse)
async def check_email_availability(email: str, db: Session = Depends(get_db)):
    """
    이메일 중복 확인 API
    """
    existing_user = get_user_by_email(db, email=email)
    if existing_user:
        return EmailCheckResponse(
            available=False,
            message="이미 사용 중인 이메일입니다."
        )
    else:
        return EmailCheckResponse(
            available=True,
            message="사용 가능한 이메일입니다."
        )

@router.post("/login", response_model=Token)
async def login_user(login_data: UserLogin, db: Session = Depends(get_db)):
    """
    로그인 API
    """
    print(f"🔐 로그인 시도: {login_data.email}")
    
    user = authenticate_user(db, login_data.email, login_data.password)
    if not user:
        print(f"❌ 로그인 실패: {login_data.email} - 인증 실패")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="이메일 또는 비밀번호가 틀렸습니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    print(f"✅ 로그인 성공: {user.email}")
    
    # Create access token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    
    return Token(access_token=access_token, token_type="bearer")

@router.get("/validate", response_model=UserSchema)
async def validate_token(current_user: User = Depends(get_current_active_user)):
    """
    토큰 검증 API
    """
    return current_user

@router.get("/me", response_model=UserSchema) 
async def get_current_user_info(current_user: User = Depends(get_current_active_user)):
    """
    현재 사용자 정보 조회 API
    """
    return current_user

@router.put("/change-password", response_model=MessageResponse)
async def change_password(
    password_data: PasswordChange, 
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    비밀번호 변경 API
    """
    # 현재 비밀번호 확인
    if not verify_password(password_data.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="현재 비밀번호가 틀렸습니다."
        )
    
    # 새 비밀번호로 업데이트
    current_user.hashed_password = get_password_hash(password_data.new_password)
    db.commit()
    db.refresh(current_user)
    
    return MessageResponse(message="비밀번호가 성공적으로 변경되었습니다.")

@router.post("/reset-password", response_model=PasswordResetResponse)
async def reset_password(
    reset_data: PasswordResetRequest,
    db: Session = Depends(get_db)
):
    """
    비밀번호 재설정 API - 이메일로 임시 비밀번호 전송
    """
    print(f"🔄 비밀번호 재설정 요청: {reset_data.email}")
    
    # 사용자 존재 확인
    user = get_user_by_email(db, email=reset_data.email)
    if not user:
        print(f"❌ 사용자 없음: {reset_data.email}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 이메일로 가입된 계정이 없습니다."
        )
    
    print(f"✅ 사용자 발견: {user.email}, ID: {user.id}")
    
    # 기존 비밀번호 백업 (롤백용)
    old_password_hash = user.hashed_password
    
    # 임시 비밀번호 생성
    temporary_password = generate_temporary_password()
    print(f"🔑 임시 비밀번호 생성: {temporary_password}")
    
    # 먼저 이메일 전송 시도
    email_sent = send_password_reset_email(reset_data.email, temporary_password)
    
    if not email_sent:
        print(f"❌ 이메일 전송 실패: {reset_data.email}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="이메일 전송에 실패했습니다. 이메일 설정을 확인해주세요."
        )
    
    print(f"📧 이메일 전송 성공: {reset_data.email}")
    
    # 이메일 전송 성공 후에만 데이터베이스 업데이트
    try:
        user.hashed_password = get_password_hash(temporary_password)
        db.commit()
        db.refresh(user)
        print(f"💾 데이터베이스 업데이트 완료: {user.email}")
    except Exception as e:
        print(f"❌ 데이터베이스 업데이트 실패: {str(e)}")
        # 롤백
        user.hashed_password = old_password_hash
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="데이터베이스 업데이트에 실패했습니다."
        )
    
    return PasswordResetResponse(
        message="임시 비밀번호가 이메일로 전송되었습니다.",
        email=reset_data.email
    ) 