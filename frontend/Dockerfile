# Quantum Vortex Generator — frontend (multi-stage: Vite build → Nginx)

# ---- Stage 1: build the React app ----
FROM node:22-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Empty API base makes the app call the relative path /api/generate,
# which Nginx proxies to the backend container (see nginx.conf).
ENV VITE_API_BASE=""
RUN npm run build

# ---- Stage 2: serve the static bundle behind Nginx ----
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
