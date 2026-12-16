# Dockerfile Templates

## Node.js

```dockerfile
FROM node:24-slim AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:24-slim
# ARGs + OCI LABELs per rules/dockerfile.md
WORKDIR /app
COPY --from=builder /app/dist ./dist
COPY --from=builder /app/node_modules ./node_modules
COPY package.json .
RUN useradd -r -s /usr/sbin/nologin -d /app app && chown -R app:app /app
USER app
EXPOSE 3000
CMD ["node", "dist/index.js"]
```

## Rust

```dockerfile
FROM rust:1.97-slim-trixie AS builder
WORKDIR /src
COPY Cargo.toml Cargo.lock ./
RUN mkdir src && echo 'fn main(){}' > src/main.rs && cargo build --release && rm -rf src
COPY . .
RUN cargo build --release

# cc-debian13 matches trixie builder glibc.
FROM gcr.io/distroless/cc-debian13:nonroot
# ARGs + OCI LABELs per rules/dockerfile.md
COPY --from=builder /src/target/release/app-name /app
EXPOSE 8080
ENTRYPOINT ["/app"]
```
