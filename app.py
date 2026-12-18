"""SkillPath AI (Streamlit edition). Run: streamlit run app.py"""
import os, re, json, html
import streamlit as st
import pandas as pd
import core

st.set_page_config(page_title="SkillPath AI", page_icon="🧭", layout="wide", initial_sidebar_state="expanded")
core.load_env()
try:  # Streamlit Cloud secrets -> environment variables
    for _k in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        if _k in st.secrets: os.environ.setdefault(_k, str(st.secrets[_k]))
except Exception:
    pass

PAGES = ["Dashboard", "Interview", "Careers", "Roadmap", "Courses", "Projects", "Portfolio", "Mentor", "Download"]
ICON = {"Dashboard": "🏠", "Interview": "💬", "Careers": "🎯", "Roadmap": "🗺️", "Courses": "📚", "Projects": "🛠️", "Portfolio": "💼", "Mentor": "🤖", "Download": "⬇️"}

CSS = """<style>
.block-container{padding-top:2.2rem;max-width:1100px}
.hero{background:linear-gradient(120deg,#1a1f6b,#5b3fd6 60%,#3b82f6);color:#fff;padding:28px 30px;border-radius:20px;margin-bottom:18px}
.hero h1{color:#fff;margin:0 0 6px;font-size:2rem;padding:0}.hero p{color:#dfe3ff;margin:0;max-width:640px}
.steps{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 14px}
.step{flex:1;min-width:84px;text-align:center;font-size:.8rem;opacity:.6}
.step b{display:grid;place-items:center;width:34px;height:34px;margin:0 auto 6px;border-radius:50%;border:2px solid rgba(128,128,128,.45)}
.step.done{opacity:1}.step.done b{background:#12a36b;border-color:#12a36b;color:#fff}
.step.cur{opacity:1;font-weight:600}.step.cur b{border-color:#6d4aff;color:#6d4aff;box-shadow:0 0 0 4px rgba(109,74,255,.18)}
.tag{display:inline-block;border:1px solid rgba(128,128,128,.38);border-radius:99px;padding:1px 10px;font-size:.75rem;margin:2px 4px 2px 0;opacity:.9}
.free{color:#12a36b;font-weight:600;font-size:.85rem}
.logo{font-size:1.25rem;font-weight:700;margin-bottom:.4rem}
</style>"""


def E(x): return html.escape(str(x if x is not None else ""))
def MD(x): return re.sub(r"([\\`*_{}\[\]()#+!|<>~$])", r"\\\1", str(x if x is not None else ""))   # escape markdown in AI text
def tags(items): return "".join(f'<span class="tag">{E(i)}</span>' for i in items)


# ------------------------------------------------------------------ state
if "S" not in st.session_state: st.session_state.S = core.new_state()
if "page" not in st.session_state: st.session_state.page = "Dashboard"
S = st.session_state.S
st.markdown(CSS, unsafe_allow_html=True)


def goto(p): st.session_state["page"] = p
def queue(*a): st.session_state["act"] = a


def tick(k, wk):
    core.set_done(st.session_state.S, k, st.session_state.get(wk))


def set_goal():
    try: st.session_state.S["goal"] = min(12, max(1, int(st.session_state.get("goal_in", 2))))
    except Exception: pass


def set_inc(k):
    st.session_state.S["inc"][k] = bool(st.session_state.get("inc_" + k))


def set_pf(x, wk): st.session_state.S["pf"][x] = bool(st.session_state.get(wk))


def set_fmt(): st.session_state.S["fmt"] = st.session_state.get("fmt_in", "pdf")


def queue_portfolio(): queue("portfolio", st.session_state.get("pf_name", ""), st.session_state.get("pf_desc", ""))


def reset_all():
    gen = st.session_state.S.get("gen", 0) + 1
    st.session_state.S = core.new_state(); st.session_state.S["gen"] = gen
    st.session_state.page = "Dashboard"; st.session_state["confirm_reset"] = False


# ------------------------------------------------------------------ AI actions (run before widgets are created, so they may change the page)
def run_action(act):
    kind = act[0]
    if S["calls"] >= core.MAX_CALLS:
        S["err"] = "You have used the AI call limit for this session. Save your progress, refresh the page, and load it again."; return
    S["err"] = ""
    try:
        if kind == "analyze":
            with st.spinner("Analysing your answers…"): S["calls"] += 1; profile, careers = core.analyze(S["a"])
            S.update(profile=profile, careers=careers, career=None, rm=None, done={}, proj=None, gen=S["gen"] + 1); st.session_state.page = "Careers"
        elif kind == "pick":
            c = S["careers"][act[1]]
            with st.spinner("Building your personalised roadmap…"): S["calls"] += 1; rm = core.build_roadmap(S["profile"], c)
            S.update(career=c, rm=rm, done={}, proj=None, gen=S["gen"] + 1); st.session_state.page = "Roadmap"
        elif kind == "projects":
            with st.spinner("Creating project ideas for you…"): S["calls"] += 1; S["proj"] = core.gen_projects(S)
        elif kind == "portfolio":
            if not act[1].strip() or not act[2].strip(): S["err"] = "Enter a project name and a few details."; return
            with st.spinner("Writing…"): S["calls"] += 1; S["pOut"] = core.write_portfolio(act[1], act[2])
    except core.AIError as e:
        S["err"] = str(e)
        if kind == "analyze" and S["a"]: S["a"].pop()
    except Exception as e:  # never show a raw traceback to the learner
        S["err"] = "Something went wrong: " + str(e)[:200]
        if kind == "analyze" and S["a"]: S["a"].pop()


_act = st.session_state.pop("act", None)
if _act: run_action(_act)


def show_err():
    if S.get("err"): st.error(S["err"]); S["err"] = ""


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown('<div class="logo">🧭 SkillPath AI</div>', unsafe_allow_html=True)
    st.radio("Go to", PAGES, key="page", format_func=lambda p: f"{ICON[p]}  {p}", label_visibility="collapsed")
    st.divider()
    if S["career"]:
        st.caption(f"**{S['career']['title']}**"); st.progress(core.pct(S) / 100, text=f"Roadmap {core.pct(S)}%")
    st.download_button("💾 Save my progress", core.save_progress(S), file_name="skillpath-progress.json", mime="application/json", key="save_btn", use_container_width=True)
    up = st.file_uploader("Load saved progress", type=["json"], key=f"up{st.session_state.get('upn', 0)}")
    if up is not None:
        try:
            new = core.load_progress(up.getvalue()); new["gen"] = S["gen"] + 1
            st.session_state.S = new; st.session_state.upn = st.session_state.get("upn", 0) + 1; st.session_state["flash"] = "Progress loaded."; st.rerun()
        except ValueError as e:
            st.error(str(e))
    st.caption("Streamlit forgets data when you close the tab, so save your progress file and load it next time.")
    if st.session_state.get("confirm_reset"):
        st.warning("Delete everything and start over?")
        st.button("Yes, delete it", on_click=reset_all, key="reset_yes", use_container_width=True)
        st.button("Cancel", on_click=lambda: st.session_state.update(confirm_reset=False), key="reset_no", use_container_width=True)
    else:
        st.button("Start over", on_click=lambda: st.session_state.update(confirm_reset=True), key="reset_ask", use_container_width=True)

_flash = st.session_state.pop("flash", None)
if _flash: st.success(_flash)


# ------------------------------------------------------------------ shared pieces
def course_card(c):
    with st.container(border=True):
        st.markdown(f'<span class="tag">{E(c["platform"])}</span><span class="tag">{E(c["level"])}</span>', unsafe_allow_html=True)
        st.markdown(f"**{MD(c['title'])}**"); st.write(c["desc"]); st.caption(f"⏱ {c['duration']} · {c['instructor']}")
        st.markdown(f'<span class="free">✔ Free to learn</span> · {E(core.CERT.get(c["cert"], ""))}', unsafe_allow_html=True)
        if c.get("note"): st.caption(c["note"])
        st.link_button("Open course ↗", c["url"])


def course_lines(cs): return "\n".join(f"- [{MD(c['title'])}]({c['url']}) · {MD(c['platform'])} · {MD(c['duration'])} · {MD(c['level'])}" for c in cs)
def video_lines(vs): return "\n".join(f"- ▶ [{MD(v['title'])}]({v['url']}) · {MD(v['desc'])}" for v in vs)


def download_cta(key):
    st.button("⬇ Download learning pack", type="primary", on_click=goto, args=("Download",), key=key)


def steps():
    return [("Interview", bool(S["profile"])), ("Careers", bool(S["career"])), ("Roadmap", bool(S["rm"])), ("Learn", core.pct(S) > 0),
            ("Projects", bool(S["proj"])), ("Portfolio", any(S["pf"].values()))]


# ------------------------------------------------------------------ pages
def page_dashboard():
    nm = f", {E(S['profile']['name'])}" if S["profile"] and S["profile"].get("name") else ""
    if not S["profile"]:
        h, p, cta = "Welcome to SkillPath AI", "Answer 6 quick questions. Your AI mentor will find the right career for you, build a roadmap, and collect free courses and YouTube videos in one place.", ("Start the AI interview →", "Interview")
    elif not S["career"]:
        h, p, cta = "Welcome back" + nm, "Your career matches are ready. Pick the one you like best and I'll build your roadmap.", ("See my careers →", "Careers")
    else:
        nt = core.next_topic(S)
        h = "Welcome back" + nm
        p = f"Next up: {E(nt)}. You are {core.pct(S)}% through your {E(S['career']['title'])} roadmap." if nt else f"Your {E(S['career']['title'])} roadmap is complete. Time to build projects!"
        cta = ("Continue learning →", "Roadmap")
    st.markdown(f'<div class="hero"><h1>{h}</h1><p>{p}</p></div>', unsafe_allow_html=True)
    c1, c2, _ = st.columns([1, 1, 2])
    c1.button(cta[0], type="primary", on_click=goto, args=(cta[1],), key="cta_main")
    if S["profile"]: c2.button("⬇ Download pack", on_click=goto, args=("Download",), key="cta_dl")
    st.markdown("##### Your journey")
    cur = next((i for i, x in enumerate(steps()) if not x[1]), -1)
    st.markdown('<div class="steps">' + "".join(f'<div class="step {"done" if d else "cur" if i == cur else ""}"><b>{"✓" if d else i + 1}</b>{n}</div>' for i, (n, d) in enumerate(steps())) + "</div>", unsafe_allow_html=True)
    if S["profile"]:
        done = sum(1 for v in S["done"].values() if v); total = len(core.topic_map(S))
        m = st.columns(4)
        m[0].metric("Career", S["career"]["title"] if S["career"] else "Not chosen")
        m[1].metric("Roadmap progress", f"{core.pct(S)}%")
        m[2].metric("Topics done", f"{done}/{total}" if total else "0")
        m[3].number_input("Daily study goal (hours)", 1, 12, value=int(S["goal"]), key="goal_in", on_change=set_goal)
        days, counts = core.week_counts(S)
        st.markdown("##### This week")
        st.bar_chart(pd.DataFrame({"Topics completed": counts}, index=days), height=220)


def page_interview():
    n = len(S["a"]); st.subheader("AI interview")
    st.progress(min(n / len(core.QS), 1.0), text=f"Question {min(n + 1, len(core.QS))} of {len(core.QS)}" if n < len(core.QS) else "All done!")
    show_err()
    for i, a in enumerate(S["a"]):
        with st.chat_message("assistant"): st.markdown(MD(core.QS[i]))
        with st.chat_message("user"): st.markdown(MD(a))
    if n < len(core.QS):
        with st.chat_message("assistant"): st.markdown(MD(core.QS[n]))
        msg = st.chat_input("Type your answer and press Enter…")
        if msg and msg.strip():
            S["a"].append(msg.strip()[:1500])
            if len(S["a"]) == len(core.QS): queue("analyze")
            st.rerun()
    else:
        st.success("Interview complete.")
        st.button("See my careers", type="primary", on_click=goto, args=("Careers",), key="int_careers")
        st.button("Retake interview", on_click=lambda: st.session_state.S.update(a=[], profile=None, careers=[], career=None, rm=None, done={}, proj=None), key="int_redo")


def page_careers():
    if not S["careers"]:
        st.subheader("Careers"); st.info("Complete the AI interview first and your personalised career matches will appear here.")
        st.button("Go to the interview", type="primary", on_click=goto, args=("Interview",), key="car_int"); return
    a, b = st.columns([3, 1]); a.subheader("Your career matches"); a.caption(MD(S["profile"]["summary"]) if S["profile"] else "")
    with b: download_cta("car_dl")
    show_err()
    for i, c in enumerate(S["careers"]):
        with st.container(border=True):
            st.markdown(f"### {MD(c['title'])}" + ("  ✅ selected" if S["career"] and S["career"]["title"] == c["title"] else ""))
            st.markdown(MD(c["overview"])); st.markdown(f"**Why it fits you:** {MD(c['why'])}")
            st.markdown("**Skills:** " + tags(c["skills"]) + "<br>**Languages:** " + tags(c["languages"]) + " **Tools:** " + tags(c["tools"]), unsafe_allow_html=True)
            st.caption(MD(f"Prerequisites: {c['prerequisites']} · Difficulty: {c['difficulty']} · Duration: {c['duration']} · Progression: {c['progression']}"))
            cs, vs = core.courses_for(c["subjects"])[:4], core.videos_for(c["subjects"])[:3]
            if cs or vs:
                with st.expander(f"Free starter resources ({len(cs)} courses, {len(vs)} YouTube)"):
                    st.markdown(course_lines(cs) + "\n" + video_lines(vs))
            st.button("Rebuild my roadmap" if S["career"] and S["career"]["title"] == c["title"] else "Choose this path & build my roadmap", type="primary", on_click=queue, args=("pick", i), key=f"pick{i}")


def page_roadmap():
    if not S["rm"]:
        st.subheader("Roadmap"); st.info("Choose a career and your personalised roadmap will be generated here.")
        st.button("See careers", type="primary", on_click=goto, args=("Careers",), key="rm_car"); return
    a, b = st.columns([3, 1]); a.subheader(f"{S['career']['title']} roadmap"); a.caption(f"{core.pct(S)}% complete · tick topics as you learn")
    with b: download_cta("rm_dl")
    st.progress(core.pct(S) / 100); show_err()
    tm = core.topic_map(S); cur = next((i for i, s in enumerate(S["rm"]["stages"]) if any(not S["done"].get(f"s{i}t{j}") for j in range(len(s["topics"])))), -1)
    for i, s in enumerate(S["rm"]["stages"]):
        d = sum(1 for j in range(len(s["topics"])) if S["done"].get(f"s{i}t{j}"))
        with st.expander(f"Stage {i + 1} · {MD(s['name'])}", expanded=(i == cur)):
            st.caption(MD(f"⏱ {s['duration']} · {d}/{len(s['topics'])} topics · Prerequisites: {s['prerequisites']}"))
            if s["objectives"]: st.markdown("**Objectives**\n" + "\n".join(f"- {MD(o)}" for o in s["objectives"]))
            st.markdown("**Topics**")
            for j, t in enumerate(s["topics"]):
                k = f"s{i}t{j}"; wk = f"t{S['gen']}_{k}"; l, r = st.columns([4, 1])
                l.checkbox(MD(t), value=bool(S["done"].get(k)), key=wk, on_change=tick, args=(k, wk))
                r.markdown(f"[▶ Find videos]({core.yt(t + ' tutorial')})")
            cs, vs = core.courses_for([s["subject"]]), core.videos_for([s["subject"]])
            if cs: st.markdown("**Free courses**\n" + course_lines(cs))
            if vs: st.markdown("**YouTube**\n" + video_lines(vs))
            if s["exercises"]: st.markdown("**Practice exercises**\n" + "\n".join(f"- {MD(x)}" for x in s["exercises"]))
    st.button("Regenerate roadmap", on_click=queue, args=("pick", next((i for i, c in enumerate(S["careers"]) if c["title"] == S["career"]["title"]), 0)), key="rm_regen")


def page_courses():
    a, b = st.columns([3, 1]); a.subheader("Courses & YouTube"); a.caption("Free learning resources, collected for you.")
    with b: download_cta("co_dl")
    res = core.exporter.resources(); labels = res["subjects"]
    t1, t2 = st.tabs(["Free courses", "YouTube"])
    with t1:
        f1, f2, f3, f4 = st.columns(4)
        sub = f1.selectbox("Subject", ["All"] + list(labels), format_func=lambda x: "All subjects" if x == "All" else labels[x], key="f_sub")
        plat = f2.selectbox("Platform", ["All"] + sorted({c["platform"] for c in res["courses"]}), key="f_plat")
        lvl = f3.selectbox("Level", ["All", "Beginner", "Intermediate"], key="f_lvl")
        cert = f4.checkbox("Free certificate only", key="f_cert")
        items = [c for c in res["courses"] if (sub == "All" or c["subject"] == sub) and (plat == "All" or c["platform"] == plat) and (lvl == "All" or c["level"] == lvl) and (not cert or c["cert"] == "free")]
        st.caption(f"{len(items)} courses. All are free to learn; each card says what applies to certificates.")
        cols = st.columns(2)
        for i, c in enumerate(items):
            with cols[i % 2]: course_card(c)
        if not items: st.info("No courses match these filters.")
    with t2:
        sub2 = st.selectbox("Subject", ["All"] + list(labels), format_func=lambda x: "All subjects" if x == "All" else labels[x], key="f_sub2")
        vs = [v for v in res["videos"] if sub2 == "All" or sub2 in v["subjects"]]
        st.caption(f"{len(vs)} YouTube channels and videos. Every roadmap topic also has its own video-search link.")
        st.markdown(video_lines(vs))


def page_projects():
    if not S["career"]:
        st.subheader("Projects"); st.info("Choose a career first so projects can match your path.")
        st.button("See careers", type="primary", on_click=goto, args=("Careers",), key="pr_car"); return
    a, b = st.columns([3, 1]); a.subheader("Project ideas"); a.caption(f"Matched to your career and {core.pct(S)}% roadmap progress.")
    b.button("Refresh ideas" if S["proj"] else "Generate project ideas", type="primary", on_click=queue, args=("projects",), key="pr_gen")
    show_err()
    cols = st.columns(2)
    for i, p in enumerate(S["proj"] or []):
        with cols[i % 2], st.container(border=True):
            st.markdown(f"**{MD(p['title'])}**  <span class='tag'>{E(p['difficulty'])}</span>", unsafe_allow_html=True)
            st.markdown(MD(p["description"])); st.markdown(tags(p["skills"]) + tags(p["tools"]), unsafe_allow_html=True)
            with st.expander("Step-by-step guide"):
                st.markdown("\n".join(f"{n + 1}. {MD(x)}" for n, x in enumerate(p["steps"])))
                st.markdown(f"**Datasets:** {MD(p['datasets'])}  \n**Final output:** {MD(p['output'])}  \n**GitHub:** {MD(p['github'])}  \n**Portfolio tip:** {MD(p['tips'])}")
            st.markdown(f"[▶ Find tutorials on YouTube]({core.yt(p['title'] + ' project tutorial')})")


def page_portfolio():
    n = sum(1 for x in core.PORTFOLIO if S["pf"].get(x)); st.subheader("Portfolio builder")
    st.progress(n / len(core.PORTFOLIO), text=f"{round(100 * n / len(core.PORTFOLIO))}% complete"); show_err()
    a, b = st.columns(2)
    with a, st.container(border=True):
        st.markdown("**Checklist**")
        for i, x in enumerate(core.PORTFOLIO):
            wk = f"pf{S['gen']}_{i}"; st.checkbox(x, value=bool(S["pf"].get(x)), key=wk, on_change=set_pf, args=(x, wk))
    with b, st.container(border=True):
        st.markdown("**AI project writer**"); st.caption("Describe a project and get a polished description and README.")
        st.text_input("Project name", key="pf_name"); st.text_area("What did you build? Tools, results…", key="pf_desc", height=120)
        st.button("Write description + README", type="primary", on_click=queue_portfolio, key="pf_go")
        if S["pOut"]: st.markdown(S["pOut"])
    with st.container(border=True):
        st.markdown("**Getting started**\n- Create a GitHub account, add a photo and bio, and pin your best 4–6 repositories.\n- Every README: what it does, a screenshot, tech stack, how to run it, results.\n- Commit often with clear messages; comment non-obvious code.\n- Publish a simple site with GitHub Pages: intro, skills, projects, resume, contact.")


def page_mentor():
    st.subheader("AI mentor"); st.caption("Ask about learning, careers or projects. I know your roadmap.")
    if not S["chat"]:
        with st.chat_message("assistant"): st.write("Hi! What would you like to learn or figure out today?")
    for m in S["chat"]:
        with st.chat_message("user" if m["r"] == "user" else "assistant"): st.markdown(MD(m["c"]) if m["r"] == "user" else m["c"])
    if S["calls"] >= core.MAX_CALLS: st.warning("AI call limit reached for this session. Save your progress and refresh."); return
    msg = st.chat_input("Ask your mentor…")
    if msg and msg.strip():
        text = msg.strip()[:2000]
        try:
            with st.spinner("Thinking…"): S["calls"] += 1; reply = core.mentor_reply(S, text)
            S["chat"] += [{"r": "user", "c": text}, {"r": "assistant", "c": reply}]
        except core.AIError as e: S["err"] = str(e)
        st.rerun()
    show_err()
    if S["chat"]: st.button("Clear chat", on_click=lambda: st.session_state.S.update(chat=[]), key="chat_clear")


@st.cache_data(show_spinner=False, max_entries=6)
def build_file(fmt, state_json, inc_json):
    return core.export_bytes(json.loads(state_json), fmt, json.loads(inc_json))


def page_download():
    st.subheader("Download your learning pack")
    if not (S["career"] or S["careers"]):
        st.info("Finish the AI interview first. Then you can download a PDF or Word file with your roadmap, every free course link and YouTube video.")
        st.button("Start the interview", type="primary", on_click=goto, args=("Interview",), key="dl_int"); return
    st.caption("One file with everything: your roadmap, free course links and YouTube videos. Links are clickable.")
    a, b = st.columns(2)
    with a, st.container(border=True):
        st.markdown("**1. Choose a format**")
        st.radio("Format", ["pdf", "docx"], index=["pdf", "docx"].index(S["fmt"]), format_func=lambda x: "📄 PDF (best for reading and printing)" if x == "pdf" else "📝 Word .docx (best for editing)", key="fmt_in", on_change=set_fmt, label_visibility="collapsed")
        st.markdown("**2. Choose what to include**")
        for k, lab in (("roadmap", "Roadmap with stages and topics"), ("courses", "Free courses"), ("videos", "YouTube channels and videos"), ("projects", "Project ideas" + ("" if S["proj"] else " (generate them first)")), ("portfolio", "Portfolio checklist")):
            st.checkbox(lab, value=S["inc"][k], key="inc_" + k, on_change=set_inc, args=(k,))
    with b, st.container(border=True):
        sb = list(dict.fromkeys(x["subject"] for x in S["rm"]["stages"])) if S["rm"] else core.career_subjects(S)
        st.markdown("**What's inside**"); st.markdown(f"**{MD(S['career']['title'] if S['career'] else 'Your recommended careers')}**")
        st.markdown(f"- {len(S['rm']['stages']) if S['rm'] else 'Starter'} {'roadmap stages' if S['rm'] else 'resources for your career matches'}\n- {len(core.courses_for(sb)) if S['inc']['courses'] else 0} free courses with direct links\n- {len(core.videos_for(sb)) if S['inc']['videos'] else 0} YouTube channels/videos plus a video search link for every topic\n- Notes on what is free and which links were checked")
        state = {k: S.get(k) for k in ("profile", "career", "careers", "rm", "proj", "pf", "done")}
        try:
            data = build_file(S["fmt"], json.dumps(state, sort_keys=True), json.dumps(S["inc"], sort_keys=True))
            st.download_button(f"⬇ Download {'PDF' if S['fmt'] == 'pdf' else 'Word file'}", data, file_name=f"SkillPath-Learning-Pack.{S['fmt']}",
                               mime="application/pdf" if S["fmt"] == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document", type="primary", key="dl_file")
        except Exception as e:
            st.error("Could not create the file: " + str(e)[:200])


{"Dashboard": page_dashboard, "Interview": page_interview, "Careers": page_careers, "Roadmap": page_roadmap, "Courses": page_courses,
 "Projects": page_projects, "Portfolio": page_portfolio, "Mentor": page_mentor, "Download": page_download}[st.session_state.page]()
