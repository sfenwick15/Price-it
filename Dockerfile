# Price It — Docker image
# Python 3.11, standard library only, so the image stays small.
FROM python:3.11-slim

WORKDIR /app

# Copy the code. .dockerignore keeps secrets and local data out of the image:
# no .env, no price-it.db, no __pycache__.
COPY . .

# Render sets PORT itself; the app reads it from the environment.
# HOST must be 0.0.0.0 so the app listens outside the container.
ENV HOST=0.0.0.0
EXPOSE 5000

# Do NOT run seed_demo.py here — that creates a demo account, which
# must never happen on the live server.
CMD ["python3", "app.py"]
