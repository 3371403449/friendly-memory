# -*- coding: utf-8 -*-
"""
QR Code Generation Router
Pure Python - qrcode library
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional
import qrcode
import io
import base64

router = APIRouter()


class QRCodeRequest(BaseModel):
    data: str = Field(..., min_length=1, max_length=4000, description="要编码到二维码的数据")
    size: int = Field(default=300, ge=100, le=1000, description="二维码尺寸（像素）")
    format: str = Field(default="png", description="输出格式: png / svg")
    error_correction: str = Field(default="M", description="纠错级别: L / M / Q / H")


EC_LEVELS = {"L": qrcode.constants.ERROR_CORRECT_L,
             "M": qrcode.constants.ERROR_CORRECT_M,
             "Q": qrcode.constants.ERROR_CORRECT_Q,
             "H": qrcode.constants.ERROR_CORRECT_H}


@router.post("/generate", summary="生成二维码")
async def generate_qrcode(req: QRCodeRequest):
    """将文本/URL等内容生成为二维码图片"""
    try:
        ec_level = EC_LEVELS.get(req.error_correction.upper(), qrcode.constants.ERROR_CORRECT_M)
        qr = qrcode.QRCode(
            version=1,
            error_correction=ec_level,
            box_size=10,
            border=4,
        )
        qr.add_data(req.data)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white").resize((req.size, req.size))

        buf = io.BytesIO()
        img.save(buf, format=req.format.upper())
        buf.seek(0)

        if req.format.lower() == "svg":
            raise HTTPException(status_code=422, detail="SVG format not yet supported, use png")

        img_bytes = buf.getvalue()
        b64 = base64.b64encode(img_bytes).decode()

        return {
            "format": "png",
            "size": req.size,
            "data": req.data,
            "image_base64": b64,
            "image_url": f"data:image/png;base64,{b64}",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"QR generation error: {str(e)}")
