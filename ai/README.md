# NutriLens — AI / LLM Layer

Local LLM inference via Ollama. Model: `llama3.2:3b`.

## Prompt templates

Stored in `ai/prompts/`. Templates are grounded — they receive structured nutrition data and scores as context. The LLM never invents nutrition facts.

## Models

Model configuration and scoring weights are in `ai/models/`.

## Ollama setup

```bash
ollama serve
ollama pull llama3.2:3b
```

## Specification

See `NutriLens_AI_ML_Scoring_Specification_v1.0.pdf`.
