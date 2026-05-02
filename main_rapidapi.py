"""
RapidAPI适配层 - 处理RapidAPI代理请求头
RapidAPI会转发请求到你的服务，并带上以下请求头：
- X-RapidAPI-Proxy-Secret: 用于验证请求来自RapidAPI
- X-RapidAPI-Subscriber: 订阅者ID
- X-RapidAPI-Usage: 使用量信息
"""

from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import os
import logging

from routers import text, image, video

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Multi-Tool API",
    description="AI文本/图片/视频处理API - RapidAPI版本",
    version="1.0.0",
    docs_url=None,  # RapidAPI提供文档，关闭自带文档
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# RapidAPI Proxy Secret（在RapidAPI项目设置中获取）
RAPIDAPI_PROXY_SECRET = os.getenv("RAPIDAPI_PROXY_SECRET", "")


@app.middleware("http")
async def verify_rapidapi_request(request: Request, call_next):
    """验证请求来自RapidAPI"""
    if RAPIDAPI_PROXY_SECRET:
        proxy_secret = request.headers.get("X-RapidAPI-Proxy-Secret", "")
        if proxy_secret != RAPIDAPI_PROXY_SECRET:
            return JSONResponse(status_code=403, content={"error": "Forbidden"})

    # 记录订阅者信息（可用于用量统计）
    subscriber = request.headers.get("X-RapidAPI-Subscriber", "unknown")
    logger.info(f"Request from subscriber: {subscriber}")

    response = await call_next(request)
    return response


app.include_router(text.router, prefix="/api/v1/text", tags=["文本处理"])
app.include_router(image.router, prefix="/api/v1/image", tags=["图片处理"])
app.include_router(video.router, prefix="/api/v1/video", tags=["视频处理"])


@app.get("/")
async def root():
    return {"status": "running", "service": "AI Multi-Tool API"}


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main_rapidapi:app", host="0.0.0.0", port=8000, reload=True)
