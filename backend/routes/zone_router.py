from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import List
import cf_api
import asyncio
import re
from datetime import datetime
from auth import get_current_user

router = APIRouter(prefix="/api/zones", tags=["zones"], dependencies=[Depends(get_current_user)])

def log(msg, level="INFO"):
    time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{time_str}] [{level}] {msg}")

class DomainBatch(BaseModel):
    domains: List[str]
    dns_records: List[dict] = []

class ZoneDeleteBatch(BaseModel):
    zone_ids: List[str]

@router.get("")
async def list_zones(page: int = 1, per_page: int = 5, status: str = None, search: str = None):
    log(f"获取列表: page={page}, per_page={per_page}, status={status}, search={search}")
    result = await cf_api.get_zones(page=page, per_page=per_page, status=status, search=search)
    
    if search and result.get("success") and not result.get("result"):
        all_res = await cf_api.get_zones(page=1, per_page=100, status=status)
        if all_res.get("success"):
            keyword = search.lower().strip()
            filtered = [z for z in all_res.get("result", []) if keyword in z["name"].lower()]
            if filtered:
                return {
                    "success": True,
                    "result": filtered,
                    "result_info": {"page": 1, "per_page": per_page, "total_count": len(filtered), "total_pages": 1}
                }
                
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("errors"))
    return result

@router.get("/{zone_id}/dns")
async def get_zone_dns(zone_id: str):
    log(f"查看 DNS 记录: zone_id={zone_id}")
    result = await cf_api.get_dns_records(zone_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("errors"))
    return result

@router.delete("/{zone_id}/dns/{record_id}")
async def delete_zone_dns(zone_id: str, record_id: str):
    log(f"删除 DNS 记录: zone_id={zone_id}, record_id={record_id}")
    result = await cf_api.delete_dns_record(zone_id, record_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("errors"))
    return result

@router.post("/batch")
async def batch_add_zones(batch: DomainBatch):
    log(f"开始批量处理 {len(batch.domains)} 个域名...")
    results = []
    for domain_raw in batch.domains:
        domain_raw = domain_raw.strip()
        if not domain_raw: continue
        await asyncio.sleep(1)
        
        current_dns_records = batch.dns_records
        domain = domain_raw
        
        if ":" in domain_raw:
            try:
                parts = domain_raw.split(":")
                domain = parts[0].strip()
                target = parts[1].strip()
                dns_type = parts[2].strip().upper() if len(parts) > 2 else "CNAME"
                if target.endswith("."): target = target[:-1]
                current_dns_records = [
                    {"name": "@", "type": dns_type, "content": target, "proxied": False},
                    {"name": "www", "type": dns_type, "content": target, "proxied": False}
                ]
            except Exception as e:
                results.append({"domain": domain_raw, "success": False, "message": f"格式解析错误: {str(e)}"})
                continue

        domain = re.sub(r'[^a-zA-Z0-9\-\.]', '', domain)
        if not domain or "." not in domain:
            results.append({"domain": domain_raw, "success": False, "message": "无效的域名格式"})
            continue

        res = await cf_api.add_zone(domain)
        zone_id = None
        is_subdomain_mode = False
        parent_domain = domain
        
        if res.get("success"):
            zone_id = res["result"]["id"]
            status_msg = "成功添加"
        else:
            zone_id = await cf_api.get_zone_id(domain)
            if zone_id:
                status_msg = "域名已存在，更新解析"
            else:
                parts = domain.split('.')
                if len(parts) > 2:
                    for i in range(1, len(parts) - 1):
                        potential_parent = ".".join(parts[i:])
                        p_zone_id = await cf_api.get_zone_id(potential_parent)
                        if p_zone_id:
                            zone_id = p_zone_id
                            parent_domain = potential_parent
                            is_subdomain_mode = True
                            status_msg = f"识别到主域名 {parent_domain}，添加子域名解析"
                            break
                
                if not zone_id:
                    errors = res.get("errors", [])
                    err_msg = errors[0].get('message') if errors else '未知错误'
                    results.append({"domain": domain, "success": False, "message": f"CF 错误: {err_msg}"})
                    continue

        domain_result = {"domain": domain, "success": True, "message": status_msg, "dns_results": []}

        if zone_id and current_dns_records:
            existing_dns_res = await cf_api.get_dns_records(zone_id)
            existing_records = existing_dns_res.get("result", []) if existing_dns_res.get("success") else []

            for record in current_dns_records:
                original_name = record.get("name", "@")
                if is_subdomain_mode and original_name == "www": continue
                
                if is_subdomain_mode:
                    prefix = domain.replace(f".{parent_domain}", "")
                    rec_name = prefix if original_name == "@" else f"{original_name}.{prefix}"
                else:
                    rec_name = domain if original_name == "@" else original_name
                
                match_record = None
                full_rec_name = rec_name if "." in rec_name else f"{rec_name}.{parent_domain}"
                for er in existing_records:
                    if er["name"] == rec_name or er["name"] == full_rec_name:
                        match_record = er
                        break
                
                if match_record:
                    dns_res = await cf_api.update_dns_record(zone_id, match_record["id"], rec_name, record.get("content"), record.get("type", "A"), record.get("proxied", False))
                    action_type = "更新"
                else:
                    dns_res = await cf_api.add_dns_record(zone_id, rec_name, record.get("content"), record.get("type", "A"), record.get("proxied", False))
                    action_type = "新增"
                
                is_dns_success = dns_res.get("success")
                domain_result["dns_results"].append({
                    "name": record.get("name"), "success": is_dns_success, "action": action_type,
                    "error": dns_res.get("errors")[0]["message"] if not is_dns_success and dns_res.get("errors") else None
                })
        results.append(domain_result)
    return {"results": results}

@router.post("/delete")
async def batch_delete_zones(batch: ZoneDeleteBatch):
    results = []
    for zone_id in batch.zone_ids:
        await asyncio.sleep(1)
        res = await cf_api.delete_zone(zone_id)
        results.append({"zone_id": zone_id, "success": res.get("success"), "errors": res.get("errors") if not res.get("success") else None})
    return {"results": results}

@router.post("/unproxy")
async def batch_unproxy_zones(batch: ZoneDeleteBatch):
    return await batch_set_proxy(batch, False)

@router.post("/proxy")
async def batch_proxy_zones(batch: ZoneDeleteBatch):
    return await batch_set_proxy(batch, True)

async def batch_set_proxy(batch: ZoneDeleteBatch, proxied: bool):
    results = []
    for zone_id in batch.zone_ids:
        dns_res = await cf_api.get_dns_records(zone_id)
        if not dns_res.get("success"):
            results.append({"zone_id": zone_id, "success": False, "message": "获取 DNS 记录失败"})
            continue
        
        records = dns_res.get("result", [])
        updated_count = 0
        for record in records:
            if record.get("type") in ["A", "AAAA", "CNAME"] and record.get("proxied") != proxied:
                await asyncio.sleep(0.5)
                up_res = await cf_api.update_dns_record(zone_id, record["id"], record["name"], record["content"], record["type"], proxied)
                if up_res.get("success"): updated_count += 1
        results.append({"zone_id": zone_id, "success": True, "updated_count": updated_count})
    return {"results": results}

