#!/usr/bin/env bash
# Labeler-2 serving script (#44 M3-c step 3, D-M3-3 checkpoint).
#
# Serves the pinned openai/gpt-oss-20b snapshot (revision
# 6cee5e81ee83917806bbde320786a8fb61efebee) via the checkpointed vLLM
# image on the DGX Spark (spark-27b7).  Run this BEFORE run_labeler2.py;
# the runner's byte-sum gate must pass against the same snapshot dir.
#
# SERVING WINDOW (recorded in the ledger): the glm53 pair on the Spark
# must be stopped for the duration -- 128 GiB unified memory cannot hold
# both servers.  Restart glm53-spark after the labeling run completes.
#
# Decoding is fixed by the runner (temperature 0 / top_p 1 / greedy),
# not by the server; the server only hosts the weights.
#
# Usage: ./serve_gptoss.sh <snapshot_dir> [port]
set -euo pipefail

SNAPSHOT="${1:?usage: serve_gptoss.sh <snapshot_dir> [port]}"
PORT="${2:-8010}"
IMAGE="eugr/spark-vllm-b12x:latest"
MODEL="/models"

exec docker run --rm \
  --name labeler2-vllm \
  -p "${PORT}:8000" \
  -v "${SNAPSHOT}:${MODEL}:ro" \
  "${IMAGE}" \
  --model "${MODEL}" \
  --served-model-name openai/gpt-oss-20b \
  --port 8000 \
  --max-model-len 8192
