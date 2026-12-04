const TONE_CLASSES = {
  Pending: "bg-slate-100 text-slate-700",
  "In Progress": "bg-indigo-50 text-indigo-700",
  "In Review": "bg-amber-50 text-amber-800",
  Completed: "bg-emerald-50 text-emerald-700",
  Planning: "bg-slate-100 text-slate-700",
  Active: "bg-indigo-50 text-indigo-700",
  "On Hold": "bg-amber-50 text-amber-800",
  Low: "bg-slate-100 text-slate-700",
  Medium: "bg-sky-50 text-sky-700",
  High: "bg-orange-50 text-orange-700",
  Critical: "bg-red-50 text-red-700",
  admin: "bg-indigo-50 text-indigo-700",
  project_manager: "bg-sky-50 text-sky-700",
  developer: "bg-slate-100 text-slate-700",
  overdue: "bg-red-100 text-red-700",
  active: "bg-emerald-50 text-emerald-700",
  inactive: "bg-slate-100 text-slate-600",
};

export default function Badge({ value, label, className = "" }) {
  const tone = TONE_CLASSES[value] || "bg-slate-100 text-slate-700";
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${tone} ${className}`}
    >
      {label || value}
    </span>
  );
}
