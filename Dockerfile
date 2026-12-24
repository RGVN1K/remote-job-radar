FROM python:3.12-slim
WORKDIR /app

# First only the list of packages: while it stays the same, Docker reuses this slow step.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY companies.csv .
COPY radar ./radar

# Not as administrator: a mistake in the program then has less power.
RUN useradd --uid 1000 radar && mkdir data && chown radar data
USER radar

EXPOSE 8000
# 0.0.0.0: inside a container, 127.0.0.1 would only be reachable from the container itself.
CMD ["uvicorn", "radar.api:app", "--host", "0.0.0.0", "--port", "8000"]
