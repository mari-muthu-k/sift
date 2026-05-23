FROM node:20-slim AS builder

WORKDIR /app
RUN npm install -g pnpm

COPY package.json .
RUN pnpm install --no-frozen-lockfile

COPY . .

# VITE_API_URL is baked in at build time; pass via --build-env-vars in deploy.sh
ARG VITE_API_URL=http://localhost:8000
ENV VITE_API_URL=$VITE_API_URL

RUN pnpm build


FROM nginx:alpine

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Cloud Run sets $PORT; substitute into nginx config at startup
ENV PORT=8080
CMD ["sh", "-c", "envsubst '${PORT}' < /etc/nginx/conf.d/default.conf > /tmp/nginx.conf && mv /tmp/nginx.conf /etc/nginx/conf.d/default.conf && exec nginx -g 'daemon off;'"]
