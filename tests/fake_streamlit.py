"""A small stand-in for Streamlit used ONLY for testing app.py logic without Streamlit installed.
It mimics the rules that cause most real bugs: reruns, callbacks that run before the script, widget-key state,
cleanup of widgets that are not rendered, and the error raised when a widget's state is modified after it is created."""
import sys, types, functools, json


class StreamlitAPIException(Exception): pass
class Rerun(Exception): pass


class RT:  # runtime shared by the fake module and the harness
    instantiated = set(); widget_keys = set(); registry = {}; clicked = set(); chat = []; uploads = {}; out = []; cache = {}


class SS(dict):
    def __getattr__(s, k):
        try: return s[k]
        except KeyError: raise AttributeError(k)
    def __setattr__(s, k, v): s[k] = v
    def __setitem__(s, k, v):
        if k in RT.instantiated: raise StreamlitAPIException(f"st.session_state.{k} cannot be modified after the widget with key {k} is instantiated.")
        dict.__setitem__(s, k, v)
    def update(s, *a, **k):
        for kk, v in dict(*a, **k).items(): s[kk] = v


class Ctx:
    def __enter__(s): return s
    def __exit__(s, *a): return False
    def __getattr__(s, name):
        f = getattr(sys.modules["streamlit"], name); return f


mod = types.ModuleType("streamlit")
mod.session_state = SS(); mod.secrets = {}; mod.StreamlitAPIException = StreamlitAPIException


def log(kind, *a): RT.out.append((kind, *a))
def _wid(label, key, default, on_change=None, args=(), kwargs=None, kind="w"):
    k = key or label
    RT.instantiated.add(k); RT.widget_keys.add(k)
    if k not in mod.session_state: dict.__setitem__(mod.session_state, k, default)
    RT.registry[k] = (on_change, args, kwargs or {}, kind, label)
    log(kind, k, label); return mod.session_state[k]


def set_page_config(**k): pass
def markdown(t, unsafe_allow_html=False, **k): log("markdown", str(t), unsafe_allow_html)
def write(*a, **k): log("markdown", " ".join(map(str, a)), False)
def caption(t, **k): log("caption", str(t))
def text(t, **k): log("text", str(t))
def subheader(t, **k): log("subheader", str(t))
def header(t, **k): log("header", str(t))
def title(t, **k): log("title", str(t))
def divider(): pass
def error(t, **k): log("error", str(t))
def warning(t, **k): log("warning", str(t))
def info(t, **k): log("info", str(t))
def success(t, **k): log("success", str(t))
def metric(label, value, **k): log("metric", label, str(value))
def bar_chart(df, **k): log("chart", list(df.iloc[:, 0]) if hasattr(df, "iloc") else df)
def progress(value, text=None):
    ok = (isinstance(value, float) and 0.0 <= value <= 1.0) or (isinstance(value, int) and 0 <= value <= 100)
    if not ok: raise StreamlitAPIException(f"Progress Value has invalid value [0.0, 1.0]: {value}")
    log("progress", value, text)
def link_button(label, url, **k): log("link_button", label, url)
def radio(label, options, index=0, format_func=str, key=None, on_change=None, args=(), kwargs=None, **k):
    for o in options: format_func(o)
    v = _wid(label, key, options[index], on_change, args, kwargs, "radio"); RT.registry[key or label] += (list(options),); return v
def selectbox(label, options, index=0, format_func=str, key=None, on_change=None, args=(), kwargs=None, **k):
    for o in options: format_func(o)
    return _wid(label, key, options[index], on_change, args, kwargs, "selectbox")
def checkbox(label, value=False, key=None, on_change=None, args=(), kwargs=None, **k): return _wid(label, key, bool(value), on_change, args, kwargs, "checkbox")
def text_input(label, value="", key=None, **k): return _wid(label, key, value, kind="text_input")
def text_area(label, value="", key=None, **k): return _wid(label, key, value, kind="text_area")
def number_input(label, min_value=None, max_value=None, value=None, key=None, on_change=None, args=(), kwargs=None, **k):
    return _wid(label, key, value if value is not None else min_value, on_change, args, kwargs, "number_input")
def button(label, key=None, on_click=None, args=(), kwargs=None, **k):
    kk = key or label; _wid(label, key, False, on_click, args, kwargs, "button"); return kk in RT.clicked
def download_button(label, data, file_name=None, mime=None, key=None, **k):
    kk = key or label; RT.instantiated.add(kk); RT.widget_keys.add(kk); RT.registry[kk] = (None, (), {}, "download", label)
    log("download", kk, label, data, file_name, mime); return kk in RT.clicked
def file_uploader(label, type=None, key=None, **k):
    kk = key or label; RT.instantiated.add(kk); RT.widget_keys.add(kk); RT.registry[kk] = (None, (), {}, "uploader", label)
    class F:
        def __init__(s, b): s.b = b
        def getvalue(s): return s.b
    return F(RT.uploads.pop(kk)) if kk in RT.uploads else None
def chat_input(placeholder=None, key=None, **k):
    log("chat_input", placeholder); return RT.chat.pop(0) if RT.chat else None
def columns(spec, **k): return [Ctx() for _ in range(spec if isinstance(spec, int) else len(spec))]
def tabs(labels): return [Ctx() for _ in labels]
def container(border=False, **k): return Ctx()
def expander(label, expanded=False, **k): log("expander", label, expanded); return Ctx()
def spinner(text=""): return Ctx()
def chat_message(name): log("chat_message", name); return Ctx()
def rerun(): raise Rerun()
def cache_data(*a, **k):
    def deco(fn):
        @functools.wraps(fn)
        def w(*args):
            key = (fn.__name__, args)
            if key not in RT.cache: RT.cache[key] = fn(*args)
            return RT.cache[key]
        return w
    return deco(a[0]) if a and callable(a[0]) else deco


for _n, _f in list(globals().items()):
    if callable(_f) and not _n.startswith("_") and _n not in ("SS", "Ctx", "RT", "StreamlitAPIException", "Rerun", "log", "sys", "types", "functools", "json"): setattr(mod, _n, _f)
mod.sidebar = Ctx()
sys.modules["streamlit"] = mod


class UI:
    """Drives app.py like a user would."""
    def __init__(self, path): self.src = open(path, encoding="utf8").read(); self.path = path; self.code = compile(self.src, path, "exec"); self.ss = mod.session_state
    def run(self):
        for _ in range(10):
            RT.instantiated = set(); RT.out = []; RT.registry_prev = dict(RT.registry); RT.registry = {}; seen_before = set(RT.widget_keys); RT.widget_keys = set()
            try:
                exec(self.code, {"__name__": "__main__", "__file__": self.path}); break
            except Rerun: RT.clicked = set(); continue
            finally:
                for k in seen_before - RT.widget_keys: dict.pop(self.ss, k, None)  # widgets not rendered lose their state
        else: raise RuntimeError("rerun loop")
        RT.clicked = set(); return self
    def _cb(self, key):
        if key not in RT.registry: raise AssertionError(f"no widget with key '{key}' on this page")
        cb, args, kw = RT.registry[key][:3]
        RT.instantiated = set()  # callbacks run before the next script run
        if cb: cb(*args, **kw)
    def click(self, key): self._cb(key); RT.clicked = {key}; return self.run()
    def set(self, key, value):
        if key not in RT.registry: raise AssertionError(f"no widget with key '{key}' on this page")
        dict.__setitem__(self.ss, key, value); cb, args, kw = RT.registry[key][:3]
        RT.instantiated = set()
        if cb: cb(*args, **kw)
        return self.run()
    def chat(self, text): RT.chat.append(text); return self.run()
    def upload(self, key, data):
        if key not in RT.registry: raise AssertionError(f"no uploader '{key}'")
        RT.uploads[key] = data; return self.run()
    def texts(self, *kinds): return [o for o in RT.out if not kinds or o[0] in kinds]
    def alltext(self): return "\n".join(str(x) for o in RT.out for x in o[1:] if isinstance(x, str))
    def downloads(self): return {o[1]: o for o in RT.out if o[0] == "download"}
    def keys(self, kind=None): return [k for k, v in RT.registry.items() if kind is None or v[3] == kind]
