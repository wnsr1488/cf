from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import cf_api
from auth import get_current_user

router = APIRouter(prefix="/api/config", tags=["config"], dependencies=[Depends(get_current_user)])


class CloudflareConfigUpdate(BaseModel):
    cf_api_token: str | None = None
    cf_account_id: str | None = None


@router.get("/cloudflare")
async def get_cloudflare_config():
    return cf_api.get_public_cf_config()


@router.post("/cloudflare")
async def update_cloudflare_config(data: CloudflareConfigUpdate):
    current = cf_api.get_cf_config()
    token = data.cf_api_token.strip() if data.cf_api_token else current["api_token"]
    account_id = data.cf_account_id.strip() if data.cf_account_id is not None else current["account_id"]

    if not token:
        raise HTTPException(status_code=400, detail="请填写 CF_API_TOKEN")
    if not account_id:
        raise HTTPException(status_code=400, detail="请填写 CF_ACCOUNT_ID")

    return cf_api.save_cf_config(api_token=token, account_id=account_id)
