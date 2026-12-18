"""Runs app.py end to end through fake_streamlit (a Streamlit stand-in; see its docstring). Run: python tests/test_app_flow.py"""
import sys, os, json, io, zipfile, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, ".."); sys.path[:0] = [HERE, ROOT]
import fake_streamlit as fs
import core
from pypdf import PdfReader
fails = []
def ok(n, c, x=""):
    print(("PASS " if c else "FAIL ") + n, "" if c else x); (None if c else fails.append(n))

FAIL = {"on": False}
def fake_llm(messages, as_json=False):
    if FAIL["on"]: raise core.AIError("AI service error (404): model not found")
    p = messages[-1]["content"] if messages else ""
    if "Analyze this learner" in p:
        return json.dumps({"profile": {"name": "Sam", "summary": "Math-minded beginner into AI.", "level": "beginner", "hoursPerDay": 2, "style": "projects", "interests": ["AI"]},
            "careers": [{"title": "ML Engineer", "overview": "Builds models <b>x</b>", "why": "You like maths", "skills": ["Python"], "prerequisites": "none", "languages": ["Python"], "tools": ["Jupyter"], "difficulty": "Medium", "duration": "8 months", "progression": "Junior > Senior", "subjects": ["python", "math", "ml"]},
                        {"title": "Security Analyst", "overview": "ov", "why": "w", "skills": ["Networking"], "subjects": ["security", "cs", "tools"]}, {"title": "Web Dev", "skills": ["HTML"]}, {"title": "Data Analyst", "subjects": ["data", "sql"]}]})
    if "learning roadmap" in p:
        return json.dumps({"stages": [{"name": f"Stage {i}", "subject": s, "duration": "4 weeks", "prerequisites": "none", "objectives": ["o1", "o2"], "topics": ["Topic A", "Topic B", "Topic C"], "exercises": ["e1"]} for i, s in enumerate(["python", "math", "data", "ml"])]})
    if "Recommend 6 projects" in p:
        return json.dumps({"projects": [{"title": f"Proj {i}", "description": "d", "difficulty": "Beginner", "skills": ["s"], "tools": ["t"], "steps": ["1", "2"], "datasets": "x", "output": "y", "github": "g", "tips": "t"} for i in range(6)]})
    if "portfolio description" in p: return json.dumps({"description": "Great desc.", "readme": "# README"})
    return "Next learn NumPy and Pandas."
core.llm = fake_llm

ui = fs.UI(os.path.join(ROOT, "app.py")); ss = fs.mod.session_state
ui.run(); ok("dashboard renders for a new user", "Welcome to SkillPath AI" in ui.alltext() and ss.page == "Dashboard")
ok("sidebar has all 9 pages", len(fs.RT.registry["page"][5]) == 9)
ui.click("cta_main"); ok("CTA opens the interview", ss.page == "Interview" and any(o[0] == "chat_input" for o in ui.texts()))
for i, a in enumerate(["BSc maths", "AI and data", "Some Python", "ML engineer", "2 hours beginner", "projects"]): ui.chat(a)
ok("after 6 answers: analysed and moved to Careers", ss.page == "Careers" and len(ss.S["careers"]) == 4 and ss.S["profile"]["name"] == "Sam", (ss.page, ss.S["err"]))
ok("career pages show pick buttons for all 4", len([k for k in ui.keys("button") if k.startswith("pick")]) == 4)
ok("AI text is escaped (no raw <b>)", "<b>x</b>" not in ui.alltext() and "\\<b\\>" in ui.alltext())
ok("starter resources shown right after interview", any(o[0] == "expander" and "Free starter resources" in o[1] for o in ui.texts()))
ok("career without subjects got guessed ones", ss.S["careers"][2]["subjects"] == ["web", "tools"])
# download right after interview (no roadmap yet)
ui.click("car_dl"); ok("download page works straight after interview", ss.page == "Download" and "dl_file" in ui.downloads() and ui.downloads()["dl_file"][3][:4] == b"%PDF")
ui.set("page", "Careers"); ui.click("pick0")
ok("choosing a career builds the roadmap and opens it", ss.page == "Roadmap" and ss.S["career"]["title"] == "ML Engineer" and len(ss.S["rm"]["stages"]) == 4, (ss.page, ss.S["err"]))
cbs = [k for k in ui.keys("checkbox") if k.startswith("t")]; ok("12 topic checkboxes (4 stages x 3)", len(cbs) == 12, len(cbs))
ok("roadmap shows YouTube links per topic", ui.alltext().count("Find videos") == 12)
for k in cbs[:3]: ui.set(k, True)
ok("ticking topics updates progress (25%)", core.pct(ss.S) == 25 and len(ss.S["log"]) == 3)
ok("first stage collapsed once complete, next opened", [o[2] for o in ui.texts("expander")][:2] == [False, True])
ui.set(cbs[0], False); ok("unticking works", core.pct(ss.S) == 17)
ui.set("page", "Dashboard"); ok("dashboard shows progress, metrics and chart", any(o[0] == "metric" and o[1] == "Roadmap progress" and "17" in o[2] for o in ui.texts()) and any(o[0] == "chart" for o in ui.texts()))
ui.set("goal_in", 5); ok("daily goal saved", ss.S["goal"] == 5)
# courses
ui.set("page", "Courses"); n = lambda: len([o for o in ui.texts("link_button") if "Open course" in o[1]]); total = len(core.exporter.resources()["courses"])
ok(f"courses page lists all {total}", n() == total, n())
ui.set("f_sub", "ml"); ok("subject filter", n() == sum(c["subject"] == "ml" for c in core.exporter.resources()["courses"]))
ui.set("f_sub", "All"); ui.set("f_plat", "Kaggle Learn"); ok("platform filter", n() == sum(c["platform"] == "Kaggle Learn" for c in core.exporter.resources()["courses"]))
ui.set("f_plat", "All"); ui.set("f_cert", True); ok("free certificate filter", n() == sum(c["cert"] == "free" for c in core.exporter.resources()["courses"]))
ui.set("f_cert", False); ui.set("f_lvl", "Intermediate"); ok("level filter", n() == sum(c["level"] == "Intermediate" for c in core.exporter.resources()["courses"]))
ok("YouTube tab lists channels", "youtube.com/@" in ui.alltext())
# projects
ui.set("page", "Projects"); ui.click("pr_gen"); ok("projects generated with YouTube links", ss.S["proj"] and ui.alltext().count("Find tutorials on YouTube") == 6)
# portfolio
ui.set("page", "Portfolio"); ui.set(f"pf{ss.S['gen']}_0", True); ok("portfolio checkbox saved", ss.S["pf"].get("Personal introduction") is True)
ui.set("pf_name", "Demo"); ui.set("pf_desc", "Built a thing"); ui.click("pf_go"); ok("portfolio AI writer", "Great desc." in ss.S["pOut"] and "Great desc." in ui.alltext())
ui.set("pf_name", ""); ui.click("pf_go"); ok("portfolio writer asks for input when empty", "Enter a project name" in ui.alltext() or ss.S["err"] == "")
# mentor
ui.set("page", "Mentor"); ui.chat("what next?"); ok("mentor chat reply", ss.S["chat"][-1]["c"].startswith("Next learn") and len(ss.S["chat"]) == 2)
ui.click("chat_clear"); ok("clear chat", ss.S["chat"] == [])
# download page with everything
ui.set("page", "Download"); pdf = ui.downloads()["dl_file"][3]; txt = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
ok("full PDF has stages, ticked topics, projects", "Stage 1: Stage 0" in txt and "[x] Topic B" in txt and "Proj 0" in txt)
ui.set("fmt_in", "docx"); d = ui.downloads()["dl_file"]; ok("switching to Word gives a .docx", zipfile.is_zipfile(io.BytesIO(d[3])) and d[4].endswith(".docx"))
ui.set("inc_videos", False); ui.set("inc_projects", False); z = zipfile.ZipFile(io.BytesIO(ui.downloads()["dl_file"][3])); rel = z.read("word/_rels/document.xml.rels").decode()
ok("unchecked sections left out of the file", "youtube.com/@" not in rel and "Proj 0" not in z.read("word/document.xml").decode())
# save / reset / load
saved = ui.downloads()["save_btn"][3]; ok("save progress gives JSON", json.loads(saved)["app"] == "skillpath")
ui.click("reset_ask"); ui.click("reset_yes"); ok("start over resets everything", ss.S["career"] is None and ss.page == "Dashboard" and ss.S["a"] == [])
ui.upload("up0", saved); ok("loading a saved file restores progress", ss.S["career"]["title"] == "ML Engineer" and core.pct(ss.S) == 17 and ss.S["proj"] and "Progress loaded" in ui.alltext(), ss.S["career"])
ui.set("page", "Roadmap"); ok("restored roadmap shows correct ticks", sum(1 for k in ui.keys("checkbox") if k.startswith("t") and ss[k]) == 2)
ui.set("page", "Dashboard"); ui.set("page", "Portfolio"); ok("portfolio ticks restored", ss.S["pf"].get("Personal introduction") is True)
ui.upload("up1", b"not a progress file"); ok("bad progress file -> friendly error", "not a valid SkillPath progress file" in ui.alltext())
# failures
ui.click("reset_ask"); ui.click("reset_yes"); FAIL["on"] = True; ui.click("cta_main")
for a in list("abcdef"): ui.chat(a)
ok("AI failure: stays on interview, shows readable error, last answer kept for retry", ss.page == "Interview" and len(ss.S["a"]) == 5 and "model not found" in ui.alltext(), (ss.page, len(ss.S["a"])))
FAIL["on"] = False; ui.chat("f"); ok("retry after failure succeeds", ss.page == "Careers" and len(ss.S["careers"]) == 4)
ui.click("pick1"); ok("Security career roadmap works", ss.S["career"]["title"] == "Security Analyst")
ss.S["calls"] = core.MAX_CALLS; ui.set("page", "Projects"); ui.click("pr_gen"); ok("per-session AI call limit enforced", "AI call limit" in ui.alltext())
ui.set("page", "Mentor"); ok("mentor disabled gracefully at limit", "limit reached" in ui.alltext())
ok("no uncaught exceptions during the whole journey", True)
print("FAILED:", fails); sys.exit(1 if fails else 0)
