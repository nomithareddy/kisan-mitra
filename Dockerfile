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
ARG LANGUAGE_MODEL_REVISION=f050aac33e6908a2da7a74f6dde9790b79b69673
RUN mkdir /model/language-id \
    && cd /model/language-id \
    && source_url="https://huggingface.co/krut42/voice-lid-ecapa-voxlingua107/resolve/${LANGUAGE_MODEL_REVISION}" \
    && curl -fLsS --retry 3 -O "$source_url/lid-ecapa-voxlingua107.int8.onnx" \
    && curl -fLsS --retry 3 -O "$source_url/lid-labels.txt" \
    && printf '%s\n' \
       '3f1504000353f1da5015ae0df0bdae8d1fd7064680e45a8c9cb02740d78c4fa9  lid-ecapa-voxlingua107.int8.onnx' \
       '8be3791b6a1dfe2db769f32e93d6e7571a42662f3336a33ad837409745d5af04  lid-labels.txt' | sha256sum -c -

FROM python:3.13-slim-bookworm AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates espeak-ng ffmpeg libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home --uid 10001 farmer && install -d -o farmer /data
ENV HOME=/home/farmer FARM_DATA=/data PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY web web
COPY knowledge knowledge
USER farmer
EXPOSE 8000
CMD ["python", "-m", "app.server"]

FROM runtime AS with-local-speech
COPY --from=speech /speech/build/bin/whisper-cli /usr/local/bin/whisper-cli
COPY --from=model /model/ggml-large-v3-turbo-q5_0.bin /opt/whisper/ggml-large-v3-turbo-q5_0.bin
COPY --from=model /model/language-id /opt/language-id
ENV FARM_WHISPER_MODEL=/opt/whisper/ggml-large-v3-turbo-q5_0.bin FARM_LANGUAGE_DATA=/opt/language-id
