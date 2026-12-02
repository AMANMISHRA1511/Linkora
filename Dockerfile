FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LINKORA_DATA=/data
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home linkora && mkdir /data && chown linkora:linkora /data
COPY server.py advanced.py extras.py services.py music.py video.py device_tools.py local_ai.py auth2fa.py casting.py admin_cli.py run_local.py ./
COPY static/ static/
USER linkora
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=4)"
CMD ["python", "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
