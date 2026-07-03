import os
from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
CF_API_BASE = "https://api.cloudflare.com/client/v4"
CF_CONFIG_KEYS = ("CF_API_TOKEN", "CF_ACCOUNT_ID")


def reload_env():
    load_dotenv(dotenv_path=ENV_PATH, override=True)


def get_cf_config() -> dict:
    reload_env()
    return {
        "api_token": os.getenv("CF_API_TOKEN", "").strip(),
        "account_id": os.getenv("CF_ACCOUNT_ID", "").strip(),
    }


def get_public_cf_config() -> dict:
    config = get_cf_config()
    token = config["api_token"]
    masked = ""
    if token:
        masked = f"{token[:4]}...{token[-4:]}" if len(token) > 8 else "已设置"
    return {
        "account_id": config["account_id"],
        "has_api_token": bool(token),
        "api_token_masked": masked,
    }


def save_cf_config(api_token: str = None, account_id: str = None) -> dict:
    existing = get_cf_config()
    values = {
        "CF_API_TOKEN": api_token.strip() if api_token is not None and api_token.strip() else existing["api_token"],
        "CF_ACCOUNT_ID": account_id.strip() if account_id is not None else existing["account_id"],
    }

    lines = []
    seen = set()
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines(True)

    new_lines = []
    for line in lines:
        key = line.split("=", 1)[0].strip() if "=" in line else ""
        if key in CF_CONFIG_KEYS:
            if key not in seen:
                new_lines.append(f"{key}={values[key]}\n")
                seen.add(key)
            continue
        new_lines.append(line)

    if new_lines and not new_lines[-1].endswith("\n"):
        new_lines[-1] += "\n"

    for key in CF_CONFIG_KEYS:
        if key not in seen:
            new_lines.append(f"{key}={values[key]}\n")

    ENV_PATH.write_text("".join(new_lines), encoding="utf-8")
    os.environ.update(values)
    return get_public_cf_config()


def _credentials(token: Optional[str] = None, account_id: Optional[str] = None) -> tuple[str, str]:
    config = get_cf_config()
    resolved_token = (token or config["api_token"]).strip()
    resolved_account_id = (account_id or config["account_id"]).strip()
    return resolved_token, resolved_account_id


def _auth_headers(token: Optional[str] = None) -> dict:
    resolved_token, _ = _credentials(token=token)
    if not resolved_token:
        raise ValueError("请先在后台配置 CF_API_TOKEN")
    return {
        "Authorization": f"Bearer {resolved_token}",
        "Content-Type": "application/json",
    }


def _missing_config_error(message: str) -> dict:
    return {"success": False, "errors": [{"message": message}]}


async def add_zone(domain: str, account_id: str = None, token: str = None) -> dict:
    url = f"{CF_API_BASE}/zones"
    try:
        headers = _auth_headers(token)
        _, resolved_account_id = _credentials(account_id=account_id)
        if not resolved_account_id:
            return _missing_config_error("请先在后台配置 CF_ACCOUNT_ID")
        data = {
            "name": domain,
            "account": {"id": resolved_account_id},
            "jump_start": True,
            "type": "full",
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, json=data)
            return response.json()
    except ValueError as e:
        return _missing_config_error(str(e))
    except Exception as e:
        return _missing_config_error(str(e))


async def get_zone_id(domain: str, token: str = None) -> Optional[str]:
    url = f"{CF_API_BASE}/zones?name={domain}"
    try:
        headers = _auth_headers(token)
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers)
            data = response.json()
            if data.get("success") and data.get("result"):
                return data["result"][0]["id"]
    except Exception:
        pass
    return None


async def get_zones(page: int = 1, per_page: int = 20, status: str = None, search: str = None, token: str = None) -> dict:
    url = f"{CF_API_BASE}/zones?page={page}&per_page={per_page}"
    if status:
        url += f"&status={status}"
    if search:
        url += f"&name={search}"
    try:
        headers = _auth_headers(token)
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers)
            return response.json()
    except ValueError as e:
        return _missing_config_error(str(e))
    except Exception as e:
        return _missing_config_error(str(e))


async def delete_zone(zone_id: str, token: str = None) -> dict:
    url = f"{CF_API_BASE}/zones/{zone_id}"
    try:
        headers = _auth_headers(token)
        async with httpx.AsyncClient() as client:
            response = await client.delete(url, headers=headers)
            return response.json()
    except ValueError as e:
        return _missing_config_error(str(e))
    except Exception as e:
        return _missing_config_error(str(e))


async def add_dns_record(zone_id: str, name: str, content: str, type: str = "A", proxied: bool = True, token: str = None) -> dict:
    url = f"{CF_API_BASE}/zones/{zone_id}/dns_records"
    data = {
        "type": type,
        "name": name,
        "content": content,
        "ttl": 1,
        "proxied": proxied,
    }
    try:
        headers = _auth_headers(token)
        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, json=data)
            return response.json()
    except ValueError as e:
        return _missing_config_error(str(e))
    except Exception as e:
        return _missing_config_error(str(e))


async def update_dns_record(zone_id: str, record_id: str, name: str, content: str, type: str = "A", proxied: bool = True, token: str = None) -> dict:
    url = f"{CF_API_BASE}/zones/{zone_id}/dns_records/{record_id}"
    data = {
        "type": type,
        "name": name,
        "content": content,
        "ttl": 1,
        "proxied": proxied,
    }
    try:
        headers = _auth_headers(token)
        async with httpx.AsyncClient() as client:
            response = await client.put(url, headers=headers, json=data)
            return response.json()
    except ValueError as e:
        return _missing_config_error(str(e))
    except Exception as e:
        return _missing_config_error(str(e))


async def get_dns_records(zone_id: str, token: str = None) -> dict:
    url = f"{CF_API_BASE}/zones/{zone_id}/dns_records?per_page=100"
    try:
        headers = _auth_headers(token)
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers)
            return response.json()
    except ValueError as e:
        return _missing_config_error(str(e))
    except Exception as e:
        return _missing_config_error(str(e))


async def delete_dns_record(zone_id: str, record_id: str, token: str = None) -> dict:
    url = f"{CF_API_BASE}/zones/{zone_id}/dns_records/{record_id}"
    try:
        headers = _auth_headers(token)
        async with httpx.AsyncClient() as client:
            response = await client.delete(url, headers=headers)
            return response.json()
    except ValueError as e:
        return _missing_config_error(str(e))
    except Exception as e:
        return _missing_config_error(str(e))
