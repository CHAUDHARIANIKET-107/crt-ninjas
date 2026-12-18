# --- Build stage -------------------------------------------------------------
# Base images are pulled from Google's Docker Hub pull-through mirror
# (mirror.gcr.io) to avoid Docker Hub anonymous pull rate limits on the cluster.
FROM mirror.gcr.io/library/node:20-alpine AS build
WORKDIR /app
COPY package.json ./
RUN npm install
COPY . .
RUN npm run build

# --- Serve stage -------------------------------------------------------------
FROM mirror.gcr.io/nginxinc/nginx-unprivileged:1.27-alpine
COPY nginx.conf /etc/nginx/nginx.conf
COPY --from=build /app/dist/regintel-frontend/browser /usr/share/nginx/html
EXPOSE 8080
