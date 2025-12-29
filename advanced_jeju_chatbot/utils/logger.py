"""
로깅 설정
"""

import sys
from pathlib import Path
from loguru import logger

from utils.config import config

def setup_logger():
    """로거 설정"""
    
    # 기본 로거 제거
    logger.remove()
    
    # 콘솔 로거 추가
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level=config.log_level,
        colorize=True
    )
    
    # 파일 로거 추가
    log_file = Path(config.chroma_db_path).parent / "logs" / "chatbot.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    
    logger.add(
        log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        level=config.log_level,
        rotation="10 MB",
        retention="30 days",
        compression="zip"
    )
    
    return logger

# 전역 로거 인스턴스
setup_logger() 