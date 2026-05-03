# -*- coding: utf-8 -*-
"""
Screenshot / Webpage Capture Router
Uses Playwright for headless browser screenshot
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional
import io
import base64
import asyncio

router = APIRouter()


class ScreenshotRequest(BaseModel):
    url: str = Field(..., description="URL to capture (must be http/https)")
    width: int = Field(default=1280, ge=320, le=3840, description="Viewport width in px")
    height: int = Field(default=720, ge=240, le=2160, description="Viewport height in px")
    format: str = Field(default="png", description="Output format: png / jpeg / webp")
    full_page: bool = Field(default=False, description="Capture full scrollable page")
    quality: int = Field(default=90, ge=1, le=100, description="JPEG/WebP quality")
    delay_ms: int = Field(default=0, ge=0, le=10000, description="Wait before capture (ms)")
    dark_mode: bool = Field(default=False, description="Emulate dark mode")


# Lazy playwright instance
_browser = None
_playwright = None


async def _get_browser():
    global _browser, _playwright
    if _browser is None:
        try:
            from playwright.async_api import async_playwright
            _playwright = async_playwright()
            await _playwright.start()
            _browser = await _playwright.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
            )
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"Browser launch failed: {str(e)}")
    return _browser


@router.post("/capture", summary="Capture webpage screenshot")
async def capture_screenshot(req: ScreenshotRequest):
    """Capture a screenshot of any URL using headless Chromium"""
    if not req.url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

    browser = await _get_browser()

    try:
        context = await browser.new_context(
            viewport={"width": req.width, "height": req.height},
            color_scheme="dark" if req.dark_mode else "light",
            ignore_https_errors=True,
        )
        page = await context.new_page()

        # Navigation with timeout
        try:
            await page.goto(req.url, wait_until="networkidle", timeout=30000)
        except Exception:
            try:
                await page.goto(req.url, wait_until="domcontentloaded", timeout=20000)
            except Exception as nav_err:
                await context.close()
                raise HTTPException(status_code=502, detail=f"Failed to load URL: {str(nav_err)}")

        # Optional delay
        if req.delay_ms > 0:
            await page.wait_for_timeout(req.delay_ms)

        # Screenshot
        screenshot_bytes = await page.screenshot(
            full_page=req.full_page,
            type=req.format.lower(),
            quality=req.quality if req.format.lower() in ("jpeg", "webp") else None,
        )

        await context.close()

        b64 = base64.b64encode(screenshot_bytes).decode()
        mime = f"image/{req.format.lower()}"

        return {
            "url": req.url,
            "width": req.width,
            "height": req.height,
            "format": req.format.lower(),
            "full_page": req.full_page,
            "bytes": len(screenshot_bytes),
            "image_base64": b64,
            "image_url": f"data:{mime};base64,{b64}",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Screenshot error: {str(e)}")


@router.post("/capture/thumbnail", summary="Quick thumbnail capture (1280x720)")
async def capture_thumbnail(url: str):
    """Quick thumbnail capture at 1280x720, returns base64 image"""
    req = ScreenshotRequest(url=url, width=1280, height=720, format="jpeg", quality=80)
    return await capture_screenshot(req)
