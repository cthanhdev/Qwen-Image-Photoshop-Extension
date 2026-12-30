# OPTIONAL Docker image for the Qwen-Image Local Backend service.
# Recommended ONLY for 32 GB+ RAM workstations, Linux hosts, or dedicated LAN GPU servers.
# For 16 GB RAM / 4-6 GB VRAM Windows laptops, use the Native Windows Portable setup
# (scripts/setup_portable.ps1) to avoid Docker/WSL2 RAM overhead and NTFS mmap slowdown.

ARG CUDA_BASE_IMAGE=nvidia/cuda:12.4.1-devel-ubuntu22.04
ARG CUDA_RUNTIME_IMAGE=nvidia/cuda:12.4.1-runtime-ubuntu22.04

# ---------------------------------------------------------------------------
# Stage 1: Build stable-diffusion.cpp with optional CUDA acceleration
# ---------------------------------------------------------------------------
FROM ${CUDA_BASE_IMAGE} AS sd-builder

ARG SD_CPP_REPO=https://github.com/leejet/stable-diffusion.cpp.git
ARG SD_CPP_REF=master
ARG ENABLE_CUDA=ON
ARG CMAKE_BUILD_PARALLEL_LEVEL=4

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        ca-certificates \
        cmake \
        git \
        ninja-build \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
RUN git clone --depth 1 --branch "${SD_CPP_REF}" --recurse-submodules "${SD_CPP_REPO}" stable-diffusion.cpp

WORKDIR /src/stable-diffusion.cpp
RUN cmake -B build -G Ninja \
        -DCMAKE_BUILD_TYPE=Release \
        -DSD_CUDA="${ENABLE_CUDA}" \
    && cmake --build build --config Release --parallel "${CMAKE_BUILD_PARALLEL_LEVEL}"

RUN mkdir -p /opt/sd-bin \
    && find build -maxdepth 3 -type f \( -name "sd-cli" -o -name "sd-server" -o -name "sd" -o -name "*.so*" \) -exec cp -P {} /opt/sd-bin/ \;

# ---------------------------------------------------------------------------
# Stage 2: Runtime image for FastAPI backend + compiled sd-cpp binaries
# ---------------------------------------------------------------------------
FROM ${CUDA_RUNTIME_IMAGE} AS runtime

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    BACKEND_HOST=0.0.0.0 \
    BACKEND_PORT=8765 \
    MODELS_DIR=/app/models \
    UPSCALERS_DIR=/app/models/upscalers \
    SD_BIN_DIR=/app/bin/stable-diffusion.cpp \
    LD_LIBRARY_PATH=/app/bin/stable-diffusion.cpp \
    SD_CLI_BIN=sd-cli \
    SD_SERVER_BIN=sd-server \
    IPC_DIR=/app/runtime/ipc \
    WORK_DIR=/app/runtime/jobs \
    PRESETS_DIR=/app/backend/presets \
    HARDWARE_PROFILE=auto \
    ENABLE_VRAM_SAFETY_CAP=false \
    DEFAULT_MODEL_PRESET=qwen-image-2.1-turbo-q6k \
    DEFAULT_UPSCALER_PRESET=4x-ultrasharp-v2-lite \
    SD_SERVER_IDLE_UNLOAD_SEC=60

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        libgl1 \
        libglib2.0-0 \
        libgomp1 \
        python3 \
        python3-pip \
        python3-venv \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN python3 -m pip install --no-cache-dir --upgrade pip \
    && python3 -m pip install --no-cache-dir -r /app/backend/requirements.txt

COPY --from=sd-builder /opt/sd-bin/ /app/bin/stable-diffusion.cpp/
COPY backend/ /app/backend/

RUN mkdir -p "${MODELS_DIR}" "${UPSCALERS_DIR}" "${IPC_DIR}/requests" "${IPC_DIR}/responses" "${IPC_DIR}/progress" "${WORK_DIR}"

EXPOSE ${BACKEND_PORT}

CMD ["sh", "-c", "python3 -m uvicorn app.main:app --app-dir /app/backend --host ${BACKEND_HOST} --port ${BACKEND_PORT}"]
