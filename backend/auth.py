import os
import io
import base64
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from dotenv import load_dotenv
from pathlib import Path
import pyotp
import qrcode

# 统一加载 .env 逻辑
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(dotenv_path=env_path)

# 配置
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-666888")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 # 默认 24 小时
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH") # 建议存储哈希
TOTP_SECRET = os.getenv("TOTP_SECRET") # TOTP 密钥

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")

def verify_password(plain_password, hashed_password):
    # 优先检查哈希
    if hashed_password:
        return pwd_context.verify(plain_password, hashed_password)
    # 兜底检查环境变量中的明文
    return plain_password == os.getenv("ADMIN_PASSWORD", "admin123456")

def update_env_password(new_password):
    """更新 .env 文件中的密码记录（存储为哈希更安全）"""
    hashed = get_password_hash(new_password)
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    
    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    
    # 更新或添加哈希
    hash_found = False
    new_lines = []
    for line in lines:
        if line.startswith("ADMIN_PASSWORD_HASH="):
            new_lines.append(f"ADMIN_PASSWORD_HASH={hashed}\n")
            hash_found = True
        elif line.startswith("ADMIN_PASSWORD="):
            continue # 移除明文密码，强制使用哈希
        else:
            new_lines.append(line)
            
    if not hash_found:
        new_lines.append(f"ADMIN_PASSWORD_HASH={hashed}\n")
        
    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
    
    # 同时更新当前环境变量，避免重启才生效
    os.environ["ADMIN_PASSWORD_HASH"] = hashed
    if "ADMIN_PASSWORD" in os.environ:
        del os.environ["ADMIN_PASSWORD"]
    return True

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    if username != ADMIN_USERNAME:
        raise credentials_exception
    return username

# TOTP 配置
TOTP_ISSUER = os.getenv("TOTP_ISSUER", "CF-Manager")
TOTP_ACCOUNT_PREFIX = os.getenv("TOTP_ACCOUNT_PREFIX", "Admin")

# TOTP 相关函数
def verify_totp(code: str):
    """验证 TOTP 验证码"""
    secret = os.getenv("TOTP_SECRET")
    if not secret:
        return True # 如果没配置，默认通过
    totp = pyotp.TOTP(secret)
    return totp.verify(code)

def generate_totp_secret():
    """生成新的 TOTP 密钥"""
    return pyotp.random_base32()

def get_totp_qr_base64(secret: str, username: str = None):
    """生成 TOTP 二维码的 Base64 字符串"""
    if not username:
        username = ADMIN_USERNAME
    totp = pyotp.TOTP(secret)
    
    # 构造显示名称：例如 Admin@MyServer
    node_name = os.uname().nodename if hasattr(os, 'uname') else 'Panel'
    display_name = f"{TOTP_ACCOUNT_PREFIX}:{username}@{node_name}"
    
    provisioning_uri = totp.provisioning_uri(
        name=display_name, 
        issuer_name=TOTP_ISSUER
    )
    
    img = qrcode.make(provisioning_uri)
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode()

def save_totp_secret(secret: str):
    """保存 TOTP 密钥到 .env"""
    env_path = Path(__file__).parent.parent / '.env'
    lines = []
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    
    new_lines = []
    found = False
    for line in lines:
        if line.startswith("TOTP_SECRET="):
            new_lines.append(f"TOTP_SECRET={secret}\n")
            found = True
        else:
            new_lines.append(line)
    if not found:
        new_lines.append(f"TOTP_SECRET={secret}\n")
        
    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
    # 立即更新当前进程的环境变量
    os.environ["TOTP_SECRET"] = secret

def disable_totp():
    """禁用 TOTP"""
    env_path = Path(__file__).parent.parent / '.env'
    lines = []
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    
    new_lines = [l for l in lines if not l.startswith("TOTP_SECRET=")]
    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
    if "TOTP_SECRET" in os.environ:
        del os.environ["TOTP_SECRET"]
