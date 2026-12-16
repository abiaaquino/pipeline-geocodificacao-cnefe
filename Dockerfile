FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/
COPY tests/ tests/
COPY pytest.ini .

# os dados ficam fora da imagem (são 1,4 GB), entram por volume
CMD ["python", "src/main.py"]
