import os
import httpx
from typing import List, Optional
from dotenv import load_dotenv
from pathlib import Path

# 加载 .env 文件（尝试当前目录和上级目录）
env_path = Path('.') / '.env'
if not env_path.exists():
    env_path = Path('..') / '.env'
load_dotenv(dotenv_path=env_path)

CF_API_BASE = "https://api.cloudflare.com/client/v4"
CF_API_TOKEN = os.getenv("CF_API_TOKEN")
CF_ACCOUNT_ID = os.getenv("CF_ACCOUNT_ID")

async def add_zone(domain: str, account_id: str = CF_ACCOUNT_ID, token: str = CF_API_TOKEN) -> dict:
    """
    添加域名到 Cloudflare (Create Zone)
    """
    url = f"{CF_API_BASE}/zones"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    data = {
        "name": domain,
        "account": {"id": account_id},
        "jump_start": True, # 自动扫描 DNS 记录
        "type": "full"
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, headers=headers, json=data)
            return response.json()
        except Exception as e:
            return {"success": False, "errors": [{"message": str(e)}]}

async def get_zone_id(domain: str, token: str = CF_API_TOKEN) -> Optional[str]:
    """
    通过域名获取 Zone ID (用于处理已存在的域名)
    """
    url = f"{CF_API_BASE}/zones?name={domain}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers)
            data = response.json()
            if data.get("success") and data.get("result"):
                return data["result"][0]["id"]
        except:
            pass
    return None

async def get_zones(page: int = 1, per_page: int = 20, status: str = None, search: str = None, token: str = CF_API_TOKEN) -> dict:
    """
    获取当前账号下的域名列表（支持分页、状态过滤和搜索）
    """
    url = f"{CF_API_BASE}/zones?page={page}&per_page={per_page}"
    if status:
        url += f"&status={status}"
    if search:
        # 使用最基础的匹配方式
        url += f"&name={search}"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers)
            return response.json()
        except Exception as e:
            return {"success": False, "errors": [{"message": str(e)}]}

async def delete_zone(zone_id: str, token: str = CF_API_TOKEN) -> dict:
    """
    从 Cloudflare 删除域名 (Delete Zone)
    """
    url = f"{CF_API_BASE}/zones/{zone_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.delete(url, headers=headers)
            return response.json()
        except Exception as e:
            return {"success": False, "errors": [{"message": str(e)}]}

async def add_dns_record(zone_id: str, name: str, content: str, type: str = "A", proxied: bool = True, token: str = CF_API_TOKEN) -> dict:
    """
    为域名添加 DNS 记录
    """
    url = f"{CF_API_BASE}/zones/{zone_id}/dns_records"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    data = {
        "type": type,
        "name": name,
        "content": content,
        "ttl": 1, # 1 means 'automatic'
        "proxied": proxied
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, headers=headers, json=data)
            return response.json()
        except Exception as e:
            return {"success": False, "errors": [{"message": str(e)}]}

async def update_dns_record(zone_id: str, record_id: str, name: str, content: str, type: str = "A", proxied: bool = True, token: str = CF_API_TOKEN) -> dict:
    """
    更新现有的 DNS 记录
    """
    url = f"{CF_API_BASE}/zones/{zone_id}/dns_records/{record_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    data = {
        "type": type,
        "name": name,
        "content": content,
        "ttl": 1,
        "proxied": proxied
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.put(url, headers=headers, json=data)
            return response.json()
        except Exception as e:
            return {"success": False, "errors": [{"message": str(e)}]}

async def get_dns_records(zone_id: str, token: str = CF_API_TOKEN) -> dict:
    """
    获取指定域名的所有 DNS 记录
    """
    url = f"{CF_API_BASE}/zones/{zone_id}/dns_records?per_page=100"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers)
            return response.json()
        except Exception as e:
            return {"success": False, "errors": [{"message": str(e)}]}

async def delete_dns_record(zone_id: str, record_id: str, token: str = CF_API_TOKEN) -> dict:
    """
    删除指定的 DNS 记录
    """
    url = f"{CF_API_BASE}/zones/{zone_id}/dns_records/{record_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.delete(url, headers=headers)
            return response.json()
        except Exception as e:
            return {"success": False, "errors": [{"message": str(e)}]}
