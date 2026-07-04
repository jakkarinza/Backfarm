import { useState } from 'react';

import {
  Home, Bell, BarChart3, Users, User,
  ChevronLeft, AlertTriangle, Check, Trophy, Settings
} from 'lucide-react';

function useLocalStorage(key, init, transform) {
  const [val, setVal] = useState(() => {
    try {
      const s = localStorage.getItem(key);
      const data = s !== null ? JSON.parse(s) : init;
      return transform ? transform(data) : data;
    } catch { return init; }
  });
  function set(v) {
    setVal(prev => {
      const next = typeof v === 'function' ? v(prev) : v;
      try { localStorage.setItem(key, JSON.stringify(next)); } catch {}
      return next;
    });
  }
  return [val, set];
}

const TODAY = new Date().toISOString().slice(0, 10);

const INITIAL_PLOTS = [
  { id: 'A', name: 'แปลง A', variety: 'หมอนทอง', trees: 120, area: 45, health: 92, lastVisit: 1,  taskIds: ['harvest', 'photo'] },
  { id: 'B', name: 'แปลง B', variety: 'ก้านยาว',  trees: 95,  area: 38, health: 55, lastVisit: 8,  taskIds: ['water', 'pest', 'photo'] },
  { id: 'C', name: 'แปลง C', variety: 'ชะนี',     trees: 80,  area: 30, health: 78, lastVisit: 3,  taskIds: ['fertilizer', 'photo'] },
  { id: 'D', name: 'แปลง D', variety: 'หมอนทอง', trees: 150, area: 55, health: 38, lastVisit: 12, taskIds: ['water', 'fertilizer', 'pest', 'photo'] },
  { id: 'E', name: 'แปลง E', variety: 'พวงมณี',  trees: 60,  area: 22, health: 96, lastVisit: 0,  taskIds: ['photo'] },
  { id: 'F', name: 'แปลง F', variety: 'หมอนทอง', trees: 110, area: 42, health: 70, lastVisit: 5,  taskIds: ['pest', 'photo'] },
  { id: 'G', name: 'แปลง G', variety: 'ก้านยาว',  trees: 85,  area: 32, health: 64, lastVisit: 6,  taskIds: ['water', 'photo'] },
  { id: 'H', name: 'แปลง H', variety: 'ชะนี',     trees: 100, area: 40, health: 89, lastVisit: 2,  taskIds: ['harvest', 'photo'] },
];

function migratePlot(plot) {
  if (plot.taskIds) return plot;
  const taskIds = [];
  if (plot.alerts?.water)      taskIds.push('water');
  if (plot.alerts?.fertilizer) taskIds.push('fertilizer');
  if (plot.alerts?.pest)       taskIds.push('pest');
  if (plot.alerts?.harvest)    taskIds.push('harvest');
  if (!taskIds.includes('photo')) taskIds.push('photo');
  return { ...plot, taskIds };
}

const INITIAL_TASK_LIBRARY = [
  { id: 'water',      icon: '💧', label: 'ให้น้ำ',   bg: 'bg-sky-100'   },
  { id: 'fertilizer', icon: '🌱', label: 'ใส่ปุ๋ย',  bg: 'bg-lime-100'  },
  { id: 'pest',       icon: '🐛', label: 'ตรวจแมลง', bg: 'bg-red-100'   },
  { id: 'harvest',    icon: '⭐', label: 'เก็บผล',   bg: 'bg-amber-100' },
  { id: 'photo',      icon: '📷', label: 'ถ่ายรูป',  bg: 'bg-stone-100' },
];

const INITIAL_WORKERS = [
  { id: 'w1', name: 'สมชาย', role: 'หัวหน้าทีม ดูแลแปลง A-B', avatar: '👨‍🌾', color: 'bg-blue-500' },
  { id: 'w2', name: 'มาลี', role: 'ดูแลแปลง B-C-G', avatar: '👩‍🌾', color: 'bg-rose-500' },
  { id: 'w3', name: 'บุญมี', role: 'เร่งฟื้นฟูแปลง D', avatar: '👨‍🌾', color: 'bg-emerald-500' },
  { id: 'w4', name: 'ประยงค์', role: 'ดูแลแปลง F-G-H', avatar: '👨‍🌾', color: 'bg-violet-500' },
  { id: 'w5', name: 'ดารณี', role: 'ตรวจสภาพทั่วสวน', avatar: '👩‍🌾', color: 'bg-amber-500' },
];

const INITIAL_ASSIGNMENTS = {
  'A-harvest': 'w1', 'A-photo': 'w1',
  'B-water': 'w1', 'B-pest': 'w1', 'B-photo': 'w2',
  'C-fertilizer': 'w2', 'C-photo': 'w2',
  'D-water': 'w3', 'D-fertilizer': 'w3', 'D-pest': 'w3', 'D-photo': 'w3',
  'E-photo': 'w5',
  'F-pest': 'w4', 'F-photo': 'w4',
  'G-water': 'w2', 'G-photo': 'w4',
  'H-harvest': 'w4', 'H-photo': 'w5',
};

const ASSIGN_CYCLE = [...INITIAL_WORKERS.map(w => w.id), null];

const AVATAR_OPTIONS = ['👨‍🌾', '👩‍🌾', '🧑‍🌾', '👨🏻‍🌾', '👩🏼‍🌾', '🧑🏽‍🌾'];
const COLOR_OPTIONS = ['bg-blue-500', 'bg-rose-500', 'bg-emerald-500', 'bg-violet-500', 'bg-amber-500', 'bg-teal-500', 'bg-indigo-500', 'bg-fuchsia-500'];

function getWorkerTaskKeys(workerId, assignments) {
  return Object.entries(assignments).filter(e => e[1] === workerId).map(e => e[0]);
}

function getCurrentPlotId(workerId, assignments, done) {
  const keys = getWorkerTaskKeys(workerId, assignments);
  const nextKey = keys.find(k => !done[k]);
  return nextKey ? nextKey.split('-')[0] : null;
}

function getTasks(plot) {
  const keys = [];
  if (plot.alerts.water) keys.push('water');
  if (plot.alerts.fertilizer) keys.push('fertilizer');
  if (plot.alerts.pest) keys.push('pest');
  if (plot.alerts.harvest) keys.push('harvest');
  keys.push('photo');
  return keys;
}

function healthColor(value) {
  if (value >= 75) return '#22c55e';
  if (value >= 50) return '#f59e0b';
  return '#ef4444';
}

function HealthRing({ value, size = 64, icon = '🌳' }) {
  const color = healthColor(value);
  const inner = size - 10;
  return (
    <div
      className="rounded-full flex items-center justify-center shrink-0"
      style={{ width: size, height: size, background: `conic-gradient(${color} ${value * 3.6}deg, #e7e2d6 0deg)` }}
    >
      <div className="rounded-full bg-white flex items-center justify-center" style={{ width: inner, height: inner }}>
        <span style={{ fontSize: size * 0.32, lineHeight: 1 }}>{icon}</span>
      </div>
    </div>
  );
}

function NavItem({ icon: Icon, label, active, badge, onClick }) {
  return (
    <button onClick={onClick} className={`flex flex-col items-center gap-0.5 px-3 py-1 rounded-xl ${active ? 'text-green-700 bg-green-50' : 'text-stone-400'}`}>
      <div className="relative">
        <Icon size={20} />
        {badge > 0 && (
          <span className="absolute -top-1 -right-2 bg-orange-500 text-white text-xs leading-none font-bold rounded-full w-4 h-4 flex items-center justify-center">{badge}</span>
        )}
      </div>
      <span className="text-xs">{label}</span>
    </button>
  );
}

function AssignBadge({ workerId, workers, onClick }) {
  const worker = workers.find(w => w.id === workerId);
  return (
    <button
      onClick={onClick}
      className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 text-base ${worker ? worker.color : 'bg-stone-200'}`}
    >
      {worker ? worker.avatar : <User size={15} className="text-stone-400" />}
    </button>
  );
}

function EditField({ label, value, onChange, autoFocus }) {
  return (
    <div className="w-full text-left">
      <label className="text-xs text-stone-400 font-semibold">{label}</label>
      <input
        type="text"
        value={value}
        autoFocus={autoFocus}
        onChange={e => onChange(e.target.value)}
        onFocus={e => e.target.select()}
        className="w-full mt-0.5 bg-stone-50 border border-stone-200 rounded-xl px-3 py-2 text-sm font-medium text-stone-700 focus:outline-none focus:border-green-400"
      />
    </div>
  );
}

function InlineEdit({ value, onChange, textClass = '' }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(value);
  function save() {
    const v = draft.trim();
    if (v) onChange(v);
    setEditing(false);
  }
  if (editing) return (
    <input
      autoFocus
      value={draft}
      onChange={e => setDraft(e.target.value)}
      onFocus={e => e.target.select()}
      onBlur={save}
      onKeyDown={e => { if (e.key === 'Enter') save(); if (e.key === 'Escape') { setDraft(value); setEditing(false); } }}
      className={`text-center bg-green-50 border-b-2 border-green-400 outline-none rounded-t-lg px-2 py-0.5 ${textClass}`}
    />
  );
  return (
    <button
      type="button"
      onClick={() => { setDraft(value); setEditing(true); }}
      className={`inline-flex items-center gap-1 cursor-text active:scale-95 ${textClass}`}
    >
      {value}<span className="text-xs opacity-25">✎</span>
    </button>
  );
}

function Stepper({ label, value, onChange, min = 0, step = 1 }) {
  return (
    <div className="flex items-center justify-between w-full">
      <label className="text-xs text-stone-400 font-semibold">{label}</label>
      <div className="flex items-center gap-2">
        <button onClick={() => onChange(Math.max(min, value - step))} className="w-8 h-8 rounded-full bg-stone-100 text-stone-600 font-bold flex items-center justify-center active:scale-90">−</button>
        <span className="font-bold text-stone-800 w-10 text-center">{value}</span>
        <button onClick={() => onChange(value + step)} className="w-8 h-8 rounded-full bg-stone-100 text-stone-600 font-bold flex items-center justify-center active:scale-90">+</button>
      </div>
    </div>
  );
}

function AlertChip({ active, icon, label, onClick }) {
  return (
    <button onClick={onClick} className={`px-3 py-1.5 rounded-full text-xs font-bold flex items-center gap-1 transition-colors ${active ? 'bg-orange-400 text-white' : 'bg-stone-100 text-stone-400'}`}>
      <span>{icon}</span>{label}
    </button>
  );
}

function TaskRow({ plot, taskKey, isDone, assignedId, workers, onToggle, onCycleAssign, showPlotBadge }) {
  const def = TASK_DEFS[taskKey];
  const Icon = def.Icon;
  return (
    <div
      role="button"
      tabIndex={0}
      onClick={onToggle}
      className={`w-full flex items-center gap-2 p-3 rounded-2xl shadow-sm transition-colors cursor-pointer ${isDone ? 'bg-green-50' : 'bg-white'}`}
    >
      {showPlotBadge && (
        <span className="w-7 h-7 rounded-lg bg-green-800 text-white flex items-center justify-center text-xs font-extrabold shrink-0">{plot.id}</span>
      )}
      <div className={`w-9 h-9 rounded-full flex items-center justify-center shrink-0 ${isDone ? 'bg-green-500 text-white' : `${def.bg} ${def.fg}`}`}>
        {isDone ? <Check size={18} /> : <Icon size={18} />}
      </div>
      <span className={`flex-1 text-left text-sm font-medium ${isDone ? 'text-green-700 line-through' : 'text-stone-700'}`}>
        {showPlotBadge ? `${plot.name} • ${def.label}` : def.label}
      </span>
      <AssignBadge workerId={assignedId} workers={workers} onClick={(e) => { e.stopPropagation(); onCycleAssign(); }} />
      <div className={`w-6 h-6 rounded-full border-2 flex items-center justify-center shrink-0 ${isDone ? 'bg-green-500 border-green-500' : 'border-stone-300'}`}>
        {isDone && <Check size={14} className="text-white" />}
      </div>
    </div>
  );
}

function PlotDetail({ plot, done, assignments, workers, onToggle, onCycleAssign, onUpdatePlot, onBack }) {
  const [editing, setEditing] = useState(false);
  const tasks = getTasks(plot);

  return (
    <div>
      <div className="flex items-center justify-between mb-3">
        <button onClick={onBack} className="flex items-center gap-1 text-green-800 font-semibold">
          <ChevronLeft size={20} /> กลับหน้าหลัก
        </button>
        <button onClick={() => setEditing(e => !e)} className={`text-xs font-bold px-3 py-1.5 rounded-full ${editing ? 'bg-green-500 text-white' : 'bg-stone-100 text-stone-600'}`}>
          {editing ? '✅ เสร็จแล้ว' : '✏️ แก้ไขแปลง'}
        </button>
      </div>

      <div className="bg-white rounded-2xl p-4 shadow-md flex flex-col items-center mb-4">
        <HealthRing value={plot.health} size={100} />

        {editing ? (
          <div className="w-full mt-3 space-y-3">
            <EditField label="ชื่อแปลง" value={plot.name} onChange={v => onUpdatePlot(plot.id, { name: v })} autoFocus />
            <EditField label="พันธุ์" value={plot.variety} onChange={v => onUpdatePlot(plot.id, { variety: v })} />
            <div className="w-full text-left">
              <label className="text-xs text-stone-400 font-semibold">สุขภาพแปลง: {plot.health}%</label>
              <input
                type="range" min="0" max="100" value={plot.health}
                onChange={e => onUpdatePlot(plot.id, { health: Number(e.target.value) })}
                className="w-full accent-green-500"
              />
            </div>
            <Stepper label="จำนวนต้น" value={plot.trees} onChange={v => onUpdatePlot(plot.id, { trees: v })} step={5} />
            <Stepper label="พื้นที่ (ไร่)" value={plot.area} onChange={v => onUpdatePlot(plot.id, { area: v })} step={5} />
            <Stepper label="ไม่ได้เข้า (วัน)" value={plot.lastVisit} onChange={v => onUpdatePlot(plot.id, { lastVisit: v })} />
            <div className="w-full text-left">
              <p className="text-xs text-stone-400 font-semibold mb-1.5">สถานะวันนี้ (แตะเพื่อเปิด/ปิด)</p>
              <div className="flex gap-2 flex-wrap">
                <AlertChip active={plot.alerts.water} icon="💧" label="ให้น้ำ" onClick={() => onUpdatePlot(plot.id, { alerts: { ...plot.alerts, water: !plot.alerts.water } })} />
                <AlertChip active={plot.alerts.fertilizer} icon="🌱" label="ใส่ปุ๋ย" onClick={() => onUpdatePlot(plot.id, { alerts: { ...plot.alerts, fertilizer: !plot.alerts.fertilizer } })} />
                <AlertChip active={plot.alerts.pest} icon="🐛" label="แมลง" onClick={() => onUpdatePlot(plot.id, { alerts: { ...plot.alerts, pest: !plot.alerts.pest } })} />
                <AlertChip active={plot.alerts.harvest} icon="⭐" label="เก็บผล" onClick={() => onUpdatePlot(plot.id, { alerts: { ...plot.alerts, harvest: !plot.alerts.harvest } })} />
              </div>
            </div>
          </div>
        ) : (
          <>
            <InlineEdit value={plot.name} onChange={v => onUpdatePlot(plot.id, { name: v })} textClass="text-xl mt-2 text-stone-800 font-extrabold" />
            <p className="text-stone-500 text-sm mb-3">พันธุ์ <InlineEdit value={plot.variety} onChange={v => onUpdatePlot(plot.id, { variety: v })} textClass="text-stone-500 text-sm" /></p>
            <div className="flex gap-6 text-center">
              <div>
                <p className="font-bold text-lg text-stone-800">{plot.trees}</p>
                <p className="text-xs text-stone-400">ต้น</p>
              </div>
              <div>
                <p className="font-bold text-lg text-stone-800">{plot.area}</p>
                <p className="text-xs text-stone-400">ไร่</p>
              </div>
              <div>
                <p className={`font-bold text-lg ${plot.lastVisit > 7 ? 'text-orange-600' : 'text-stone-800'}`}>{plot.lastVisit}</p>
                <p className="text-xs text-stone-400">วันก่อน</p>
              </div>
            </div>
            {plot.lastVisit > 7 && (
              <div className="mt-3 flex items-center gap-1.5 text-orange-700 text-xs font-semibold bg-orange-50 px-3 py-1.5 rounded-full">
                <AlertTriangle size={14} /> ไม่มีคนเข้าแปลงนี้นานแล้ว
              </div>
            )}
          </>
        )}
      </div>

      <div className="flex items-center justify-between mb-2">
        <h3 className="text-stone-700 font-extrabold">✅ ภารกิจวันนี้</h3>
        <p className="text-xs text-stone-400">แตะไอคอนกลมเพื่อมอบงาน</p>
      </div>
      <div className="space-y-2 pb-2">
        {tasks.map(key => (
          <TaskRow
            key={key}
            plot={plot}
            taskKey={key}
            isDone={!!done[`${plot.id}-${key}`]}
            assignedId={assignments[`${plot.id}-${key}`]}
            workers={workers}
            onToggle={() => onToggle(plot.id, key)}
            onCycleAssign={() => onCycleAssign(plot.id, key)}
            showPlotBadge={false}
          />
        ))}
      </div>
    </div>
  );
}

function TeamOverview({ plots, workers, assignments, done, doneCount, totalTasks, onSelectWorker }) {
  const pct = totalTasks ? Math.round((doneCount / totalTasks) * 100) : 0;
  return (
    <div>
      <div className="rounded-2xl p-4 mb-4 shadow-md bg-gradient-to-r from-sky-500 to-emerald-500 text-white">
        <div className="flex items-center justify-between mb-2">
          <span className="text-lg font-extrabold">👥 แผนงานทีมวันนี้</span>
          <span className="font-bold">{doneCount}/{totalTasks}</span>
        </div>
        <div className="w-full bg-emerald-700 rounded-full h-3 overflow-hidden">
          <div className="bg-white h-3 rounded-full transition-all duration-300" style={{ width: `${pct}%` }} />
        </div>
        <p className="text-xs mt-2 text-sky-50">แตะชื่อคนงานเพื่อดูแผนงานรายคน</p>
      </div>

      <h2 className="text-stone-700 mb-2 font-extrabold">🧑‍🌾 ทีมงาน ({workers.length} คน)</h2>

      <div className="space-y-2 pb-2">
        {workers.map(worker => {
          const myKeys = getWorkerTaskKeys(worker.id, assignments);
          const total = myKeys.length;
          const myDone = myKeys.filter(k => done[k]).length;
          const wPct = total ? Math.round((myDone / total) * 100) : 0;
          const curPlotId = getCurrentPlotId(worker.id, assignments, done);

          let status;
          if (total === 0) {
            status = 'ยังไม่มีงานมอบหมาย';
          } else if (!curPlotId) {
            status = 'ทำงานครบแล้ววันนี้ 🎉';
          } else {
            status = `📍 กำลังทำที่ ${plots.find(p => p.id === curPlotId).name}`;
          }

          return (
            <button key={worker.id} onClick={() => onSelectWorker(worker.id)} className="w-full bg-white rounded-2xl p-3 shadow-md flex items-center gap-3 active:scale-95 transition-transform">
              <HealthRing value={wPct} size={56} icon={worker.avatar} />
              <div className="flex-1 text-left">
                <p className="font-extrabold text-stone-800">{worker.name}</p>
                <p className="text-xs text-stone-500">{status}</p>
              </div>
              <div className="text-right shrink-0">
                <p className="font-bold text-stone-700 text-sm">{myDone}/{total}</p>
                <p className="text-xs text-stone-400">งาน</p>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}

function WorkerDetail({ worker, plots, workers, assignments, done, onToggle, onCycleAssign, onUpdateWorker, onBack }) {
  const [editing, setEditing] = useState(false);
  const myKeys = getWorkerTaskKeys(worker.id, assignments);
  const total = myKeys.length;
  const myDone = myKeys.filter(k => done[k]).length;
  const pct = total ? Math.round((myDone / total) * 100) : 0;

  return (
    <div>
      <div className="flex items-center justify-between mb-3">
        <button onClick={onBack} className="flex items-center gap-1 text-green-800 font-semibold">
          <ChevronLeft size={20} /> กลับทีมงาน
        </button>
        <button onClick={() => setEditing(e => !e)} className={`text-xs font-bold px-3 py-1.5 rounded-full ${editing ? 'bg-green-500 text-white' : 'bg-stone-100 text-stone-600'}`}>
          {editing ? '✅ เสร็จแล้ว' : '✏️ แก้ไขข้อมูล'}
        </button>
      </div>

      <div className="bg-white rounded-2xl p-4 shadow-md flex flex-col items-center mb-4">
        <HealthRing value={pct} size={100} icon={worker.avatar} />

        {editing ? (
          <div className="w-full mt-3 space-y-3">
            <EditField label="ชื่อ" value={worker.name} onChange={v => onUpdateWorker(worker.id, { name: v })} autoFocus />
            <EditField label="บทบาท / พื้นที่รับผิดชอบ" value={worker.role} onChange={v => onUpdateWorker(worker.id, { role: v })} />
            <div className="w-full text-left">
              <p className="text-xs text-stone-400 font-semibold mb-1.5">เลือกตัวละคร</p>
              <div className="flex gap-2 flex-wrap">
                {AVATAR_OPTIONS.map(a => (
                  <button key={a} onClick={() => onUpdateWorker(worker.id, { avatar: a })} className={`w-10 h-10 rounded-full flex items-center justify-center text-lg ${worker.avatar === a ? 'ring-2 ring-green-500 bg-green-50' : 'bg-stone-100'}`}>
                    {a}
                  </button>
                ))}
              </div>
            </div>
            <div className="w-full text-left">
              <p className="text-xs text-stone-400 font-semibold mb-1.5">เลือกสีประจำตัว</p>
              <div className="flex gap-2 flex-wrap">
                {COLOR_OPTIONS.map(c => (
                  <button key={c} onClick={() => onUpdateWorker(worker.id, { color: c })} className={`w-9 h-9 rounded-full ${c} flex items-center justify-center text-white font-bold ${worker.color === c ? 'ring-2 ring-offset-2 ring-stone-400' : ''}`}>
                    {worker.color === c && '✓'}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <>
            <InlineEdit value={worker.name} onChange={v => onUpdateWorker(worker.id, { name: v })} textClass="text-xl mt-2 text-stone-800 font-extrabold" />
            <InlineEdit value={worker.role} onChange={v => onUpdateWorker(worker.id, { role: v })} textClass="text-stone-500 text-sm" />
            <p className="text-stone-600 text-sm mt-1 font-semibold">{myDone}/{total} งานวันนี้</p>
          </>
        )}
      </div>

      <div className="flex items-center justify-between mb-2">
        <h3 className="text-stone-700 font-extrabold">📋 แผนงานวันนี้</h3>
        <p className="text-xs text-stone-400">แตะไอคอนกลมเพื่อสลับคนทำ</p>
      </div>

      {total === 0 ? (
        <div className="bg-white rounded-2xl p-6 text-center text-stone-400 shadow-sm">ยังไม่มีงานมอบหมายวันนี้ 🌴</div>
      ) : (
        <div className="space-y-2 pb-2">
          {myKeys.map(k => {
            const [plotId, taskKey] = k.split('-');
            const plot = plots.find(p => p.id === plotId);
            return (
              <TaskRow
                key={k}
                plot={plot}
                taskKey={taskKey}
                isDone={!!done[k]}
                assignedId={assignments[k]}
                workers={workers}
                onToggle={() => onToggle(plotId, taskKey)}
                onCycleAssign={() => onCycleAssign(plotId, taskKey)}
                showPlotBadge={true}
              />
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function DurianFarmApp() {
  const [view, setView] = useState('overview');
  const [selectedId, setSelectedId] = useState(null);
  const [selectedWorkerId, setSelectedWorkerId] = useState(null);
  const [plots, setPlots] = useLocalStorage('durian-plots', INITIAL_PLOTS);
  const [workers, setWorkers] = useLocalStorage('durian-workers', INITIAL_WORKERS);
  const [assignments, setAssignments] = useLocalStorage('durian-assignments', INITIAL_ASSIGNMENTS);
  const [points, setPoints] = useLocalStorage('durian-points', 180);
  const [done, setDone] = useState(() => {
    try {
      if (localStorage.getItem('durian-last-day') !== TODAY) {
        localStorage.setItem('durian-last-day', TODAY);
        localStorage.removeItem('durian-done');
        return {};
      }
      const s = localStorage.getItem('durian-done');
      return s ? JSON.parse(s) : {};
    } catch { return {}; }
  });
  const [toast, setToast] = useState(null);

  const selectedPlot = plots.find(p => p.id === selectedId);
  const selectedWorker = workers.find(w => w.id === selectedWorkerId);

  let totalTasks = 0, doneCount = 0;
  plots.forEach(plot => {
    getTasks(plot).forEach(k => {
      totalTasks++;
      if (done[`${plot.id}-${k}`]) doneCount++;
    });
  });
  const pct = totalTasks ? Math.round((doneCount / totalTasks) * 100) : 0;
  const alertCount = plots.filter(p => Object.values(p.alerts).some(Boolean) || p.lastVisit > 7).length;

  function toggleTask(plotId, key) {
    const k = `${plotId}-${key}`;
    setDone(prev => {
      const next = !prev[k];
      setPoints(p => p + (next ? 10 : -10));
      if (next) {
        setToast('🎉 สำเร็จ! +10 แต้ม');
        setTimeout(() => setToast(null), 1400);
      }
      const newDone = { ...prev, [k]: next };
      try { localStorage.setItem('durian-done', JSON.stringify(newDone)); } catch {}
      return newDone;
    });
  }

  function cycleAssign(plotId, key) {
    const k = `${plotId}-${key}`;
    setAssignments(prev => {
      const current = prev[k] ?? null;
      const idx = ASSIGN_CYCLE.indexOf(current);
      const next = ASSIGN_CYCLE[(idx + 1) % ASSIGN_CYCLE.length];
      if (next === null) {
        const rest = { ...prev };
        delete rest[k];
        return rest;
      }
      return { ...prev, [k]: next };
    });
  }

  function updatePlot(plotId, patch) {
    setPlots(prev => prev.map(p => p.id === plotId ? { ...p, ...patch } : p));
  }

  function updateWorker(workerId, patch) {
    setWorkers(prev => prev.map(w => w.id === workerId ? { ...w, ...patch } : w));
  }

  function goHome() {
    setView('overview');
    setSelectedId(null);
    setSelectedWorkerId(null);
  }

  return (
    <div className="h-screen w-full bg-stone-200 flex items-center justify-center">
      <div
        className="h-full w-full max-w-md flex flex-col relative"
        style={{ background: 'linear-gradient(180deg, #FFF8E7 0%, #EAF4E3 60%, #DCEFD6 100%)' }}
      >
        {/* Header */}
        <header
          className="shrink-0 px-4 py-3 flex items-center justify-between shadow-md"
          style={{ background: 'linear-gradient(135deg, #1F3D23, #3F6B35)' }}
        >
          <div className="flex items-center gap-2">
            <span className="text-2xl">🌳</span>
            <div>
              <h1 className="text-white leading-tight font-extrabold text-lg">สวนทุเรียนสุขใจ</h1>
              <p className="text-xs text-green-100">400 ไร่ • {plots.length} แปลง • {workers.length} คนงาน</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1 bg-green-900 rounded-full px-2.5 py-1">
              <Star size={14} className="text-amber-300" />
              <span className="text-sm font-bold text-white">{points}</span>
            </div>
            <div className="relative">
              <Bell size={20} className="text-white" />
              {alertCount > 0 && (
                <span className="absolute -top-1.5 -right-1.5 bg-orange-500 text-white text-xs leading-none font-bold rounded-full w-4 h-4 flex items-center justify-center">{alertCount}</span>
              )}
            </div>
          </div>
        </header>

        {/* Main */}
        <main className="flex-1 overflow-y-auto px-4 pt-4 pb-2">
          {view === 'overview' && (
            <>
              <div className="rounded-2xl p-4 mb-4 shadow-md bg-gradient-to-r from-amber-400 to-orange-400 text-white">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-lg font-extrabold">📋 ภารกิจวันนี้</span>
                  <span className="font-bold">{doneCount}/{totalTasks}</span>
                </div>
                <div className="w-full bg-amber-600 rounded-full h-3 overflow-hidden">
                  <div className="bg-white h-3 rounded-full transition-all duration-300" style={{ width: `${pct}%` }} />
                </div>
                {pct === 100 && (
                  <div className="flex items-center gap-1 mt-2 text-sm font-semibold">
                    <Trophy size={16} className="text-white" /> ครบทุกภารกิจวันนี้!
                  </div>
                )}
              </div>

              <h2 className="text-stone-700 mb-2 font-extrabold">👥 ทีมงานตอนนี้</h2>
              <div className="flex gap-2 overflow-x-auto pb-1 mb-4">
                {workers.map(worker => {
                  const curPlotId = getCurrentPlotId(worker.id, assignments, done);
                  const curPlot = curPlotId ? plots.find(p => p.id === curPlotId) : null;
                  const myKeys = getWorkerTaskKeys(worker.id, assignments);
                  const statusLabel = curPlot ? curPlot.name : (myKeys.length > 0 ? 'เสร็จแล้ว' : 'ว่าง');
                  return (
                    <button
                      key={worker.id}
                      onClick={() => { setSelectedWorkerId(worker.id); setView('worker'); }}
                      className="flex flex-col items-center gap-1 bg-white rounded-2xl p-2 shadow-sm shrink-0 w-20 active:scale-95 transition-transform"
                    >
                      <div className="relative">
                        <div className={`w-10 h-10 rounded-full flex items-center justify-center text-lg ${worker.color}`}>{worker.avatar}</div>
                        <span className={`absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full border-2 border-white ${curPlot ? 'bg-green-500' : 'bg-stone-300'}`} />
                      </div>
                      <p className="text-xs font-bold text-stone-700 truncate w-full text-center">{worker.name}</p>
                      <p className={`text-xs text-center truncate w-full ${curPlot ? 'text-green-600 font-semibold' : 'text-stone-400'}`}>{statusLabel}</p>
                    </button>
                  );
                })}
              </div>

              <h2 className="text-stone-700 mb-2 font-extrabold">🗺️ แปลงทั้งหมด</h2>

              <div className="grid grid-cols-2 gap-3 pb-2">
                {plots.map(plot => {
                  const tasks = getTasks(plot);
                  const allDone = tasks.every(k => done[`${plot.id}-${k}`]);
                  const workersHere = workers.filter(w => getCurrentPlotId(w.id, assignments, done) === plot.id);
                  return (
                    <button
                      key={plot.id}
                      onClick={() => { setSelectedId(plot.id); setView('detail'); }}
                      className="relative bg-white rounded-2xl pt-5 pb-3 px-2 shadow-md flex flex-col items-center text-center active:scale-95 transition-transform"
                    >
                      <span className="absolute -top-2 -left-2 w-7 h-7 rounded-lg bg-green-800 text-white flex items-center justify-center text-sm shadow font-extrabold">{plot.id}</span>
                      {allDone && (
                        <span className="absolute -top-2 -right-2 w-6 h-6 rounded-full bg-green-500 text-white flex items-center justify-center shadow">
                          <Check size={14} />
                        </span>
                      )}
                      <HealthRing value={plot.health} />
                      <p className="mt-2 text-stone-800 font-extrabold">{plot.name}</p>
                      <p className="text-xs text-stone-500 mb-1.5">{plot.variety} • {plot.trees} ต้น</p>
                      <div className="flex gap-1.5 h-4 items-center">
                        {plot.alerts.water && <Droplet size={14} className="text-sky-500" />}
                        {plot.alerts.fertilizer && <Sprout size={14} className="text-lime-600" />}
                        {plot.alerts.pest && <Bug size={14} className="text-red-500" />}
                        {plot.alerts.harvest && <Star size={14} className="text-amber-500" />}
                        {plot.lastVisit > 7 && <AlertTriangle size={14} className="text-orange-600" />}
                      </div>
                      {workersHere.length > 0 && (
                        <div className="flex gap-1 flex-wrap justify-center mt-1.5">
                          {workersHere.map(w => (
                            <div key={w.id} className={`w-5 h-5 rounded-full flex items-center justify-center text-xs ${w.color}`}>{w.avatar}</div>
                          ))}
                        </div>
                      )}
                    </button>
                  );
                })}
              </div>
            </>
          )}

          {view === 'detail' && selectedPlot && (
            <PlotDetail
              plot={selectedPlot}
              done={done}
              assignments={assignments}
              workers={workers}
              onToggle={toggleTask}
              onCycleAssign={cycleAssign}
              onUpdatePlot={updatePlot}
              onBack={() => setView('overview')}
            />
          )}

          {view === 'team' && (
            <TeamOverview
              plots={plots}
              workers={workers}
              assignments={assignments}
              done={done}
              doneCount={doneCount}
              totalTasks={totalTasks}
              onSelectWorker={(id) => { setSelectedWorkerId(id); setView('worker'); }}
            />
          )}

          {view === 'worker' && selectedWorker && (
            <WorkerDetail
              worker={selectedWorker}
              plots={plots}
              workers={workers}
              assignments={assignments}
              done={done}
              onToggle={toggleTask}
              onCycleAssign={cycleAssign}
              onUpdateWorker={updateWorker}
              onBack={() => setView('team')}
            />
          )}
        </main>

        {/* Toast */}
        {toast && (
          <div className="absolute bottom-20 left-1/2 -translate-x-1/2 bg-stone-800 text-amber-300 font-bold px-4 py-2 rounded-full shadow-lg z-20 text-sm">
            {toast}
          </div>
        )}

        {/* Bottom nav */}
        <nav className="shrink-0 bg-white border-t border-stone-200 flex justify-around py-2">
          <NavItem icon={Home} label="หน้าหลัก" active={view === 'overview'} onClick={goHome} />
          <NavItem icon={Users} label="ทีมงาน" active={view === 'team' || view === 'worker'} onClick={() => { setView('team'); setSelectedWorkerId(null); }} />
          <NavItem icon={BarChart3} label="รายงาน" />
          <NavItem icon={Bell} label="แจ้งเตือน" badge={alertCount} />
          <NavItem icon={User} label="โปรไฟล์" />
        </nav>
      </div>
    </div>
  );
}
