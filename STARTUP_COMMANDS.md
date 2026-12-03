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

## Formats, images and publishing

- **Formats:** pick Article, Essay, LinkedIn post or Newsletter issue in the Studio. Each format sets the structure the writer follows and the checks a draft must pass (`app/core/formats.py`).
- **Images:** every finished piece gets a branded header card (no API needed). To add stock candidates, type visual keywords under *Find stock images*; results come from Openverse with commercial-use licences, and credits are kept with each image. AI covers are off unless `IMAGE_GENERATION_PROVIDER=openai` is set and the OpenAI account has credits.
- **Export:** *Prepare export bundle* downloads a zip with Markdown, standalone HTML, LinkedIn-ready text, the cover image and image credits.
- **Publishing:** approve a draft, then queue it from the *Publish* panel. Add tokens to `.env.local` and restart the stack:
  - `MEDIUM_ACCESS_TOKEN`: Medium integration token. Drafts are the default; review on Medium before making public.
  - `LINKEDIN_ACCESS_TOKEN`: member token with `w_member_social` (and `openid profile`, unless `LINKEDIN_AUTHOR_URN` is set). LinkedIn has no drafts, so the UI asks you to confirm a public post. A long piece posts as a teaser and links to its Medium version if that was published first.
  - `LINKEDIN_API_VERSION` defaults to `202609`; LinkedIn retires old versions after about a year.
