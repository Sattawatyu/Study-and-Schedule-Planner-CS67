import streamlit as st
import sqlite3
import pandas as pd
import re

# ---------------------------------
# 1. ฟังก์ชันจัดการฐานข้อมูล (พร้อมระบบ Auto-Migration ไม่ให้ข้อมูลหาย)
# ---------------------------------
def get_db_connection():
    conn = sqlite3.connect('study_planner.db', check_same_thread=False)
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    # 1. สร้างตารางโครงสร้างพื้นฐาน (เผื่อสำหรับคนที่ยังไม่เคยมีตาราง)
    c.execute('''CREATE TABLE IF NOT EXISTS courses (course_code TEXT PRIMARY KEY, course_name TEXT, credits INTEGER, prerequisite TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS study_plans (plan_id INTEGER PRIMARY KEY AUTOINCREMENT, student_name TEXT, course_code TEXT, term TEXT, academic_year TEXT, status TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS profiles (student_name TEXT PRIMARY KEY, major TEXT)''')
    
    # 2. 🚀 ระบบ Auto-Migration (เช็คและเพิ่มคอลัมน์ใหม่โดยไม่ลบข้อมูลเก่า)
    
    # อัปเดตตาราง courses
    c.execute("PRAGMA table_info(courses)")
    course_cols = [col[1] for col in c.fetchall()]
    if 'category' not in course_cols:
        c.execute("ALTER TABLE courses ADD COLUMN category TEXT DEFAULT 'ทั่วไป'")
        
    # อัปเดตตาราง study_plans
    c.execute("PRAGMA table_info(study_plans)")
    plan_cols = [col[1] for col in c.fetchall()]
    if 'day_of_week' not in plan_cols: c.execute("ALTER TABLE study_plans ADD COLUMN day_of_week TEXT DEFAULT '-'")
    if 'start_time' not in plan_cols: c.execute("ALTER TABLE study_plans ADD COLUMN start_time TEXT DEFAULT '-'")
    if 'end_time' not in plan_cols: c.execute("ALTER TABLE study_plans ADD COLUMN end_time TEXT DEFAULT '-'")
    if 'grade' not in plan_cols: c.execute("ALTER TABLE study_plans ADD COLUMN grade TEXT DEFAULT '-'")
    if 'section' not in plan_cols: c.execute("ALTER TABLE study_plans ADD COLUMN section TEXT DEFAULT '-'")

    # 3. จัดการโปรไฟล์เริ่มต้น
    c.execute('SELECT COUNT(*) FROM profiles')
    if c.fetchone()[0] == 0:
        c.execute('INSERT OR IGNORE INTO profiles VALUES (?, ?)', ('Manee', 'วิทยาการคอมพิวเตอร์ (CS)'))
    
    # 4. อัปเดตรายวิชา (ใช้เทคนิค UPDATE เพื่อใส่หมวดหมู่ให้วิชาที่เคยถูกบันทึกไปแล้ว)
    # ข้อมูลรายวิชาทั้งหมดจากหลักสูตรปี 2567 คณะเทคโนโลยีสารสนเทศและนวัตกรรม
    sample_courses = [
        # ==========================================
        # หมวดวิชาศึกษาทั่วไป (GE)
        # ==========================================
        ('EN101', 'Everyday English', 3, 'ไม่มี', 'GE (หมวดวิชาศึกษาทั่วไป)'),
        ('EN102', 'Social English', 3, 'ไม่มี', 'GE (หมวดวิชาศึกษาทั่วไป)'),
        ('EN103', 'Global English', 3, 'ไม่มี', 'GE (หมวดวิชาศึกษาทั่วไป)'),
        ('GE101', 'Thinking Skills for Lifelong Learning', 3, 'ไม่มี', 'GE (หมวดวิชาศึกษาทั่วไป)'),
        ('GE102', 'Citizenship and Social Transformation', 3, 'ไม่มี', 'GE (หมวดวิชาศึกษาทั่วไป)'),
        ('GE103', 'Technology and Innovation for the Future', 3, 'ไม่มี', 'GE (หมวดวิชาศึกษาทั่วไป)'),
        ('GE104', 'Aesthetics and Well-being for Life', 3, 'ไม่มี', 'GE (หมวดวิชาศึกษาทั่วไป)'),
        ('GE105', 'Global Alliance and Emerging Issues', 3, 'ไม่มี', 'GE (หมวดวิชาศึกษาทั่วไป)'),
        ('GE106', 'Financial Literacy and Sustainable Development', 3, 'ไม่มี', 'GE (หมวดวิชาศึกษาทั่วไป)'),
        ('GE107', 'Entrepreneurial Spirit and Leadership Skills', 3, 'ไม่มี', 'GE (หมวดวิชาศึกษาทั่วไป)'),

        # ==========================================
        # สาขาวิชาวิทยาการคอมพิวเตอร์ (CS)
        # ==========================================
        ('CS101', 'Fundamental Theorem of Calculus', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS250', 'Discrete Structures', 3, 'สอบได้ CS311', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('ST207', 'Probability and Statistics', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS100', 'Introduction to Computational Thinking', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS436', 'Software Engineering', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS497', 'Computer Science Project I', 1, 'สอบได้ CS403', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS498', 'Computer Science Project II', 3, 'สอบได้ CS497', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS310', 'Computer Programming I', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS311', 'Computer Programming II', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS318', 'Object-Oriented Programming', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS350', 'Data Structures', 3, 'สอบได้ CS311', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS410', 'Organization of Programming Languages', 3, 'สอบได้ CS311', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS460', 'Artificial Intelligence', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS461', 'Neural Networks and Deep Learning', 3, 'สอบได้ ST207', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS462', 'Data Analytics and Mining', 3, 'สอบได้ ST207', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS403', 'Systems Analysis and Design', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS413', 'Automata, Computability and Formal Languages', 3, 'สอบได้ CS311', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS423', 'Internet of Things and Applications', 3, 'สอบได้ CS100', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS430', 'Database Systems', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS441', 'Algorithms Analysis and Design', 3, 'สอบได้ CS350', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS448', 'Cybersecurity', 3, 'สอบได้ CS454', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS454', 'Computer Communication Networks', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS320', 'Computer Organization and Architecture', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS422', 'Operating Systems', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CO301', 'Pre-Cooperative Education', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS390', 'Cooperative Education', 6, 'สอบได้ CO301 และ CS436', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS202', 'Introduction to Business Computing', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS414', 'Compiler Construction', 3, 'สอบได้ CS413', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS490', 'Seminar', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS491', 'Special Topics I', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS492', 'Special Topics II', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS493', 'Special Topics III', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS446', 'Cloud Computing', 3, 'สอบได้ CS320', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS447', 'Blockchain and Cryptography Technology', 3, 'สอบได้ CS454', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS457', 'Computer Security', 3, 'สอบได้ CS454', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS458', 'Wireless and Mobile Networks', 3, 'สอบได้ CS454', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS459', 'Network Design and Management', 3, 'สอบได้ CS454', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS471', 'Ethical Hacking and Penetration Testing', 3, 'สอบได้ CS454 และ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS472', 'Risk Assessment and Contingency Planning', 3, 'สอบได้ CS454 และ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS473', 'Incident Response Management', 3, 'สอบได้ CS454 และ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS474', 'Secure Software Design', 3, 'สอบได้ CS403', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS475', 'Cloud Systems Security', 3, 'สอบได้ CS454 และ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS431', 'Advanced Database Systems', 3, 'สอบได้ CS430', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS432', 'Distributed Database Systems', 3, 'สอบได้ CS430', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS434', 'Data Mining', 3, 'สอบได้ CS430', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS443', 'Data Warehousing', 3, 'สอบได้ CS430', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS445', 'Big Data Systems', 3, 'สอบได้ CS430', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS463', 'Text Analytics', 3, 'สอบได้ CS486', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS486', 'Text Processing', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS487', 'R Programming', 3, 'สอบได้ ST207', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS488', 'Data Visualization', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS489', 'Machine Learning', 3, 'สอบได้ CS462 และ ST207', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS469', 'Computer Simulation', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS480', 'Computer Graphics', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS481', 'Digital Signal and Image Processing', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS483', 'Image and Video Processing', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS484', 'Virtual and Augmented Reality', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS485', 'Multimedia Technology', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS319', 'Internet Programming I', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS356', 'Mobile Application Development I', 3, 'สอบได้ CS310', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS357', 'Mobile Application Development II', 3, 'สอบได้ CS356', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS402', 'Computer Applications in Business', 3, 'สอบได้ CS403', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS411', 'Object-Oriented Analysis and Design', 3, 'สอบได้ CS311', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS415', 'Internet Programming II', 3, 'สอบได้ CS319', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS416', 'Enterprise Application Development', 3, 'สอบได้ CS403', 'CS (วิทยาการคอมพิวเตอร์)'),
        ('CS204', 'Introduction to Data Science', 3, 'ไม่มี', 'CS (วิทยาการคอมพิวเตอร์)'),

        # ==========================================
        # สาขาวิชาเทคโนโลยีสารสนเทศ (IT)
        # ==========================================
        ('IT494', 'Legal and Ethical Aspects of Information Technology', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT358', 'Technology Entrepreneurship', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT401', 'Information Systems for Management', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT360', 'Integrated Digital Marketing', 3, 'สอบได้ CS310', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT331', 'Computing Platform Technology', 3, 'สอบได้ CS310', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT365', 'Computer Graphics Applications for Information', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT423', 'Information Technology Strategic Management', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT373', 'User Experience and User Interface Design', 3, 'สอบได้ IT446', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT441', 'Cybersecurity Management', 3, 'สอบได้ IT435', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT446', 'Human-Computer Interaction', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT452', 'Information Technology Professional Communication', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT332', 'Cloud Computing Technology and Applications', 3, 'สอบได้ IT331', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT427', 'Introduction to Business Intelligence System', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT410', 'Web Programming', 3, 'สอบได้ CS310', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT420', 'Systems Analysis and Design', 3, 'สอบได้ CS310', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT440', 'Database Management Systems', 3, 'สอบได้ CS310', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT464', 'Web Administration', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT497', 'Information Technology Project I', 1, 'สอบได้ IT440 หรือ IT466', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT498', 'Information Technology Project II', 3, 'สอบได้ IT497', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT350', 'Data Structures and Fundamental Algorithms', 3, 'สอบได้ CS310', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT435', 'Computer Networks and Telecommunications', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT317', 'Programming for Information Technology Professionals', 3, 'สอบได้ CS310', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT319', 'Low-Code and No-Code Development Platform', 3, 'สอบได้ CS310', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT321', 'Principles of Information Retrieval', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT402', 'Enterprise Application Design and Development', 3, 'สอบได้ CS310', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT453', 'Robotic Process Automation Development', 3, 'สอบได้ CS310', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT465', 'Web Design and Implementation', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT466', 'Multimedia Technology', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT480', 'Games Design and Development', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT483', 'Introduction to Visual Effects', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT322', 'Information Technology Project Management', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT359', 'Ideas Generation for Technology Start-up Ventures', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT424', 'Decision Support Systems', 3, 'สอบได้ IT401', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT425', 'Information Resource Management', 3, 'สอบได้ IT401', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT443', 'Data Warehousing and Data Mining', 3, 'สอบได้ IT440', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT428', 'Practical Digital Marketing', 3, 'สอบได้ IT331', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT429', 'Digital Transformation', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT467', 'Electronic Business', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT364', 'Digital Arts', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT366', 'Three-Dimensional Images and Animations', 3, 'สอบได้ IT365', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT367', 'Advanced Three-Dimensional Images and Animations', 3, 'สอบได้ IT366', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT368', 'Video and Sound for Multimedia Technology', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT369', 'Color Theory and Human Vision', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT370', 'Programming for Interactive Media', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT371', 'Digital Media Production', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT372', 'Creative Thinking for Storytelling', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT481', 'Interface Design for Mobile Devices', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT426', 'Information Storage and Management', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT436', 'Network Design and Management', 3, 'สอบได้ IT435', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT437', 'Wireless and Mobile Networks', 3, 'สอบได้ IT435', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT442', 'System Administration', 3, 'สอบได้ IT331', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT447', 'Software Engineering', 3, 'สอบได้ IT420', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT451', 'Technology Transfer', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT390', 'Cooperative Education', 6, 'สอบได้ CO301 และ IT420', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT274', 'Computer Applications for Research', 3, 'สอบได้ ST207', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT490', 'Seminar', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT491', 'Special Topics I', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT492', 'Special Topics II', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT493', 'Special Topics III', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT201', 'Computer and Information Technology', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),
        ('IT202', 'Disruptive Technology', 3, 'ไม่มี', 'IT (เทคโนโลยีสารสนเทศ)'),

        # ==========================================
        # สาขาวิชาเกมและสื่อเชิงโต้ตอบ (GI)
        # ==========================================
        ('GI102', 'Fundamentals of Mathematics for Games and Interactive Media', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI112', 'Fundamentals of Calculus', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI204', 'Physics for Games and Interactive Media', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI207', 'Statistics for Science and Technology', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI113', 'Computer Programming', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI464', 'Legal and Ethical Aspects of Information Technology', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI125', 'Introduction to 2D and 3D Design', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI233', 'Video and Sound for Multimedia Technology', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI341', 'Game Design I', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI347', 'Game Production I', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI131', 'Digital Storytelling', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI241', 'Human-computer Interaction for Games and Interactive Media', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI343', 'User Experience Design for Games and Interactive Media', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI142', 'Introduction to Games and Interactive Media', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI282', 'Disruptive Innovation', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI383', 'Idea Generation', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI453', 'Game Analytics', 3, 'สอบได้ GI207', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI124', 'Visual Scripting', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI262', 'Data Structures and Algorithms', 3, 'สอบได้ GI113', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI263', 'Introduction to Database', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI395', 'Seminar in Games and Interactive Media', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI498', 'Industrial Innovation Projects', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI331', 'Mobile Game Design and Development', 3, 'สอบได้ GI244', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI332', 'Networking and Multiplayer Online Games', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI456', 'Security for Game Design and Development', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI334', 'Serious Games', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI335', 'Mobile Application Development I', 3, 'สอบได้ GI113', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI336', 'Mobile Application Development II', 3, 'สอบได้ GI335', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI474', 'Web Design and Implementation', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI161', 'Object-Oriented Programming', 3, 'สอบได้ GI113', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI244', 'Game Programming I', 3, 'สอบได้ GI113', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI245', 'Game Programming II', 3, 'สอบได้ GI244', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI365', 'Introduction to Computer Graphics', 3, 'สอบได้ GI113', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI346', 'Basic Theory in Artificial Intelligence', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI479', 'Virtual Reality', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI480', 'Augmented Reality', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI454', 'Artificial Intelligence for Games', 3, 'สอบได้ GI346', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI337', 'Internet of Things and Applications in Game', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI126', 'Drawing for Creator', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI231', 'Three-Dimensional Modelling', 3, 'สอบได้ GI125', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI234', '2D and 3D Animations', 3, 'สอบได้ GI125', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI342', 'Game Design II', 3, 'สอบได้ GI341', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI349', 'Game Production II', 3, 'สอบได้ GI347', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI459', 'Advanced 3D Modelling', 3, 'สอบได้ GI231', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI461', 'Character Design for Games', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI462', 'Digital Painting for Games', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI467', 'Visual Effects for Games and Interactive Media', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI468', 'Digital Compositing and Matte Painting', 3, 'สอบได้ GI462', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI381', 'Esport Games', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI481', 'Esports Event Management', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI482', 'Esports Project Management', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI483', 'Digital Marketing for Games', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI484', 'Digital Media Production for Games', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI485', 'Game Caster and Streamer', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI486', 'Digital Marketing Content and Design', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI487', 'Esports Event Experience Design and Creation', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI421', 'Special Topics in Games and Interactive Media I', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI422', 'Special Topics in Games and Interactive Media II', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI423', 'Special Topics in Games and Interactive Media III', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI424', 'Workshop in Games and Interactive Media', 3, 'สอบได้วิชาเฉพาะด้านบังคับอย่างน้อย 3 วิชา', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI391', 'Game and Interactive Media Internship', 3, 'สอบได้ GI342 หรือ GI349', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI338', 'Game System Design', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI339', 'Level Design for Video Game', 3, 'เคยเรียน GI113', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI348', '2D Level Design & Mechanics', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)'),
        ('GI351', 'Rapid Game Development', 3, 'ไม่มี', 'GI (เกมและสื่อเชิงโต้ตอบ)')
    ]
    
    # อัปเดตข้อมูลวิชาเดิมให้มีหมวดหมู่
    c.executemany('''UPDATE courses SET course_name = ?, credits = ?, prerequisite = ?, category = ? WHERE course_code = ?''', 
                  [(c[1], c[2], c[3], c[4], c[0]) for c in sample_courses])
    # ใส่เพิ่มสำหรับวิชาใหม่ๆ
    c.executemany('INSERT OR IGNORE INTO courses (course_code, course_name, credits, prerequisite, category) VALUES (?, ?, ?, ?, ?)', sample_courses)
    
    conn.commit()
    conn.close()

# --- ฟังก์ชันจัดการ Profile ---
def add_profile(name, major):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute('INSERT INTO profiles (student_name, major) VALUES (?, ?)', (name, major))
        conn.commit()
        success = True
    except sqlite3.IntegrityError:
        success = False
    conn.close()
    return success

def rename_profile(old_name, new_name):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute('UPDATE profiles SET student_name = ? WHERE student_name = ?', (new_name, old_name))
        c.execute('UPDATE study_plans SET student_name = ? WHERE student_name = ?', (new_name, old_name))
        conn.commit()
        success = True
    except sqlite3.IntegrityError:
        success = False
    conn.close()
    return success

def delete_profile(name):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM profiles WHERE student_name = ?', (name,))
    c.execute('DELETE FROM study_plans WHERE student_name = ?', (name,))
    conn.commit()
    conn.close()

def get_all_profiles():
    conn = get_db_connection()
    df = pd.read_sql_query('SELECT * FROM profiles', conn)
    conn.close()
    return df

# --- ฟังก์ชันจัดการวิชาเรียน ---
def add_to_plan(student, course_code, term, year, status, day, start_t, end_t, grade, section):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO study_plans (student_name, course_code, term, academic_year, status, day_of_week, start_time, end_time, grade, section)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (student, course_code, term, year, status, day, start_t, end_t, grade, section))
    conn.commit()
    conn.close()

def delete_from_plan(plan_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM study_plans WHERE plan_id = ?', (plan_id,))
    conn.commit()
    conn.close()

def get_student_plan(student):
    conn = get_db_connection()
    query = '''
        SELECT sp.plan_id, c.category AS "หมวดหมู่", sp.course_code AS "รหัสวิชา", c.course_name AS "ชื่อวิชา", 
               sp.section AS "เซคชั่น", c.credits AS "หน่วยกิต", sp.term AS "เทอม", 
               sp.academic_year AS "ปีการศึกษา", sp.status AS "สถานะ", sp.grade AS "เกรด",
               sp.day_of_week AS "วัน", sp.start_time AS "เวลาเริ่ม", sp.end_time AS "เวลาเลิก"
        FROM study_plans sp
        JOIN courses c ON sp.course_code = c.course_code
        WHERE sp.student_name = ?
        ORDER BY c.category, sp.academic_year, sp.term
    '''
    df = pd.read_sql_query(query, conn, params=(student,))
    conn.close()
    return df

def get_all_courses():
    conn = get_db_connection()
    df = pd.read_sql_query('SELECT course_code, course_name, prerequisite, category FROM courses', conn)
    conn.close()
    return df

def get_passed_courses(student):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT course_code FROM study_plans WHERE student_name = ? AND status = "เรียนแล้ว" AND grade NOT IN ("F", "W", "U", "-")', (student,))
    passed = [row[0] for row in c.fetchall()]
    conn.close()
    return passed

# ---------------------------------
# 2. ส่วน UI Streamlit
# ---------------------------------
st.set_page_config(page_title="Study & Schedule Planner", page_icon="🎓", layout="wide")
init_db()

# ---------------- Sidebar ----------------
st.sidebar.title("👤 ระบบโปรไฟล์")
profiles_df = get_all_profiles()
profile_list = profiles_df['student_name'].tolist()

selected_profile = None

if not profile_list:
    st.sidebar.warning("⚠️ ไม่พบโปรไฟล์ในระบบ กรุณาสร้างโปรไฟล์ใหม่ด้านล่าง")
else:
    selected_profile = st.sidebar.selectbox("เลือกโปรไฟล์เพื่อใช้งาน:", profile_list)
    current_major = profiles_df.loc[profiles_df['student_name'] == selected_profile, 'major'].values[0]
    st.sidebar.caption(f"สาขาวิชา: **{current_major}**")

st.sidebar.divider()

with st.sidebar.expander("➕ สร้างโปรไฟล์นักศึกษาใหม่"):
    with st.form("new_profile_form"):
        new_name = st.text_input("ชื่อนักศึกษา (ต้องไม่ซ้ำ):")
        new_major = st.selectbox("สาขาวิชา:", ["วิทยาการคอมพิวเตอร์ (CS)", "เทคโนโลยีสารสนเทศ (IT)", "เกมและสื่อเชิงโต้ตอบ (GI)"])
        if st.form_submit_button("บันทึกโปรไฟล์"):
            if new_name.strip() != "":
                if add_profile(new_name.strip(), new_major):
                    st.success(f"สร้างโปรไฟล์ {new_name} สำเร็จ!")
                    st.rerun()
                else:
                    st.error("ชื่อนี้มีในระบบแล้วจ้า")

if selected_profile:
    with st.sidebar.expander("⚙️ จัดการโปรไฟล์ปัจจุบัน"):
        st.markdown("**แก้ไขชื่อโปรไฟล์**")
        rename_to = st.text_input("เปลี่ยนชื่อเป็น:", value=selected_profile)
        if st.button("💾 บันทึกชื่อใหม่", use_container_width=True):
            if rename_to.strip() != "" and rename_to != selected_profile:
                if rename_profile(selected_profile, rename_to.strip()):
                    st.success("เปลี่ยนชื่อสำเร็จ!")
                    st.rerun()
                else:
                    st.error("ชื่อนี้ถูกใช้งานไปแล้ว")
        
        st.divider()
        st.markdown("⚠️ **ลบโปรไฟล์ถาวร**")
        if st.button("🗑️ ลบโปรไฟล์นี้", use_container_width=True, type="primary"):
            delete_profile(selected_profile)
            st.success("ลบโปรไฟล์และข้อมูลทั้งหมดเรียบร้อย!")
            st.rerun()

# ---------------- Main UI ----------------
if selected_profile:
    target_credits = 135 if "GI" in current_major else 136
    st.title(f"🎓 แผนการเรียนของ: {selected_profile}")

    tab1, tab2 = st.tabs(["📋 จัดการแผนการเรียน", "🗓️ ตารางเรียน"])

    with tab1:
        col1, col2 = st.columns([1, 1.8])
        
        with col1:
            st.subheader("📌 ค้นหาและลงรายวิชา")
            courses_df = get_all_courses()
            
            categories = ["ทั้งหมด"] + list(courses_df['category'].unique())
            selected_category = st.selectbox("🗂️ กรองตามหมวดหมู่วิชา:", categories)
            
            filtered_courses = courses_df[courses_df['category'] == selected_category] if selected_category != "ทั้งหมด" else courses_df
            course_list = filtered_courses['course_code'] + " - " + filtered_courses['course_name']
            
            selected_course = st.selectbox("🔍 พิมพ์ค้นหารหัสหรือชื่อวิชาได้ที่นี่:", course_list)
            
            course_code = ""
            prereq = "ไม่มี"
            can_enroll = True
            missing_courses = []
            
            if selected_course:
                course_code = selected_course.split(" - ")[0]
                prereq = courses_df.loc[courses_df['course_code'] == course_code, 'prerequisite'].values[0]
                
                if prereq != "ไม่มี":
                    passed_list = get_passed_courses(selected_profile)
                    req_codes = re.findall(r'[A-Z]{2}\d{3}', prereq)
                    
                    if 'หรือ' in prereq:
                        can_enroll = any(c in passed_list for c in req_codes)
                        if not can_enroll: missing_courses = req_codes
                    else:
                        missing_courses = [c for c in req_codes if c not in passed_list]
                        if missing_courses: can_enroll = False
                    
                    if not can_enroll:
                        st.error(f"🚨 **เดี๋ยวก่อน!** คุณต้องเก็บวิชา **{', '.join(missing_courses)}** ให้ผ่านก่อนนะ\n\n*(เงื่อนไข: {prereq})*")
                    else:
                        st.success(f"✅ คุณผ่านวิชาพื้นฐานแล้ว สามารถลงวิชานี้ได้เลย! *(เงื่อนไข: {prereq})*")
            
            col_t, col_y = st.columns(2)
            with col_t: term = st.selectbox("เทอม:", ["1", "2", "Summer"])
            with col_y: year = st.selectbox("ปีการศึกษา:", ["2567", "2568", "2569", "2570"])
            
            col_stat, col_grade = st.columns(2)
            with col_stat:
                status = st.radio("สถานะ:", ["เรียนแล้ว", "กำลังเรียน", "แผนในอนาคต"])
            with col_grade:
                if status == "เรียนแล้ว":
                    grade_options = ["A", "B+", "B", "C+", "C", "D+", "D", "F", "W", "S", "U"]
                    grade = st.selectbox("เกรดที่ได้:", grade_options)
                else:
                    grade = st.selectbox("เกรดที่ได้:", ["-"], disabled=True)
            
            st.markdown("---")
            st.markdown("🕒 **วัน-เวลาเรียน และ เซคชั่น (จำเป็นถ้าจะจัดตาราง)**")
            day = st.selectbox("วันเรียน:", ["-", "จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"])
            
            time_col1, time_col2, sec_col = st.columns([1, 1, 1])
            with time_col1: start_t = st.time_input("เวลาเริ่ม", value=None)
            with time_col2: end_t = st.time_input("เวลาเลิก", value=None)
            with sec_col: section_input = st.text_input("เซคชั่น:", value="-")
            
            st.markdown("---")
            col_btn1, col_btn2 = st.columns(2)
            with col_btn1: btn_summary = st.button("✅ บันทึกสรุปหน่วยกิต", use_container_width=True)
            with col_btn2: btn_timetable = st.button("🗓️ บันทึกลงตารางเรียน", use_container_width=True)
            
            if btn_summary or btn_timetable:
                if not can_enroll and status != "แผนในอนาคต":
                    st.error("❌ ระบบล็อกไว้จ้า! กรุณาไปลงวิชาพื้นฐานให้เสร็จก่อน หรือเลือกสถานะเป็น 'แผนในอนาคต'")
                else:
                    if btn_summary:
                        add_to_plan(selected_profile, course_code, term, year, status, "-", "-", "-", grade, "-")
                        st.toast(f"บันทึกวิชาลงแผนแล้ว!", icon="✅")
                        st.rerun()
                    elif btn_timetable:
                        s_time = start_t.strftime("%H:%M") if start_t else "-"
                        e_time = end_t.strftime("%H:%M") if end_t else "-"
                        if day == "-" or s_time == "-" or e_time == "-":
                            st.warning("⚠️ โปรดเลือกวันและเวลาให้ครบด้วยน้า")
                        else:
                            add_to_plan(selected_profile, course_code, term, year, "กำลังเรียน", day, s_time, e_time, "-", section_input)
                            st.toast(f"เพิ่มลงตารางเรียนแล้ว!", icon="🗓️")
                            st.rerun()
                            
            st.divider()
            st.subheader("🗑️ ลบข้อมูลที่บันทึกผิด")
            plan_df = get_student_plan(selected_profile)
            if not plan_df.empty:
                delete_options = {f"{row['รหัสวิชา']} - {row['ชื่อวิชา']} (เทอม {row['เทอม']}/{row['ปีการศึกษา']})": row['plan_id'] for idx, row in plan_df.iterrows()}
                course_to_delete = st.selectbox("เลือกรายการที่ต้องการลบ:", list(delete_options.keys()))
                
                if st.button("🗑️ ลบรายการนี้", use_container_width=True):
                    delete_from_plan(delete_options[course_to_delete])
                    st.toast(f"ลบรายการออกจากระบบเรียบร้อย!", icon="🗑️")
                    st.rerun()
            else:
                st.caption("ยังไม่มีข้อมูลให้ลบ")

        with col2:
            st.subheader(f"🎯 เป้าหมายจบ: {target_credits} หน่วยกิต")
            
            if not plan_df.empty:
                # คำนวณ GPAX
                grade_mapping = {'A': 4.0, 'B+': 3.5, 'B': 3.0, 'C+': 2.5, 'C': 2.0, 'D+': 1.5, 'D': 1.0, 'F': 0.0}
                valid_grades_df = plan_df[plan_df['เกรด'].isin(grade_mapping.keys())]
                
                if not valid_grades_df.empty:
                    total_grade_points = (valid_grades_df['หน่วยกิต'] * valid_grades_df['เกรด'].map(grade_mapping)).sum()
                    total_graded_credits = valid_grades_df['หน่วยกิต'].sum()
                    gpax = total_grade_points / total_graded_credits if total_graded_credits > 0 else 0.0
                else:
                    gpax = 0.0

                passed_credits = plan_df[plan_df['สถานะ'] == 'เรียนแล้ว']['หน่วยกิต'].sum()
                total_planned = plan_df['หน่วยกิต'].sum()
                
                progress_ratio = min(passed_credits / target_credits, 1.0)
                st.progress(progress_ratio, text=f"เก็บไปแล้ว {passed_credits} / {target_credits} นก. ({int(progress_ratio*100)}%)")
                
                m1, m2, m3 = st.columns(3)
                m1.metric(label="✅ หน่วยกิตที่ผ่านแล้ว", value=f"{passed_credits} นก.")
                m2.metric(label="📚 หน่วยกิตในแผนทั้งหมด", value=f"{total_planned} นก.")
                m3.metric(label="🎓 เกรดเฉลี่ยสะสม (GPAX)", value=f"{gpax:.2f}")
                
                filter_summary = st.multiselect("กรองหมวดหมู่ที่ต้องการดู:", plan_df['หมวดหมู่'].unique(), default=plan_df['หมวดหมู่'].unique())
                display_plan = plan_df[plan_df['หมวดหมู่'].isin(filter_summary)]
                
                columns_to_drop = ['plan_id', 'วัน', 'เวลาเริ่ม', 'เวลาเลิก', 'เซคชั่น']
                st.dataframe(display_plan.drop(columns=columns_to_drop), use_container_width=True, hide_index=True)
            else:
                st.info("โปรไฟล์นี้ยังไม่มีการบันทึกวิชาเรียน")

    with tab2:
        st.subheader(f"🗓️ ตารางเรียนของ {selected_profile}")
        
        if not plan_df.empty:
            schedule_df = plan_df[(plan_df['วัน'] != "-") & (plan_df['วัน'].notna())].copy()
            
            if not schedule_df.empty:
                selected_term = st.selectbox("กรองตามเทอม/ปีการศึกษา:", (schedule_df['เทอม'] + "/" + schedule_df['ปีการศึกษา']).unique())
                term_filter = selected_term.split("/")[0]
                year_filter = selected_term.split("/")[1]
                
                display_df = schedule_df[(schedule_df['เทอม'] == term_filter) & (schedule_df['ปีการศึกษา'] == year_filter)]
                
                day_order = {"จันทร์": 1, "อังคาร": 2, "พุธ": 3, "พฤหัสบดี": 4, "ศุกร์": 5, "เสาร์": 6, "อาทิตย์": 7}
                display_df['ลำดับวัน'] = display_df['วัน'].map(day_order)
                display_df = display_df.sort_values(by=['ลำดับวัน', 'เวลาเริ่ม']).drop(columns=['ลำดับวัน'])
                
                st.dataframe(
                    display_df[['วัน', 'เวลาเริ่ม', 'เวลาเลิก', 'รหัสวิชา', 'ชื่อวิชา', 'เซคชั่น']],
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.warning("ยังไม่มีวิชาที่มีการระบุวัน-เวลาในโปรไฟล์นี้")
        else:
            st.info("โปรไฟล์นี้ยังไม่มีข้อมูล")
else:
    st.title("ยินดีต้อนรับสู่ระบบจัดตารางเรียน 🎓")
    st.info("👈 กรุณาสร้างโปรไฟล์นักศึกษาใหม่ที่เมนูด้านซ้ายเพื่อเริ่มต้นใช้งานครับ!")