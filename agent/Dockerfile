FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --uid 10001 --create-home agent
COPY agent.py probe.py ./
USER agent
CMD ["python", "agent.py"]
