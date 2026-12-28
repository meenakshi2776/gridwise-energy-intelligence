FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/gridwise
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY .streamlit .streamlit
COPY app app
COPY src src
COPY models models
COPY data/processed data/processed

RUN useradd --create-home gridwise
USER gridwise

# One thread each: the free instance has a fraction of one CPU.
ENV PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1 PORT=8501
EXPOSE 8501
CMD ["sh", "-c", "exec streamlit run app/main.py --server.address=0.0.0.0 --server.port=${PORT}"]
