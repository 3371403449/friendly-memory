# -*- coding: utf-8 -*-
"""
PDF Generation Router
Pure Python - reportlab + weasyprint
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional, List
import io
import base64

router = APIRouter()

# Lazy import to avoid crash if not installed
pdf_engine = None


def _get_pdf_engine():
    global pdf_engine
    if pdf_engine is None:
        try:
            from reportlab.pdfgen import canvas
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import mm
            from reportlab.lib import colors
            pdf_engine = "reportlab"
        except ImportError:
            try:
                import weasyprint
                pdf_engine = "weasyprint"
            except ImportError:
                pdf_engine = None
    return pdf_engine


# ---------- Request Models ----------

class SimplePDFRequest(BaseModel):
    title: str = Field(..., max_length=200, description="Document title")
    content: str = Field(..., max_length=10000, description="Main content (text or HTML)")
    author: Optional[str] = Field(default="AI Generated", max_length=100)
    format: str = Field(default="text", description="Content type: text / html")


class InvoicePDFRequest(BaseModel):
    invoice_number: str = Field(..., description="Invoice number")
    from_name: str = Field(..., description="Sender name")
    from_address: str = Field(default="", description="Sender address")
    to_name: str = Field(..., description="Recipient name")
    to_address: str = Field(default="", description="Recipient address")
    items: List[dict] = Field(..., description="Line items: [{'description': str, 'quantity': int, 'unit_price': float}]")
    currency: str = Field(default="USD", description="Currency code")
    notes: Optional[str] = Field(default="", description="Optional notes")


# ---------- Endpoints ----------

@router.post("/simple", summary="Simple PDF from text/HTML")
async def generate_simple_pdf(req: SimplePDFRequest):
    """Convert text or HTML into a PDF document"""
    engine = _get_pdf_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="PDF engine not available. Install reportlab or weasyprint.")

    try:
        if engine == "reportlab":
            from reportlab.pdfgen import canvas
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import mm

            buf = io.BytesIO()
            c = canvas.Canvas(buf, pagesize=A4)
            w, h = A4

            # Title
            c.setFont("Helvetica-Bold", 18)
            c.drawString(20*mm, h - 30*mm, req.title[:80])

            # Author
            c.setFont("Helvetica", 10)
            c.drawString(20*mm, h - 40*mm, f"Author: {req.author}")

            # Separator line
            c.setStrokeColorRGB(0.8, 0.8, 0.8)
            c.line(20*mm, h - 43*mm, w - 20*mm, h - 43*mm)

            # Content (simple word wrap)
            c.setFont("Helvetica", 11)
            text = req.content[:8000]
            y = h - 55*mm
            line_height = 6*mm
            import textwrap
            lines = []
            for paragraph in text.split('\n'):
                wrapped = textwrap.wrap(paragraph, width=85)
                lines.extend(wrapped if wrapped else [''])
            for line in lines:
                if y < 30*mm:
                    c.showPage()
                    c.setFont("Helvetica", 11)
                    y = h - 20*mm
                c.drawString(20*mm, y, line)
                y -= line_height

            c.save()
            buf.seek(0)

        else:  # weasyprint
            from weasyprint import HTML, CSS
            html_content = f"<h1>{req.title}</h1><p><strong>Author:</strong> {req.author}</p><hr/><div>{req.content}</div>"
            buf = io.BytesIO()
            HTML(string=html_content).write_pdf(target=buf)
            buf.seek(0)

        buf.seek(0)
        data = buf.read()
        b64 = base64.b64encode(data).decode()

        return {
            "format": "pdf",
            "title": req.title,
            "pages_estimate": "auto",
            "pdf_base64": b64,
            "pdf_url": f"data:application/pdf;base64,{b64}",
            "engine": engine,
            "size_bytes": len(data),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation error: {str(e)}")


@router.post("/invoice", summary="Invoice PDF")
async def generate_invoice_pdf(req: InvoicePDFRequest):
    """Generate a professional invoice PDF"""
    engine = _get_pdf_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="PDF engine not available")

    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import mm

        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=A4)
        w, h = A4

        # Header
        c.setFont("Helvetica-Bold", 22)
        c.setFillColorRGB(0.2, 0.4, 0.8)
        c.drawString(20*mm, h - 25*mm, "INVOICE")
        c.setFillColorRGB(0, 0, 0)

        # Invoice info
        c.setFont("Helvetica-Bold", 12)
        c.drawString(20*mm, h - 35*mm, f"Invoice #: {req.invoice_number}")
        c.drawString(20*mm, h - 42*mm, f"Currency: {req.currency}")

        # From / To boxes
        c.setFont("Helvetica-Bold", 11)
        c.drawString(20*mm, h - 55*mm, "FROM:")
        c.setFont("Helvetica", 10)
        c.drawString(20*mm, h - 61*mm, req.from_name)
        for i, line in enumerate(req.from_address.split('\n')):
            c.drawString(20*mm, h - (66 + i*5)*mm, line)

        c.setFont("Helvetica-Bold", 11)
        c.drawString(20*mm, h - 83*mm, "BILL TO:")
        c.setFont("Helvetica", 10)
        c.drawString(20*mm, h - 89*mm, req.to_name)
        for i, line in enumerate(req.to_address.split('\n')):
            c.drawString(20*mm, h - (94 + i*5)*mm, line)

        # Table header
        y = h - 105*mm
        c.setFillColorRGB(0.2, 0.4, 0.8)
        c.rect(20*mm, y - 3*mm, w - 40*mm, 8*mm, fill=1)
        c.setFillColorRGB(1, 1, 1)
        c.setFont("Helvetica-Bold", 10)
        c.drawString(22*mm, y, "Description")
        c.drawString(110*mm, y, "Qty")
        c.drawString(130*mm, y, "Unit Price")
        c.drawString(160*mm, y, "Total")

        # Table rows
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica", 10)
        grand_total = 0
        row_y = y - 10*mm
        for i, item in enumerate(req.items[:20]):
            qty = item.get("quantity", 1)
            unit_price = float(item.get("unit_price", 0))
            total = qty * unit_price
            grand_total += total
            fill = (i % 2 == 0)
            if fill:
                c.setFillColorRGB(0.95, 0.95, 0.95)
                c.rect(20*mm, row_y - 3*mm, w - 40*mm, 8*mm, fill=1)
            c.setFillColorRGB(0, 0, 0)
            c.drawString(22*mm, row_y, str(item.get("description", ""))[:45])
            c.drawString(112*mm, row_y, str(qty))
            c.drawString(130*mm, row_y, f"{req.currency} {unit_price:.2f}")
            c.drawString(160*mm, row_y, f"{req.currency} {total:.2f}")
            row_y -= 10*mm

        # Total
        c.setFont("Helvetica-Bold", 13)
        c.setFillColorRGB(0.2, 0.4, 0.8)
        c.drawString(130*mm, row_y - 5*mm, "TOTAL:")
        c.drawString(160*mm, row_y - 5*mm, f"{req.currency} {grand_total:.2f}")

        # Notes
        if req.notes:
            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica-Bold", 10)
            c.drawString(20*mm, row_y - 20*mm, "Notes:")
            c.setFont("Helvetica", 9)
            c.drawString(20*mm, row_y - 27*mm, req.notes[:200])

        c.save()
        buf.seek(0)
        data = buf.read()
        b64 = base64.b64encode(data).decode()

        return {
            "format": "pdf",
            "invoice_number": req.invoice_number,
            "grand_total": f"{req.currency} {grand_total:.2f}",
            "pdf_base64": b64,
            "pdf_url": f"data:application/pdf;base64,{b64}",
            "engine": "reportlab",
            "size_bytes": len(data),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Invoice PDF error: {str(e)}")
