"""SkillPath AI core logic (no Streamlit): AI calls, validation, progress tracking, resources, export."""
import os, re, json, time, datetime
from pathlib import Path
import requests
import exporter

BASE = Path(__file__).parent
SUBJ = ["python", "math", "data", "sql", "ml", "dl", "genai", "web", "cs", "security", "tools"]
QS = ["Hi! I'm your AI career mentor. Let's start simple: what's your educational background?",
      "Which subjects or fields interest you most? (for example AI, web development, data science, cybersecurity)",
      "What skills do you already have, and what's your programming experience?",
      "What's your ultimate career goal?",
      "How many hours can you study each day, and what's your current level: beginner, intermediate or advanced?",
      "Last one: do you prefer theory or hands-on projects? Anything else I should know?"]
PORTFOLIO = ["Personal introduction", "Skills & technologies", "Completed projects", "GitHub profile", "README files written",
             "Certificates", "Education", "Resume", "Contact information", "Personal website"]
INCLUDE = ("roadmap", "courses", "videos", "projects", "portfolio")
CERT = {"free": "Free certificate or badge available", "paid": "Certificate costs extra", "none": "No certificate", "check": "Check the site for certificates"}
MAX_CALLS = 80  # AI calls allowed per browser session


class AIError(Exception):
    pass


def load_env():
    f = BASE / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1); os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def cfg(k, d=""): return os.environ.get(k, d)


# ---------------------------------------------------------------- cleaning / validation
def _s(x, n=600): return re.sub(r"\s+", " ", re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(x if x is not None else ""))).strip()[:n]
def _l(x, n=12, m=200): return [t for t in (_s(i, m) for i in x[:n] if isinstance(i, (str, int, float)) and not isinstance(i, bool)) if t] if isinstance(x, list) else []


def guess_subjects(text):
    t = text.lower(); out = []
    for pat, subs in ((r"\b(ml|ai|nlp)\b|machine|data scien|deep learn|computer vision|neural", ["python", "math", "data", "ml"]),
                      (r"\bweb\b|front.?end|back.?end|full.?stack|javascript|\bhtml\b|\bcss\b", ["web", "tools"]),
                      (r"secur|hack|pentest|cyber|forensic", ["security", "cs", "tools"]),
                      (r"data analy|\bsql\b|business intelligence|\bbi\b", ["data", "sql", "python"])):
        if re.search(pat, t): out += [x for x in subs if x not in out]
    return out or ["python", "cs", "tools"]


def clean_profile(p):
    p = p if isinstance(p, dict) else {}
    return {"name": _s(p.get("name"), 40), "summary": _s(p.get("summary"), 500), "level": _s(p.get("level"), 40),
            "hoursPerDay": _s(p.get("hoursPerDay"), 20), "style": _s(p.get("style"), 60), "interests": _l(p.get("interests"), 8, 60)}


def clean_career(c):
    if not isinstance(c, dict) or not _s(c.get("title"), 100): return None
    subs = [x for x in _l(c.get("subjects"), 8, 30) if x in SUBJ] or guess_subjects(_s(c.get("title")) + " " + " ".join(_l(c.get("skills"))))
    return {"title": _s(c["title"], 100), "overview": _s(c.get("overview"), 600), "why": _s(c.get("why"), 600), "skills": _l(c.get("skills"), 10, 60),
            "prerequisites": _s(c.get("prerequisites"), 300), "languages": _l(c.get("languages"), 8, 40), "tools": _l(c.get("tools"), 10, 40),
            "difficulty": _s(c.get("difficulty"), 40), "duration": _s(c.get("duration"), 60), "progression": _s(c.get("progression"), 300), "subjects": subs[:5]}


def clean_careers(lst): return [c for c in (clean_career(x) for x in (lst[:6] if isinstance(lst, list) else [])) if c]


def clean_roadmap(r):
    stages = []
    for s in (r.get("stages") if isinstance(r, dict) and isinstance(r.get("stages"), list) else [])[:10]:
        if not isinstance(s, dict): continue
        topics = _l(s.get("topics"), 10, 120)
        if not topics or not _s(s.get("name"), 120): continue
        sub = _s(s.get("subject"), 30)
        stages.append({"name": _s(s["name"], 120), "subject": sub if sub in SUBJ else guess_subjects(_s(s["name"]))[0], "duration": _s(s.get("duration"), 60) or "flexible",
                       "prerequisites": _s(s.get("prerequisites"), 200) or "none", "objectives": _l(s.get("objectives"), 6, 200), "topics": topics, "exercises": _l(s.get("exercises"), 5, 200)})
    return {"stages": stages} if stages else None


def clean_projects(lst):
    out = []
    for p in (lst[:8] if isinstance(lst, list) else []):
        if isinstance(p, dict) and _s(p.get("title"), 120):
            out.append({"title": _s(p["title"], 120), "description": _s(p.get("description"), 500), "difficulty": _s(p.get("difficulty"), 30), "skills": _l(p.get("skills"), 8, 40),
                        "tools": _l(p.get("tools"), 8, 40), "steps": _l(p.get("steps"), 8, 250), "datasets": _s(p.get("datasets"), 250), "output": _s(p.get("output"), 250),
                        "github": _s(p.get("github"), 250), "tips": _s(p.get("tips"), 250)})
    return out


# ---------------------------------------------------------------- AI
def llm(messages, as_json=False):
    key = cfg("LLM_API_KEY")
    if not key or key.startswith("PASTE_"): raise AIError("AI is not configured yet. Add LLM_API_KEY (see the README).")
    url = cfg("LLM_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/") + "/chat/completions"
    payload = {"model": cfg("LLM_MODEL", "openrouter/free"), "messages": messages}
    if as_json: payload["response_format"] = {"type": "json_object"}
    hdr = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    r = None
    for attempt in range(3):
        try:
            r = requests.post(url, headers=hdr, json=payload, timeout=120)
            if as_json and "response_format" in payload and r.status_code in (400, 404, 422):  # some models reject JSON mode
                payload.pop("response_format", None); r = requests.post(url, headers=hdr, json=payload, timeout=120)
        except requests.RequestException:
            if attempt == 2: raise AIError("Could not reach the AI service. Check your internet connection.")
            time.sleep(2); continue
        if r.status_code in (429, 502, 503) and attempt < 2: time.sleep(2.5); continue
        break
    if r.status_code != 200:
        try: why = r.json()["error"]["message"][:240]
        except Exception: why = r.text[:240]
        raise AIError(f"AI service error ({r.status_code}): {why}")
    try: return r.json()["choices"][0]["message"]["content"] or ""
    except Exception: raise AIError("The AI service returned an unexpected answer. Please try again.")


def parse_json(text):
    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    for cand in (t, t[t.find("{"):t.rfind("}") + 1] if "{" in t else ""):
        try:
            v = json.loads(cand)
            if isinstance(v, dict): return v
        except ValueError: pass
    return None


def ai_json(prompt):
    for _ in range(2):
        v = parse_json(llm([{"role": "user", "content": prompt + "\nReturn ONLY valid JSON, no markdown."}], True))
        if v is not None: return v
    raise AIError("The AI returned an unreadable answer. Please try again.")


def analyze(answers):
    qa = "\n".join(f"Q: {QS[i]}\nA: {a}" for i, a in enumerate(answers))
    r = ai_json("Analyze this learner interview and recommend 4 suitable careers.\n" + qa +
                '\nJSON: {"profile":{"name":"first name or empty","summary":"2 sentences","level":"","hoursPerDay":0,"style":"","interests":[]},"careers":[{"title","overview","why":"tie to their answers","skills":[],"prerequisites","languages":[],"tools":[],"difficulty","duration","progression","subjects":[3 to 5 values chosen ONLY from: ' + ", ".join(SUBJ) + ']}]}')
    careers = clean_careers(r.get("careers"))
    if not careers: raise AIError("The AI answer was incomplete. Please try again.")
    return clean_profile(r.get("profile")), careers


def build_roadmap(profile, career):
    r = ai_json(f'Create a personalized learning roadmap for "{career["title"]}". Learner: {json.dumps(profile)}. Skip or shorten stages they already know. 5-7 stages. Each stage\'s "subject" must be one of {",".join(SUBJ)}. '
                'JSON: {"stages":[{"name","subject","duration","prerequisites","objectives":[3-4],"topics":[4-6 short],"exercises":[2-3]}]}')
    rm = clean_roadmap(r)
    if not rm: raise AIError("The AI answer was incomplete. Please try again.")
    return rm


def context(S):
    done = [t for k, t in topic_map(S).items() if S["done"].get(k)]
    return f"Learner profile: {json.dumps(S.get('profile'))}. Career: {(S.get('career') or {}).get('title')}. Completed topics: {', '.join(done) or 'none'}. Next topic: {next_topic(S)}."


def gen_projects(S):
    r = ai_json(context(S) + "\nRecommend 6 projects (2 beginner, 2 intermediate, 2 advanced) matched to the learner's actual progress. "
                'JSON: {"projects":[{"title","description","difficulty","skills":[],"tools":[],"steps":[5-7 strings],"datasets","output","github","tips"}]}')
    p = clean_projects(r.get("projects"))
    if not p: raise AIError("The AI answer was incomplete. Please try again.")
    return p


def write_portfolio(name, details):
    r = ai_json(f'Write a professional portfolio description (3-4 sentences) and a concise README in markdown for project "{_s(name, 100)}": {_s(details, 1500)}. JSON: {{"description":"","readme":""}}')
    d, rd = _s(r.get("description"), 1200), str(r.get("readme") or "")[:4000]
    if not d: raise AIError("The AI answer was incomplete. Please try again.")
    return d + "\n\n" + rd


def mentor_reply(S, text):
    hist = [{"role": "user" if m["r"] == "user" else "assistant", "content": m["c"]} for m in S["chat"][-10:]]
    msgs = [{"role": "user", "content": "You are SkillPath AI, a friendly, concise learning and career mentor. " + context(S) + " Conversation follows; answer the last user message."},
            {"role": "assistant", "content": "Understood."}] + hist + [{"role": "user", "content": text}]
    return llm(msgs).strip() or "Sorry, I had no answer. Please try again."


# ---------------------------------------------------------------- progress / resources
def new_state():
    return {"a": [], "profile": None, "careers": [], "career": None, "rm": None, "done": {}, "log": [], "goal": 2, "proj": None, "pf": {}, "chat": [],
            "pOut": "", "fmt": "pdf", "inc": {k: True for k in INCLUDE}, "gen": 0, "err": "", "calls": 0}


def topic_map(S):
    return {f"s{i}t{j}": t for i, s in enumerate((S.get("rm") or {}).get("stages", [])) for j, t in enumerate(s["topics"])}


def pct(S):
    k = list(topic_map(S)); return round(100 * sum(bool(S["done"].get(x)) for x in k) / len(k)) if k else 0


def next_topic(S):
    for k, t in topic_map(S).items():
        if not S["done"].get(k): return t
    return ""


def today(): return datetime.date.today().isoformat()


def week_counts(S, ref=None):
    ref = ref or datetime.date.today(); days = [ref - datetime.timedelta(days=i) for i in range(6, -1, -1)]
    return [d.strftime("%a") for d in days], [sum(1 for x in S["log"] if x == d.isoformat()) for d in days]


def set_done(S, key, val):
    S["done"][key] = bool(val)
    if val: S["log"].append(today())
    elif today() in S["log"]: S["log"].reverse(); S["log"].remove(today()); S["log"].reverse()


def courses_for(subs): return [c for c in exporter.resources()["courses"] if c["subject"] in subs]
def videos_for(subs): return [v for v in exporter.resources()["videos"] if any(s in subs for s in v["subjects"])]
yt = exporter.yt_search


def career_subjects(S):
    if S.get("career"): return list(S["career"]["subjects"])
    return list(dict.fromkeys(s for c in S.get("careers", []) for s in c["subjects"]))


def save_progress(S):
    keep = {k: v for k, v in S.items() if k not in ("err", "calls")}
    return json.dumps({"app": "skillpath", "v": 1, "saved": today(), "state": keep}, indent=1).encode("utf-8")


def load_progress(raw):
    if len(raw) > 2_000_000: raise ValueError("That file is too large to be a SkillPath progress file.")
    try: d = json.loads(raw.decode("utf-8-sig"))
    except Exception: raise ValueError("That is not a valid SkillPath progress file.")
    if not isinstance(d, dict) or d.get("app") != "skillpath" or not isinstance(d.get("state"), dict): raise ValueError("That is not a SkillPath progress file.")
    o, S = d["state"], new_state()
    S["a"] = _l(o.get("a"), 6, 1500)
    S["profile"] = clean_profile(o["profile"]) if isinstance(o.get("profile"), dict) else None
    S["careers"] = clean_careers(o.get("careers")); c = clean_career(o.get("career"))
    S["career"] = c if c and S["careers"] else None
    S["rm"] = clean_roadmap(o.get("rm")) if S["career"] else None
    S["proj"] = clean_projects(o.get("proj")) or None
    tm = topic_map(S); S["done"] = {k: True for k, v in (o.get("done") or {}).items() if v and k in tm} if isinstance(o.get("done"), dict) else {}
    S["log"] = [x for x in (o.get("log") or []) if isinstance(x, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", x)][-2000:] if isinstance(o.get("log"), list) else []
    S["pf"] = {k: True for k, v in (o.get("pf") or {}).items() if v and k in PORTFOLIO} if isinstance(o.get("pf"), dict) else {}
    S["chat"] = [{"r": "user" if m.get("r") == "user" else "assistant", "c": _s(m.get("c"), 4000)} for m in (o.get("chat") or [])[-40:] if isinstance(m, dict) and _s(m.get("c"))] if isinstance(o.get("chat"), list) else []
    try: S["goal"] = min(12, max(1, int(o.get("goal", 2))))
    except Exception: pass
    S["pOut"] = str(o.get("pOut") or "")[:6000]
    return S


def export_bytes(S, fmt, inc):
    state = {k: S.get(k) for k in ("profile", "career", "careers", "rm", "proj", "pf", "done")}
    return exporter.make(fmt, state, inc)
