<p align="center"><img src="static/logo_light.png" width="340" alt="CS Planner 67"></p>

<p align="center"><b>วางแผนการเรียน 4 ปี เช็กหน่วยกิต และจัดตารางเรียน</b><br>
สำหรับนักศึกษาวิทยาการคอมพิวเตอร์ ม.กรุงเทพ หลักสูตร 2567 (CS67)<br>
<sub>A 4-year study planner, credit audit and weekly timetable for Computer Science at Bangkok University (curriculum 2567)</sub></p>

<p align="center">
<a href="https://github.com/Sattawatyu/Study-and-Schedule-Planner-CS67/actions"><img src="https://github.com/Sattawatyu/Study-and-Schedule-Planner-CS67/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python">
<img src="https://img.shields.io/badge/รายวิชา-81-2563eb" alt="Courses">
<img src="https://img.shields.io/badge/หลักสูตร-136%20หน่วยกิต-2563eb" alt="Credits">
</p>

| หน้าแรก | ภาพรวม |
|---|---|
| ![](docs/images/cs_welcome.png) | ![](docs/images/cs_overview.png) |

> อยากใช้กับมหาวิทยาลัย/สาขาอื่น ดู [**StudyPath**](https://github.com/Sattawatyu/Universal-Study-Planner-for-University-in-thai-): อัปโหลด PDF หลักสูตรได้ทุกที่ สแกนตารางเรียนจากรูปได้

## ทำอะไรได้บ้าง

| | |
|---|---|
| 📊 **ภาพรวม** | GPAX, หน่วยกิตที่ผ่านเทียบโครงสร้างหลักสูตร (ศึกษาทั่วไป / แกน / เฉพาะด้านบังคับ-เลือก / เลือกเสรี), กราฟเกรดรายเทอม และสิ่งที่ควรตรวจในแผน |
| 🗺️ **แผน 4 ปี** | แผนมาตรฐานของรุ่น 1/1, 1/2, 2 (แผนปกติและสหกิจ) ใส่ให้อัตโนมัติตอนสร้างโปรไฟล์ แล้วย้ายวิชาข้ามเทอมได้ |
| ✅ **เช็กวิชาบังคับก่อน** | เตือนเมื่อวางวิชาไว้ก่อนวิชาที่ต้องผ่านมาก่อน และเตือนเมื่อหน่วยกิตเกิน 22 ต่อเทอม |
| 📚 **รายวิชาในหลักสูตร** | ค้นหาได้ 81 วิชา พร้อมคำอธิบายรายวิชาไทย/อังกฤษ และบอกว่าแต่ละวิชาปลดล็อกวิชาไหนต่อ |
| 🗓️ **ตารางเรียน** | ใส่วัน เวลา ห้อง แล้วดูเป็นตารางรายสัปดาห์ เตือนเมื่อเวลาเรียนชนกัน |
| 🧮 **คำนวณเกรด** | ลองใส่เกรดที่คาดว่าจะได้เทอมนี้ แล้วดูว่า GPAX จะเป็นเท่าไหร่ และต้องได้เท่าไหร่ถึงจะถึงเป้า |
| 🪟 **หน้าตาแบบ glass · โหมดมืด** | พื้นหลังสีเบลอ การ์ดใสขอบโค้ง โหมดมืดเปลี่ยนตามเครื่อง หรือเลือกเองที่ ⋮ → Settings |
| 💾 **บันทึกเป็นไฟล์** | ดาวน์โหลดแผนเป็นไฟล์ `.json` แล้วเปิดกลับมาใช้ต่อได้ทุกเมื่อ |

| แผน 4 ปี | ตารางเรียน | คำนวณเกรด |
|---|---|---|
| ![](docs/images/cs_map.png) | ![](docs/images/cs_timetable.png) | ![](docs/images/cs_whatif.png) |

![โหมดมืด](docs/images/cs_dark.png)

## วิธีใช้

**ออนไลน์:** กดปุ่ม **เปิดแอป** ด้านบน → สร้างโปรไฟล์ → กด **💾 ดาวน์โหลดแผน** เก็บไว้ทุกครั้งที่แก้
> บนเว็บ ข้อมูลของแต่ละคนแยกกัน และอยู่แค่ในแท็บที่เปิดอยู่ ปิดแท็บแล้วข้อมูลจะหาย จึงต้องดาวน์โหลดไฟล์เก็บไว้ ครั้งต่อไปเปิดได้ที่ **📂 เปิดไฟล์แผนที่บันทึกไว้**

**ในเครื่องตัวเอง** (ข้อมูลบันทึกอัตโนมัติที่ `Documents\StudyPlanner\cs_degree_planner_2567.db` ไม่ว่าจะรันจากโฟลเดอร์ไหน):

```bash
pip install -r requirements.txt
streamlit run app.py
```

## ไฟล์ในโปรเจกต์

```
app.py               แอป Streamlit
curriculum_cs.json   ข้อมูลหลักสูตร 2567: 81 วิชา, โครงสร้างหน่วยกิต, แผนการเรียนมาตรฐาน 6 แบบ
build_data.py        สคริปต์ที่สร้าง curriculum_cs.json จากข้อความในเล่มหลักสูตร (PDF)
```

## หมายเหตุ

- ข้อมูลหลักสูตรถอดมาจากเล่มหลักสูตรปีการศึกษา 2567 ของคณะเทคโนโลยีสารสนเทศและนวัตกรรม ก่อนลงทะเบียนควรตรวจกับเล่มจริงหรืออาจารย์ที่ปรึกษาทุกครั้ง
- ถ้าลงวิชาซ้ำ เลือกวิธีคิด GPAX ได้ที่แถบด้านซ้าย (นับทุกครั้ง หรือนับเฉพาะครั้งล่าสุด) ให้ตรงตามระเบียบมหาวิทยาลัย
- ถ้าจะใช้กับมหาวิทยาลัยหรือสาขาอื่น ดู [Universal Study Planner](https://github.com/Sattawatyu/Universal-Study-Planner-for-University-in-thai-)
