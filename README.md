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


December 2026; the rest are official landing pages that were not re-checked. YouTube topic links are live searches.
