# NotebookLM

Python automation that turns links in `Links.txt` into NotebookLM audio overviews in batch.

## How it works

`notebooklm_infografico.py` reads `Links.txt` and, for each topic, creates a NotebookLM notebook, adds the links as sources and generates one audio per focus line. Each audio is downloaded as an MP3 file to the `audios/` folder.

In `Links.txt`:

- A line starting with `#` starts a new topic.
- The following lines are the links to add as sources for that topic.
- A line starting with `Audio N - Foco:` defines the focus of one audio to generate for the topic.

The script generates short audios in brief format, in English, retries when NotebookLM rate-limits a request, waits between audios and checks authentication with `notebooklm auth check` before starting.

## Files

- `notebooklm_infografico.py` — the automation script.
- `Links.txt` — topics, links and audio focuses.
- `Dockerfile` and `docker-compose.yml` — run the script in a Docker container.
- `requirements.txt` — Python dependencies.
- `renew-auth.bat` — renews the local NotebookLM authentication.
- `.github/workflows/docker-image.yml` — GitHub Actions workflow.
- `auth/` — local authentication files.
