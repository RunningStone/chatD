# Voice Agent

A local voice assistant powered by Qwen3-Omni multimodal model.

## Overview

Voice Agent is a locally-deployed intelligent voice assistant that runs on Linux desktop environments. It uses the Qwen3-Omni multimodal model as its core, providing low-latency voice interaction capabilities with intelligent routing to external powerful models (Claude API / Claude-Code) for complex tasks.

## Features

- **Low Latency**: Local model processing with voice interaction response < 2 seconds
- **Privacy**: Sensitive conversations processed locally, controllable external routing
- **Intelligent**: Automatically identifies capability boundaries, intelligently routes complex tasks
- **Persistent Memory**: Cross-session memory, understands user preferences and context

## Hardware Requirements

| Component | Specification | Notes |
|-----------|--------------|-------|
| CPU | Intel i9-13900KF (24-core/32-thread) | Sufficient, no bottleneck |
| RAM | 64GB DDR5 | Sufficient for model offload |
| GPU | NVIDIA RTX 4090 24GB | **Core constraint**, determines model selection |
| Storage | NVMe SSD | Model loading < 30s |

## Installation

```bash
# Clone repository
git clone <repository-url>
cd voice-agent

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -e .

# Install dev dependencies
pip install -e ".[dev]"
```

## Quick Start

1. **Configure the system**:

```bash
# Copy example config
cp config.example.yaml ~/.voice-agent/config.yaml

# Edit configuration
vim ~/.voice-agent/config.yaml
```

2. **Start vLLM server** (in separate terminal):

```bash
vllm serve Qwen/Qwen3-Omni-7B \
  --port 8901 \
  --gpu-memory-utilization 0.85 \
  --quantization awq \
  --kv-cache-dtype fp8
```

3. **Run Voice Agent**:

```bash
voice-agent
```

## Architecture

The system follows a layered architecture:

```
┌─────────────────────────────────────────────────────────────┐
│                    Voice Agent System                       │
├─────────────────────────────────────────────────────────────┤
│  Audio Layer │ Core Layer │ Memory Layer │ Tools Layer     │
│  ────────────┼────────────┼──────────────┼─────────────     │
│  AudioIn/Out │ Orchestr.  │ Context Mgr  │ Tool Registry  │
│  VAD         │ Router     │ Storage      │ Sandbox        │
│              │ Thinker    │ Compressor   │ Executor       │
└─────────────────────────────────────────────────────────────┘
                    Infrastructure Layer
              (Config, Logger, Monitor, Events)
```

## Development

### Run Tests

```bash
# Run all tests
pytest

# Run unit tests only
pytest -m unit

# Run with coverage
pytest --cov=voice_agent --cov-report=html
```

### Code Quality

```bash
# Format code
black .

# Lint code
ruff check .

# Type checking
mypy voice_agent
```

## Configuration

Configuration file: `~/.voice-agent/config.yaml`

Key configuration sections:
- **Audio**: Sample rate, VAD threshold, silence detection
- **Model**: vLLM URL, context limits, temperature
- **Memory**: Storage path, compression thresholds
- **Router**: Confidence threshold, daily budget, Claude API settings

## License

MIT

## Contributing

Contributions welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) for details.
