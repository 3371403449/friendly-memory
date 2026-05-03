FROM mcr.microsoft.com/playwright/python:3.12-bookworm

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "main_rapidapi:app", "--host", "0.0.0.0", "--port", "8000"]
