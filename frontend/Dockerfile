# Dev image: Vite dev server with /api proxied to the backend container.
# (Hosted builds use `npm run build` and serve dist/ from Caddy; PLAN.md section 11.)
FROM node:22-slim
WORKDIR /app/frontend
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
EXPOSE 5173
CMD ["npx", "vite", "--host", "0.0.0.0", "--port", "5173"]
