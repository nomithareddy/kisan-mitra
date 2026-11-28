FROM debian:bookworm-slim AS speech
ARG WHISPER_VERSION=v1.8.3
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates cmake curl
WORKDIR /speech
RUN curl -fLsS --retry 3 "https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/refs/tags/${WHISPER_VERSION}" -o whisper.tar.gz \
    && tar -xzf whisper.tar.gz --strip-components=1 \
    && arm_arch="" \
    && if [ "$(uname -m)" = aarch64 ] && grep -qw asimddp /proc/cpuinfo && grep -qw asimdhp /proc/cpuinfo; then arm_arch="armv8.2-a+dotprod+fp16"; fi \
    && cmake -S . -B build -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF -DGGML_CPU_ARM_ARCH="$arm_arch" -DWHISPER_BUILD_TESTS=OFF \
    && cmake --build build --config Release --target whisper-cli -j 2

FROM debian:bookworm-slim AS model
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl
WORKDIR /model
ARG WHISPER_MODEL_SHA256=394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2
RUN curl -fLsS --retry 3 -o ggml-large-v3-turbo-q5_0.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin \
    && echo "${WHISPER_MODEL_SHA256}  ggml-large-v3-turbo-q5_0.bin" | sha256sum -c -

FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates espeak-ng ffmpeg libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home --uid 10001 farmer && install -d -o farmer /data
COPY --from=speech /speech/build/bin/whisper-cli /usr/local/bin/whisper-cli
COPY --from=model /model/ggml-large-v3-turbo-q5_0.bin /opt/whisper/ggml-large-v3-turbo-q5_0.bin
ENV HOME=/home/farmer FARM_WHISPER_MODEL=/opt/whisper/ggml-large-v3-turbo-q5_0.bin FARM_DATA=/data PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY web web
USER farmer
EXPOSE 3000
CMD ["python", "-m", "app.server"]
