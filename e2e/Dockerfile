FROM python:3.12-slim

RUN pip install --no-cache-dir pytest==8.4.2 pytest-xdist==3.8.0 playwright==1.55.0 \
    && PLAYWRIGHT_BROWSERS_PATH=/browsers playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*

ENV PLAYWRIGHT_BROWSERS_PATH=/browsers PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
WORKDIR /e2e
CMD ["pytest", "-p", "no:cacheprovider", "-n", "4", "."]
