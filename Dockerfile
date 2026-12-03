FROM node:22-bookworm-slim

ENV COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates python3 python3-venv \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY . .

RUN corepack enable \
    && corepack prepare pnpm@11.25.0 --activate \
    && pnpm install --frozen-lockfile \
    && python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r artifacts/python-predictor/requirements.txt \
    && VITE_DEMO_MODE=true BASE_PATH=/ VITE_API_BASE_URL= pnpm --filter @workspace/oracle-x run build \
    && pnpm --filter @workspace/api-server run build

ENV PATH="/opt/venv/bin:$PATH" \
    NODE_ENV=production \
    PORT=3000 \
    PYTHON_PORT=8001 \
    PYTHON_URL=http://127.0.0.1:8001

RUN chmod +x /app/docker-entrypoint.sh

EXPOSE 3000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
