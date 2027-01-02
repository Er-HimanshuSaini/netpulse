# This nginx image already runs as a non-root user (uid 101) on port 8080.
FROM nginxinc/nginx-unprivileged:1.30-alpine
COPY nginx.docker.conf /etc/nginx/conf.d/default.conf
COPY public /usr/share/nginx/html
EXPOSE 8080
