#!/bin/bash
# 답변 모델: 내려받기 + vLLM 서버 (127.0.0.1:8001)
export HF_HOME=/workspace/hf HF_HUB_ENABLE_HF_TRANSFER=0
cd /workspace
pip install -q --break-system-packages uv
[ -d /workspace/vllm-env ] || uv venv /workspace/vllm-env --python 3.12
source /workspace/vllm-env/bin/activate
uv pip install -q vllm --torch-backend=auto || uv pip install -q vllm
python -c "import vllm, torch; print('vllm', vllm.__version__, 'torch', torch.__version__, torch.cuda.is_available())"
exec vllm serve Qwen/Qwen2.5-32B-Instruct-AWQ --served-model-name qwen --host 127.0.0.1 --port 18001 \
  --max-model-len 16384 --gpu-memory-utilization 0.60 --enable-auto-tool-choice --tool-call-parser hermes
