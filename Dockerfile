FROM python:3.15-slim AS base

# Setup env
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONFAULTHANDLER=1


FROM base AS python-deps

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Install python dependencies in /.venv
COPY api/pyproject.toml .
COPY api/uv.lock .
RUN uv sync --locked --no-dev


FROM node:26 AS node-deps

WORKDIR /app
# Root manifest + single root lockfile drive the workspace install. Every
# workspace manifest is copied so `npm ci` can validate the lockfile.
COPY package.json package-lock.json ./
COPY app/package.json ./app/package.json
RUN npm ci --workspace app --ignore-scripts
COPY app ./app
COPY api/schema.graphql ./api/schema.graphql
RUN npm run build --workspace app


FROM base AS runtime

# Copy virtual env from python-deps stage
COPY --from=python-deps /.venv /.venv
ENV PATH="/.venv/bin:$PATH"

# Install application into container
WORKDIR /project
COPY api/ ./
COPY --from=node-deps /app/app/dist/ /app/


# Run the application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "80", "--log-config", "logging.yaml"]
