# NutriLens — AI Capability Assessment

## ⚠️ Important: Ollama is Disabled by Default in Production

When `OLLAMA_BASE_URL` is empty (production default), the following AI explanation endpoints are **UNAVAILABLE**:

| Endpoint | Method | Behavior When Ollama Disabled | Rule-Based Fallback? |
|----------|--------|------------------------------|---------------------|
| `/api/v1/explanations/product` | POST | Returns 422 `OLLAMA_DISABLED` | ❌ No |
| `/api/v1/explanations/ingredient` | POST | Returns 422 `OLLAMA_DISABLED` | ❌ No |
| `/api/v1/explanations/question` | POST | Returns 422 `OLLAMA_DISABLED` | ❌ No |

**No silent fallback is provided.** The code comments state "Fail fast so the caller's exception handler can use the rule-based fallback," but the actual implementation re-raises `ValidationError` instead of falling back. The `except Exception` block (which provides fallback) is only reached for non-`ValidationError` exceptions (e.g., network errors when Ollama is configured but temporarily down).

## ✅ Features That Work WITHOUT Ollama (Rule-Based, Deterministic)

| Feature | Mechanism | Works Without Ollama? |
|---------|-----------|----------------------|
| Nutrition parsing | `NutritionExtractor` — deterministic regex patterns | ✅ Yes |
| Product scoring | `ScoringEngine` — hardcoded thresholds (sugar >22.5g, sodium >400mg, etc.) | ✅ Yes |
| Personalization | `PersonalizationService` — dietary preference/avoid-list/goal checking | ✅ Yes |
| Authentication | JWT + bcrypt | ✅ Yes |
| Scan CRUD | Database operations | ✅ Yes |
| Image OCR | Tesseract OCR | ✅ Yes |
| Health check | Database connectivity check | ✅ Yes |

## Hosted LLM Alternatives (for AI Explanations)

To enable AI explanations, you need a hosted LLM compatible with Ollama's API format (`/api/generate`, `/api/tags`). These are **not integrated** and **no purchases have been made**.

| Provider | Model | Expected Cost | Notes |
|----------|-------|--------------|-------|
| Ollama (self-hosted on Compute Engine/VM) | llama3.2:3b | VM cost only (~$20-50/month) | Requires GPU for good performance |
| Together AI | llama3.1-8b | ~$0.20/million tokens | Pay-per-token, no GPU needed |
| Groq | llama3-8b-8192 | ~$0.59/million tokens | Very fast inference |
| Fireworks AI | llama3.1-8b | ~$0.90/million tokens | Pay-per-token |
| Ollama Cloud (when available) | llama3.2:3b | TBD | Not yet widely available |

**Expected monthly cost for AI explanations (light usage):** ~$5-15/month on pay-per-token providers.

**To enable:** Set `OLLAMA_BASE_URL=https://<your-llm-endpoint>` and `OLLAMA_MODEL=<model-name>` in Render environment variables. The backend must be able to reach the LLM endpoint over HTTPS.
