"""สร้าง curriculum_cs.json จากข้อความที่สกัดจาก PDF หลักสูตร ปีการศึกษา 2567 (สาขาวิทยาการคอมพิวเตอร์)
- รายชื่อวิชา / หน่วยกิต / วิชาบังคับก่อน / หมวด : พิมพ์ตามตารางหน้า 5-10 ของ PDF
- คำอธิบายรายวิชา (ไทย+อังกฤษ) และชื่อวิชาภาษาไทย : parse อัตโนมัติจากหน้า 52-81
- แผนการศึกษา 6 แบบ (รุ่น 1/1, 1/2, 2 x ปกติ/สหกิจ) : หน้า 23-29
รัน:  python build_data.py   (ต้องมี pdf_text.txt อยู่ในโฟลเดอร์เดียวกัน)
"""
import json, re, pathlib

HERE = pathlib.Path(__file__).parent

# ---------------------------------------------------------------- รายวิชา
# (code, name, credits, prereq_text, group, subgroup)
GE, CORE, REQ, ELEC = "GE", "CORE", "REQ", "ELEC"
C = []
def add(group, sub, rows):
    for code, name, cr, pre in rows:
        C.append(dict(code=code, name=name, credits=cr, prereq=pre, group=group, subgroup=sub))

add(GE, "กลุ่มวิชาภาษาอังกฤษ", [
    ("EN101", "Everyday English", 3, ""),
    ("EN102", "Social English", 3, ""),
    ("EN103", "Global English", 3, ""),
])
add(GE, "กลุ่มวิชาบูรณาการทักษะวิชาชีพ", [
    ("GE101", "Thinking Skills for Lifelong Learning", 3, ""),
    ("GE102", "Citizenship and Social Transformation", 3, ""),
    ("GE103", "Technology and Innovation for the Future", 3, ""),
    ("GE104", "Aesthetics and Well-being for Life", 3, ""),
    ("GE105", "Global Alliance and Emerging Issues", 3, ""),
    ("GE106", "Financial Literacy and Sustainable Development", 3, ""),
    ("GE107", "Entrepreneurial Spirit and Leadership Skills", 3, ""),
])
add(CORE, "กลุ่มวิชาแกน", [
    ("CS101", "Fundamental Theorem of Calculus", 3, ""),
    ("CS250", "Discrete Structures", 3, "CS311"),          # PDF เขียน "CS 311" (ไม่มีคำว่าสอบได้)
    ("IT494", "Legal and Ethical Aspects of Information Technology", 3, ""),
    ("ST207", "Probability and Statistics", 3, ""),
])
add(REQ, "กลุ่มประเด็นด้านองค์กรและระบบสารสนเทศ", [
    ("CS100", "Introduction to Computational Thinking", 3, ""),
    ("CS436", "Software Engineering", 3, "สอบได้ CS310"),
    ("IT446", "Human-Computer Interaction", 3, ""),
])
add(REQ, "กลุ่มเทคโนโลยีเพื่องานประยุกต์", [
    ("CS497", "Computer Science Project I", 1, "สอบได้ CS403"),
    ("CS498", "Computer Science Project II", 3, "สอบได้ CS497"),
    ("IT358", "Technology Entrepreneurship", 3, ""),
    ("IT359", "Ideas Generation for Technology Start-up Ventures", 3, ""),
])
add(REQ, "กลุ่มเทคโนโลยีและวิธีการทางซอฟต์แวร์", [
    ("CS310", "Computer Programming I", 3, ""),
    ("CS311", "Computer Programming II", 3, "สอบได้ CS310"),
    ("CS318", "Object-Oriented Programming", 3, "สอบได้ CS310"),
    ("CS350", "Data Structures", 3, "สอบได้ CS311"),
    ("CS410", "Organization of Programming Languages", 3, "สอบได้ CS311"),
    ("CS460", "Artificial Intelligence", 3, "สอบได้ CS310"),
    ("CS461", "Neural Networks and Deep Learning", 3, "สอบได้ ST207"),
    ("CS462", "Data Analytics and Mining", 3, "สอบได้ ST207"),
])
add(REQ, "กลุ่มโครงสร้างพื้นฐานของระบบ", [
    ("CS403", "Systems Analysis and Design", 3, "สอบได้ CS310"),
    ("CS413", "Automata, Computability, and Formal Languages", 3, "สอบได้ CS311"),
    ("CS423", "Internet of Things and Applications", 3, "สอบได้ CS100"),
    ("CS430", "Database Systems", 3, "สอบได้ CS310"),
    ("CS441", "Algorithms Analysis and Design", 3, "สอบได้ CS350"),
    ("CS448", "Cybersecurity", 3, "สอบได้ CS454"),
    ("CS454", "Computer Communication Networks", 3, ""),
])
add(REQ, "กลุ่มฮาร์ดแวร์และสถาปัตยกรรมคอมพิวเตอร์", [
    ("CS320", "Computer Organization and Architecture", 3, ""),
    ("CS422", "Operating Systems", 3, ""),
])
add(ELEC, "วิชาชีพคอมพิวเตอร์ (Cooperative Education)", [
    ("CO301", "Pre-Cooperative Education", 3, ""),
    ("CS390", "Cooperative Education", 6, "สอบได้ CO301 และ CS436"),
])
add(ELEC, "การวิจัยทางด้านคอมพิวเตอร์ (Computer Research)", [
    ("CS202", "Introduction to Business Computing", 3, ""),
    ("CS414", "Compiler Construction", 3, "สอบได้ CS413"),
    ("CS490", "Seminar", 3, "สอบได้วิชาเฉพาะด้าน-บังคับอย่างน้อย 3 วิชา"),
    ("CS491", "Special Topics I", 3, "สอบได้วิชาเฉพาะด้าน-บังคับอย่างน้อย 3 วิชา"),
    ("CS492", "Special Topics II", 3, "สอบได้วิชาเฉพาะด้าน-บังคับอย่างน้อย 3 วิชา"),
    ("CS493", "Special Topics III", 3, "สอบได้วิชาเฉพาะด้าน-บังคับอย่างน้อย 3 วิชา"),
])
add(ELEC, "ความมั่นคงปลอดภัยทางไซเบอร์ (Cybersecurity)", [
    ("CS446", "Cloud Computing", 3, "สอบได้ CS320"),
    ("CS447", "Blockchain and Cryptography Technology", 3, "สอบได้ CS454"),
    ("CS457", "Computer Security", 3, "สอบได้ CS454"),
    ("CS458", "Wireless and Mobile Networks", 3, "สอบได้ CS454"),
    ("CS459", "Network Design and Management", 3, "สอบได้ CS454"),
    ("CS471", "Ethical Hacking and Penetration Testing", 3, "สอบได้ CS454 และ CS310"),
    ("CS472", "Risk Assessment and Contingency Planning", 3, "สอบได้ CS454 และ CS310"),
    ("CS473", "Incident Response Management", 3, "สอบได้ CS454 และ CS310"),
    ("CS474", "Secure Software Design", 3, "สอบได้ CS403"),
    ("CS475", "Cloud Systems Security", 3, "สอบได้ CS454 และ CS310"),
])
add(ELEC, "วิทยาศาสตร์ทางข้อมูล (Data Science)", [
    ("CS431", "Advanced Database Systems", 3, "สอบได้ CS430"),
    ("CS432", "Distributed Database Systems", 3, "สอบได้ CS430"),
    ("CS434", "Data Mining", 3, "สอบได้ CS430"),
    ("CS443", "Data Warehousing", 3, "สอบได้ CS430"),
    ("CS445", "Big Data Systems", 3, "สอบได้ CS430"),
    ("CS463", "Text Analytics", 3, "สอบได้ CS486"),
    ("CS486", "Text Processing", 3, "สอบได้ CS310"),
    ("CS487", "R Programming", 3, "สอบได้ ST207"),
    ("CS488", "Data Visualization", 3, ""),
    ("CS489", "Machine Learning", 3, "สอบได้ CS462 และ ST207"),
    ("IT427", "Introduction to Business Intelligence System", 3, ""),
])
add(ELEC, "เทคโนโลยีทางด้านสื่อ (Media Technology)", [
    ("CS469", "Computer Simulation", 3, "สอบได้ CS310"),
    ("CS480", "Computer Graphics", 3, ""),
    ("CS481", "Digital Signal and Image Processing", 3, ""),
    ("CS483", "Image and Video Processing", 3, "สอบได้ CS310"),
    ("CS484", "Virtual and Augmented Reality", 3, ""),
    ("CS485", "Multimedia Technology", 3, ""),
])
add(ELEC, "การพัฒนาซอฟต์แวร์ (Software Development)", [
    ("CS319", "Internet Programming I", 3, "สอบได้ CS310"),
    ("CS356", "Mobile Application Development I", 3, "สอบได้ CS310"),
    ("CS357", "Mobile Application Development II", 3, "สอบได้ CS356"),
    ("CS402", "Computer Applications in Business", 3, "สอบได้ CS403"),
    ("CS411", "Object-Oriented Analysis and Design", 3, "สอบได้ CS311"),
    ("CS415", "Internet Programming II", 3, "สอบได้ CS319"),
    ("CS416", "Enterprise Application Development", 3, "สอบได้ CS403"),
])
# วิชาที่ PDF ระบุไว้ท้ายหมวดวิชาเลือกเสรี (หน้า 10)
add("FREE", "วิชาเลือกเสรีที่หลักสูตรแนะนำ", [
    ("CS204", "Introduction to Data Science", 3, ""),
])

# ---------------------------------------------------------------- คำอธิบายรายวิชา
lines = (HERE / "pdf_text.txt").read_text(encoding="utf-8").splitlines()
start = next(i for i, l in enumerate(lines) if l.strip() == "คำอธิบายรายวิชา")
end = next(i for i, l in enumerate(lines) if i > start + 5 and l.strip() == "คำอธิบายรายวิชา")
sec = [l for l in lines[start:end]
       if not l.startswith("=====PAGE") and "หลักสูตรปริญญาตรี คณะเทคโนโลยีสารสนเทศ" not in l]

th_head = re.compile(r"^\s*([ก-๙]{1,4}\.)\s*(\d{3})\s+(.+?)\s+(\d)\s*\(\s*(\d+)\s*[–-]\s*(\d+)\s*[–-]\s*(\d+)\s*\)\s*$")
en_head = re.compile(r"^\s*([A-Z]{2})\s*(\d{3})\s+(.+?)\s*$")
heads = [i for i, l in enumerate(sec) if th_head.match(l)]
desc = {}
for n, i in enumerate(heads):
    m = th_head.match(sec[i])
    j = i + 1
    while j < len(sec) and not sec[j].strip():
        j += 1
    e = en_head.match(sec[j]) if j < len(sec) else None
    if not e:
        continue
    code = e.group(1) + e.group(2)
    stop = heads[n + 1] if n + 1 < len(heads) else len(sec)
    body = sec[j + 1:stop]
    # ตัดหัวข้อกลุ่ม (เช่น "กลุ่มวิชา...(9 หน่วยกิต)" / "2. หมวดวิชาเฉพาะ") ที่อยู่ท้าย body
    while body and (not body[-1].strip() or re.search(r"หน่วยกิต\)?\s*$|^\s*\d\.\d?\s|^\s*กลุ่ม", body[-1])):
        body.pop()
    pre = ""
    if body and body[0].strip().startswith("วิชาบังคับก่อน"):
        pre = body.pop(0).split(":", 1)[-1].strip()
    th_lines, en_lines = [], []
    for l in body:
        s = l.strip()
        if not s:
            continue
        thai = len(re.findall(r"[ก-๙]", s))
        (en_lines if (en_lines or thai == 0) else th_lines).append(s)
    def join(ls, sep):
        return re.sub(r"\s+", " ", sep.join(ls)).strip()
    desc[code] = dict(name_th=m.group(3).strip(), hours=f"{m.group(5)}-{m.group(6)}-{m.group(7)}",
                      prereq_th=pre, desc_th=join(th_lines, ""), desc_en=join(en_lines, " "))

for c in C:
    d = desc.get(c["code"], {})
    c.update(name_th=d.get("name_th", ""), hours=d.get("hours", ""),
             desc_th=d.get("desc_th", ""), desc_en=d.get("desc_en", ""))

# ---------------------------------------------------------------- แผนการศึกษา
# cohort keys: 11N 11C 12N 12C 2N 2C  (N=ปกติ, C=สหกิจ)
ALL = ["11N", "11C", "12N", "12C", "2N", "2C"]
A1 = ["11N", "11C", "12N", "12C"]        # รุ่น 1/1 + 1/2
R2 = ["2N", "2C"]
NOR = ["11N", "12N", "2N"]
# (ปีที่, เทอม, รหัส/placeholder, cohorts)   เทอม: "1/1","1/2"(เฉพาะปี1),"1","2","S"
P = [
    (1, "1/1", "GE101", ["11N", "11C"]), (1, "1/1", "CS100", ["11N", "11C"]),
    (1, "1/2", "GE101", ["12N", "12C"]),
    *[(1, "1/2", c, A1) for c in ["GE102", "GE103", "CS310", "EN101", "IT446"]],
    *[(1, "2", c, ALL) for c in ["GE104", "GE106", "GE107", "ST207", "CS101"]],
    (1, "2", "CS311", A1), (1, "2", "CS310", R2),
    (1, "S", "CS100", ["12N", "12C", "2N", "2C"]), (1, "S", "GE101", R2),
    *[(2, "1", c, ALL) for c in ["CS318", "IT494", "CS436", "EN102"]],
    (2, "1", "CS350", A1), (2, "1", "GE105", A1), (2, "1", "IT446", R2),
    *[(2, "2", c, ALL) for c in ["CS250", "CS320", "CS413", "CS403", "CS454"]],
    (2, "2", "CS311", R2),
    (2, "S", "FREE1", ["11C", "12C"]), (2, "S", "FREE2", ["11C", "12C"]),
    *[(2, "S", c, R2) for c in ["EN101", "GE102", "GE103"]],
    *[(3, "1", c, ALL) for c in ["CS430", "CS448", "EN103", "ELEC1"]],
    (3, "1", "CS422", A1), (3, "1", "CS441", A1), (3, "1", "CS350", R2), (3, "1", "GE105", R2),
    *[(3, "2", c, ALL) for c in ["CS423", "IT359", "CS460", "CS410", "CS462", "ELEC2"]],
    (3, "2", "CS497", A1),
    *[(4, "1", c, ALL) for c in ["CS461", "ELEC3", "IT358"]],
    (4, "1", "CS498", A1), (4, "1", "ELEC4", NOR), (4, "1", "CO301", ["11C", "12C"]),
    *[(4, "1", c, R2) for c in ["CS497", "CS441", "CS422"]],
    (4, "2", "ELEC5", NOR), (4, "2", "ELEC6", NOR),
    (4, "2", "FREE1", NOR + ["2C"]), (4, "2", "FREE2", NOR + ["2C"]),
    (4, "2", "CS390", ["11C", "12C"]), (4, "2", "CO301", ["2C"]), (4, "2", "CS498", R2),
    (4, "S", "CS390", ["2C"]),
]
plans = {k: [] for k in ALL}
for yr, term, code, cohorts in P:
    for k in cohorts:
        plans[k].append(dict(year=yr, term=term, code=code))

credit = {c["code"]: c["credits"] for c in C}
for k, rows in plans.items():
    tot = sum(credit.get(r["code"], 3) for r in rows)
    assert tot == 136, (k, tot)

out = dict(
    title="หลักสูตรวิทยาศาสตรบัณฑิต สาขาวิชาวิทยาการคอมพิวเตอร์ ปีการศึกษา 2567",
    faculty="คณะเทคโนโลยีสารสนเทศและนวัตกรรม มหาวิทยาลัยกรุงเทพ",
    total_credits=136,
    requirements=[
        dict(key="GE", label="หมวดวิชาศึกษาทั่วไป", credits=30, subs=[["กลุ่มวิชาภาษาอังกฤษ", 9], ["กลุ่มวิชาบูรณาการทักษะวิชาชีพ", 21]]),
        dict(key="CORE", label="กลุ่มวิชาแกน", credits=12, subs=[]),
        dict(key="REQ", label="กลุ่มวิชาเฉพาะด้าน-บังคับ", credits=70, subs=[
            ["กลุ่มประเด็นด้านองค์กรและระบบสารสนเทศ", 9], ["กลุ่มเทคโนโลยีเพื่องานประยุกต์", 10],
            ["กลุ่มเทคโนโลยีและวิธีการทางซอฟต์แวร์", 24], ["กลุ่มโครงสร้างพื้นฐานของระบบ", 21],
            ["กลุ่มฮาร์ดแวร์และสถาปัตยกรรมคอมพิวเตอร์", 6]]),
        dict(key="ELEC", label="กลุ่มวิชาเฉพาะด้าน-เลือก", credits=18, subs=[]),
        dict(key="FREE", label="หมวดวิชาเลือกเสรี", credits=6, subs=[]),
    ],
    courses=C,
    plans=plans,
)
(HERE / "curriculum_cs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
missing = [c["code"] for c in C if not c["desc_th"]]
print(len(C), "courses;", len(desc), "descriptions parsed; missing desc:", missing)
