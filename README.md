# SkillPath AI (Streamlit edition)

Interview -> career matches -> personal roadmap -> free courses + YouTube -> projects -> portfolio -> mentor chat,
plus a one-click PDF/Word "learning pack" with every course and YouTube link.

## Run on your computer (Windows PowerShell)
```
python -m venv .venv
Set-ExecutionPolicy -Scope Process Bypass
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```
Open `.env` in VS Code, paste your OpenRouter key after `LLM_API_KEY=`, save, then:
```
streamlit run app.py
```
It opens at http://localhost:8501. Restart it after changing `.env`.

## Deploy free on Streamlit Community Cloud
1. Put this folder in its own GitHub repository (`.gitignore` already keeps `.env` and secrets out).
2. share.streamlit.io -> sign in with GitHub -> New app -> pick the repository, branch `main`, main file `app.py`.
3. Advanced settings -> Secrets -> paste (with your real key):
```
LLM_API_KEY = "your-key"
LLM_BASE_URL = "https://openrouter.ai/api/v1"
LLM_MODEL = "openrouter/free"
```
4. Deploy. Updating later: `git add . && git commit -m "update" && git push`.

## Saving progress
Streamlit forgets everything when the tab is closed. Use **Save my progress** (sidebar) to download a small file and
**Load saved progress** to restore it next time.

## Files
- `app.py` - the Streamlit interface   - `core.py` - AI calls, validation, progress, export glue (no Streamlit inside)
- `exporter.py` - PDF/Word builder      - `resources.json` - curated free courses and YouTube channels (edit to add more)
- `tests/` - `test_core.py`, `test_app_flow.py` (runs app.py through `fake_streamlit.py`), run with `python tests/test_core.py`

## About the links
All courses are free to learn; each says what applies to certificates. Items marked [checked] were verified in
December 2026; the rest are official landing pages that were not re-checked. YouTube topic links are live searches.
