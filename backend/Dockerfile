# Fit Control AI — Food API
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY fitfood ./fitfood
COPY data ./data
COPY db ./db

RUN useradd --create-home --uid 10001 app
USER app

ENV PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import os,urllib.request;urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/health',timeout=4)"
# Secrets (DATABASE_URL, SUPABASE_URL, OPENAI_API_KEY ...) come from the platform's env settings, never from the image.
CMD ["sh", "-c", "uvicorn fitfood.api.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers ${WEB_CONCURRENCY:-2} --proxy-headers"]
