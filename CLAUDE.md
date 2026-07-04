# บริบทโปรเจค: แอปบริหารสวนทุเรียน (สไตล์เกม) — Tharnthip Farm

> ไฟล์นี้ตั้งชื่อ `CLAUDE.md` ตามธรรมเนียมของ Claude Code — ถ้าวางไฟล์นี้ไว้ที่ root ของโปรเจค Claude Code จะอ่านเป็น context อัตโนมัติทุกครั้งที่เริ่มงาน ไม่ต้องอธิบายซ้ำ

## 🎯 เป้าหมายโปรเจค

เจ้าของสวนทุเรียนขนาด **400 ไร่ แบ่งเป็นหลายแปลง** ต้องการแอปบริหารจัดการสวนที่:

- ใช้งานง่าย ไม่ซับซ้อน เน้น **ไอคอน/สัญลักษณ์** มากกว่าตัวอักษร (pixel art สไตล์ Pokemon)
- มีความรู้สึกแบบ **เกม** (เหรียญสุขภาพ, แต้มสะสม, เควสประจำวัน, toast เมื่อทำสำเร็จ) เพื่อจูงใจคนงาน
- ใช้งานได้ทั้งฝั่ง **เจ้าของ** (ภาพรวมทั้งสวน, มอบหมายงาน, แก้ไขข้อมูล, ดูรายงาน) และ **คนงาน** (เช็คงานวันนี้ของตัวเอง, กดทำงานเสร็จ, มอบหมายงานให้ตัวเอง)

## 📱 สถานะปัจจุบัน: มี backend จริงแล้ว (Flask + Google Sheets/in-memory)

แอปแบ่งเป็น 2 ส่วน:

- **Frontend**: `durian-farm-app.html` — React component ไฟล์เดียว (React/Babel/Tailwind โหลดจาก `/vendor/*.js` ของเซิร์ฟเวอร์เราเอง ไม่ใช่ CDN ไม่ต้อง build) คุยกับ backend ผ่าน `fetch` ไปที่ `/api/*`
  - **ทำไม vendor เอง ไม่ใช้ CDN**: เคยให้คนงานเข้าผ่าน LAN IP แล้วเจอหน้าจอเปล่าสีน้ำเงินเข้มเฉยๆ (พื้นหลัง CSS ขึ้นเพราะ inline แต่ React ไม่ขึ้นเลย ไม่มี error โชว์) สาเหตุคือ WiFi ของสวนต่อ LAN ให้มือถือคุยกับเซิร์ฟเวอร์ได้ปกติ แต่ internet ขาออกจริงไม่มี/ช้า ทำให้ดึง React/Babel/Tailwind จาก `unpkg.com`/`cdn.tailwindcss.com` ไม่ได้ — ทั้งแอปจึงพังเงียบๆ ตอนนี้ดึงไฟล์เหล่านี้มาเก็บไว้ใน `vendor/` แล้ว เสิร์ฟเองผ่าน Flask ไม่ง้อ internet เลย (ใช้แค่ LAN พอ) ถ้าจะอัปเดตเวอร์ชัน React/Babel/Tailwind ต้องโหลดไฟล์ใหม่มาทับใน `vendor/` เอง ไม่ได้ auto-update จาก CDN แล้ว
- **Backend**: `server/` — Flask app ใน Python ดูแล auth, ข้อมูลแปลง/คนงาน/งาน, audit log

ต้องรันเซิร์ฟเวอร์ก่อนเปิดแอป:

```bash
python run_server.py
```

แล้วเปิด `http://localhost:3001/` (หรือ IP เครื่องเซิร์ฟเวอร์ ถ้าเปิดจากมือถือคนอื่นใน WiFi เดียวกัน)

**Login เริ่มต้น**: เจ้าของสวน PIN `0000`, คนงานทุกคน PIN `1234` (บังคับเปลี่ยน PIN ตอน login ครั้งแรก)

### เลือก backend ด้วย `.env` → `STORE_BACKEND`
- `mock` (ค่าเริ่มต้น) — ข้อมูลอยู่ในหน่วยความจำ รีสตาร์ทเซิร์ฟเวอร์แล้วรีเซ็ตกลับเป็นข้อมูลตัวอย่าง ใช้ทดสอบ/เดโม
- `sheets` — ใช้ Google Sheets จริงเป็นฐานข้อมูล ใช้งานจริงกับคนงานหลายคนพร้อมกันได้ ตั้งค่าตาม [docs/GOOGLE_SHEETS_SETUP.md](docs/GOOGLE_SHEETS_SETUP.md)

## 🏗 สถาปัตยกรรม backend (`server/`)

```
server/
  config.py          # โหลด .env, ค่าตั้งต้น
  auth.py             # bcrypt PIN hashing, JWT session, @require_auth / @require_owner
  app.py              # Flask routes ทั้งหมด (ดูรายการ endpoint ด้านล่าง)
  store/
    base.py           # DataStore abstract interface — ทั้ง MockStore และ SheetsStore implement ตัวนี้
    mock_store.py      # in-memory, ใช้ตอน dev/test
    sheets_store.py     # Google Sheets ผ่าน googleapiclient + optimistic locking
tests/test_api.py      # unittest ครอบคลุม auth, role gating, race-condition regression
run_server.py          # entry point
```

**ทำไมงานเสร็จ (toggle task) ไม่ชนกันเวลาคนงานหลายคนกดพร้อมกัน**: การ "กดงานเสร็จ" ไม่ได้เขียนทับ cell เดิม แต่ **append แถวใหม่เข้า TaskLog ทุกครั้ง** (ดู docstring บนสุดของ `sheets_store.py`) แล้วคำนวณ "เสร็จหรือยัง" จาก log entry ล่าสุดของแต่ละ key — สองคนกดพร้อมกันก็ไม่มีข้อมูลหาย ส่วนการแก้ไขแปลง/คนงาน (ไม่บ่อย, ปกติมีแค่เจ้าของแก้) ใช้ read-modify-write พร้อม optimistic lock + retry

**"เสร็จ" รีเซ็ตทุกวัน**: `done[key]` หมายถึง "log entry ล่าสุดของ key นี้เป็น action='done' **และเกิดขึ้นวันนี้**" งานที่ทำเสร็จเมื่อวานจะกลับมาเป็น "ยังไม่เสร็จ" วันนี้ (เหมาะกับงานประจำวันเช่นให้น้ำ) แต่แต้มที่ได้จากเมื่อวานยังคงสะสมอยู่ ไม่หาย — points เป็น cumulative ตลอดประวัติ ไม่ reset

**ทุกคนเห็นข้อมูลชุดเดียวกันแบบเกือบเรียลไทม์**: frontend (`DurianFarmApp`) poll `/api/state` ทุก 6 วินาทีโดยอัตโนมัติ (ดู `pollServerState`) — ถ้าคนงานอีกคนกดงานเสร็จ/เจ้าของมอบหมายงานใหม่ หน้าจอคนอื่นจะอัปเดตเองโดยไม่ต้องรีเฟรช มีเงื่อนไขเดียวที่ "พัก" การ poll ไว้ชั่วคราว: ตอนกำลังพิมพ์แก้ไขชื่อ/พันธุ์ในโหมดแก้ไข (`editingGuardRef`) เพราะ `EditField` ผูก state ตรงกับ prop ถ้าข้อมูลใหม่มาทับขณะพิมพ์จะรบกวนได้ — **ห้าม**เพิ่มเงื่อนไขพักตาม `document.visibilityState` กลับเข้าไปอีก เคยลองแล้วเจอว่า่ามันรายงาน `'hidden'` ผิดๆ ได้ในบางบริบทเบราว์เซอร์ ทำให้ sync หยุดเงียบๆทั้งที่คนยังเปิดแอปอยู่

### REST API หลัก (ทั้งหมดอยู่ใน `server/app.py`)
| Endpoint | Method | สิทธิ์ |
|---|---|---|
| `/api/login` | POST | ทุกคน (ใส่ userId+pin) |
| `/api/state` | GET | login แล้ว — คืน plots/workers/assignments/done/points/photos ทั้งหมด |
| `/api/plots` | POST | เจ้าของเท่านั้น — สร้างแปลงใหม่ (id ตัวอักษรถัดไปอัตโนมัติ) |
| `/api/plots/<id>` | PATCH, DELETE | เจ้าของเท่านั้น |
| `/api/workers` | POST | เจ้าของเท่านั้น — สร้างคนงานใหม่ (id `w<N>` อัตโนมัติ + login User ใหม่ PIN เริ่มต้น) |
| `/api/workers/<id>` | PATCH, DELETE | PATCH: เจ้าของ (ทุก field) หรือเจ้าตัว (แค่ avatar/color/avatarImg). DELETE: เจ้าของเท่านั้น |
| `/api/assignments/toggle` | POST | เจ้าของ (มอบหมายใครก็ได้) หรือคนงาน (มอบหมาย/ถอนตัวเองเท่านั้น) |
| `/api/tasks/toggle` | POST | เจ้าของ หรือคนงานที่ถูกมอบหมายงานนั้น (รับ `photoUrl` ออปชันสำหรับงานถ่ายรูป) |
| `/api/upload` | POST | login แล้ว — อัปโหลดรูป (base64 data URL, ≤8MB, jpg/png/webp เท่านั้น) คืน `{url}` |
| `/uploads/<file>` | GET | login แล้ว — เสิร์ฟไฟล์ที่อัปโหลด (filename ต้องตรง pattern `<uuid>.<ext>` เท่านั้น กัน path traversal) |
| `/api/notifications` | GET | login แล้ว |
| `/api/reports/summary` | GET | login แล้ว |
| `/api/audit-log` | GET | เจ้าของเท่านั้น |

## 🎨 Design System

### โทนสี — Pokemon Pixel Theme
- พื้นหลังแอป: navy เข้ม `#1a2840` + grid pattern
- Header: `linear-gradient(180deg,#3060c0 0%,#2040a0 100%)`
- ขอบ/เงา: ขอบดำหนา `3-4px solid #1a1818` + drop shadow offset `4-6px #1a1818` มุมเหลี่ยม (ไม่มี border-radius)
- สถานะสุขภาพ (HealthRing): เขียว `#18c030` (≥75), เหลือง `#f8c800` (50-74), แดง `#c81818` (<50)
- สีเหลืองทอง `#f8c800` ใช้กับแต้ม/ดาว/ข้อความเด่นบน header

### ฟอนต์
- หัวข้อ/ป้าย/ตัวเลขเกม: **Press Start 2P** (pixel font)
- ข้อความทั่วไป: **Sarabun**

### ระบบไอคอน — PNG ที่ generate ด้วย PIL (ไม่ใช่ SVG ทำมือแล้ว)
ไอคอนทุกตัว (`icons/*.png`) สร้างจาก `generate_icons.py` โดยใช้ shape primitive ของ PIL (`ImageDraw.polygon/ellipse/rectangle`) วาดบน canvas เล็ก (32×32) แล้วขยายด้วย `NEAREST` resampling ให้คมแบบ pixel art — เปลี่ยนจากระบบเดิมที่พิมพ์ ASCII pixel grid มือ (เคยมีบั๊กสัดส่วนผิดบ่อยจาก count ตัวอักษรพลาด เช่น ต้นไม้อ้วนเกิน, ดาวเพี้ยน) ถ้าจะแก้ไอคอน **แก้ที่ `generate_icons.py` แล้วรัน `python generate_icons.py`** ไม่ใช่แก้ pixel grid ในโค้ด frontend อีกแล้ว — component `PixI` ใน `durian-farm-app.html` ตอนนี้แค่ render `<img src="/icons/{n}.png">` (เสิร์ฟผ่าน Flask, allowlist ชื่อไฟล์ใน `app.py`)

### องค์ประกอบสไตล์เกม
- `HealthRing` — วงแหวน progress แบบ conic-gradient รอบไอคอนกลาง (PixI tree หรือ avatar คนงาน)
- ระบบแต้ม (⭐ แสดงบน header) — เจ้าของเห็นแต้มรวมทั้งทีม, คนงานเห็นแต้มตัวเอง
- Toast popup "🎉 สำเร็จ! +10 แต้ม" เด้งล่างจอตอนทำงานเสร็จ
- PIN pad login แบบเกม (numeric keypad + dots indicator)

## 🗂 โครงสร้างข้อมูล (Data Model)

```js
// Plot — มี 8 แปลง A-H
{
  id: 'A', name: 'แปลง A', variety: 'หมอนทอง', trees: 120, area: 45,
  health: 92,        // 0-100 → HealthRing
  lastVisit: 1,       // วันที่ไม่มีคนเข้าแปลง (>7 = แจ้งเตือน)
  taskIds: ['harvest', 'photo'],  // ประเภทงานที่ active ของแปลงนี้
}

// Worker — มี 5 คน w1-w5
{ id: 'w1', name: 'สมชาย', role: 'หัวหน้าทีม ดูแลแปลง A-B', avatar: '👨‍🌾', color: 'bg-blue-500', avatarImg: null }

// assignments: { "<plotId>-<taskKey>": ["<workerId>", ...] }  — มอบหมายได้หลายคนต่องาน
// done:        { "<plotId>-<taskKey>": true/false }            — เฉพาะ "วันนี้"
// points:      { "<workerId>": number }                        — สะสมตลอด ไม่ reset
// photos:      { "<plotId>-<taskKey>": "/uploads/<file>" }      — เฉพาะงาน 'photo' ที่เสร็จวันนี้ + มีรูปแนบ
```

**id แปลง/คนงานเป็นอัตโนมัติ ไม่ใช่ fix ตายตัวแล้ว** — เพิ่มแปลงใหม่ได้ id ตัวอักษรว่างตัวแรก (I, J, ... ถ้าเกิน 26 จะ error), เพิ่มคนงานใหม่ได้ `w<N>` ตัวถัดไป ลบแปลง/คนงานจะลบ assignment ที่ active อยู่ด้วย แต่ TaskLog/AuditLog ประวัติเก่ายังเก็บไว้เสมอ (ไม่ลบ เพื่อความถูกต้องของ audit trail)

**TASK_DEFS** (5 ประเภทงาน): `water` 💧, `fertilizer` 🌱, `pest` 🐛, `harvest` ⭐, `photo` 📷 — เพิ่มประเภทเองได้ผ่าน "คลังประเภทงาน" (เก็บ local เท่านั้น ยังไม่ sync ผ่าน backend — ดูหัวข้อ "ยังไม่ได้ทำ" ด้านล่าง)

## ✅ ฟีเจอร์ที่ทำแล้ว

1. **Login ด้วย PIN** — เลือกผู้ใช้ → ใส่ PIN 4 หลัก → บังคับเปลี่ยน PIN ถ้าเป็นครั้งแรก
2. **หน้าหลัก (Overview)** — เควสรวมทั้งสวน, ทีมงานตอนนี้, grid แปลงทั้งหมดพร้อม HealthRing, ปุ่ม "+ เพิ่มแปลง" (เจ้าของ)
3. **รายละเอียดแปลง** — ทำ/ยกเลิกงาน, มอบหมายงาน (หลายคนต่องานได้), โหมดแก้ไข + ลบแปลง (เจ้าของเท่านั้น)
4. **ทีมงาน + รายละเอียดคนงาน** — % งานเสร็จ, แก้ไขข้อมูลคนงาน (เจ้าของ หรือเจ้าตัวแก้ avatar/สีได้), ปุ่ม "+ เพิ่มคนงาน" + ลบคนงาน (เจ้าของ)
5. **โปรไฟล์** (ปุ่ม 👑/🧑‍🌾 บน header) — เปลี่ยน PIN, ออกจากระบบ, ลิงก์ไปรายงาน (เจ้าของ)
6. **แจ้งเตือน** (ปุ่ม 🔔ตัวเลข บน header) — รายการจริงจาก backend (งานค้าง, สุขภาพต่ำ, ไม่เข้าแปลงนาน)
7. **รายงานสวน** (เจ้าของเท่านั้น) — งานเสร็จวันนี้, สุขภาพเฉลี่ย, แปลงที่ต้องดูแล, อันดับคนงาน
8. **Audit log** ฝั่ง server — บันทึกทุกการแก้ไขแปลง/คนงาน/มอบหมายงาน/toggle งาน (ดูได้ทาง `/api/audit-log`)
9. **ถ่ายรูปจริง (งาน 📷)** — แตะแล้วเปิดกล้อง/เลือกไฟล์ (`capture="environment"` บนมือถือ), ย่อรูปฝั่ง browser (canvas, max 1280px, JPEG q0.8) ก่อนอัปโหลดไป `/api/upload`, เก็บไฟล์จริงใน `uploads/` ของเซิร์ฟเวอร์ (ไม่ใช่ base64 ยัดใน Sheet cell), โชว์ thumbnail แทนเครื่องหมาย ✓ ตอนงานเสร็จ
10. **เพิ่ม/ลบแปลงและคนงานได้แล้ว** — ไม่ fix 8 แปลง/5 คนแล้ว (ดู API table ด้านบน)
11. **โกดัง / ปฏิทิน / งานขาย** — ใช้งานได้ แต่**ยังเก็บแบบ local (localStorage) ไม่ผ่าน backend** (ดูหัวข้อถัดไป)
12. **PWA** — ปุ่ม "📲" บน header กดติดตั้งเป็น shortcut ชื่อ "Backfarm" ได้ทั้ง Android (Chrome: `beforeinstallprompt` → `.prompt()` ตรง) และ iOS (Safari ไม่มี API ติดตั้งอัตโนมัติ ปุ่มจะเปิด modal สอนกดปุ่มแชร์ → "เพิ่มไปยังหน้าจอโฮม" เอง) ชื่อ/โลโก้ shortcut กำหนดที่ `manifest.json` + `apple-mobile-web-app-title` ไม่ใช่จากโลโก้ในแอป — **manifest.json ต้อง network-first ใน `sw.js` เหมือน HTML** (เคยเจอ cache ค้างทำให้แก้ชื่อ/ไอคอนแล้วไม่อัปเดตจริงมาแล้ว — ดู comment ใน sw.js)
    - **ข้อจำกัดสำคัญ**: `beforeinstallprompt` (ปุ่มติดตั้งอัตโนมัติของ Chrome) ใช้ได้แค่บน secure context (HTTPS หรือ `localhost`) — เข้าผ่าน LAN IP ตรงๆแบบ `http://192.168.x.x:3001` (วิธีที่คนงานเข้าจากมือถือตามปกติ) **จะไม่มีทาง trigger prompt นี้ได้เลย** ไม่ใช่บั๊ก เป็นกฎความปลอดภัยของเบราว์เซอร์ ปุ่มจะ fallback ไปโชว์วิธีกดเพิ่มเองผ่านเมนู Chrome (⋮ → "เพิ่มไปยังหน้าจอหลัก") แทน ถ้าจะให้ปุ่มอัตโนมัติทำงานได้บน LAN ต้องตั้ง HTTPS (self-signed cert) ให้เซิร์ฟเวอร์ ซึ่งจะมีปัญหาใหม่คือเบราว์เซอร์เตือน cert ไม่น่าเชื่อถือทุกเครื่องที่เข้า — ยังไม่ทำเพราะความซับซ้อนไม่คุ้มกับทีมเล็กขนาดนี้
13. **Live sync ทุกคนเห็นข้อมูลเดียวกัน** — poll `/api/state` ทุก 6 วินาที (ดูหัวข้อสถาปัตยกรรมด้านบน) คนงาน/เจ้าของที่เปิดแอปพร้อมกันเห็นการเปลี่ยนแปลงของกันและกันโดยไม่ต้องรีเฟรช

## 🚧 สิ่งที่ยังไม่ได้ทำ / ทำต่อได้

### สำคัญกว่า
- [ ] **ทดสอบ `STORE_BACKEND=sheets` กับ Google Sheets จริง** — เขียนโค้ดและเทสต์กับ mock store ผ่านหมดแล้ว แต่ยังไม่มีบัญชี Google ทดสอบในสภาพแวดล้อมที่พัฒนา ควรสร้างชีตทดสอบแยกแล้วลองใช้จริงสักวันสองวันก่อนสลับมาใช้กับข้อมูลสวนจริง

### รองลงมา
- [ ] **โกดัง/ปฏิทิน/งานขาย ผ่าน backend** — ตอนนี้ตั้งใจเก็บ local ไปก่อน (ความเสี่ยง race-condition ต่ำกว่าข้อมูลแปลง/งาน เพราะปกติเจ้าของคนเดียวแก้) ถ้าจะให้คนงานหลายคนแก้พร้อมกันได้ต้องย้ายเข้า backend แบบเดียวกับ plots/workers
- [ ] **คลังประเภทงานที่เพิ่มเอง (custom task types)** — ยังเก็บ local เท่านั้น เพิ่มจากเครื่องนึงจะไม่ไปโชว์อีกเครื่อง
- [ ] **mustChangePin บังคับจริงฝั่ง server** — ตอนนี้บังคับแค่ฝั่ง UI (ถ้า client ข้ามขั้นตอนนี้ไปเรียก endpoint อื่นตรงๆ ก็เข้าได้โดยไม่เปลี่ยน PIN) ความเสี่ยงต่ำเพราะเป็นแค่ nag screen ไม่ใช่ security boundary หลัก แต่ถ้าจะให้รัดกุมต้องเช็คฝั่ง server ด้วย
- [ ] **ไฟล์ที่อัปโหลดไม่มีระบบลบขยะ (garbage collection)** — toggle งานถ่ายรูปกลับไปกลับมาหลายครั้งจะสร้างไฟล์ใหม่ทุกครั้งแต่ไม่ลบไฟล์เก่าจาก disk (เก็บไว้เผื่อย้อนดูประวัติ แต่ `uploads/` จะโตขึ้นเรื่อยๆ ถ้าใช้งานนาน ๆ ควรมี cron ทำความสะอาดไฟล์ที่ไม่มีการอ้างอิงในอนาคต)

## 📁 ไฟล์อ้างอิง

- `durian-farm-app.html` — frontend ทั้งหมด (React component เดียว, ไม่ build)
- `server/` — Flask backend (ดูหัวข้อสถาปัตยกรรมด้านบน)
- `run_server.py` — รันเซิร์ฟเวอร์
- `tests/test_api.py` — เทสต์ (`python -m unittest discover -s tests -v`)
- `docs/GOOGLE_SHEETS_SETUP.md` — วิธีตั้งค่า Google Sheets เป็น backend จริง
- `.env.example` — เทมเพลตตั้งค่า (copy เป็น `.env`)
- `generate_icons.py` — สร้างไอคอนทั้งหมดใน `icons/*.png` ด้วย PIL (รันใหม่ทุกครั้งที่แก้ดีไซน์ไอคอน)
- `icons/` — ไอคอน PNG ที่ generate แล้ว (เสิร์ฟผ่าน Flask `/icons/<name>.png`)
- `vendor/` — React/ReactDOM/Babel/Tailwind ที่ดาวน์โหลดมาเก็บไว้เอง (เสิร์ฟผ่าน Flask `/vendor/<file>`) ไม่ใช้ CDN เพื่อให้แอปทำงานได้แม้ WiFi สวนไม่มี internet ขาออก (ดูเหตุผลในหัวข้อสถาปัตยกรรมด้านบน)
- `uploads/` — รูปถ่ายงานที่อัปโหลดจริง (auto-create, อยู่ใน `.gitignore`, ไม่ commit)
- `manifest.json`, `sw.js`, `icon-192.png`, `icon-512.png`, `logo.png` — ไฟล์ประกอบ PWA/โลโก้
- `durian-farm-app-team.jsx` — ต้นฉบับ JSX เก่า (ใช้ lucide-react icons) เก็บไว้อ้างอิงสไตล์เดิม ไม่ใช่ source of truth แล้ว
