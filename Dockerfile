FROM python:3.12-slim

LABEL maintainer="SortAI Contributors"
LABEL description="📂 SortAI — Smart File Organizer"

WORKDIR /app

# Install system dependencies for Pillow and PDF processing
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libjpeg62-turbo-dev \
        zlib1g-dev \
        libpng-dev \
        poppler-utils \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN pip install --no-cache-dir -e .

# Default: show help
ENTRYPOINT ["sortai"]
CMD ["--help"]
