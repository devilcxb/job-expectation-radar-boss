#!/usr/bin/env bash
# job-expectation-radar 一键入口：自动采集 → 分析 → 生成报告 → 一致性自检
set -euo pipefail
cd "$(dirname "$0")"
exec python3 scripts/pipeline.py "$@"
