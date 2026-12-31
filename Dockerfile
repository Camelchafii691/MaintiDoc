FROM ghcr.io/astral-sh/uv:0.13.0 AS uv
FROM python:3.13-slim
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
RUN useradd --uid 1000 --create-home maintidoc && mkdir -p /app && chown maintidoc:maintidoc /app
WORKDIR /app
USER maintidoc
COPY --chown=maintidoc:maintidoc pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache --extra training
COPY --chown=maintidoc:maintidoc . .
RUN mkdir -p resultats models /tmp/huggingface && chmod 1777 /tmp/huggingface
ENV PATH="/app/.venv/bin:$PATH"
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
