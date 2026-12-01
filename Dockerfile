FROM python:3.13.18-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY manage.py .
COPY roster roster
RUN python manage.py collectstatic --noinput --settings=roster.test_settings
RUN useradd --system --uid 10001 --home-dir /app roster
USER roster
RUN python manage.py makemigrations --check --dry-run --settings=roster.test_settings
RUN python manage.py test roster --verbosity 2
CMD ["sh", "-c", "exec waitress-serve --listen=0.0.0.0:${PORT:-8000} roster.wsgi:application"]
