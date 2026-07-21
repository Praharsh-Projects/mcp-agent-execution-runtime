FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MCP_AGENT_RUNTIME_HOME=/tmp/mcp-agent-runtime

RUN useradd --create-home --uid 10001 runtime

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY evals ./evals
RUN python -m pip install --no-cache-dir .

USER runtime
ENTRYPOINT ["mcp-agent-runtime"]
CMD ["mcp"]
