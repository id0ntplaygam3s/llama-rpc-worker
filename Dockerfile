FROM nvidia/cuda:12.4.0-devel-ubuntu22.04 AS build

RUN apt-get update && apt-get install -y --no-install-recommends \
    git cmake build-essential && \
    rm -rf /var/lib/apt/lists/*

# The llama.cpp pin is single-sourced from the VERSION file (repo root): the
# Docker build and the CI image tags both read it. Bumping it must stay in
# lockstep with the Windows coordinator build - see AGENTS.md rule 1.
COPY VERSION /tmp/llama-version
ARG LLAMA_TAG
RUN tag="${LLAMA_TAG:-$(tr -d '[:space:]' < /tmp/llama-version)}" && \
    echo "llama.cpp pin: ${tag}" && \
    git clone --depth 1 --branch "${tag}" https://github.com/ggml-org/llama.cpp /src

WORKDIR /src

# GGML_CUDA_NO_VMM disables CUDA virtual-memory management. The RPC worker
# never allocates unified-memory buffers locally, and with VMM off ggml-cuda
# does not link the driver API (CUDA::cuda_driver) at all. That keeps the
# binary free of any libcuda dependency - the driver is loaded at runtime by
# libcudart via nvidia-container-toolkit - and removes the need for the
# hand-written driver-API stub this image used to compile (FINDINGS F6/V3).
RUN cmake -B build \
    -DCMAKE_BUILD_TYPE=Release \
    -DGGML_CUDA=ON \
    -DGGML_RPC=ON \
    -DGGML_CUDA_NO_VMM=ON \
    -DGGML_NATIVE=OFF \
    -DCMAKE_CUDA_ARCHITECTURES=86 \
    -DBUILD_SHARED_LIBS=OFF \
    && cmake --build build --target ggml-rpc-server -j$(nproc)

FROM nvidia/cuda:12.4.0-runtime-ubuntu22.04

# Drop the CUDA compat library so it cannot shadow the host driver's libcuda.
RUN rm -rf /usr/local/cuda/compat

COPY --from=build /src/build/bin/ggml-rpc-server /usr/local/bin/

RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

EXPOSE 50052/tcp
ENTRYPOINT ["ggml-rpc-server"]
CMD ["-H", "0.0.0.0", "-p", "50052"]
