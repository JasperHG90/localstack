# Rehearsal of the native install. Everything stays under $B.
set -u
B=$HOME/hermes-rig; mkdir -p $B/dl $B/home $B/bin; cd $B/dl
export UV_CACHE_DIR=$B/cache UV_PYTHON_INSTALL_DIR=$B/python UV_NO_CONFIG=1 HOME=$B/home npm_config_cache=$B/npm
f=uv-x86_64-apple-darwin.tar.gz; u=https://github.com/astral-sh/uv/releases/download/0.13.5
curl -fsSLO $u/$f; curl -fsSLO $u/$f.sha256; shasum -a 256 -c $f.sha256 && tar xzf $f; UV=$PWD/uv-x86_64-apple-darwin/uv
n=node-v26.12.1-darwin-x64.tar.gz; curl -fsSLO https://nodejs.org/dist/v26.12.1/$n; curl -fsSL https://nodejs.org/dist/v26.12.1/SHASUMS256.txt | grep " $n\$" | shasum -a 256 -c && tar xzf $n
export PATH=$B/dl/node-v26.12.1-darwin-x64/bin:$PATH; echo "node $(node --version)"
cd $B; git clone -q --depth 1 -b v0.23.4 https://github.com/NousResearch/hermes-agent src 2>/dev/null
( cd src; $UV sync --frozen --extra all --extra messaging > $B/sync.log 2>&1; echo "sync rc=$?" ) &
( git clone -q --depth 1 -b v1.9.6 https://github.com/ggml-org/whisper.cpp wcpp 2>/dev/null; cd wcpp
  $UV tool run cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_METAL=OFF -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF >$B/cmake.log 2>&1
  $UV tool run cmake --build build -j 6 --target whisper-cli >>$B/cmake.log 2>&1; echo "whisper rc=$?" ) &
( curl -fsSL -o ggml-base.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-base.bin; echo "60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe  ggml-base.bin" | shasum -a 256 -c ) &
wait
O=9f150ece247ad683494ab172d738023bd6dc6170; mkdir -p src/plugins/memory/openviking
curl -fsSL https://codeload.github.com/volcengine/OpenViking/tar.gz/$O | tar xz -C src/plugins/memory/openviking --strip-components=3 OpenViking-$O/examples/hermes-plugin; grep version: src/plugins/memory/openviking/plugin.yaml
cp -R $HOME/../openviking_tools src/plugins/memory/ 2>/dev/null
echo "== web build hints"; grep -nE 'npm|web_dist|ui-tui' src/Dockerfile | cut -c1-200
echo RIG_END
