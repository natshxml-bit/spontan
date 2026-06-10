# Gunakan base image Python resmi versi slim agar ukuran build kecil
FROM python:3.9-slim

# Install dependensi sistem Linux yang dibutuhkan Google Chrome & Selenium
RUN apt-get update && apt-get install -y \
    wget \
    gnupg2 \
    curl \
    unzip \
    ca-certificates \
    --no-install-recommends \
    && wget -q -O - https://dl-ssl.google.com/linux/linux_signing_key.pub | apt-key add - \
    && sh -c 'echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" >> /etc/apt/sources.list.d/google-chrome.list' \
    && apt-get update && apt-get install -y \
    google-chrome-stable \
    && rm -rf /var/lib/apt/lists/*

# Tentukan folder kerja di dalam container server
WORKDIR /app

# Copy file requirements dan install semua library Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy seluruh source code proyek lu dari GitHub ke dalam container
COPY . .

# Jalankan Flask app menggunakan Gunicorn di port 10000 dengan 1 worker (hemat RAM)
# (Pastikan file utama lu namanya 'main.py' agar cocok dengan 'main:app')
CMD ["gunicorn", "-w", "1", "-b", "0.0.0.0:10000", "main:app"]
