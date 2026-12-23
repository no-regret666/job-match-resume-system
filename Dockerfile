FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 REQUIRE_AUTH=1 PORT=8080
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 ca-certificates && apt-get clean
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY app ./app
COPY config ./config
COPY data ./data
COPY artifacts/performance.json artifacts/evaluation.json artifacts/match_head.json ./artifacts/
USER 10001:10001
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --no-access-log --no-proxy-headers"]
