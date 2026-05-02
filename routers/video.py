# -*- coding: utf-8 -*-
"""
视频处理路由 - 音频转录/字幕生成/视频摘要
- Whisper音频转录: Silicon Flow (国内免费) 或 OpenRouter
- 文本摘要: WeeLinking + deepseek-v4-flash
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from typing import Optional
import openai
import os
import tempfile
import httpx
import io

from config import wl_client, DEFAULT_MODEL, whisper_client, whisper_model

router = APIRouter()

# 最大文件大小限制 (50MB)
MAX_FILE_SIZE = 50 * 1024 * 1024


# ---------- 请求模型 ----------

class VideoTranscribeRequest(BaseModel):
    audio_url: str = Field(..., description="音频/视频文件URL")
    language: Optional[str] = Field(None, description="语言代码，如zh/en，不填自动检测")


class SubtitleRequest(BaseModel):
    audio_url: str = Field(..., description="音频/视频文件URL")
    language: Optional[str] = Field(None, description="语言代码")
    format: str = Field(default="srt", description="字幕格式: srt/vtt")


# ---------- 内部函数 ----------

async def _download_audio(url: str) -> str:
    """下载音频文件到临时路径"""
    headers = {"User-Agent": "AI-MultiTool-API/2.0"}
    async with httpx.AsyncClient(timeout=120, follow_redirects=True, headers=headers) as http:
        resp = await http.get(url)
        if resp.status_code != 200:
            raise HTTPException(status_code=400, detail=f"下载文件失败: HTTP {resp.status_code}")
        audio_bytes = resp.content

    # 根据URL后缀推断格式
    suffix = ".mp4"
    if ".mp3" in url.lower():
        suffix = ".mp3"
    elif ".wav" in url.lower():
        suffix = ".wav"
    elif ".ogg" in url.lower():
        suffix = ".ogg"
    elif ".m4a" in url.lower():
        suffix = ".m4a"
    elif ".webm" in url.lower():
        suffix = ".webm"

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio_bytes)
        return tmp.name


def _whisper_transcribe(file_path: str = None, file_bytes: bytes = None, filename: str = "audio.wav",
                        language: str = None, response_format: str = "verbose_json",
                        timestamp_granularities: list = None):
    """调用Whisper转录，使用Silicon Flow(国内免费)"""
    if not whisper_client:
        raise HTTPException(
            status_code=503,
            detail="音频转录需要 Silicon Flow API Key（国内免费）。注册: https://cloud.siliconflow.cn ，"
                   "获取Key后填入 .env 的 SILICONFLOW_API_KEY。"
        )

    # 支持文件路径或字节流
    if file_path:
        with open(file_path, "rb") as audio_file:
            audio_data = audio_file.read()
    elif file_bytes:
        audio_data = file_bytes
    else:
        raise ValueError("需要提供 file_path 或 file_bytes")

    # 创建BytesIO对象，需要设置name属性
    audio_io = io.BytesIO(audio_data)
    audio_io.name = filename

    kwargs = {
        "model": whisper_model,
        "file": audio_io,
        "response_format": response_format,
    }
    if response_format == "verbose_json" and timestamp_granularities:
        kwargs["timestamp_granularities"] = timestamp_granularities
    if language:
        kwargs["language"] = language

    return whisper_client.audio.transcriptions.create(**kwargs)


def _format_timestamp(seconds: float, fmt: str = "srt") -> str:
    """将秒数格式化为字幕时间戳"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)

    if fmt == "vtt":
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


# ---------- 接口 ----------

@router.post("/transcribe", summary="音频/视频转录")
async def transcribe_audio(req: VideoTranscribeRequest):
    """将音频或视频中的语音转为文字。
    需要 Silicon Flow API Key（国内免费）以使用Whisper模型。
    """
    if not whisper_client:
        raise HTTPException(
            status_code=503,
            detail="需要 Silicon Flow API Key（国内免费）。注册: https://cloud.siliconflow.cn ，获取Key后填入 .env 的 SILICONFLOW_API_KEY",
        )
    tmp_path = None
    try:
        tmp_path = await _download_audio(req.audio_url)
        transcript = _whisper_transcribe(
            file_path=tmp_path,
            language=req.language,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

        segments = []
        if hasattr(transcript, "segments") and transcript.segments:
            for seg in transcript.segments:
                segments.append({
                    "start": seg.start,
                    "end": seg.end,
                    "text": seg.text,
                })

        return {
            "text": transcript.text,
            "language": getattr(transcript, "language", req.language),
            "duration": getattr(transcript, "duration", None),
            "segments": segments,
        }
    except HTTPException:
        raise
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"Whisper服务错误: {str(e)}")
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"下载文件失败: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.post("/subtitle", summary="生成字幕文件")
async def generate_subtitle(req: SubtitleRequest):
    """生成SRT或VTT格式字幕文件。
    需要 Silicon Flow API Key（国内免费）以使用Whisper模型。
    """
    if not whisper_client:
        raise HTTPException(
            status_code=503,
            detail="需要 Silicon Flow API Key（国内免费）。注册: https://cloud.siliconflow.cn ，获取Key后填入 .env 的 SILICONFLOW_API_KEY",
        )
    tmp_path = None
    try:
        tmp_path = await _download_audio(req.audio_url)
        transcript = _whisper_transcribe(
            file_path=tmp_path,
            language=req.language,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

        # 生成字幕文本
        subtitle_lines = []
        for i, seg in enumerate(transcript.segments, 1):
            start_ts = _format_timestamp(seg.start, req.format)
            end_ts = _format_timestamp(seg.end, req.format)
            subtitle_lines.append(f"{i}")
            subtitle_lines.append(f"{start_ts} --> {end_ts}")
            subtitle_lines.append(seg.text.strip())
            subtitle_lines.append("")

        subtitle_text = "\n".join(subtitle_lines)
        if req.format == "vtt":
            subtitle_text = "WEBVTT\n\n" + subtitle_text

        return {
            "subtitle": subtitle_text,
            "format": req.format,
            "segment_count": len(transcript.segments),
        }
    except HTTPException:
        raise
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"Whisper服务错误: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.post("/summarize-video", summary="视频内容摘要")
async def summarize_video(req: VideoTranscribeRequest):
    """先转录视频音频，再生成内容摘要。
    需要 Silicon Flow API Key（国内免费）以使用Whisper模型。
    """
    if not whisper_client:
        raise HTTPException(
            status_code=503,
            detail="需要 Silicon Flow API Key（国内免费）。注册: https://cloud.siliconflow.cn ，获取Key后填入 .env 的 SILICONFLOW_API_KEY",
        )
    tmp_path = None
    try:
        tmp_path = await _download_audio(req.audio_url)
        transcript = _whisper_transcribe(
            file_path=tmp_path,
            language=req.language,
            response_format="text",
        )

        # 生成摘要 - 使用WeeLinking文本模型
        summary_prompt = (
            f"请对以下视频转录文本生成简洁摘要，提取关键信息和要点：\n\n{transcript}"
        )
        summary_response = wl_client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": summary_prompt}],
            max_tokens=500,
            temperature=0.3,
        )

        return {
            "transcript": transcript,
            "summary": summary_response.choices[0].message.content,
            "usage": {"total_tokens": summary_response.usage.total_tokens},
        }
    except HTTPException:
        raise
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"AI服务错误: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


# ---------- 本地文件上传接口（跳过下载步骤）----------

@router.post("/transcribe-file", summary="上传音频文件转录")
async def transcribe_file(
    file: UploadFile = File(..., description="音频文件 (mp3/wav/m4a/mp4等)"),
    language: Optional[str] = Form(None, description="语言代码，如zh/en")
):
    """直接上传音频文件进行转录，跳过下载步骤，速度更快。
    支持 mp3, wav, m4a, mp4, webm, ogg �n等格式。
    最大文件大小: 50MB
    """
    if not whisper_client:
        raise HTTPException(
            status_code=503,
            detail="需要 Silicon Flow API Key（国内免费）。注册: https://cloud.siliconflow.cn",
        )

    # 检查文件大小
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"文件过大，最大支持 {MAX_FILE_SIZE // 1024 // 1024}MB"
        )

    # 获取文件名
    filename = file.filename or "audio.wav"
    if not any(filename.lower().endswith(ext) for ext in ['.mp3', '.wav', '.m4a', '.mp4', '.webm', '.ogg', '.flac', '.aac']):
        filename = filename + '.wav'  # 默认后缀

    try:
        transcript = _whisper_transcribe(
            file_bytes=content,
            filename=filename,
            language=language,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

        segments = []
        if hasattr(transcript, "segments") and transcript.segments:
            for seg in transcript.segments:
                segments.append({
                    "start": seg.start,
                    "end": seg.end,
                    "text": seg.text,
                })

        return {
            "text": transcript.text,
            "language": getattr(transcript, "language", language),
            "duration": getattr(transcript, "duration", None),
            "segments": segments,
        }
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"Whisper服务错误: {str(e)}")


@router.post("/subtitle-file", summary="上传音频生成字幕")
async def subtitle_file(
    file: UploadFile = File(..., description="音频文件"),
    language: Optional[str] = Form(None, description="语言代码"),
    format: str = Form(default="srt", description="字幕格式: srt/vtt")
):
    """上传音频文件生成字幕，速度更快。
    最大文件大小: 50MB
    """
    if not whisper_client:
        raise HTTPException(
            status_code=503,
            detail="需要 Silicon Flow API Key（国内免费）。注册: https://cloud.siliconflow.cn",
        )

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"文件过大，最大支持 {MAX_FILE_SIZE // 1024 // 1024}MB")

    filename = file.filename or "audio.wav"

    try:
        transcript = _whisper_transcribe(
            file_bytes=content,
            filename=filename,
            language=language,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

        # 生成字幕文本
        subtitle_lines = []
        for i, seg in enumerate(transcript.segments, 1):
            start_ts = _format_timestamp(seg.start, format)
            end_ts = _format_timestamp(seg.end, format)
            subtitle_lines.append(f"{i}")
            subtitle_lines.append(f"{start_ts} --> {end_ts}")
            subtitle_lines.append(seg.text.strip())
            subtitle_lines.append("")

        subtitle_text = "\n".join(subtitle_lines)
        if format == "vtt":
            subtitle_text = "WEBVTT\n\n" + subtitle_text

        return {
            "subtitle": subtitle_text,
            "format": format,
            "segment_count": len(transcript.segments),
        }
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"Whisper服务错误: {str(e)}")


@router.post("/summarize-file", summary="上传音频生成摘要")
async def summarize_file(
    file: UploadFile = File(..., description="音频文件"),
    language: Optional[str] = Form(None, description="语言代码")
):
    """上传音频文件，转录后生成内容摘要。
    最大文件大小: 50MB
    """
    if not whisper_client:
        raise HTTPException(
            status_code=503,
            detail="需要 Silicon Flow API Key（国内免费）。注册: https://cloud.siliconflow.cn",
        )

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"文件过大，最大支持 {MAX_FILE_SIZE // 1024 // 1024}MB")

    filename = file.filename or "audio.wav"

    try:
        # 转录
        transcript = _whisper_transcribe(
            file_bytes=content,
            filename=filename,
            language=language,
            response_format="text",
        )

        # 摘要
        summary_prompt = f"请对以下音频转录文本生成简洁摘要，提取关键信息和要点：\n\n{transcript}"
        summary_response = wl_client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": summary_prompt}],
            max_tokens=500,
            temperature=0.3,
        )

        return {
            "transcript": transcript,
            "summary": summary_response.choices[0].message.content,
            "usage": {"total_tokens": summary_response.usage.total_tokens},
        }
    except openai.APIError as e:
        raise HTTPException(status_code=502, detail=f"AI服务错误: {str(e)}")
