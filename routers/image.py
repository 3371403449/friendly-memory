# -*- coding: utf-8 -*-
"""
图片处理路由 - AI生成/描述/风格转换
- 图片描述: WeeLinking + kimi-k2-instruct (视觉模型)
- 图片生成: Pollinations.ai (免费，无需Key)；如有OpenRouter Key则用DALL-E
- 风格转换: 视觉分析 + 重新生成
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
import openai
import os
import httpx
from urllib.parse import quote

from config import wl_client, VISION_MODEL, or_client, POLLINATIONS_URL

router = APIRouter()


# ---------- 请求模型 ----------

class ImageGenerateRequest(BaseModel):
    prompt: str = Field(..., max_length=2000, description="图片描述提示词")
    size: str = Field(default="1024x1024", description="尺寸: 512x512/768x768/1024x1024")
    n: int = Field(default=1, ge=1, le=4, description="生成数量")
    model: str = Field(default="pollinations", description="生成引擎: pollinations(免费)/dall-e(需OpenRouter)")


class ImageDescribeRequest(BaseModel):
    image_url: Optional[str] = Field(None, description="图片URL")
    detail: str = Field(default="high", description="描述详细程度: low/high")
    question: str = Field(default="请详细描述这张图片的内容，如果有文字请一并识别出来", description="对图片的提问")


class StyleTransferRequest(BaseModel):
    prompt: str = Field(..., description="风格描述，如'油画风格'、'赛博朋克'")
    image_url: str = Field(..., description="原始图片URL")
    strength: float = Field(default=0.7, ge=0.1, le=1.0, description="风格强度")


# ---------- 接口 ----------

@router.post("/generate", summary="AI图片生成")
async def generate_image(req: ImageGenerateRequest):
    """根据文字描述生成图片。
    - pollinations(默认): 免费，无需API Key
    - dall-e: 需要配置OpenRouter API Key
    """
    if req.model == "dall-e" and or_client:
        # 使用 OpenRouter + DALL-E
        try:
            response = or_client.images.generate(
                model="openai/dall-e-3",
                prompt=req.prompt,
                size=req.size,
                n=req.n,
                quality="standard",
            )
            images = []
            for img in response.data:
                images.append({
                    "url": img.url,
                    "revised_prompt": getattr(img, "revised_prompt", None),
                })
            return {"images": images, "count": len(images), "engine": "dall-e-3"}
        except openai.APIError as e:
            raise HTTPException(status_code=502, detail=f"DALL-E服务错误: {str(e)}")
    else:
        # 使用 Pollinations.ai (免费)
        try:
            # Pollinations URL格式: https://image.pollinations.ai/prompt/{prompt}?width={w}&height={h}&nologo=true
            size_parts = req.size.split("x")
            width = int(size_parts[0]) if len(size_parts) == 2 else 1024
            height = int(size_parts[1]) if len(size_parts) == 2 else 1024

            images = []
            for i in range(req.n):
                seed = int.from_bytes(os.urandom(4), "big") + i
                encoded_prompt = quote(req.prompt)
                img_url = (
                    f"{POLLINATIONS_URL}/prompt/{encoded_prompt}"
                    f"?width={width}&height={height}&nologo=true&seed={seed}"
                )
                # 预验证URL可访问
                async with httpx.AsyncClient(timeout=30) as http:
                    resp = await http.head(img_url, follow_redirects=True)
                    if resp.status_code not in (200, 302, 307):
                        raise HTTPException(status_code=502, detail=f"Pollinations生成失败: HTTP {resp.status_code}")

                images.append({"url": img_url, "seed": seed})

            return {"images": images, "count": len(images), "engine": "pollinations"}
        except httpx.HTTPError as e:
            raise HTTPException(status_code=502, detail=f"网络错误: {str(e)}")


@router.post("/describe", summary="图片描述/OCR")
async def describe_image(req: ImageDescribeRequest):
    """识别图片内容并生成文字描述，支持OCR。
    使用 WeeLinking + kimi-k2-instruct 视觉模型。
    """
    if not req.image_url:
        raise HTTPException(status_code=400, detail="请提供image_url")

    try:
        response = wl_client.chat.completions.create(
            model=VISION_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": req.question},
                        {"type": "image_url", "image_url": {"url": req.image_url, "detail": req.detail}},
                    ],
                }
            ],
            max_tokens=1000,
        )
        return {
            "description": response.choices[0].message.content,
            "model": VISION_MODEL,
            "usage": {"total_tokens": response.usage.total_tokens},
        }
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"AI服务错误: {str(e)}")


@router.post("/style-transfer", summary="风格转换")
async def style_transfer(req: StyleTransferRequest):
    """对图片进行风格转换。
    1. 用视觉模型分析原图内容
    2. 用风格描述+原图描述生成新图片
    """
    # 第一步：分析原图内容
    try:
        desc_response = wl_client.chat.completions.create(
            model=VISION_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "详细描述这张图片的内容、构图、主体、颜色和氛围，用于AI重新生成："},
                        {"type": "image_url", "image_url": {"url": req.image_url, "detail": "high"}},
                    ],
                }
            ],
            max_tokens=500,
        )
        original_desc = desc_response.choices[0].message.content
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"图片分析失败: {str(e)}")

    # 第二步：组合提示词生成风格化图片
    style_prompt = (
        f"{req.prompt} style rendering of: {original_desc}. "
        f"Style strength: {int(req.strength * 100)}%. "
        f"Maintain the original composition and subject."
    )

    try:
        encoded_prompt = quote(style_prompt)
        seed = int.from_bytes(os.urandom(4), "big")
        img_url = (
            f"{POLLINATIONS_URL}/prompt/{encoded_prompt}"
            f"?width=1024&height=1024&nologo=true&seed={seed}"
        )
        return {
            "image_url": img_url,
            "style": req.prompt,
            "strength": req.strength,
            "original_description": original_desc,
            "engine": "pollinations",
        }
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"生成失败: {str(e)}")
