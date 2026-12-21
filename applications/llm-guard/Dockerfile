FROM --platform=$BUILDPLATFORM golang:1.27-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY *.go ./
RUN CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -ldflags="-s -w" -o /out/llm-guard .

# No shell and no CA bundle: it calls the llm-token-proxy sidecar over plain
# HTTP on loopback.
FROM scratch
COPY --from=build /out/llm-guard /llm-guard
USER 65532
ENTRYPOINT ["/llm-guard"]
