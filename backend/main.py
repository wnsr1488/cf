from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import os
import uvicorn
from routes import auth_router, config_router, zone_router

app = FastAPI(title="CF域名管理系统")

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth_router.router)
app.include_router(config_router.router)
app.include_router(zone_router.router)

# 托管前端页面
from pathlib import Path

def get_frontend_file():
    # 方案 1：直接指定服务器上的绝对物理路径（最高优先级）
    server_path = Path("/www/wwwroot/CF.com/frontend/index.html")
    if server_path.exists():
        return str(server_path)

    # 方案 2：从脚本位置推导（本地开发环境兼容）
    try:
        current_script_dir = Path(__file__).resolve().parent
        root_dir = current_script_dir.parent
        frontend_path = root_dir / "frontend" / "index.html"
        if frontend_path.exists():
            return str(frontend_path)
    except:
        pass
    
    return None

@app.get("/")
async def read_index():
    path = get_frontend_file()
    if path:
        return FileResponse(path)
    
    # 如果还是失败，说明环境确实特殊，返回绝对路径诊断
    return {
        "error": "Frontend file not found",
        "diagnostic": {
            "__file__": __file__,
            "resolved_script_path": str(Path(__file__).resolve()),
            "expected_frontend_path": str(Path(__file__).resolve().parent.parent / "frontend" / "index.html"),
            "current_working_dir": str(Path.cwd().absolute())
        }
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8010)
