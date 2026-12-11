#!/bin/bash
export HF_HOME=/workspace/hf
cd /workspace/citeguard
pkill -f "uvicorn app.main" 2>/dev/null; sleep 1
exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
