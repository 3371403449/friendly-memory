# -*- coding: utf-8 -*-
"""
双中转客户端配置
- WeeLinking: 文本(deepseek-v4-flash) + 视觉(kimi-k2-instruct)
- OpenRouter: 图片生成(DALL-E) + Whisper音频转录(可选)
- Pollinations.ai: 免费图片生成(无需Key)
"""

import openai
import os
from dotenv import load_dotenv

load_dotenv()

# ===== WeeLinking 中转 (文本 + 视觉) =====
WL_API_KEY = os.getenv("OPENAI_API_KEY")
WL_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.weelinking.com/v1")
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "deepseek-v4-flash")
VISION_MODEL = os.getenv("VISION_MODEL", "kimi-k2-instruct")

wl_client = openai.OpenAI(
    api_key=WL_API_KEY,
    base_url=WL_BASE_URL,
)

# ===== Silicon Flow (国内, 免费Whisper, 可选) =====
# 注册: https://cloud.siliconflow.cn  免费额度支持 whisper-large-v3
SF_API_KEY = os.getenv("SILICONFLOW_API_KEY", "")
SF_BASE_URL = os.getenv("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1")
SF_WHISPER_MODEL = os.getenv("SILICONFLOW_WHISPER_MODEL", "FunAudioLLM/SenseVoiceSmall")

sf_client = None
if SF_API_KEY:
    sf_client = openai.OpenAI(
        api_key=SF_API_KEY,
        base_url=SF_BASE_URL,
    )

# ===== OpenRouter 中转 (备选, 已验证无Whisper) =====
OR_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OR_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

or_client = None
if OR_API_KEY:
    or_client = openai.OpenAI(
        api_key=OR_API_KEY,
        base_url=OR_BASE_URL,
    )

# ===== Pollinations.ai (免费图片生成) =====
POLLINATIONS_URL = os.getenv("POLLINATIONS_BASE_URL", "https://image.pollinations.ai")

# ===== Whisper 客户端 (Silicon Flow) =====
whisper_client = sf_client
whisper_model = SF_WHISPER_MODEL
