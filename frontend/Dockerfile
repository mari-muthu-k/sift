FROM node:22-slim AS builder

WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine AS production

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

ENV PORT=8080
ENV BACKEND_URL=http://localhost:8000/api/v1

# Substitute $PORT into nginx config and write /config.json from $BACKEND_URL at startup.
CMD ["sh", "-c", "envsubst '${PORT}' < /etc/nginx/conf.d/default.conf > /tmp/nginx.conf && mv /tmp/nginx.conf /etc/nginx/conf.d/default.conf && printf '{\"apiUrl\":\"%s\"}' \"${BACKEND_URL}\" > /usr/share/nginx/html/config.json && exec nginx -g 'daemon off;'"]
