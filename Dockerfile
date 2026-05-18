# 1. Start with a lightweight, robust Python OS image
FROM python:3.11-slim

# 2. Set the working directory inside the container
WORKDIR /app

# 3. Optimize Docker build caching by copying dependencies first
COPY requirements.txt .

# 4. Install dependencies without saving pip package caches (saves space)
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy the entire source code into the container (respects .dockerignore)
COPY . .

# 6. Force Python stdout/stderr to print instantly to terminal logs
ENV PYTHONUNBUFFERED=1

# No default CMD specified, as each container will run its own script via Docker Compose
