FROM node:24-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
FROM nginx:1.28-alpine
# The base image installs nginx from nginx.org, so `apk upgrade` never sees
# Alpine's patched build. Install that package, then put the image's own
# nginx.conf back: it loads conf.d inside http, which the HTTPS overlay uses.
RUN cp /etc/nginx/nginx.conf /tmp/nginx.origin.conf \
 && apk upgrade --no-cache libcrypto3 libssl3 brotli-libs \
 && apk del --no-cache $(apk info -q | grep '^nginx') \
 && apk add --no-cache nginx \
 && cp /tmp/nginx.origin.conf /etc/nginx/nginx.conf \
 && apk info -e 'nginx>=1.28.3-r8'
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
