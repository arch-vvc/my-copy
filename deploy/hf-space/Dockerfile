# Hugging Face Space image. The Space repo holds only this file and its README;
# the app itself is cloned from GitHub at build time, so no large data files
# ever need pushing to Hugging Face. Rebuild the Space to pick up new commits.
FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends git libgomp1 \
 && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 user
USER user
ENV PATH=/home/user/.local/bin:$PATH \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /home/user/app
ARG REPO=https://github.com/arch-vvc/my-copy.git
ARG REF=main
RUN git clone --depth 1 --branch ${REF} ${REPO} .

# CPU-only torch is far smaller than the default CUDA wheel.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install -r requirements.txt \
 && pip install -e . --no-deps

EXPOSE 7860
CMD ["streamlit", "run", "app.py", "--server.port=7860", "--server.address=0.0.0.0", "--server.headless=true"]
