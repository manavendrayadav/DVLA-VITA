FROM node:24-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY vita/ vita/
COPY --from=web /web/dist web/dist
RUN useradd --create-home vita && mkdir data && chown vita data
USER vita
ENV VITA_HOST=0.0.0.0
EXPOSE 8000
CMD ["python", "-m", "vita"]
