FROM node:22.20.0-alpine@sha256:dbcedd8aeab47fbc0f4dd4bffa55b7c3c729a707875968d467aaaea42d6225af AS build
WORKDIR /app
COPY package*.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund --fetch-retries=2 --fetch-timeout=60000 --fetch-retry-maxtimeout=10000
COPY . .
RUN npm run build

FROM nginx:1.30.9-alpine@sha256:f4d899d80aace5e118306956588eb256be0a1bcac97058d98e4788cd1c9082d5
ARG OS_PATCH_EPOCH=2026-12-11
RUN echo "Vendor package refresh: ${OS_PATCH_EPOCH}" && apk upgrade --no-cache
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/site.template
COPY nginx-main.conf /etc/nginx/nginx.conf
COPY --chmod=0555 start-nginx.sh /start-nginx.sh
USER 101:101
EXPOSE 8080
ENTRYPOINT ["/start-nginx.sh"]
