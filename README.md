# Restaurant Management AI Agent

This is a small restaurant ordering system I built with LangGraph. You type an order the way you would say it ("2 butter naan"), and the agent works out the dish and quantity, checks the stock, "cooks" it and "serves" it. There is a simple web page on top, so you don't need the terminal to use it.

## Live Demo

**[Try the Restaurant Management AI Agent](https://restaurant-management-ai-agent.onrender.com)**

> Hosted on Render's free plan, so the first load may take a minute if the app has been idle.

## What it does

- Shows a menu with prices and how many portions are left
- Reads your order using a model hosted on Groq (`openai/gpt-oss-120b`)
- If there isn't enough stock, lets you take what's available, order something else, or cancel
- Shows the order moving through cooking and serving

One order covers one dish. I kept it that way on purpose to keep the flow simple.

## How the agent works

The graph has these steps:

1. **extract_order** reads the dish and quantity from your message.
2. **order_confirm** checks the menu: available, partly available or not available.
3. **order_resolution** pauses and waits for your decision if the full order can't be met.
4. **cook** succeeds 60% of the time.
5. **serve** also succeeds 60% of the time.
6. **final_result** says whether the order was completed, and puts stock back if it wasn't.

Cooking and serving fail randomly to imitate a real kitchen, so don't be surprised if an order doesn't go through.

Retry limits: 3 order attempts, 2 for cooking and 2 for serving. These are total tries, so 2 means one retry. Cooking again after a failed serve also uses up a cooking retry.

## Project files

| File | What's in it |
|---|---|
| `main.py` | The LangGraph agent, also usable from the terminal |
| `server.py` | The FastAPI server |
| `static/index.html` | The web page |
| `menu.py` | Dishes, prices and stock |
| `test_scenarios.py` | Three test cases for the retry rules |

## Run it on your computer

You need a Groq API key from https://console.groq.com/keys and Python 3.14 (uv will download it for you).

```
uv sync
cp .env.example .env    # or just create .env yourself
uv run uvicorn server:app --reload
```

The `.env` file needs one line: `GROQ_API_KEY=your_key`. Then open http://127.0.0.1:8000.

If you prefer pip, create a virtual environment, run `pip install -r requirements.txt`, then `uvicorn server:app --reload`.

To run the tests (no API key needed): `uv run test_scenarios.py`

## Deploy on Render

1. Push the project to GitHub.
2. On Render, choose New > Web Service and connect the repository.
3. Set the runtime to Python 3.
4. Build command: `pip install -r requirements.txt`
5. Start command: `uvicorn server:app --host 0.0.0.0 --port $PORT`
6. Pick the Free instance type.
7. Add environment variables `GROQ_API_KEY` (your key) and `PYTHON_VERSION` (`3.14.3`).

## Things to know

- Stock and paused orders live in memory. They reset whenever the server restarts.
- Run a single server process, otherwise each one keeps its own stock.
- There's no login, so anyone with the link can place orders using your Groq quota.
- On Render's free plan the app sleeps after 15 minutes of no traffic, and the next visit takes about a minute.
