# -*- coding: utf-8 -*-
"""
文本处理路由 - 生成/摘要/翻译/情感分析
使用 WeeLinking 中转 + deepseek-v4-flash
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
import openai

from config import wl_client, DEFAULT_MODEL

router = APIRouter()


# ---------- 请求模型 ----------

class TextGenerateRequest(BaseModel):
    prompt: str = Field(..., max_length=5000, description="输入提示文本")
    model: str = Field(default="", description="模型名称，留空用默认")
    max_tokens: int = Field(default=1000, ge=1, le=4000)
    temperature: float = Field(default=0.7, ge=0, le=2)


class TextSummarizeRequest(BaseModel):
    text: str = Field(..., max_length=10000, description="待摘要的文本")
    max_length: int = Field(default=200, ge=50, le=1000, description="摘要最大字数")
    language: str = Field(default="chinese", description="输出语言: chinese/english")


class TextTranslateRequest(BaseModel):
    text: str = Field(..., max_length=5000, description="待翻译文本")
    source_lang: str = Field(default="auto", description="源语言，auto为自动检测")
    target_lang: str = Field(default="english", description="目标语言")


class TextSentimentRequest(BaseModel):
    text: str = Field(..., max_length=5000, description="待分析文本")


# ---------- 接口 ----------

@router.post("/generate", summary="文本生成")
async def generate_text(req: TextGenerateRequest):
    """根据提示生成文本，适用于内容创作、对话、代码生成等"""
    model = req.model or DEFAULT_MODEL
    try:
        response = wl_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": req.prompt}],
            max_tokens=req.max_tokens,
            temperature=req.temperature,
        )
        return {
            "result": response.choices[0].message.content,
            "model": model,
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            },
        }
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"AI服务错误: {str(e)}")


@router.post("/summarize", summary="文本摘要")
async def summarize_text(req: TextSummarizeRequest):
    """将长文本压缩为简洁摘要"""
    prompt = (
        f"请用{req.language}将以下文本总结为不超过{req.max_length}字的摘要，"
        f"保留关键信息和核心观点：\n\n{req.text}"
    )
    try:
        response = wl_client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=req.max_length * 2,
            temperature=0.3,
        )
        return {
            "summary": response.choices[0].message.content,
            "original_length": len(req.text),
            "usage": {
                "total_tokens": response.usage.total_tokens,
            },
        }
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"AI服务错误: {str(e)}")


@router.post("/translate", summary="文本翻译")
async def translate_text(req: TextTranslateRequest):
    """多语言翻译，支持自动检测源语言"""
    prompt = (
        f"将以下文本从{req.source_lang}翻译为{req.target_lang}，"
        f"只返回翻译结果，不要解释：\n\n{req.text}"
    )
    try:
        response = wl_client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )
        return {
            "translation": response.choices[0].message.content,
            "source_lang": req.source_lang,
            "target_lang": req.target_lang,
            "usage": {
                "total_tokens": response.usage.total_tokens,
            },
        }
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"AI服务错误: {str(e)}")


@router.post("/sentiment", summary="情感分析")
async def analyze_sentiment(req: TextSentimentRequest):
    """分析文本的情感倾向和关键词"""
    prompt = (
        f"分析以下文本的情感倾向，返回JSON格式：\n"
        f'{{"sentiment": "positive/negative/neutral", '
        f'"confidence": 0.0-1.0, '
        f'"keywords": ["关键词1", "关键词2"], '
        f'"explanation": "简短解释"}}\n\n'
        f"文本：{req.text}"
    )
    try:
        response = wl_client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
        )
        return {
            "analysis": response.choices[0].message.content,
            "usage": {
                "total_tokens": response.usage.total_tokens,
            },
        }
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"AI服务错误: {str(e)}")
