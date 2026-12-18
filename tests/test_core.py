"""Unit tests for core.py (no Streamlit needed). Run from the project folder: python tests/test_core.py"""
import sys, os, json, io, zipfile, datetime, types
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import core, requests
fails = []
def ok(n, c, x=""):
    print(("PASS " if c else "FAIL ") + n, "" if c else x); (None if c else fails.append(n))

class Resp:
    def __init__(s, code, body): s.status_code = code; s._b = body; s.text = json.dumps(body) if not isinstance(body, str) else body
    def json(s):
        if isinstance(s._b, str): raise ValueError()
        return s._b
def chat_body(t): return {"choices": [{"message": {"content": t}}]}
os.environ.update(LLM_API_KEY="k", LLM_BASE_URL="https://openrouter.ai/api/v1/", LLM_MODEL="m"); core.time.sleep = lambda s: None
calls = []
def mock(seq):
    it = iter(seq)
    def post(url, headers=None, json=None, timeout=None):
        calls.append((url, dict(json))); r = next(it)
        if isinstance(r, Exception): raise r
        return r
    requests.post = post

mock([Resp(200, chat_body("hi"))]); calls.clear(); ok("llm: success + url normalised", core.llm([{"role": "user", "content": "x"}]) == "hi" and calls[0][0] == "https://openrouter.ai/api/v1/chat/completions")
mock([Resp(429, {"error": {"message": "busy"}}), Resp(200, chat_body("ok"))]); ok("llm: retries after 429", core.llm([]) == "ok")
mock([Resp(404, {"error": {"message": "no JSON mode"}}), Resp(200, chat_body('{"a":1}'))]); calls.clear(); r = core.llm([], True)
ok("llm: retries without JSON mode when rejected", r == '{"a":1}' and "response_format" in calls[0][1] and "response_format" not in calls[1][1])
mock([Resp(401, {"error": {"message": "Invalid API key"}})])
try: core.llm([]); ok("llm: 401 raises", False)
except core.AIError as e: ok("llm: 401 shows provider message", "401" in str(e) and "Invalid API key" in str(e))
mock([requests.ConnectionError()] * 3)
try: core.llm([]); ok("llm: network error raises", False)
except core.AIError as e: ok("llm: network error -> friendly message", "Could not reach" in str(e))
mock([Resp(200, {"weird": 1})])
try: core.llm([]); ok("llm: odd body raises", False)
except core.AIError as e: ok("llm: unexpected body -> friendly message", "unexpected" in str(e))
mock([Resp(200, chat_body(None))]); ok("llm: null content -> empty string", core.llm([]) == "")
os.environ["LLM_API_KEY"] = "PASTE_YOUR_KEY"
try: core.llm([]); ok("llm: placeholder key refused", False)
except core.AIError as e: ok("llm: placeholder key -> 'not configured'", "not configured" in str(e))
os.environ["LLM_API_KEY"] = "k"

ok("parse_json: fenced", core.parse_json('```json\n{"a": 1}\n```') == {"a": 1})
ok("parse_json: text around JSON", core.parse_json('Sure! {"a": {"b": 2}} hope it helps') == {"a": {"b": 2}})
ok("parse_json: garbage -> None", core.parse_json("no json") is None and core.parse_json("[1,2]") is None)
mock([Resp(200, chat_body("garbage")), Resp(200, chat_body('{"x":1}'))]); ok("ai_json: retries once on unreadable answer", core.ai_json("p") == {"x": 1})
mock([Resp(200, chat_body("garbage"))] * 2)
try: core.ai_json("p"); ok("ai_json: gives up", False)
except core.AIError: ok("ai_json: gives up with friendly error", True)

# validation of hostile / malformed AI output
cs = core.clean_careers([{"title": "ML Engineer", "subjects": ["ml", "../../x", 5, "python"], "skills": "notalist"}, {"title": ""}, "junk", None, {"title": "Pen Tester", "skills": ["hacking"]}])
ok("clean_careers: drops junk, filters subjects", [c["title"] for c in cs] == ["ML Engineer", "Pen Tester"] and cs[0]["subjects"] == ["ml", "python"])
ok("clean_careers: guesses subjects when missing", "security" in cs[1]["subjects"])
rm = core.clean_roadmap({"stages": [{"name": "A", "subject": "nope", "topics": ["t1", {"x": 1}, "t2"], "objectives": "x"}, {"name": "", "topics": ["x"]}, {"name": "B", "topics": []}, "junk"]})
ok("clean_roadmap: keeps valid stages only, fixes subject", len(rm["stages"]) == 1 and rm["stages"][0]["topics"] == ["t1", "t2"] and rm["stages"][0]["subject"] in core.SUBJ)
ok("clean_roadmap: none valid -> None", core.clean_roadmap({"stages": []}) is None and core.clean_roadmap("x") is None and core.clean_roadmap(None) is None)
ok("clean_projects: handles junk", core.clean_projects([{"title": "P", "steps": [1, 2]}, 5, {}]) [0]["steps"] == ["1", "2"] and core.clean_projects("x") == [])
ok("clean_profile: handles non-dict", core.clean_profile("x")["name"] == "")

# progress
S = core.new_state(); S["careers"] = cs; S["career"] = cs[0]; S["profile"] = core.clean_profile({"name": "Sam"}); S["rm"] = rm; S["done"] = {"s0t0": True}; S["pf"] = {"Resume": True}; S["chat"] = [{"r": "user", "c": "hi"}]
ok("pct / next_topic", core.pct(S) == 50 and core.next_topic(S) == "t2")
core.set_done(S, "s0t1", True); ok("set_done logs and updates", core.pct(S) == 100 and S["log"].count(core.today()) == 1 and core.next_topic(S) == "")
core.set_done(S, "s0t1", False); ok("set_done undo removes today's log", S["log"].count(core.today()) == 0 and core.pct(S) == 50)
days, counts = core.week_counts({"log": [core.today(), core.today(), (datetime.date.today() - datetime.timedelta(days=2)).isoformat(), "2001-01-01"]})
ok("week_counts: 7 days, correct counts", len(days) == 7 and counts[-1] == 2 and counts[-3] == 1 and sum(counts) == 3)
raw = core.save_progress(S); L = core.load_progress(raw)
ok("save/load round-trip keeps everything", L["career"]["title"] == "ML Engineer" and L["done"] == {"s0t0": True} and L["pf"] == {"Resume": True} and L["chat"][0]["c"] == "hi" and L["rm"]["stages"][0]["topics"] == ["t1", "t2"])
for name, bad in (("not json", b"hello"), ("wrong app", b'{"app":"x","state":{}}'), ("huge", b"x" * 2_100_000), ("array", b"[1]")):
    try: core.load_progress(bad); ok(f"load_progress rejects {name}", False)
    except ValueError: ok(f"load_progress rejects {name}", True)
evil = json.dumps({"app": "skillpath", "state": {"done": {"s9t9": True, "s0t0": True}, "pf": {"Hack": True}, "log": ["x", "2020-01-01", 5], "goal": "999", "career": {"title": "T"}, "careers": [{"title": "T"}], "rm": {"stages": [{"name": "S", "topics": ["a"]}]}, "chat": ["junk", {"r": "user", "c": "ok"}]}}).encode()
E = core.load_progress(evil); ok("load_progress sanitises hostile content", E["done"] == {"s0t0": True} and E["pf"] == {} and E["log"] == ["2020-01-01"] and E["goal"] == 12 and len(E["chat"]) == 1)
ok("saved file excludes errors/call counters", b'"err"' not in raw and b'"calls"' not in raw)

# export
for fmt in ("pdf", "docx"):
    b = core.export_bytes(S, fmt, {k: True for k in core.INCLUDE}); ok(f"export {fmt}", (b[:4] == b"%PDF") if fmt == "pdf" else zipfile.is_zipfile(io.BytesIO(b)))
try: core.export_bytes(core.new_state(), "pdf", {}); ok("export before interview refused", False)
except ValueError: ok("export before interview -> friendly error", True)
ok("courses_for / videos_for / yt", len(core.courses_for(["ml"])) >= 3 and len(core.videos_for(["security"])) >= 3 and core.yt("a b").startswith("https://www.youtube.com/results?search_query=a+b"))
print("FAILED:", fails); sys.exit(1 if fails else 0)
