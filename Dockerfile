FROM python:3.12-slim

WORKDIR /app

# Install dependencies before copying frequently changing code.
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

# Copy only the files needed to run the API and migrations.
COPY app/ ./app/
COPY alembic/ ./alembic/
COPY alembic.ini .

# Run the application without root privileges.
RUN useradd --create-home --uid 10001 appuser
USER appuser

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]