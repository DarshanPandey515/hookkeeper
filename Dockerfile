FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=backend.configuration.settings
WORKDIR /app
RUN pip install --no-cache-dir uv==0.12.5
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend ./backend
RUN uv sync --frozen --no-dev
USER 10001:10001
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "backend.configuration.asynchronous_gateway:application", "--host", "0.0.0.0", "--port", "8000", "--lifespan", "off"]
