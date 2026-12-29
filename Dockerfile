
FROM node:22-slim AS dashboard
WORKDIR /dashboard
COPY dashboard/package.json dashboard/package-lock.json ./
RUN npm ci
COPY dashboard/ ./
RUN npm run build
# Step 1: Python base image
FROM python:3.13-slim

# Step 2: Working directory
WORKDIR /app

# Step 3: Environment configuration
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV UV_PROJECT_ENVIRONMENT=/app/.venv

# Step 4: Install uv
RUN pip install --no-cache-dir uv

# Step 5: Copy dependency files
COPY pyproject.toml uv.lock ./

# Step 6: Install project dependencies
RUN uv sync --frozen --no-dev --no-install-project

# Step 7: Copy application code
COPY . .

# Step 8: Expose FastAPI port
EXPOSE 8000

# Step 9: Start FastAPI
CMD ["./.venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
