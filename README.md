# NovaMart AI E-Commerce

A complete responsive demo e-commerce website using FastAPI, Vanilla JavaScript, local JSON products, and the official Google Gen AI SDK. The catalogue is dummy data and is not a real offer.

## Technology

- HTML5, CSS3 and Vanilla JavaScript
- Python 3.11+
- FastAPI and Pydantic
- Uvicorn
- Google Gen AI Python SDK
- Google Gemini 3.1 Flash-Lite (`gemini-3.1-flash-lite`)
- Local `backend/data/products.json`

## Project structure

```text
ecommerce-ai/
  backend/
    data/products.json
    routes/products.py
    routes/ai.py
    services/product_service.py
    services/gemini_service.py
    utils/rate_limiter.py
  frontend/
    index.html
    css/style.css
    js/app.js
    assets/images/
  tests/
  .env.example
  requirements.txt
```

## Setup

Python 3.11 or newer is recommended.

```powershell
cd "D:\Mangesh\Ai model\ecommerce-ai"
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env` and replace `GEMINI_API_KEY`:

```dotenv
GEMINI_API_KEY=your_real_api_key
GEMINI_MODEL=gemini-3.1-flash-lite
AI_MAX_INPUT_TOKENS=3000
AI_MAX_OUTPUT_TOKENS=500
AI_MAX_HISTORY_MESSAGES=6
AI_MAX_MESSAGE_LENGTH=1000
MAX_CONTEXT_PRODUCTS=8
RATE_LIMIT_PER_MINUTE=10
MAX_CONCURRENT_AI_REQUESTS=3
AI_REQUEST_TIMEOUT=30
FRONTEND_ORIGIN=http://127.0.0.1:5500
MAX_RETRIES=2
```

Never commit `.env`.

## Run

```powershell
.\\.venv\\Scripts\\Activate.ps1
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`. API documentation is at `http://127.0.0.1:8000/api/docs`.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Backend health |
| GET | `/api/products` | Search, category, price filtering and sorting |
| GET | `/api/products/{product_id}` | Product details |
| GET | `/api/products/categories` | Available categories |
| POST | `/api/ai/chat` | Grounded shopping chat |
| POST | `/api/ai/recommend` | Verified catalogue recommendations |
| POST | `/api/ai/compare` | Compare existing catalogue products |

Example chat body:

```json
{"message":"What smartphone has 256GB storage?","history":[]}
```

Example compare body:

```json
{"product_ids":[1,7]}
```

## AI grounding and safety

The backend retrieves only relevant catalogue products before calling Gemini. The model receives no API key and sees only a concise catalogue context. Prompts enforce catalogue-only answers.

Recommendations are validated: only IDs that exist in the retrieved catalogue can be returned. Product records and prices are rendered from the backend catalogue, never from model output. Unsupported price claims are rejected.

The system prompt prohibits fabricated products, prices, stock, specifications, reviews and policies. Missing information produces a catalogue-unavailable response or a structured API error.

## Limits

Environment variables control input length, history length, context size and output tokens. AI requests are limited to 10 per minute per client IP, with a maximum of 3 concurrent requests and a 30-second timeout by default. Temporary failures are retried up to twice with exponential backoff; authentication and invalid-request failures are not retried.

The in-memory limiter resets on process restart and is not suitable for multi-worker or distributed production use.

## Testing

Tests use FastAPI's TestClient and mock Gemini responses. No real Gemini API call is required.

```powershell
.\\.venv\\Scripts\\Activate.ps1
python -m pytest -q
```

## Security and limitations

- Keep `.env` private and never commit API credentials.
- Gemini calls are made only by FastAPI.
- The frontend has no credentials.
- CORS is open for this local demo.
- Cart state is stored in browser `localStorage`; it is not a server-side order system.
- Checkout is a demo action and does not process payments.
- In-memory rate limiting and local JSON storage are suitable for development, not multi-worker production.