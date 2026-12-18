#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   bash scripts/reproduce.sh vllm Qwen/Qwen2.5-7B-Instruct http://localhost:8080/v1 16
#   bash scripts/reproduce.sh vllm /path/to/mlx-community/Qwen2.5-7B-Instruct-4bit http://localhost:8080/v1 8

CLIENT_NAME="${1:-vllm}"
MODEL_ID="${2:-Qwen/Qwen2.5-7B-Instruct}"
BASE_URL="${3:-http://localhost:8080/v1}"
WORKERS="${4:-16}"
ENVS="${5:-babyai-babaisai-textworld-crafter-nle-minihack}"

export BALROG_ROOT="${BALROG_ROOT:-$(pwd)/../BALROG}"
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES

sage-eval \
  agent.type=sage \
  agent.max_image_history=0 \
  agent.max_text_history=16 \
  eval.num_workers="${WORKERS}" \
  envs.names="${ENVS}" \
  client.client_name="${CLIENT_NAME}" \
  client.model_id="${MODEL_ID}" \
  client.base_url="${BASE_URL}" \
  client.generate_kwargs.temperature=0.0 \
  client.generate_kwargs.max_tokens=128
