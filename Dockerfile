FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    KEEL_LLM_PROVIDER=mock \
    KEEL_EMBEDDER=tfidf \
    KEEL_NOTION_MODE=mock \
    KEEL_SLACK_MODE=mock

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY app ./app
COPY data ./data
RUN pip install --no-cache-dir .

EXPOSE 8741
CMD ["sh", "-c", "python -m keel demo && python -m streamlit run app/streamlit_app.py --server.port=8741 --server.address=0.0.0.0 --server.headless=true"]
