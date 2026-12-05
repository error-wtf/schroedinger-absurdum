FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
WORKDIR /app
COPY requirements-mcp.txt /app/
RUN pip install --no-cache-dir -r requirements-mcp.txt
COPY persona_mcp.py engine.py snapshot_verify.py /app/
COPY personas /app/personas
COPY denylist.txt CHANGELOG.md /app/
COPY public-release/LICENSE /app/public-release/LICENSE
USER 65532:65532
ENTRYPOINT ["python", "-B", "persona_mcp.py", "--transport", "streamable-http", "--bind", "0.0.0.0"]
CMD ["--host", "localhost:8000", "--host", "127.0.0.1:8000"]
