# ตั้งค่า Google Sheets เป็นฐานข้อมูล

ขั้นตอนนี้ทำครั้งเดียว ใช้เวลาประมาณ 10-15 นาที ต้องมีบัญชี Google ของตัวเอง
(ใช้ Gmail ปกติได้ ไม่ต้องเสียเงิน — Google Sheets API ในระดับการใช้งานของสวนนี้
อยู่ใน free tier)

ถ้ายังไม่อยากทำตอนนี้ ข้ามได้ — แอปจะใช้ `STORE_BACKEND=mock` (ข้อมูลอยู่ใน
หน่วยความจำ รีสตาร์ทเซิร์ฟเวอร์แล้วหายกลับไปเป็นข้อมูลตัวอย่าง) ซึ่งใช้ทดสอบ/
เดโมได้ดี แต่ **ใช้งานจริงกับคนงานหลายคนพร้อมกันไม่ได้** ต้องทำตามขั้นตอนนี้ก่อน

## 1. สร้าง Google Cloud Project

1. เข้า https://console.cloud.google.com/
2. มุมซ้ายบน กดเลือกโปรเจค → **New Project**
3. ตั้งชื่อ เช่น `tharnthip-farm` → **Create**
4. รอสักครู่ให้โปรเจคถูกสร้าง แล้วเลือกโปรเจคนี้จาก dropdown มุมซ้ายบน

## 2. เปิดใช้งาน Google Sheets API

1. ในเมนูซ้าย (☰) → **APIs & Services** → **Library**
2. ค้นหา "Google Sheets API"
3. กดเข้าไป → กด **Enable**

## 3. สร้าง Service Account (บัญชีหุ่นยนต์สำหรับเซิร์ฟเวอร์)

นี่คือ "ผู้ใช้" พิเศษที่เซิร์ฟเวอร์ใช้แทนตัวคุณในการอ่าน/เขียน Sheet — ไม่ต้องใช้
รหัสผ่าน Gmail ของคุณเอง ปลอดภัยกว่า และเพิกถอนสิทธิ์ได้ทุกเมื่อโดยไม่กระทบ
บัญชีส่วนตัว

1. เมนูซ้าย → **APIs & Services** → **Credentials**
2. กด **+ Create Credentials** → **Service Account**
3. ตั้งชื่อ เช่น `tharnthip-sheets-bot` → **Create and Continue**
4. ขั้น "Grant this service account access to project" — ข้ามได้ (กด **Continue**)
5. กด **Done**

## 4. สร้างกุญแจ (JSON Key)

1. ในหน้า Credentials กดเข้าไปที่ service account ที่สร้างไว้
2. แท็บ **Keys** → **Add Key** → **Create new key**
3. เลือก **JSON** → **Create**
4. ไฟล์ `.json` จะถูกดาวน์โหลดอัตโนมัติ — **ไฟล์นี้คือกุญแจเข้าระบบ ห้ามแชร์ ห้าม
   commit เข้า git โดยเด็ดขาด**
5. ย้ายไฟล์นี้มาไว้ในโฟลเดอร์โปรเจค แล้วเปลี่ยนชื่อเป็น `credentials.json`
   (path ตรงกับ `GOOGLE_CREDENTIALS_PATH` ใน `.env`)

จากในไฟล์ JSON นี้ จะมีบรรทัด `"client_email": "tharnthip-sheets-bot@xxxxx.iam.gserviceaccount.com"`
— จดอีเมลนี้ไว้ ใช้ในขั้นตอนต่อไป

## 5. สร้าง Google Sheet และแชร์ให้ Service Account

1. เข้า https://sheets.google.com → สร้างชีตใหม่เปล่าๆ
2. ตั้งชื่อ เช่น "Tharnthip Farm Data"
3. กด **Share** (มุมขวาบน) → ใส่อีเมล service account จากขั้นที่ 4
   (`xxx@xxxxx.iam.gserviceaccount.com`) → ให้สิทธิ์ **Editor** → **Send**
   (ไม่ต้องห่วงว่าจะส่งอีเมลแจ้งเตือนไม่ได้ เพราะเป็นบัญชีหุ่นยนต์ ไม่ต้อง check
   "Notify people" ก็ได้)
4. ดู URL ของชีต จะมีรูปแบบ:
   `https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit`
   ตัวอักษร/ตัวเลขยาวๆ ตรงกลางนั้นคือ **Sheet ID** — copy เก็บไว้

ไม่ต้องสร้างคอลัมน์หรือ tab เอง — เซิร์ฟเวอร์จะสร้าง tab ที่จำเป็นทั้งหมด
(Plots, Workers, Users, Assignments, TaskLog, AuditLog) พร้อมหัวตารางและข้อมูล
ตัวอย่างให้อัตโนมัติตอนรันครั้งแรก ถ้าชีตยังว่างอยู่

## 6. ตั้งค่าไฟล์ `.env`

1. คัดลอก `.env.example` เป็น `.env` (อยู่โฟลเดอร์เดียวกับ `run_server.py`)
2. แก้ค่าตามนี้:

```env
STORE_BACKEND=sheets
GOOGLE_SHEET_ID=1AbCdEfGhIjKlMnOpQrStUvWxYz        # จากขั้นที่ 5
GOOGLE_CREDENTIALS_PATH=credentials.json            # path ไปยังไฟล์จากขั้นที่ 4
JWT_SECRET=<generate ตามคำสั่งด้านล่าง>
```

3. สร้างค่า `JWT_SECRET` แบบสุ่ม (รันคำสั่งนี้แล้ว copy ผลลัพธ์ไปวางใน `.env`):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

**อย่าใช้ค่า default ที่มาพร้อมโค้ด** — ใครก็ตามที่รู้ค่านี้สามารถปลอม session
login ของเจ้าของสวนได้

## 7. รันเซิร์ฟเวอร์

```bash
python run_server.py
```

ครั้งแรกที่รัน เซิร์ฟเวอร์จะ:
- สร้าง tab ทั้ง 6 ใน Google Sheet ที่ยังไม่มี
- ใส่ข้อมูลตัวอย่าง (8 แปลง, 5 คนงาน) ถ้า tab "Plots" ยังว่างอยู่
- สร้างบัญชีผู้ใช้: เจ้าของสวน (PIN `0000`) และคนงาน 5 คน (PIN `1234` ทุกคน)
  ทุกบัญชีจะถูกบังคับให้เปลี่ยน PIN ตอน login ครั้งแรก

เปิดเบราว์เซอร์ (เครื่องไหนก็ได้ใน WiFi เดียวกับเซิร์ฟเวอร์) ไปที่
`http://<IP เครื่องเซิร์ฟเวอร์>:3001/` — หา IP เครื่องด้วยคำสั่ง `ipconfig`
(บรรทัด "IPv4 Address" ใต้ WiFi adapter)

## ข้อจำกัดที่ควรรู้

- **Sheets API มี quota** ประมาณ 300 requests/นาที/โปรเจค เซิร์ฟเวอร์ cache การ
  อ่านไว้ 4 วินาที (`SHEETS_CACHE_TTL_SECONDS` ใน `.env`) เพื่อไม่ให้ชน quota
  ตอนมีคนงานหลายคนเปิดแอปพร้อมกัน — ถ้าทีมงานใหญ่ขึ้นมากในอนาคต (>20 คนใช้
  พร้อมกัน) อาจต้องพิจารณาย้ายไป Firestore
- **การแก้ไขแปลง/คนงาน** ใช้ optimistic locking (อ่าน-แก้-เขียน พร้อม retry)
  ถ้าเจ้าของแก้แปลงเดียวกันพร้อมกันสองเครื่องเป๊ะๆ คนที่ช้ากว่าจะได้ error
  "changed concurrently" ให้กดบันทึกซ้ำ — เกิดยากเพราะปกติมีแค่เจ้าของคนเดียว
  ที่แก้ข้อมูลแปลง
- **การกดงานเสร็จ** ไม่มีปัญหานี้เลย เพราะถูกออกแบบเป็น append-only log
  (ดู docstring บนสุดของ `server/store/sheets_store.py`) — คนงานหลายคนกด
  พร้อมกันได้โดยไม่มีข้อมูลหาย
- ฟีเจอร์นี้ยังไม่ได้ทดสอบกับ Google Sheets จริง (ไม่มีบัญชีทดสอบในสภาพแวดล้อม
  นี้) — ทดสอบกับ `tests/test_api.py` ทั้งหมดผ่านบน mock store แล้ว แต่แนะนำให้
  สร้างชีตทดสอบแยกก่อน (ไม่ใช่ชีตข้อมูลจริงของสวน) แล้วลองกดใช้งานทุกฟีเจอร์
  สักวันสองวันก่อนสลับมาใช้กับข้อมูลจริง
