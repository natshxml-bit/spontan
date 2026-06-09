# Pake OS Linux + Python super ringan
FROM python:3.10-slim

# Install dependencies wajib buat server & download Google Chrome Asli
RUN apt-get update && apt-get install -y wget unzip curl gnupg && \
    wget -q -O - https://dl-ssl.google.com/linux/linux_signing_key.pub | apt-key add - && \
    sh -c 'echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" >> /etc/apt/sources.list.d/google-chrome.list' && \
    apt-get update && apt-get install -y google-chrome-stable

# Bikin folder app di dalam server
WORKDIR /app

# Pindahin semua file project lu ke dalam folder app
COPY . /app

# Install semua library Python dari requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Jalanin server pake Gunicorn (Biar kuat nahan banyak user)
CMD ["gunicorn", "-w", "2", "--timeout", "120", "-b", "0.0.0.0:10000", "main:app"]
