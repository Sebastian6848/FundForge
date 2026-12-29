FROM node:22-slim
WORKDIR /service
COPY services/data-bridge/package*.json ./
RUN npm ci --no-audit
COPY services/data-bridge/ ./
RUN npm run build && npm prune --omit=dev --no-audit
USER node
ENV BRIDGE_HOST=0.0.0.0
EXPOSE 3100
CMD ["node", "dist/index.js"]
