# Run Hemist locally

Docker Desktop must be running. From the project directory, start the complete local stack:

```bash
cd /Users/a/Documents/Hemist
docker compose --env-file .env --env-file .env.local -p hemist-preview up -d --build
```

`.env` contains provider keys; `.env.local` contains local runtime secrets and is ignored by Git. Keep both files private.

Open the app at [http://localhost:8501](http://localhost:8501). Sign in with the local admin credentials configured in `.env.local`. The API is at [http://localhost:8000](http://localhost:8000), with interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs).

Check service status and recent logs:

```bash
docker compose --env-file .env --env-file .env.local -p hemist-preview ps
docker compose --env-file .env --env-file .env.local -p hemist-preview logs -f ai_agents frontend
```

Stop the stack while preserving the database and saved voice profile:

```bash
docker compose --env-file .env --env-file .env.local -p hemist-preview down
```

The app stores its local voice profile in a persistent Docker volume, so rebuilding containers does not erase it.
