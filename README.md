# LLM Benchmark Platform

A simple web platform to manage OpenAI-compatible providers and benchmark models.

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Run the application:
   ```bash
   uvicorn app.main:app --reload
   ```

3. Open your browser at `http://127.0.0.1:8000`.

## Features

- **User Auth**: Register and Login.
- **Providers**: Add multiple OpenAI-compatible providers (e.g., OpenAI, DeepSeek, LocalAI).
- **Models**: Add models to each provider.
- **Benchmark**: Send a message to multiple models simultaneously and compare response times.
