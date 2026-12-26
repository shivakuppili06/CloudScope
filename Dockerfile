FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CLOUDSCOPE_HOST=0.0.0.0 CLOUDSCOPE_MODE=demo
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 scanner \
    && mkdir data && chown scanner data
COPY app.py .
COPY cloudscope/ cloudscope/
COPY static/ static/
USER scanner
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=4s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz',timeout=2)"
CMD ["python", "app.py"]
