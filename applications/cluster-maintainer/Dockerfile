# The images of the cluster maintainer: diagnostician, analyst, maintainer, orchestrator
# and proxy are what gets deployed. The *-attack and peer targets are for `just test-sandbox`, and
# fakes is for running the others on a laptop.
ARG GRAFEO=v0.6.4

FROM --platform=$BUILDPLATFORM golang:1.27-trixie AS source
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN mkdir -p /empty

FROM source AS plain
ARG TARGETARCH
RUN --mount=type=cache,target=/root/.cache/go-build \
    export CGO_ENABLED=0 GOARCH=$TARGETARCH; \
    go build -trimpath -ldflags='-s -w' -o /out/ ./cmd/maintainer ./cmd/orchestrator ./cmd/proxy ./cmd/fakes ./internal/sandbox/peer \
    && go test -c -trimpath -o /out/maintainer.test ./cmd/maintainer \
    && go test -c -trimpath -o /out/orchestrator.test ./cmd/orchestrator

# Grafeo's C library. Its project publishes none for riscv64, so that one is
# compiled here, as a static library.
FROM --platform=$BUILDPLATFORM golang:1.27-trixie AS grafeo-arm64
ARG GRAFEO
ADD --checksum=sha256:c16c89e588acfa56affb1dc64c9dd4a1bb718a0e032773481c3b0152be5ab80f \
    https://github.com/GrafeoDB/grafeo/releases/download/$GRAFEO/grafeo-c-$GRAFEO-aarch64-unknown-linux-gnu-all.tar.gz /grafeo.tar.gz
RUN mkdir /lib-out && tar -xzf /grafeo.tar.gz -C /lib-out --strip-components=1 --wildcards '*/libgrafeo_c.so'

FROM --platform=$BUILDPLATFORM golang:1.27-trixie AS grafeo-amd64
ARG GRAFEO
ADD --checksum=sha256:841c693f0eb36463b144ae230d03a4bfdf139689d69fc4da9fd1ff861b764bc6 \
    https://github.com/GrafeoDB/grafeo/releases/download/$GRAFEO/grafeo-c-$GRAFEO-x86_64-unknown-linux-gnu-all.tar.gz /grafeo.tar.gz
RUN mkdir /lib-out && tar -xzf /grafeo.tar.gz -C /lib-out --strip-components=1 --wildcards '*/libgrafeo_c.so'

FROM --platform=$BUILDPLATFORM rust:1.100-slim-trixie AS grafeo-riscv64
ARG GRAFEO
RUN apt-get update -qq && apt-get install -y -qq gcc-riscv64-linux-gnu git ca-certificates >/dev/null \
    && rustup target add riscv64gc-unknown-linux-gnu
RUN git clone -q --depth 1 --branch $GRAFEO https://github.com/GrafeoDB/grafeo /grafeo && rm /grafeo/rust-toolchain.toml
WORKDIR /grafeo
ENV CARGO_TARGET_RISCV64GC_UNKNOWN_LINUX_GNU_LINKER=riscv64-linux-gnu-gcc CC_riscv64gc_unknown_linux_gnu=riscv64-linux-gnu-gcc
RUN cargo build --locked --profile ci-release -p grafeo-c --features full --target riscv64gc-unknown-linux-gnu \
    && mkdir /lib-out && cp target/riscv64gc-unknown-linux-gnu/ci-release/libgrafeo_c.a /lib-out/

ARG TARGETARCH
FROM grafeo-$TARGETARCH AS grafeo-any
FROM scratch AS grafeo
COPY --from=grafeo-any /lib-out/ /

FROM source AS memory
ARG TARGETARCH
RUN case $TARGETARCH in arm64) cc=aarch64 ;; amd64) cc=x86-64 ;; *) cc=$TARGETARCH ;; esac; \
    apt-get update -qq && apt-get install -y -qq gcc-$cc-linux-gnu >/dev/null \
    && ln -s "$(command -v $(echo $cc | tr - _)-linux-gnu-gcc)" /usr/local/bin/target-gcc
COPY --from=grafeo / /usr/local/lib/grafeo/
RUN --mount=type=cache,target=/root/.cache/go-build \
    export CGO_ENABLED=1 GOARCH=$TARGETARCH CC=target-gcc CGO_LDFLAGS=-L/usr/local/lib/grafeo CGO_CFLAGS=-Wno-deprecated-declarations; \
    link='-linkmode external -extldflags -Wl,-rpath,/usr/local/lib/grafeo'; \
    [ $TARGETARCH != riscv64 ] || link='-linkmode external -extldflags -static'; \
    tags=grafeo,netgo,osusergo; \
    go build -trimpath -tags $tags -ldflags="-s -w $link" -o /out/ ./cmd/diagnostician ./cmd/analyst \
    && go test -c -trimpath -tags $tags -ldflags="$link" -o /out/diagnostician.test ./cmd/diagnostician \
    && go test -c -trimpath -tags $tags -ldflags="$link" -o /out/analyst.test ./cmd/analyst \
    && go test -c -trimpath -tags $tags -ldflags="$link" -o /out/memory.test ./internal/memory

FROM gcr.io/distroless/cc-debian13:nonroot AS diagnostician
COPY --from=memory /usr/local/lib/grafeo/ /usr/local/lib/grafeo/
COPY --from=memory /out/diagnostician /diagnostician
COPY --from=source --chown=65532:65532 /empty /data
ENTRYPOINT ["/diagnostician"]

FROM gcr.io/distroless/cc-debian13:nonroot AS analyst
COPY --from=memory /usr/local/lib/grafeo/ /usr/local/lib/grafeo/
COPY --from=memory /out/analyst /analyst
COPY --from=source --chown=65532:65532 /empty /data
ENTRYPOINT ["/analyst"]

FROM gcr.io/distroless/static-debian13:nonroot AS maintainer
COPY --from=plain /out/maintainer /maintainer
ENTRYPOINT ["/maintainer"]

FROM gcr.io/distroless/static-debian13:nonroot AS orchestrator
COPY --from=plain /out/orchestrator /orchestrator
ENTRYPOINT ["/orchestrator"]

FROM gcr.io/distroless/static-debian13:nonroot AS proxy
COPY --from=plain /out/proxy /proxy
COPY --from=source --chown=65532:65532 /empty /sock
ENTRYPOINT ["/proxy"]

FROM diagnostician AS diagnostician-attack
COPY --from=memory /out/diagnostician.test /attack
COPY --from=memory /out/memory.test /memory
COPY --from=plain /out/peer /peer

FROM analyst AS analyst-attack
COPY --from=memory /out/analyst.test /attack
COPY --from=memory /out/memory.test /memory
COPY --from=plain /out/peer /peer

FROM maintainer AS maintainer-attack
COPY --from=plain /out/maintainer.test /attack
COPY --from=plain /out/peer /peer

FROM orchestrator AS orchestrator-attack
COPY --from=plain /out/orchestrator.test /attack
COPY --from=plain /out/peer /peer

FROM gcr.io/distroless/static-debian13:nonroot AS peer
COPY --from=plain /out/peer /peer
ENTRYPOINT ["/peer"]

FROM gcr.io/distroless/static-debian13:nonroot AS fakes
COPY --from=plain /out/fakes /fakes
ENTRYPOINT ["/fakes"]
