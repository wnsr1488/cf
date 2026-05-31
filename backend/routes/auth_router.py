from fastapi import APIRouter, Depends, HTTPException, status, Form
from fastapi.security import OAuth2PasswordRequestForm
from auth import (
    verify_password, create_access_token, ADMIN_USERNAME, ACCESS_TOKEN_EXPIRE_MINUTES, 
    get_current_user, update_env_password, verify_totp, generate_totp_secret, 
    get_totp_qr_base64, save_totp_secret, disable_totp
)
from datetime import timedelta
from pydantic import BaseModel
import os

router = APIRouter(prefix="/api/auth", tags=["auth"])

class PasswordChange(BaseModel):
    old_password: str
    new_password: str

class TOTPSetup(BaseModel):
    secret: str
    code: str

class TOTPVerify(BaseModel):
    code: str

@router.post("/login")
async def login_for_access_token(
    username: str = Form(...),
    password: str = Form(...),
    otp_code: str = Form(None)
):
    current_hash = os.getenv("ADMIN_PASSWORD_HASH")
    if username != ADMIN_USERNAME or not verify_password(password, current_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # 如果启用了 TOTP，则必须提供验证码
    totp_secret = os.getenv("TOTP_SECRET")
    if totp_secret:
        if not otp_code:
            return {"need_otp": True}
        if not verify_totp(otp_code):
            raise HTTPException(status_code=400, detail="谷歌验证码错误")

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer", "need_otp": False}

@router.post("/change-password")
async def change_password(data: PasswordChange, current_user: str = Depends(get_current_user)):
    current_hash = os.getenv("ADMIN_PASSWORD_HASH")
    if not verify_password(data.old_password, current_hash):
        raise HTTPException(status_code=400, detail="旧密码错误")
    
    update_env_password(data.new_password)
    return {"success": True, "message": "密码修改成功，请重新登录"}

@router.get("/totp/setup")
async def totp_setup(current_user: str = Depends(get_current_user)):
    """获取 TOTP 设置信息（二维码和密钥）"""
    if os.getenv("TOTP_SECRET"):
        return {"enabled": True}
    
    secret = generate_totp_secret()
    qr_code = get_totp_qr_base64(secret, current_user)
    return {
        "enabled": False,
        "secret": secret,
        "qr_code": f"data:image/png;base64,{qr_code}"
    }

@router.post("/totp/enable")
async def totp_enable(data: TOTPSetup, current_user: str = Depends(get_current_user)):
    """开启 TOTP 验证"""
    import pyotp
    totp = pyotp.TOTP(data.secret)
    if totp.verify(data.code):
        save_totp_secret(data.secret)
        return {"success": True, "message": "谷歌验证器已成功绑定"}
    else:
        raise HTTPException(status_code=400, detail="验证码错误，绑定失败")

@router.post("/totp/disable")
async def totp_disable(data: TOTPVerify, current_user: str = Depends(get_current_user)):
    """关闭 TOTP 验证"""
    if verify_totp(data.code):
        disable_totp()
        return {"success": True, "message": "谷歌验证器已关闭"}
    else:
        raise HTTPException(status_code=400, detail="验证码错误")

@router.get("/totp/status")
async def totp_status(current_user: str = Depends(get_current_user)):
    """检查 TOTP 是否开启"""
    return {"enabled": bool(os.getenv("TOTP_SECRET"))}
