"""CS Degree Planner v4 — หลักสูตรวิทยาการคอมพิวเตอร์ ปีการศึกษา 2567 (คณะเทคโนโลยีสารสนเทศและนวัตกรรม)
รัน:  python -m streamlit run app_cs.py
ข้อมูลหลักสูตรอยู่ใน curriculum_cs.json (สร้างจาก PDF ด้วย build_data.py)
"""
import json
import os
from html import escape
import re
import shutil
import sqlite3
import tempfile
import uuid
from contextlib import closing
from datetime import datetime, time
from pathlib import Path

import pandas as pd
import streamlit as st

import glass

HERE = Path(__file__).resolve().parent
OLD_DB = HERE.parent / "study_planner.db"
# On Streamlit Community Cloud the app lives under /mount/src and is shared by every visitor, so each
# browser session gets its own database there. Locally the data is kept in study_planner_cs.db.
ON_CLOUD = str(HERE).startswith("/mount/src") or os.environ.get("PLANNER_SESSION_DB") == "1"

ACCENT = "#2563eb"
GRADE_POINTS = {"A": 4.0, "B+": 3.5, "B": 3.0, "C+": 2.5, "C": 2.0, "D+": 1.5, "D": 1.0, "F": 0.0}
GRADES = ["-", "A", "B+", "B", "C+", "C", "D+", "D", "F", "S", "U", "W", "I"]
PASS_GRADES = {"A", "B+", "B", "C+", "C", "D+", "D", "S"}
STATUSES = ["เรียนแล้ว", "กำลังเรียน", "วางแผน"]
TERMS = ["1", "2", "S"]
TERM_LABEL = {"1": "เทอม 1", "2": "เทอม 2", "S": "ซัมเมอร์"}
TERM_ORDER = {"1": 1, "2": 2, "S": 3}
DAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"]
COHORTS = {"11": "รุ่น 1/1", "12": "รุ่น 1/2", "2": "รุ่น 2"}
TRACKS = {"N": "แผนปกติ", "C": "แผนสหกิจศึกษา"}
GROUP_LABEL = {"GE": "ศึกษาทั่วไป", "CORE": "วิชาแกน", "REQ": "เฉพาะด้าน-บังคับ",
               "ELEC": "เฉพาะด้าน-เลือก", "FREE": "เลือกเสรี"}
MAX_TERM_CREDITS = 22


# ============================================================ ข้อมูลหลักสูตร
@st.cache_data
def load_curriculum():
    data = json.loads((HERE / "curriculum_cs.json").read_text(encoding="utf-8"))
    data["by_code"] = {c["code"]: c for c in data["courses"]}
    return data


CUR = load_curriculum()
BY_CODE = CUR["by_code"]
PLACEHOLDER_NAMES = {
    **{f"ELEC{i}": (f"วิชาเฉพาะด้าน-เลือก {i} (ยังไม่ได้เลือก)", "ELEC") for i in range(1, 7)},
    "FREE1": ("วิชาเลือกเสรี I (ยังไม่ได้เลือก)", "FREE"),
    "FREE2": ("วิชาเลือกเสรี II (ยังไม่ได้เลือก)", "FREE"),
}


def fmt_code(code: str) -> str:
    m = re.match(r"^([A-Z]{2})(\d{3})$", code or "")
    return f"{m.group(1)} {m.group(2)}" if m else code


def unlocks(code: str):
    return [c["code"] for c in CUR["courses"] if code in re.findall(r"[A-Z]{2}\d{3}", c["prereq"])]


# ============================================================ ฐานข้อมูล
_DOCS = Path.home() / "Documents"
# Fixed place on this computer (Documents/StudyPlanner), wherever the app is started from.
LOCAL_DB = (_DOCS if _DOCS.is_dir() else Path.home()) / "StudyPlanner" / "cs_degree_planner_2567.db"


def db_path() -> Path:
    if os.environ.get("CS_PLANNER_DB"):
        return Path(os.environ["CS_PLANNER_DB"])
    if ON_CLOUD:
        if "_db_file" not in st.session_state:
            st.session_state["_db_file"] = str(Path(tempfile.gettempdir()) / f"cs_planner_{uuid.uuid4().hex}.db")
        return Path(st.session_state["_db_file"])
    if not LOCAL_DB.exists():
        LOCAL_DB.parent.mkdir(parents=True, exist_ok=True)
        old = HERE / "study_planner_cs.db"                 # earlier versions kept the file next to the app
        if old.exists():
            shutil.copy2(old, LOCAL_DB)
    return LOCAL_DB


def db():
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def run(sql, params=(), many=False):
    with closing(db()) as conn, conn:
        cur = conn.executemany(sql, params) if many else conn.execute(sql, params)
        return cur.lastrowid


def query(sql, params=()):
    with closing(db()) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def init_db():
    with closing(db()) as conn, conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS profiles (
            name TEXT PRIMARY KEY, entry_year INTEGER, cohort TEXT, track TEXT,
            target_gpax REAL DEFAULT 3.25, created TEXT);
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student TEXT NOT NULL REFERENCES profiles(name) ON UPDATE CASCADE ON DELETE CASCADE,
            code TEXT NOT NULL, name TEXT, credits INTEGER, grp TEXT,
            ac_year INTEGER, term TEXT, status TEXT, grade TEXT DEFAULT '-',
            section TEXT DEFAULT '', placeholder INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_id INTEGER NOT NULL REFERENCES records(id) ON DELETE CASCADE,
            day TEXT, start TEXT, end TEXT, room TEXT DEFAULT '');
        """)


def get_profiles():
    return query("SELECT * FROM profiles ORDER BY created")


def get_records(student):
    df = query("SELECT * FROM records WHERE student = ?", (student,))
    if df.empty:
        return df
    df["sort"] = df["ac_year"] * 10 + df["term"].map(TERM_ORDER).fillna(9)
    return df.sort_values(["sort", "grp", "code"]).reset_index(drop=True)


def add_record(student, code, name, credits, grp, ac_year, term, status, grade="-", section="", placeholder=0):
    if status != "เรียนแล้ว":
        grade = "-"
    return run("""INSERT INTO records (student, code, name, credits, grp, ac_year, term, status, grade, section, placeholder)
                  VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
               (student, code, name, int(credits), grp, int(ac_year), term, status, grade, section, placeholder))


def add_curriculum_record(student, code, ac_year, term, status, grade="-", section=""):
    c = BY_CODE[code]
    return add_record(student, code, c["name"], c["credits"], c["group"], ac_year, term, status, grade, section)


# ============================================================ กฎของหลักสูตร
def is_passed(row) -> bool:
    return row["status"] == "เรียนแล้ว" and row["grade"] in PASS_GRADES


def has_taken(row) -> bool:
    """'เคยเรียน' = เรียนจบเทอมแล้วได้อย่างน้อย F (W ใช้ไม่ได้)"""
    return row["status"] == "เรียนแล้ว" and row["grade"] not in ("W", "-", "I")


def check_prereq(code, history, assume_future_pass=False):
    """history: list ของ dict(code, status, grade, grp) ที่ 'เกิดก่อน' วิชานี้
    คืนค่า (ok: bool, ข้อความเงื่อนไข, รายการที่ยังขาด)"""
    c = BY_CODE.get(code)
    if not c or not c["prereq"]:
        return True, "", []
    text = c["prereq"]

    def ok_pass(h):
        return is_passed(h) or (assume_future_pass and h["status"] in ("กำลังเรียน", "วางแผน"))

    def ok_taken(h):
        return has_taken(h) or (assume_future_pass and h["status"] in ("กำลังเรียน", "วางแผน"))

    if "อย่างน้อย 3 วิชา" in text:
        n = len({h["code"] for h in history if h.get("grp") == "REQ" and ok_pass(h)})
        return n >= 3, text, ([] if n >= 3 else [f"วิชาเฉพาะด้าน-บังคับอีก {3 - n} วิชา"])
    need_pass = "สอบได้" in text
    test = ok_pass if need_pass else ok_taken
    missing = [r for r in re.findall(r"[A-Z]{2}\d{3}", text)
               if not any(h["code"] == r and test(h) for h in history)]
    label = text if need_pass else f"เคยเรียน {text} (ได้ F ก็ผ่านเงื่อนไข แต่ W ไม่ได้)"
    return not missing, label, missing


def audit(df, count_statuses=("เรียนแล้ว",)):
    """คำนวณหน่วยกิตที่นับเข้าหลักสูตรแต่ละหมวด (นับวิชาซ้ำครั้งเดียว, เลือกเฉพาะด้านเกิน 18 → ไปเลือกเสรี)"""
    out = {r["key"]: 0 for r in CUR["requirements"]}
    sub = {}
    if df.empty:
        return out, sub, 0
    seen = set()
    for _, r in df.iterrows():
        counts = (r["status"] == "เรียนแล้ว" and is_passed(r)) or \
                 (r["status"] != "เรียนแล้ว" and r["status"] in count_statuses)
        if not counts:
            continue
        key = r["code"] if not r["placeholder"] else f"ph{r['id']}"
        if key in seen:
            continue
        seen.add(key)
        g = r["grp"] if r["grp"] in out else "FREE"
        out[g] += int(r["credits"])
        c = BY_CODE.get(r["code"])
        if c:
            sub[c["subgroup"]] = sub.get(c["subgroup"], 0) + int(r["credits"])
    elec_cap = next(x["credits"] for x in CUR["requirements"] if x["key"] == "ELEC")
    if out["ELEC"] > elec_cap:
        out["FREE"] += out["ELEC"] - elec_cap
        out["ELEC"] = elec_cap
    counted = sum(min(v, next(x["credits"] for x in CUR["requirements"] if x["key"] == k)) for k, v in out.items())
    return out, sub, counted


def gpa_rows(df, latest_only):
    g = df[(df["status"] == "เรียนแล้ว") & (df["grade"].isin(GRADE_POINTS.keys())) & (df["placeholder"] == 0)]
    if latest_only and not g.empty:
        g = g.sort_values("sort").groupby("code", as_index=False).tail(1)
    return g


def calc_gpa(rows):
    cr = rows["credits"].sum()
    return (rows["credits"] * rows["grade"].map(GRADE_POINTS)).sum() / cr if cr else 0.0, int(cr)


def term_name(y, t):
    return f"{TERM_LABEL[t]}/{y}"


# ============================================================ นำเข้าข้อมูล
def import_standard_plan(student, entry_year, cohort, track, statuses_up_to=None):
    """ใส่แผนการศึกษามาตรฐานของรุ่น (ข้ามวิชาที่มีอยู่แล้ว)"""
    plan = CUR["plans"][cohort + track]
    cur_df = get_records(student)
    existing = set(cur_df["code"]) if not cur_df.empty else set()
    have = {"ELEC": 0, "FREE": 0}
    if not cur_df.empty:
        for g in have:
            have[g] = int(cur_df[cur_df["grp"] == g]["credits"].sum())
    cap = {"ELEC": 18, "FREE": 6}
    # วิชาจริงในแผน (เช่น CO301/CS390 ของสหกิจ) ก็นับเป็นหน่วยกิตเลือกด้วย
    for p in plan:
        c = BY_CODE.get(p["code"])
        if c and p["code"] not in existing and c["group"] in have:
            have[c["group"]] += c["credits"]
    # เหลือช่องว่างกี่ช่อง → ใช้ช่อง placeholder 'ท้ายสุด' ของแผน (ช่องต้น ๆ ถือว่าเรียนไปแล้ว)
    keep = set()
    for grp in have:
        slots = [i for i, p in enumerate(plan) if PLACEHOLDER_NAMES.get(p["code"], ("", ""))[1] == grp
                 and p["code"] not in existing]
        k = max(0, (cap[grp] - have[grp]) // 3)
        keep.update(slots[len(slots) - k:] if k else [])
    n = 0
    for i, p in enumerate(plan):
        ac = entry_year + p["year"] - 1
        term = "1" if p["term"].startswith("1/") else p["term"]
        code = p["code"]
        if code in existing:
            continue
        if code in PLACEHOLDER_NAMES:
            if i not in keep:
                continue
            name, grp = PLACEHOLDER_NAMES[code]
            add_record(student, code, name, 3, grp, ac, term, "วางแผน", placeholder=1)
        else:
            add_curriculum_record(student, code, ac, term, "วางแผน")
        existing.add(code)
        n += 1
    return n


def import_old_db(new_name, old_name):
    """นำเข้าข้อมูลจากแอปเดิม (study_planner.db) สำหรับโปรไฟล์ old_name"""
    status_map = {"เรียนแล้ว": "เรียนแล้ว", "กำลังเรียน": "กำลังเรียน", "แผนในอนาคต": "วางแผน"}
    with closing(sqlite3.connect(OLD_DB)) as old:
        rows = old.execute("""SELECT sp.course_code, c.course_name, c.credits, sp.term, sp.academic_year,
                                     sp.status, sp.grade, sp.section, sp.day_of_week, sp.start_time, sp.end_time
                              FROM study_plans sp LEFT JOIN courses c ON c.course_code = sp.course_code
                              WHERE sp.student_name = ?""", (old_name,)).fetchall()
    n = 0
    for code, cname, cr, term, year, status, grade, section, day, s, e in rows:
        term = {"Summer": "S"}.get(term, term)
        status = status_map.get(status, "วางแผน")
        grade = grade if grade in GRADES else "-"
        section = "" if section in (None, "-") else section
        try:
            year = int(year)
        except (TypeError, ValueError):
            year = datetime.now().year + 543
        if code in BY_CODE:
            rid = add_curriculum_record(new_name, code, year, term, status, grade, section)
        else:
            rid = add_record(new_name, code, cname or code, cr or 3, "FREE", year, term, status, grade, section)
        if day and day != "-" and s and s != "-" and e and e != "-":
            run("INSERT INTO slots (record_id, day, start, end) VALUES (?,?,?,?)", (rid, day, s, e))
        n += 1
    return n


# ============================================================ สำรอง / กู้ข้อมูล (JSON)
BACKUP_VERSION = 1


def export_profile(student) -> str:
    """Profile + records + class times as JSON, so a plan can be saved and loaded again later."""
    with closing(db()) as conn:
        prof = dict(conn.execute("SELECT * FROM profiles WHERE name=?", (student,)).fetchone())
        recs = [dict(r) for r in conn.execute("SELECT * FROM records WHERE student=? ORDER BY id", (student,))]
        for r in recs:
            r["slots"] = [dict(x) for x in conn.execute("SELECT day, start, end, room FROM slots WHERE record_id=?",
                                                         (r["id"],))]
    return json.dumps({"app": "cs-degree-planner-2567", "version": BACKUP_VERSION, "profile": prof, "records": recs},
                      ensure_ascii=False, indent=1)


def import_profile(raw: bytes, new_name=None) -> str:
    data = json.loads(raw.decode("utf-8"))
    if data.get("app") != "cs-degree-planner-2567":
        raise ValueError("ไฟล์นี้ไม่ใช่ข้อมูลจาก CS Degree Planner")
    prof = data["profile"]
    name = (new_name or prof["name"]).strip()
    with closing(db()) as conn, conn:
        if conn.execute("SELECT 1 FROM profiles WHERE name=?", (name,)).fetchone():
            raise ValueError(f"มีโปรไฟล์ชื่อ '{name}' อยู่แล้ว")
        conn.execute("INSERT INTO profiles (name, entry_year, cohort, track, target_gpax, created) VALUES (?,?,?,?,?,?)",
                     (name, int(prof["entry_year"]), prof["cohort"], prof["track"],
                      float(prof.get("target_gpax") or 3.25), prof.get("created") or datetime.now().isoformat()))
        for r in data["records"]:
            cur = conn.execute("""INSERT INTO records (student, code, name, credits, grp, ac_year, term, status, grade,
                                  section, placeholder) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                               (name, r["code"], r["name"], int(r["credits"]), r["grp"], int(r["ac_year"]), r["term"],
                                r["status"], r.get("grade") or "-", r.get("section") or "", int(r.get("placeholder") or 0)))
            conn.executemany("INSERT INTO slots (record_id, day, start, end, room) VALUES (?,?,?,?,?)",
                             [(cur.lastrowid, x["day"], x["start"], x["end"], x.get("room", "")) for x in r.get("slots", [])])
    return name


# ============================================================ UI helpers
STATUS_STYLE = {
    "passed": ("✅", "ผ่านแล้ว", "#1b7f3b", "rgba(27,127,59,.10)"),
    "failed": ("❌", "ไม่ผ่าน", "#c62828", "rgba(198,40,40,.10)"),
    "progress": ("📘", "กำลังเรียน", ACCENT, "rgba(37,99,235,.10)"),
    "plan": ("🗓️", "วางแผน", "#6b6a66", "rgba(120,120,120,.10)"),
    "none": ("⬜", "ยังไม่ได้ลง", "#6b6a66", "transparent"),
}


def row_state(r):
    if r["status"] == "เรียนแล้ว":
        return "passed" if is_passed(r) else "failed"
    return "progress" if r["status"] == "กำลังเรียน" else "plan"


def course_state(code, df):
    if df.empty:
        return "none"
    rows = df[df["code"] == code]
    if rows.empty:
        return "none"
    states = [row_state(r) for _, r in rows.iterrows()]
    for s in ("passed", "progress", "plan", "failed"):
        if s in states:
            return s
    return "none"


def chip(r, warn=""):
    icon, label, color, bg = STATUS_STYLE[row_state(r)]
    grade = f" · <b>{r['grade']}</b>" if r["status"] == "เรียนแล้ว" else ""
    dash = "border-style:dashed;" if r["placeholder"] else ""
    w = f"<div style='color:#b26a00;font-size:.78rem'>⚠️ {warn}</div>" if warn else ""
    return (f"<div style='border:1px solid {color};{dash}background:{bg};border-radius:8px;"
            f"padding:6px 8px;margin-bottom:6px;font-size:.85rem;line-height:1.3'>"
            f"<span title='{label}'>{icon}</span> <b>{fmt_code(r['code']) if not r['placeholder'] else '—'}</b>"
            f" <span style='opacity:.7'>({int(r['credits'])})</span>{grade}<br>"
            f"<span style='opacity:.85'>{r['name']}</span>{w}</div>")


def course_card(code, df):
    c = BY_CODE[code]
    st.markdown(f"#### {fmt_code(code)} {c['name']}")
    if c["name_th"]:
        st.caption(f"{c['name_th']} · {c['credits']} หน่วยกิต ({c['hours']}) · {GROUP_LABEL[c['group']]} › {c['subgroup']}")
    history = df.to_dict("records") if not df.empty else []
    ok, label, missing = check_prereq(code, history)
    if label:
        if ok:
            st.success(f"✅ ผ่านเงื่อนไขแล้ว — {label}")
        else:
            st.error(f"🔒 ยังลงไม่ได้ — {label}  \nยังขาด: **{', '.join(fmt_code(m) for m in missing)}**")
    else:
        st.info("ไม่มีวิชาบังคับก่อน")
    nxt = unlocks(code)
    if nxt:
        st.caption("🔓 ผ่านวิชานี้แล้วจะลงวิชาเหล่านี้ได้: " + ", ".join(fmt_code(x) for x in nxt))
    if c["desc_th"] or c["desc_en"]:
        with st.expander("คำอธิบายรายวิชา", icon=":material/description:"):
            if c["desc_th"]:
                st.write(c["desc_th"])
            if c["desc_en"]:
                st.caption(c["desc_en"])
    return ok


def time_to_min(s):
    h, m = map(int, s.split(":"))
    return h * 60 + m


# ============================================================ เริ่มแอป
st.set_page_config(page_title="CS Degree Planner 2567", page_icon="static/icon.png", layout="wide")
DARK = st.context.theme.type == "dark"
st.logo("static/logo_dark.png" if DARK else "static/logo_light.png", size="large", icon_image="static/icon.png")
st.html(glass.css(DARK))
init_db()


# ---------------- Sidebar: โปรไฟล์ ----------------

st.sidebar.caption("หลักสูตรวิทยาการคอมพิวเตอร์ ปีการศึกษา 2567 · 136 หน่วยกิต")
profiles = get_profiles()
names = profiles["name"].tolist()
if "_goto" in st.session_state:
    st.session_state.profile = st.session_state.pop("_goto")
if "profile" in st.session_state and st.session_state.profile not in names:
    del st.session_state["profile"]
student = st.sidebar.selectbox("โปรไฟล์", names, key="profile") if names else None

with st.sidebar.expander("สร้างโปรไฟล์ใหม่", expanded=not names, icon=":material/person_add:"):
    with st.form("new_profile", clear_on_submit=True):
        nm = st.text_input("ชื่อ")
        this_year = datetime.now().year + 543
        ey = st.number_input("ปีการศึกษาที่เข้า (พ.ศ.)", 2560, 2580, 2567)
        coh = st.radio("รุ่น", list(COHORTS), format_func=COHORTS.get, horizontal=True)
        trk = st.radio("แผนการศึกษา", list(TRACKS), format_func=TRACKS.get, horizontal=True)
        std = st.checkbox("ใส่แผนการเรียนมาตรฐานของรุ่นให้อัตโนมัติ", value=True)
        if st.form_submit_button("สร้างโปรไฟล์", type="primary"):
            nm = nm.strip()
            if not nm:
                st.error("กรุณาใส่ชื่อ")
            elif nm in names:
                st.error("ชื่อนี้มีอยู่แล้ว")
            else:
                run("INSERT INTO profiles (name, entry_year, cohort, track, created) VALUES (?,?,?,?,?)",
                    (nm, int(ey), coh, trk, datetime.now().isoformat()))
                if std:
                    import_standard_plan(nm, int(ey), coh, trk)
                st.session_state["_goto"] = nm
                st.rerun()

with st.sidebar.expander("เปิดไฟล์แผนที่บันทึกไว้", expanded=not names and ON_CLOUD, icon=":material/folder_open:"):
    up = st.file_uploader("ไฟล์ .json ที่ดาวน์โหลดจากแอปนี้", type=["json"], key="restore_file")
    if up is not None and st.button("เปิดแผนนี้", type="primary", width="stretch"):
        try:
            st.session_state["_goto"] = import_profile(up.getvalue())
            st.rerun()
        except (ValueError, KeyError, json.JSONDecodeError) as err:
            st.error(f"เปิดไฟล์ไม่ได้: {err}")

if not ON_CLOUD and not os.environ.get("CS_PLANNER_DB"):
    st.sidebar.caption(":material/save: ข้อมูลบันทึกอัตโนมัติที่")
    st.sidebar.code(str(LOCAL_DB), language=None, wrap_lines=True)
    if os.name == "nt" and st.sidebar.button("เปิดโฟลเดอร์ข้อมูล", width="stretch", icon=":material/folder:", type="tertiary"):
        os.startfile(LOCAL_DB.parent)

if ON_CLOUD:
    st.sidebar.info("🔒 ข้อมูลของคุณแยกจากผู้ใช้คนอื่น และอยู่แค่ในหน้าเว็บนี้ "
                    "กด **💾 ดาวน์โหลดแผน** เก็บไว้ แล้วเปิดไฟล์ได้ในครั้งต่อไป")

if OLD_DB.exists():
    with st.sidebar.expander("นำเข้าข้อมูลจากแอปเดิม", icon=":material/move_to_inbox:"):
        with closing(sqlite3.connect(OLD_DB)) as old:
            old_names = [r[0] for r in old.execute("SELECT DISTINCT student_name FROM study_plans")]
        if old_names:
            on = st.selectbox("โปรไฟล์ในแอปเดิม", old_names)
            target = st.text_input("ชื่อโปรไฟล์ใหม่", value=on)
            ey2 = st.number_input("ปีที่เข้า (พ.ศ.)", 2560, 2580, 2567, key="ey2")
            coh2 = st.radio("รุ่น", list(COHORTS), format_func=COHORTS.get, horizontal=True, key="coh2")
            trk2 = st.radio("แผน", list(TRACKS), format_func=TRACKS.get, horizontal=True, key="trk2")
            fill = st.checkbox("เติมวิชาที่เหลือจากแผนมาตรฐานเป็น 'วางแผน'", value=True)
            if st.button("นำเข้า", width="stretch"):
                if target.strip() in names:
                    st.error("ชื่อนี้มีอยู่แล้ว")
                elif target.strip():
                    t = target.strip()
                    run("INSERT INTO profiles (name, entry_year, cohort, track, created) VALUES (?,?,?,?,?)",
                        (t, int(ey2), coh2, trk2, datetime.now().isoformat()))
                    n = import_old_db(t, on)
                    if fill:
                        import_standard_plan(t, int(ey2), coh2, trk2)
                    st.session_state["_goto"] = t
                    st.toast(f"นำเข้า {n} รายการเรียบร้อย", icon="📥")
                    st.rerun()
        else:
            st.caption("ไม่พบข้อมูลในแอปเดิม")

if not student:
    st.space("large")
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid, st.container(key="glass_hero"):
        st.html('<div style="display:flex;gap:14px;align-items:center"><img src="app/static/icon.png" width="52" style="border-radius:14px">'
                '<div><div style="font-weight:700;font-size:1.15rem">CS Degree Planner 2567</div>'
                '<div style="opacity:.65">วางแผนเรียนจบ วิทยาการคอมพิวเตอร์ ม.กรุงเทพ · 136 หน่วยกิต</div></div></div>')
        st.space("small")
        for icon, text in [(":material/person_add:", "**สร้างโปรไฟล์** ที่แถบด้านซ้าย เลือกรุ่นและแผน (ปกติ/สหกิจ)"),
                           (":material/edit_note:", "**ใส่เกรด** วิชาที่เรียนแล้ว ระบบตรวจหน่วยกิตตามหมวดให้"),
                           (":material/calendar_month:", "**ดูแผน 4 ปี ตารางเรียน** และคำนวณเกรดที่ต้องได้")]:
            st.markdown(f"{icon} {text}")
        st.caption(":material/folder_open: มีไฟล์ .json จากแอปนี้อยู่แล้ว? เปิดได้ที่ **เปิดไฟล์แผนที่บันทึกไว้** ด้านซ้าย")
    st.stop()

prof = profiles.set_index("name").loc[student]
with st.sidebar.expander("ตั้งค่าโปรไฟล์", icon=":material/settings:"):
    with st.form("edit_profile"):
        rn = st.text_input("ชื่อ", value=student)
        ey3 = st.number_input("ปีที่เข้า (พ.ศ.)", 2560, 2580, int(prof["entry_year"]))
        coh3 = st.radio("รุ่น", list(COHORTS), index=list(COHORTS).index(prof["cohort"]),
                        format_func=COHORTS.get, horizontal=True)
        trk3 = st.radio("แผน", list(TRACKS), index=list(TRACKS).index(prof["track"]),
                        format_func=TRACKS.get, horizontal=True)
        tg = st.number_input("เป้าหมาย GPAX", 2.0, 4.0, float(prof["target_gpax"] or 3.25), 0.05)
        if st.form_submit_button("บันทึก"):
            rn = rn.strip()
            if rn != student and rn in names:
                st.error("ชื่อนี้มีอยู่แล้ว")
            elif rn:
                run("UPDATE profiles SET name=?, entry_year=?, cohort=?, track=?, target_gpax=? WHERE name=?",
                    (rn, int(ey3), coh3, trk3, float(tg), student))
                st.session_state["_goto"] = rn
                st.rerun()
    if st.button("➕ เติมวิชาที่ยังไม่มีจากแผนมาตรฐาน", width="stretch"):
        n = import_standard_plan(student, int(prof["entry_year"]), prof["cohort"], prof["track"])
        st.toast(f"เพิ่ม {n} วิชาลงแผน", icon="🗓️")
        st.rerun()
    st.divider()
    confirm = st.checkbox("ยืนยันการลบโปรไฟล์นี้และข้อมูลทั้งหมด")
    if st.button("🗑️ ลบโปรไฟล์", disabled=not confirm, type="primary", width="stretch"):
        run("DELETE FROM profiles WHERE name=?", (student,))
        st.rerun()

st.sidebar.download_button("ดาวน์โหลดแผน (.json)", export_profile(student), type="primary", icon=":material/download:",
                           file_name=f"cs-plan-{student}-{datetime.now():%Y%m%d}.json", mime="application/json",
                           width="stretch")

latest_only = st.sidebar.toggle("คิด GPAX จากเกรดครั้งล่าสุดเมื่อลงซ้ำ", value=False,
                                help="ปิด = นับเกรดทุกครั้งที่ลงเรียน (ตรวจสอบระเบียบมหาวิทยาลัยอีกครั้ง)")
st.sidebar.caption(f"{COHORTS[prof['cohort']]} · {TRACKS[prof['track']]} · เข้าปี {prof['entry_year']}")

df = get_records(student)

# ---------------- คำนวณภาพรวม ----------------
req_map = {r["key"]: r for r in CUR["requirements"]}
earned, earned_sub, earned_total = audit(df)
proj, proj_sub, proj_total = audit(df, ("กำลังเรียน", "วางแผน"))
graded = gpa_rows(df, latest_only) if not df.empty else df
gpax, gpax_cr = calc_gpa(graded) if not df.empty else (0.0, 0)
in_progress_cr = int(df[df["status"] == "กำลังเรียน"]["credits"].sum()) if not df.empty else 0

# ปัญหาในแผน: วิชาบังคับก่อนไม่อยู่ก่อนหน้า / หน่วยกิตเกิน / วิชาซ้ำในแผน
plan_warn = {}
if not df.empty:
    hist = df.to_dict("records")
    for r in hist:
        if r["status"] == "เรียนแล้ว" or r["placeholder"]:
            continue
        before = [h for h in hist if h["sort"] < r["sort"]]
        ok, label, missing = check_prereq(r["code"], before, assume_future_pass=True)
        if not ok:
            plan_warn[r["id"]] = "ต้องเรียน " + ", ".join(fmt_code(m) for m in missing) + " ก่อน"

_ini = escape(student.split()[0].lstrip("เแโใไ")[:1] if "฀" <= student[:1] <= "๿"
               else "".join(w[0] for w in student.split()[:2]).upper())
st.html(f'<div style="display:flex;gap:16px;align-items:center;margin:4px 0 10px">{glass.avatar(_ini, 56, "#2563eb")}'
        f'<div><div style="font-size:2rem;font-weight:700;line-height:1.2">{escape(student)}</div>'
        f'<div style="opacity:.65">{escape(CUR["title"])} · {escape(CUR["faculty"])}</div></div></div>')

tabs = st.tabs([":material/dashboard: ภาพรวม", ":material/map: แผน 4 ปี", ":material/edit_note: บันทึก/แก้ไขวิชา",
                ":material/menu_book: รายวิชาในหลักสูตร", ":material/calendar_month: ตารางเรียน",
                ":material/calculate: คำนวณเกรด"])

# ============================================================ TAB 1: ภาพรวม
with tabs[0]:
    with st.container(horizontal=True):
        st.metric("GPAX", f"{gpax:.2f}", help=f"จาก {gpax_cr} หน่วยกิตที่มีเกรด", border=True, height="stretch",
                  delta=f"เป้า {float(prof['target_gpax'] or 3.25):.2f}", delta_color="off", delta_arrow="off")
        st.metric("หน่วยกิตที่ผ่าน", f"{earned_total} / {CUR['total_credits']}", border=True, height="stretch",
                  delta="นับเฉพาะที่เข้าหลักสูตร", delta_color="off", delta_arrow="off")
        st.metric("กำลังเรียน", f"{in_progress_cr} นก.", border=True, height="stretch",
                  delta=f"{int((df['status'] == 'กำลังเรียน').sum()) if not df.empty else 0} วิชา",
                  delta_color="off", delta_arrow="off")
        st.metric("ถ้าเรียนตามแผนทั้งหมด", f"{proj_total} / {CUR['total_credits']}", border=True, height="stretch",
                  delta="ครบหลักสูตร" if proj_total >= CUR["total_credits"] else f"ขาด {CUR['total_credits'] - proj_total}",
                  delta_color="normal" if proj_total >= CUR["total_credits"] else "inverse", delta_arrow="off")
    st.progress(min(earned_total / CUR["total_credits"], 1.0),
                text=f"ความคืบหน้า {earned_total / CUR['total_credits'] * 100:.0f}%")

    left, right = st.columns([1.15, 1])
    with left:
        st.subheader("เช็กหน่วยกิตตามโครงสร้างหลักสูตร")
        for r in CUR["requirements"]:
            k, need = r["key"], r["credits"]
            got, pj = earned[k], proj[k]
            icon = "✅" if got >= need else ("🟦" if pj >= need else "⚠️")
            st.markdown(f"**{icon} {r['label']}** — ผ่าน {got}/{need} นก. "
                        f"<span style='opacity:.65'>(รวมแผน {pj})</span>", unsafe_allow_html=True)
            st.progress(min(got / need, 1.0))
            if r["subs"]:
                with st.expander("ดูรายกลุ่มย่อย"):
                    st.dataframe(pd.DataFrame([{"กลุ่ม": s, "ต้องได้": n, "ผ่านแล้ว": earned_sub.get(s, 0),
                                                "รวมแผน": proj_sub.get(s, 0)} for s, n in r["subs"]]),
                                 hide_index=True, width="stretch")
        if not df.empty:
            ph = df[df["placeholder"] == 1]
            if not ph.empty:
                st.caption(f"🗂️ ยังมีช่องวิชาเลือกที่ยังไม่ได้เลือก {len(ph)} ช่อง — เลือกได้ที่แท็บ 'แผน 4 ปี'")

        # วิชาบังคับที่ยังไม่มีในแผนเลย
        must = [c for c in CUR["courses"] if c["group"] in ("GE", "CORE", "REQ")]
        not_in = [c for c in must if df.empty or c["code"] not in set(df["code"])]
        not_passed = [c for c in must if course_state(c["code"], df) != "passed"]
        with st.expander(f"📋 วิชาบังคับที่ยังไม่ผ่าน ({len(not_passed)} วิชา)"):
            if not_passed:
                st.dataframe(pd.DataFrame([{
                    "รหัส": fmt_code(c["code"]), "ชื่อวิชา": c["name"], "นก.": c["credits"],
                    "หมวด": GROUP_LABEL[c["group"]],
                    "สถานะ": STATUS_STYLE[course_state(c["code"], df)][1]} for c in not_passed]),
                    hide_index=True, width="stretch")
            else:
                st.success("ผ่านวิชาบังคับครบแล้ว 🎉")
        if not_in:
            st.warning("วิชาบังคับที่ยังไม่อยู่ในแผนเลย: " + ", ".join(fmt_code(c["code"]) for c in not_in))

    with right:
        st.subheader("เกรดรายเทอม")
        if df.empty or graded.empty:
            st.info("ยังไม่มีเกรด — บันทึกวิชาที่เรียนแล้วพร้อมเกรดในแท็บ 'บันทึก/แก้ไขวิชา'")
        else:
            rows, cum_pts, cum_cr = [], 0.0, 0
            for (y, t), g in graded.groupby(["ac_year", "term"], sort=False):
                pts = (g["credits"] * g["grade"].map(GRADE_POINTS)).sum()
                cr = g["credits"].sum()
                cum_pts += pts
                cum_cr += cr
                rows.append({"เทอม": term_name(y, t), "sort": y * 10 + TERM_ORDER[t], "นก.": int(cr),
                             "GPA": round(pts / cr, 2), "GPAX สะสม": round(cum_pts / cum_cr, 2)})
            tdf = pd.DataFrame(rows).sort_values("sort")
            chart_df = tdf.assign(เทอม_=tdf["sort"].map(lambda s: f"{s // 10}/{'12S'[s % 10 - 1]}"))
            chart_df = chart_df.set_index("เทอม_")[["GPAX สะสม"]]
            st.line_chart(chart_df, color=ACCENT, x_label="ปีการศึกษา/เทอม", y_label="GPAX สะสม", height=230)
            st.dataframe(tdf.drop(columns="sort"), hide_index=True, width="stretch")

        st.subheader("สิ่งที่ควรตรวจในแผน")
        issues = []
        for rid, w in plan_warn.items():
            r = df[df["id"] == rid].iloc[0]
            issues.append(f"**{fmt_code(r['code'])}** ({term_name(r['ac_year'], r['term'])}): {w}")
        if not df.empty:
            load = df[df["status"] != "เรียนแล้ว"].groupby(["ac_year", "term"])["credits"].sum()
            for (y, t), v in load.items():
                if v > MAX_TERM_CREDITS:
                    issues.append(f"{term_name(y, t)} ลง {v} หน่วยกิต (มากกว่า {MAX_TERM_CREDITS})")
            fails = df[(df["status"] == "เรียนแล้ว") & (~df["grade"].isin(PASS_GRADES))]
            for _, r in fails.iterrows():
                if course_state(r["code"], df) == "failed" and r["grp"] in ("GE", "CORE", "REQ"):
                    issues.append(f"**{fmt_code(r['code'])}** ได้ {r['grade']} — เป็นวิชาบังคับ ต้องลงใหม่")
            bad = df[(df["status"] == "เรียนแล้ว") & (df["grade"] == "-")]
            for _, r in bad.iterrows():
                issues.append(f"**{fmt_code(r['code'])}** สถานะเรียนแล้วแต่ยังไม่ใส่เกรด")
        if issues:
            for i in dict.fromkeys(issues):
                st.markdown("- " + i)
        else:
            st.success("ไม่พบปัญหาในแผน 👍")

# ============================================================ TAB 2: แผน 4 ปี
with tabs[1]:
    if df.empty:
        st.info("ยังไม่มีวิชาในแผน — กด '➕ เติมวิชาที่ยังไม่มีจากแผนมาตรฐาน' ในแถบ ⚙️ ตั้งค่าโปรไฟล์")
    else:
        st.caption("✅ ผ่าน · ❌ ไม่ผ่าน · 📘 กำลังเรียน · 🗓️ วางแผน · กรอบเส้นประ = ช่องวิชาเลือกที่ยังไม่ได้เลือก · ⚠️ = วิชาบังคับก่อนยังไม่อยู่ก่อนหน้า")
        years = sorted(df["ac_year"].unique())
        for y in years:
            yi = y - int(prof["entry_year"]) + 1
            st.markdown(f"### ปีการศึกษา {y}" + (f" · ชั้นปีที่ {yi}" if 1 <= yi <= 8 else ""))
            cols = st.columns(3)
            for col, t in zip(cols, TERMS):
                g = df[(df["ac_year"] == y) & (df["term"] == t)]
                with col:
                    with st.container(border=True):
                        cr = int(g["credits"].sum())
                        tgpa = calc_gpa(gpa_rows(g, False))[0] if not g.empty else 0
                        extra = f" · GPA {tgpa:.2f}" if not gpa_rows(g, False).empty else ""
                        st.markdown(f"**{TERM_LABEL[t]}** — {cr} นก.{extra}")
                        if g.empty:
                            st.caption("—")
                        st.markdown("".join(chip(r, plan_warn.get(r["id"], "")) for _, r in g.iterrows()),
                                    unsafe_allow_html=True)

        st.divider()
        st.subheader("เลือกวิชาแทนช่องที่ยังไม่ได้เลือก / ย้ายเทอม")
        ph = df[df["placeholder"] == 1]
        c1, c2 = st.columns(2)
        with c1:
            if ph.empty:
                st.caption("ไม่มีช่องวิชาเลือกที่ค้างอยู่")
            else:
                slot = st.selectbox("ช่องที่จะเลือก", ph["id"],
                                    format_func=lambda i: f"{ph.set_index('id').loc[i, 'name']} — "
                                    f"{term_name(*ph.set_index('id').loc[i, ['ac_year', 'term']])}")
                srow = ph.set_index("id").loc[slot]
                taken = set(df["code"])
                if srow["grp"] == "ELEC":
                    opts = [c["code"] for c in CUR["courses"] if c["group"] == "ELEC" and c["code"] not in taken]
                else:
                    opts = [c["code"] for c in CUR["courses"] if c["group"] in ("ELEC", "FREE") and c["code"] not in taken]
                pick = st.selectbox("เลือกวิชา", opts,
                                    format_func=lambda c: f"{fmt_code(c)} {BY_CODE[c]['name']} · {BY_CODE[c]['subgroup']}")
                if pick:
                    ok, label, missing = check_prereq(pick, [h for h in df.to_dict("records") if h["sort"] < srow["sort"]], True)
                    if not ok:
                        st.warning(f"เงื่อนไข: {label} — ยังไม่มี {', '.join(missing)} ในเทอมก่อนหน้า")
                if st.button("ใช้วิชานี้", type="primary", disabled=not pick):
                    c = BY_CODE[pick]
                    run("UPDATE records SET code=?, name=?, credits=?, grp=?, placeholder=0 WHERE id=?",
                        (pick, c["name"], c["credits"], srow["grp"], int(slot)))
                    st.rerun()
                if srow["grp"] == "FREE":
                    with st.popover("หรือใส่วิชาเลือกเสรีจากคณะอื่น"):
                        fc = st.text_input("รหัสวิชา", key="ph_fc").strip().upper().replace(" ", "")
                        fn = st.text_input("ชื่อวิชา", key="ph_fn")
                        fcr = st.number_input("หน่วยกิต", 1, 6, 3, key="ph_fcr")
                        if st.button("บันทึก", key="ph_save", disabled=not fc):
                            run("UPDATE records SET code=?, name=?, credits=?, grp='FREE', placeholder=0 WHERE id=?",
                                (fc, fn or fc, int(fcr), int(slot)))
                            st.rerun()
        with c2:
            movable = df[df["status"] != "เรียนแล้ว"]
            if not movable.empty:
                mv = st.selectbox("ย้ายวิชา", movable["id"],
                                  format_func=lambda i: (lambda r: f"{fmt_code(r['code']) if not r['placeholder'] else ''} {r['name']} "
                                                                   f"({term_name(r['ac_year'], r['term'])})")(movable.set_index('id').loc[i]))
                mc1, mc2 = st.columns(2)
                ny = mc1.number_input("ไปปีการศึกษา", 2560, 2585, int(movable.set_index("id").loc[mv, "ac_year"]))
                nt = mc2.selectbox("เทอม", TERMS, format_func=TERM_LABEL.get,
                                   index=TERMS.index(movable.set_index("id").loc[mv, "term"]))
                if st.button("ย้าย"):
                    run("UPDATE records SET ac_year=?, term=? WHERE id=?", (int(ny), nt, int(mv)))
                    st.rerun()

# ============================================================ TAB 3: บันทึก/แก้ไข
with tabs[2]:
    a, b = st.columns([1, 1.6])
    with a:
        st.subheader("เพิ่มวิชา")
        mode = st.segmented_control("ประเภท", ["วิชาในหลักสูตร", "วิชาเลือกเสรี/วิชานอกหลักสูตร"],
                                    default="วิชาในหลักสูตร")
        if mode == "วิชาในหลักสูตร":
            gsel = st.pills("หมวด", list(GROUP_LABEL), format_func=GROUP_LABEL.get, selection_mode="multi",
                            default=list(GROUP_LABEL))
            pool = [c for c in CUR["courses"] if c["group"] in (gsel or [])]
            code = st.selectbox("ค้นหาวิชา (พิมพ์รหัส/ชื่อไทย/อังกฤษได้)", [c["code"] for c in pool],
                                format_func=lambda c: f"{fmt_code(c)} {BY_CODE[c]['name']} · {BY_CODE[c]['name_th']}",
                                index=None, placeholder="เช่น CS441 หรือ อัลกอริทึม")
            if code:
                prereq_ok = course_card(code, df)
                st.markdown("---")
                with st.form("add_course", clear_on_submit=False):
                    f1, f2 = st.columns(2)
                    yr = f1.number_input("ปีการศึกษา", 2560, 2585, datetime.now().year + 543 - (1 if datetime.now().month < 6 else 0))
                    tm = f2.selectbox("เทอม", TERMS, format_func=TERM_LABEL.get)
                    f3, f4 = st.columns(2)
                    stt = f3.selectbox("สถานะ", STATUSES)
                    grd = f4.selectbox("เกรด (ถ้าเรียนแล้ว)", GRADES)
                    sec = st.text_input("Section", "")
                    replace = False
                    dup = df[(df["code"] == code)] if not df.empty else df
                    if not dup.empty:
                        st.caption("ℹ️ มีวิชานี้ในระบบแล้ว: " + ", ".join(
                            f"{term_name(r['ac_year'], r['term'])} ({r['status']} {r['grade'] if r['grade'] != '-' else ''})"
                            for _, r in dup.iterrows()))
                        planned_dup = dup[dup["status"] == "วางแผน"]
                        if not planned_dup.empty:
                            replace = st.checkbox("อัปเดตรายการที่วางแผนไว้แทนการเพิ่มใหม่", value=True)
                    if st.form_submit_button("บันทึก", type="primary", width="stretch"):
                        if stt == "เรียนแล้ว" and grd == "-":
                            st.error("กรุณาเลือกเกรด")
                        else:
                            if not prereq_ok and stt != "วางแผน":
                                st.toast("บันทึกแล้ว แต่ยังไม่ผ่านวิชาบังคับก่อน — ตรวจสอบอีกครั้งนะ", icon="⚠️")
                            if replace:
                                rid = int(planned_dup.iloc[0]["id"])
                                run("UPDATE records SET ac_year=?, term=?, status=?, grade=?, section=? WHERE id=?",
                                    (int(yr), tm, stt, grd if stt == "เรียนแล้ว" else "-", sec, rid))
                            else:
                                add_curriculum_record(student, code, yr, tm, stt, grd, sec)
                            st.toast(f"บันทึก {fmt_code(code)} แล้ว", icon="✅")
                            st.rerun()
        else:
            st.caption("ใช้สำหรับวิชาเลือกเสรีจากคณะอื่น หรือวิชาจากสาขาอื่นในคณะที่จะนับเป็นวิชาเฉพาะด้าน-เลือก (ไม่เกิน 18 นก.)")
            with st.form("add_custom", clear_on_submit=True):
                cc = st.text_input("รหัสวิชา เช่น MK101")
                cn = st.text_input("ชื่อวิชา")
                g1, g2 = st.columns(2)
                ccr = g1.number_input("หน่วยกิต", 1, 9, 3)
                cg = g2.selectbox("นับเป็นหมวด", ["FREE", "ELEC"], format_func=GROUP_LABEL.get)
                g3, g4 = st.columns(2)
                cy = g3.number_input("ปีการศึกษา", 2560, 2585, datetime.now().year + 543 - (1 if datetime.now().month < 6 else 0))
                ct = g4.selectbox("เทอม", TERMS, format_func=TERM_LABEL.get)
                g5, g6 = st.columns(2)
                cs = g5.selectbox("สถานะ", STATUSES)
                cgr = g6.selectbox("เกรด", GRADES)
                if st.form_submit_button("บันทึก", type="primary", width="stretch"):
                    code_clean = cc.strip().upper().replace(" ", "")
                    if not code_clean:
                        st.error("กรุณาใส่รหัสวิชา")
                    elif cs == "เรียนแล้ว" and cgr == "-":
                        st.error("กรุณาเลือกเกรด")
                    else:
                        add_record(student, code_clean, cn.strip() or code_clean, ccr, cg, cy, ct, cs, cgr)
                        st.rerun()

    with b:
        st.subheader("รายการทั้งหมด (แก้ไขในตารางได้เลย)")
        if df.empty:
            st.info("ยังไม่มีข้อมูล")
        else:
            f1, f2 = st.columns(2)
            sf = f1.multiselect("กรองสถานะ", STATUSES, default=STATUSES)
            yf = f2.multiselect("กรองปีการศึกษา", sorted(df["ac_year"].unique()), default=sorted(df["ac_year"].unique()))
            view = df[df["status"].isin(sf) & df["ac_year"].isin(yf)].copy()
            view["ลบ"] = False
            view["รหัส"] = view["code"].map(fmt_code)
            view["หมวด"] = view["grp"].map(GROUP_LABEL)
            edited = st.data_editor(
                view[["id", "รหัส", "name", "credits", "หมวด", "ac_year", "term", "status", "grade", "section", "ลบ"]],
                column_config={
                    "id": None,
                    "name": st.column_config.TextColumn("ชื่อวิชา", width="large",
                                                         help="แก้ได้เฉพาะวิชานอกหลักสูตร"),
                    "credits": st.column_config.NumberColumn("นก.", disabled=True, width="small"),
                    "รหัส": st.column_config.TextColumn(disabled=True, width="small"),
                    "หมวด": st.column_config.TextColumn(disabled=True),
                    "ac_year": st.column_config.NumberColumn("ปีการศึกษา", min_value=2560, max_value=2585, step=1, format="%d"),
                    "term": st.column_config.SelectboxColumn("เทอม", options=TERMS, required=True),
                    "status": st.column_config.SelectboxColumn("สถานะ", options=STATUSES, required=True),
                    "grade": st.column_config.SelectboxColumn("เกรด", options=GRADES, required=True),
                    "section": st.column_config.TextColumn("Sec"),
                    "ลบ": st.column_config.CheckboxColumn("🗑️", width="small"),
                },
                hide_index=True, width="stretch", height=520, key=f"editor_{student}")
            s1, s2 = st.columns([1, 1])
            if s1.button("💾 บันทึกการแก้ไข", type="primary", width="stretch"):
                orig = view.set_index("id")
                changed = deleted = 0
                for _, r in edited.iterrows():
                    rid = int(r["id"])
                    if r["ลบ"]:
                        run("DELETE FROM records WHERE id=?", (rid,))
                        deleted += 1
                        continue
                    o = orig.loc[rid]
                    grade = r["grade"] if r["status"] == "เรียนแล้ว" else "-"
                    if o["code"] not in BY_CODE and not o["placeholder"] and (r["name"] or "").strip()                             and r["name"] != o["name"]:
                        run("UPDATE records SET name=? WHERE id=?", (r["name"].strip(), rid))
                        changed += 1
                    if (int(r["ac_year"]), r["term"], r["status"], grade, r["section"] or "") != \
                            (int(o["ac_year"]), o["term"], o["status"], o["grade"], o["section"] or ""):
                        run("UPDATE records SET ac_year=?, term=?, status=?, grade=?, section=? WHERE id=?",
                            (int(r["ac_year"]), r["term"], r["status"], grade, r["section"] or "", rid))
                        changed += 1
                st.toast(f"แก้ไข {changed} · ลบ {deleted} รายการ", icon="💾")
                st.rerun()
            s2.download_button("สำรองข้อมูล (CSV)", df.drop(columns="sort").to_csv(index=False).encode("utf-8-sig"),
                               file_name=f"degree_plan_{student}.csv", mime="text/csv", width="stretch")
            st.caption("เปลี่ยนสถานะจาก 'วางแผน' เป็น 'เรียนแล้ว' แล้วเลือกเกรดได้ในตารางเลย · ติ๊ก 🗑️ แล้วกดบันทึกเพื่อลบ")

# ============================================================ TAB 4: รายวิชาในหลักสูตร
with tabs[3]:
    q = st.text_input("🔎 ค้นหา", placeholder="รหัส ชื่อวิชา หรือคำในคำอธิบาย เช่น network, ฐานข้อมูล")
    view_mode = st.segmented_control("มุมมอง", ["รายการ", "แผนผังวิชาบังคับก่อน"], default="รายการ")
    if view_mode == "แผนผังวิชาบังคับก่อน":
        scope = st.pills("แสดงหมวด", list(GROUP_LABEL), format_func=GROUP_LABEL.get,
                         selection_mode="multi", default=["CORE", "REQ"])
        color = {"passed": "#c8e6c9", "progress": "#cde2fb", "plan": "#eeeeee", "failed": "#ffcdd2", "none": "#ffffff"}
        lines = ['digraph G { rankdir=LR; bgcolor="transparent"; node [shape=box, style="rounded,filled", fontname="Tahoma", fontsize=10];']
        shown = {c["code"] for c in CUR["courses"] if c["group"] in (scope or [])}
        for c in CUR["courses"]:
            reqs = re.findall(r"[A-Z]{2}\d{3}", c["prereq"])
            if c["code"] in shown:
                for r in reqs:
                    shown.add(r)
        for code in shown:
            if code in BY_CODE:
                s = course_state(code, df)
                lines.append(f'"{code}" [label="{fmt_code(code)}\\n{BY_CODE[code]["name"][:28]}", fillcolor="{color[s]}"];')
        for c in CUR["courses"]:
            if c["code"] in shown:
                for r in re.findall(r"[A-Z]{2}\d{3}", c["prereq"]):
                    style = "" if "สอบได้" in c["prereq"] else ' [style=dashed]'
                    lines.append(f'"{r}" -> "{c["code"]}"{style};')
        lines.append("}")
        st.graphviz_chart("\n".join(lines), width="stretch")
        st.caption("เขียว = ผ่าน · ฟ้า = กำลังเรียน · เทา = วางแผน · แดง = ไม่ผ่าน · ขาว = ยังไม่ได้ลง · เส้นประ = แค่ 'เคยเรียน'")
    else:
        ql = q.strip().lower().replace(" ", "")
        for r in CUR["requirements"]:
            courses = [c for c in CUR["courses"] if c["group"] == r["key"]]
            if ql:
                courses = [c for c in courses if ql in (c["code"] + c["name"] + c["name_th"] + c["desc_th"] + c["desc_en"]).lower().replace(" ", "")]
            if not courses:
                continue
            st.markdown(f"### {r['label']} ({r['credits']} หน่วยกิต)")
            if r["key"] == "ELEC":
                st.caption("เลือกไม่น้อยกว่า 18 หน่วยกิต · เลือกวิชาเฉพาะของสาขาคอมพิวเตอร์อื่นในคณะได้ไม่เกิน 18 นก. · สหกิจ: CO 301 + CS 390 = 9 นก.")
            if r["key"] == "FREE":
                st.caption("เลือกวิชาที่เปิดสอนในมหาวิทยาลัยที่ไม่ใช่วิชาศึกษาทั่วไป และคณะอนุมัติ ไม่น้อยกว่า 6 หน่วยกิต")
            for sub in dict.fromkeys(c["subgroup"] for c in courses):
                st.markdown(f"**{sub}**")
                for c in [x for x in courses if x["subgroup"] == sub]:
                    s = course_state(c["code"], df)
                    icon = STATUS_STYLE[s][0]
                    pre = f" · 🔒 {c['prereq']}" if c["prereq"] else ""
                    with st.expander(f"{icon} {fmt_code(c['code'])} {c['name']} · {c['credits']} นก.{pre}"):
                        course_card(c["code"], df)

# ============================================================ TAB 5: ตารางเรียน
with tabs[4]:
    if df.empty:
        st.info("ยังไม่มีวิชา")
    else:
        open_rows = df[df["status"] != "เรียนแล้ว"]
        src = open_rows if not open_rows.empty else df
        terms_avail = src[["ac_year", "term", "sort"]].drop_duplicates().sort_values("sort").reset_index(drop=True)
        labels = [term_name(r.ac_year, r.term) for r in terms_avail.itertuples()]
        cur_rows = df[df["status"] == "กำลังเรียน"]
        default = labels[0]
        if not cur_rows.empty:
            default = term_name(cur_rows.iloc[0]["ac_year"], cur_rows.iloc[0]["term"])
        picked = st.segmented_control("เลือกเทอมที่จะจัดตาราง", labels, default=default, key="tt_term") or default
        y, t = terms_avail.iloc[labels.index(picked)][["ac_year", "term"]]
        tdf = df[(df["ac_year"] == y) & (df["term"] == t) & (df["placeholder"] == 0)]
        ids = tuple(int(i) for i in tdf["id"]) or (-1,)
        slots = query(f"SELECT s.*, r.code, r.name, r.section FROM slots s JOIN records r ON r.id=s.record_id "
                      f"WHERE s.record_id IN ({','.join('?' * len(ids))})", ids)

        a, b = st.columns([1, 2.2])
        with a:
            st.markdown("**เพิ่มเวลาเรียน**")
            with st.form("slot", clear_on_submit=True):
                rid = st.selectbox("วิชา", tdf["id"], format_func=lambda i: f"{fmt_code(tdf.set_index('id').loc[i, 'code'])} {tdf.set_index('id').loc[i, 'name']}")
                d = st.selectbox("วัน", DAYS)
                c1, c2 = st.columns(2)
                s_t = c1.time_input("เริ่ม", time(9, 0), step=1800)
                e_t = c2.time_input("เลิก", time(12, 0), step=1800)
                room = st.text_input("ห้อง (ถ้ามี)")
                if st.form_submit_button("เพิ่ม", type="primary", width="stretch"):
                    if e_t <= s_t:
                        st.error("เวลาเลิกต้องหลังเวลาเริ่ม")
                    elif rid is not None:
                        run("INSERT INTO slots (record_id, day, start, end, room) VALUES (?,?,?,?,?)",
                            (int(rid), d, s_t.strftime("%H:%M"), e_t.strftime("%H:%M"), room))
                        st.rerun()
            if not slots.empty:
                rm = st.selectbox("ลบช่วงเวลา", slots["id"],
                                  format_func=lambda i: (lambda s: f"{fmt_code(s['code'])} {s['day']} {s['start']}-{s['end']}")(slots.set_index('id').loc[i]))
                if st.button("ลบ", width="stretch"):
                    run("DELETE FROM slots WHERE id=?", (int(rm),))
                    st.rerun()
            no_time = [fmt_code(c) for c in tdf["code"] if slots.empty or c not in set(slots["code"])]
            if no_time:
                st.caption("ยังไม่ได้ใส่เวลา: " + ", ".join(no_time))

        with b:
            if slots.empty:
                st.info("ยังไม่มีเวลาเรียนในเทอมนี้")
            else:
                sl = slots.copy()
                sl["s"] = sl["start"].map(time_to_min)
                sl["e"] = sl["end"].map(time_to_min)
                # หาเวลาชน
                conflicts = []
                for dname, g in sl.groupby("day"):
                    g = g.sort_values("s").to_dict("records")
                    for i in range(len(g)):
                        for j in range(i + 1, len(g)):
                            if g[j]["s"] < g[i]["e"]:
                                conflicts.append((dname, g[i], g[j]))
                conflict_ids = {x["id"] for _, p, q2 in conflicts for x in (p, q2)}
                lo = min(8 * 60, sl["s"].min() // 60 * 60)
                hi = max(17 * 60, -(-sl["e"].max() // 60) * 60)
                days_used = [d for d in DAYS if d in set(sl["day"]) or DAYS.index(d) < 5]
                rows_n = (hi - lo) // 30
                palette = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
                ccol = {code: palette[i % len(palette)] for i, code in enumerate(sorted(tdf["code"]))}
                html = [f"<div style='display:grid;grid-template-columns:72px repeat({len(days_used)},1fr);"
                        f"grid-template-rows:28px repeat({rows_n},22px);gap:0;font-size:.78rem;"
                        f"border:1px solid rgba(128,128,128,.3);border-radius:8px;overflow:hidden'>"]
                html.append("<div></div>")
                for i, d in enumerate(days_used):
                    html.append(f"<div style='grid-column:{i + 2};grid-row:1;text-align:center;font-weight:600;"
                                f"padding-top:5px;border-left:1px solid rgba(128,128,128,.2)'>{d}</div>")
                for k in range(rows_n):
                    m_ = lo + k * 30
                    lbl = f"{m_ // 60:02d}:00" if m_ % 60 == 0 else ""
                    html.append(f"<div style='grid-column:1;grid-row:{k + 2};opacity:.6;padding-left:6px;"
                                f"border-top:1px solid rgba(128,128,128,{.18 if m_ % 60 == 0 else .06})'>{lbl}</div>")
                    for i in range(len(days_used)):
                        html.append(f"<div style='grid-column:{i + 2};grid-row:{k + 2};border-left:1px solid rgba(128,128,128,.2);"
                                    f"border-top:1px solid rgba(128,128,128,{.18 if m_ % 60 == 0 else .06})'></div>")
                for _, s in sl.iterrows():
                    if s["day"] not in days_used:
                        continue
                    ci = days_used.index(s["day"]) + 2
                    r0 = (s["s"] - lo) // 30 + 2
                    r1 = -(-(s["e"] - lo) // 30) + 2
                    colr = ccol.get(s["code"], ACCENT)
                    border = "2px solid #c62828" if s["id"] in conflict_ids else f"1px solid {colr}"
                    room_txt = f"<br>📍 {s['room']}" if s["room"] else ""
                    sec_txt = f" · sec {s['section']}" if s["section"] else ""
                    html.append(f"<div style='grid-column:{ci};grid-row:{r0}/{r1};margin:1px 3px;padding:3px 5px;"
                                f"border-radius:6px;background:{colr}22;border:{border};border-left:4px solid {colr};"
                                f"overflow:hidden;z-index:1'><b>{fmt_code(s['code'])}</b>{sec_txt}<br>"
                                f"{s['start']}–{s['end']}{room_txt}</div>")
                html.append("</div>")
                st.markdown("".join(html), unsafe_allow_html=True)
                if conflicts:
                    for dname, p, q2 in conflicts:
                        st.error(f"⛔ เวลาชน วัน{dname}: {fmt_code(p['code'])} ({p['start']}-{p['end']}) กับ "
                                 f"{fmt_code(q2['code'])} ({q2['start']}-{q2['end']})")
                hrs = (sl["e"] - sl["s"]).sum() / 60
                st.caption(f"รวม {int(tdf['credits'].sum())} หน่วยกิต · เรียนในห้อง {hrs:.1f} ชม./สัปดาห์")

# ============================================================ TAB 6: คำนวณเกรด
with tabs[5]:
    a, b = st.columns(2)
    with a:
        st.subheader("ถ้าเทอมนี้ได้เกรดแบบนี้…")
        cand = df[(df["status"] != "เรียนแล้ว") & (df["placeholder"] == 0)] if not df.empty else df
        if cand.empty:
            st.info("ไม่มีวิชาที่กำลังเรียน/วางแผน")
        else:
            next_terms = cand[["ac_year", "term", "sort"]].drop_duplicates().sort_values("sort")
            labels = [term_name(r.ac_year, r.term) for r in next_terms.itertuples()]
            chosen = st.multiselect("คิดรวมเทอม", labels, default=labels[:1])
            pts, cr = (graded["credits"] * graded["grade"].map(GRADE_POINTS)).sum() if not graded.empty else 0.0, gpax_cr
            sim_pts, sim_cr = 0.0, 0
            for r in cand.itertuples():
                if term_name(r.ac_year, r.term) not in chosen:
                    continue
                g = st.select_slider(f"{fmt_code(r.code)} {r.name} ({r.credits} นก.)", list(GRADE_POINTS),
                                     value="B", key=f"sim_{r.id}")
                sim_pts += GRADE_POINTS[g] * r.credits
                sim_cr += r.credits
            if sim_cr:
                new_gpax = (pts + sim_pts) / (cr + sim_cr)
                st.metric("GPA เฉพาะวิชาที่จำลอง", f"{sim_pts / sim_cr:.2f}")
                st.metric("GPAX ใหม่", f"{new_gpax:.2f}", delta=f"{new_gpax - gpax:+.2f}")
    with b:
        st.subheader("ต้องได้เฉลี่ยเท่าไหร่ถึงจะถึงเป้า")
        target = st.number_input("เป้าหมาย GPAX", 1.0, 4.0, float(prof["target_gpax"] or 3.25), 0.05)
        remaining_default = max(CUR["total_credits"] - gpax_cr, 0)
        rem = st.number_input("หน่วยกิตที่เหลือที่จะมีเกรด", 0, 200, int(remaining_default),
                              help="ค่าเริ่มต้น = 136 − หน่วยกิตที่มีเกรดแล้ว")
        pts = (graded["credits"] * graded["grade"].map(GRADE_POINTS)).sum() if not graded.empty else 0.0
        if rem > 0:
            need = (target * (gpax_cr + rem) - pts) / rem
            if need > 4:
                st.error(f"ต้องได้เฉลี่ย {need:.2f} — เกิน 4.00 เป็นไปไม่ได้แล้วในหน่วยกิตที่เหลือ")
            elif need <= 0:
                st.success("ถึงเป้าแน่นอน ต่อให้ได้ F ทั้งหมดก็ยังเกินเป้า 😄")
            else:
                st.metric("ต้องได้เกรดเฉลี่ยในวิชาที่เหลือ", f"{need:.2f}")
                st.progress(need / 4)
        st.caption("อ้างอิงเกณฑ์ทั่วไป: เกียรตินิยมอันดับ 1 ≥ 3.50 · อันดับ 2 ≥ 3.25 (ตรวจระเบียบมหาวิทยาลัยประกอบ "
                   "เช่น ต้องไม่เคยได้ F/ไม่เคยลงซ้ำ)")
