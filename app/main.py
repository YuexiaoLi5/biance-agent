from fastapi import FastAPI
from .routes.api import router as api_router
from .scheduler.jobs import ensure_scheduler_started
from fastapi.middleware.cors import CORSMiddleware


app = FastAPI(title="Binance Market AI Monitor")

# 允许前端 (Vite 默认 http://localhost:5200) 跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 如需收紧可改为 ["http://localhost:5200"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    """启动时初始化调度器"""
    ensure_scheduler_started()


@app.get("/health")
def health_check():
    return {"status": "ok", "message": "Binance Market AI Monitor is running"}


app.include_router(api_router, prefix="/api")


