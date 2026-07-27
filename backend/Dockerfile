# Quantum Vortex Generator — backend (FastAPI + OpenSCAD CLI)
FROM python:3.11-slim

# OpenSCAD from the Debian repos: provides the `openscad` CLI that app.py
# invokes via subprocess. Headless STL export needs no display server.
RUN apt-get update \
    && apt-get install -y --no-install-recommends openscad \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py scad_generator.py assistant.py ./

# Compiled .scad/.stl artifacts land here at runtime
RUN mkdir -p /app/output

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=4)"

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
