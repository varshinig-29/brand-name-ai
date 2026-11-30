# Brand Name AI

Brand Name AI is a beginner-friendly college mini-project that helps a founder explore business name ideas. Enter a category and short business description, add optional keywords and an audience, and generate 5–10 suggestions with a meaning, description, and fit note for each.

The app uses Flask for its backend, SQLite for favourites, and an OpenAI-compatible generative AI API when an API key is configured. Without a key, the app clearly switches to a local demo mode so the rest of the website can still be explored.

> Generated suggestions are brainstorming ideas. The app does not check trademarks, company registries, or domain availability, and it does not guarantee that a name is legally available.

## Project objectives

- Build a working web application using HTML, CSS, JavaScript, Python Flask, and SQLite.
- Collect enough business context to generate more relevant names.
- Keep the AI API key on the server in an environment file.
- Show a clear demo mode if no API key is configured.
- Let users copy, save, view, and remove favourite suggestions.
- Prevent duplicate suggestions in a single generation and duplicate saved names.

## Features

- Categories: Clothing, Restaurant, Technology, Education, Beauty, Healthcare, Electronics, Sports, and Other.
- Business description, optional comma-separated keywords, target audience, style (Modern, Classic, Premium, or Creative), and result count (5, 6, 8, or 10).
- Structured results with brand name, meaning, short description, and why it suits the business.
- AI mode through an API key, or visibly labelled local demo mode when no key is set.
- Duplicate removal that ignores capitalization, spaces, and punctuation.
- SQLite favourites that remain saved after restarting Flask.
- Copy and delete controls, responsive layout, form validation, and clear connection/API error messages.

## Technologies

- HTML5, CSS3, and vanilla JavaScript
- Python 3.10 or later
- Flask
- SQLite (Python standard library)
- `python-dotenv` for local environment variable loading
- OpenAI-compatible Chat Completions endpoint (configurable)

## Project structure

```text
brand-name-ai/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── database/                 # SQLite file is created on first run (not committed)
├── tests/
│   └── test_app.py
├── templates/
│   └── index.html
└── static/
    ├── css/styles.css
    └── js/app.js
```

## Installation

1. Install Python 3.10 or later.
2. Open a terminal in the `brand-name-ai` project folder.
3. Create and activate a virtual environment.

   **Windows PowerShell**

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS / Linux**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

4. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

5. Copy `.env.example` to `.env`. You can skip the AI configuration to use demo mode.

   **Windows PowerShell**

   ```powershell
   Copy-Item .env.example .env
   ```

   **macOS / Linux**

   ```bash
   cp .env.example .env
   ```

## Configure the AI API key

Edit `.env` and set:

```dotenv
AI_API_KEY=your_api_key_here
AI_API_URL=https://api.openai.com/v1/chat/completions
AI_MODEL=gpt-4o-mini
```

The default URL and model are suitable for an OpenAI-compatible Chat Completions API. If you use another compatible provider, set `AI_API_URL` and `AI_MODEL` to that provider's values. Keep `.env` private; `.gitignore` excludes it from Git.

When `AI_API_KEY` is blank or missing, the app shows **Demo mode** and returns local sample ideas. If an API key is configured but the service cannot be reached or returns an error, the app shows an error instead of pretending the results came from AI.

## Run the project

From the project folder, with the virtual environment activated:

```bash
python app.py
```

Then open [http://127.0.0.1:5000](http://127.0.0.1:5000). The SQLite file is created automatically at `database/brand_names.db`.

For local development only, set `FLASK_DEBUG=true` in `.env` and restart the app. Do not enable Flask debug mode on a public deployment.

## Screenshots

The homepage includes the naming form, generated idea cards, and saved-name shortlist. To add a screenshot for a report or GitHub README, run the project, capture the browser window, and save the image as `screenshots/homepage.png`; then embed it here:

```markdown
![Brand Name AI homepage](screenshots/homepage.png)
```

## API routes

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/` | Render the website |
| `GET` | `/api/status` | Report AI or demo mode |
| `POST` | `/api/generate` | Generate brand name suggestions |
| `GET` | `/api/favorites` | List saved favourites |
| `POST` | `/api/favorites` | Save a favourite |
| `DELETE` | `/api/favorites/<id>` | Remove a favourite |

## Testing

Run the included application checks with:

```bash
python -m unittest discover -s tests -v
```

The checks cover demo generation, category handling, empty form validation, duplicate removal, favourite create/list/delete, persistence across database connections, and AI API error handling. The AI response check uses a mocked response and does not require a paid API key. Copying is a browser control and should be verified in the running website.

## Future improvements

- Add multilingual name generation with careful spelling and pronunciation review.
- Integrate domain availability as an informational check.
- Add links to official trademark search services, while keeping legal review with the user.
- Add user accounts if the project needs separate favourites for multiple people.

These are future ideas; this mini-project does not currently claim trademark or domain availability.


## Publish a demo on Render

The repository includes a `render.yaml` Blueprint for deploying this Flask app as a public Render web service. Connect Render to the GitHub repository, create a new Blueprint from `render.yaml`, and use the free plan. The app starts in Demo mode unless `AI_API_KEY` is added as a secret in the Render dashboard. Do not upload `.env` or commit API keys.

**Free-tier limits:** Render free services sleep after 15 minutes without traffic and can take about a minute to wake. Free web services have an ephemeral filesystem, so SQLite favourites can be lost when the service sleeps, restarts, or redeploys. A persistent disk requires paid compute. Keep this deployment as a demo; use persistent storage before relying on saved favourites.
