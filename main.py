# -*- coding: utf-8 -*-
"""
AI Multi-Tool API - FastAPI 服务主入口
双中转架构：
  - WeeLinking: 文本(deepseek-v4-flash) + 视觉(kimi-k2-instruct)
  - Pollinations.ai: 免费图片生成
  - OpenRouter: DALL-E图片生成 + Whisper音频转录(可选)
"""

from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
import os
import logging

from routers import text, image, video, qrcode, pdfgen, screenshot

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Multi-Tool API",
    description="AI文本/图片/视频处理API - 双中转架构，支持10个接口",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = os.getenv("API_KEY", "your-secret-key-here")


async def verify_api_key(x_api_key: str = Header(..., alias="X-API-Key")):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API Key")
    return x_api_key


app.include_router(screenshot.router, prefix="/api/v1/screenshot", tags=["Screenshot & Capture"])
app.include_router(qrcode.router, prefix="/api/v1/qrcode", tags=["QR Code"])
app.include_router(pdfgen.router, prefix="/api/v1/pdf", tags=["PDF Generation"])
app.include_router(text.router, prefix="/api/v1/text", tags=["Text Processing"])
app.include_router(image.router, prefix="/api/v1/image", tags=["Image Processing"])
app.include_router(video.router, prefix="/api/v1/video", tags=["Video Processing"])


@app.get("/")
async def root():
    return {
        "service": "AI Multi-Tool API",
        "version": "2.0.0",
        "status": "running",
        "architecture": "dual-relay",
        "providers": {
            "weelinking": "文本 + 视觉 (kimi-k2-instruct)",
            "pollinations": "免费图片生成",
            "siliconflow": "Whisper音频转录",
        },
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
