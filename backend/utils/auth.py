from datetime import datetime, timedelta
from typing import Optional
import smtplib
import random
import string
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import Header
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from config import settings
from database import get_db
from models import User
from schemas import TokenData

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT Token security
security = HTTPBearer()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify plain password against hashed password"""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Hash password"""
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def verify_token(token: str, credentials_exception: HTTPException):
    """Verify JWT token and extract email"""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
        token_data = TokenData(email=email)
    except JWTError:
        raise credentials_exception
    return token_data

def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    """Authenticate user with email and password"""
    print(f"🔍 인증 확인: {email}")
    
    user = db.query(User).filter(User.email == email).first()
    if not user:
        print(f"❌ 사용자 없음: {email}")
        return None
    
    print(f"👤 사용자 발견: {user.email}")
    print(f"🔑 입력된 비밀번호: {password}")
    print(f"🔒 저장된 해시: {user.hashed_password[:20]}...")
    
    if not verify_password(password, user.hashed_password):
        print(f"❌ 비밀번호 불일치: {email}")
        return None
    
    print(f"✅ 비밀번호 일치: {email}")
    return user

def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Get user by email"""
    return db.query(User).filter(User.email == email).first()

def get_current_user(token: str = Depends(security), db: Session = Depends(get_db)) -> User:
    """Get current authenticated user"""
    import logging
    logger = logging.getLogger(__name__)
    
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        # Extract token from Bearer format
        token_str = token.credentials
        logger.info(f"🔑 토큰 수신: {token_str[:20]}...")
        
        # Verify token
        token_data = verify_token(token_str, credentials_exception)
        logger.info(f"✅ 토큰 검증 성공: {token_data.email}")
        
        # Get user from database
        user = get_user_by_email(db, email=token_data.email)
        if user is None:
            logger.error(f"❌ 사용자 없음: {token_data.email}")
            raise credentials_exception
            
        logger.info(f"✅ 사용자 인증 성공: {user.email}")
        return user
        
    except Exception as e:
        logger.error(f"❌ 인증 실패: {str(e)}")
        raise credentials_exception

def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Get current active user"""
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user

def get_current_admin_user(current_user: User = Depends(get_current_active_user)) -> User:
    """Get current admin user"""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Admin access required"
        )
    return current_user

def generate_temporary_password(length: int = 8) -> str:
    """Generate a temporary password"""
    characters = string.ascii_letters + string.digits
    return ''.join(random.choice(characters) for _ in range(length))

def send_password_reset_email(email: str, temporary_password: str) -> bool:
    """Send password reset email with temporary password"""
    try:
        # Gmail SMTP 설정
        smtp_server = "smtp.gmail.com"
        smtp_port = 587
        sender_email = settings.EMAIL_HOST_USER
        sender_password = settings.EMAIL_HOST_PASSWORD
        
        # 이메일 설정값 확인
        if not sender_email or sender_email == "your-gmail@gmail.com":
            print("이메일 전송 실패: Gmail 주소가 설정되지 않았습니다.")
            return False
        if not sender_password or sender_password == "your-app-password":
            print("이메일 전송 실패: Gmail 앱 비밀번호가 설정되지 않았습니다.")
            return False
        
        # 한글 제목
        subject = "[오르다] 임시 비밀번호 발급"
        
        # 한글 본문
        body = f"""안녕하세요, 오르다입니다!

요청하신 임시 비밀번호가 발급되었습니다.

임시 비밀번호: {temporary_password}

보안을 위해 로그인 후 반드시 비밀번호를 변경해주세요.

감사합니다.
오르다 팀"""
        
        # MIMEText 직접 사용 (더 안전)
        message = MIMEText(body, "plain", "utf-8")
        message["From"] = sender_email
        message["To"] = email
        message["Subject"] = Header(subject, "utf-8")
        
        # SMTP 서버를 통해 이메일 전송
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()  # TLS 암호화 활성화
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, email, message.as_string())
        server.quit()
        
        print(f"이메일 전송 성공: {email}")
        return True
        
    except Exception as e:
        print(f"이메일 전송 실패: {str(e)}")
        return False 