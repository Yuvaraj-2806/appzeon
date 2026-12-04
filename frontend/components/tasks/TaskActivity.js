"use client";

import { ACTION_LABELS, ROLE_LABELS, formatDateTime } from "@/lib/formatters";
import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";
import Pagination from "@/components/ui/Pagination";

function formatActivityDetail(item) {
  if (item.action === "status_changed" || item.action === "assignment_changed") {
    return `${item.old_value ?? "Unassigned"} -> ${item.new_value ?? "Unassigned"}`;
  }
  if (typeof item.new_value === "string") return item.new_value;
  if (typeof item.old_value === "string") return item.old_value;
  if (item.new_value && typeof item.new_value === "object") {
    return Object.keys(item.new_value).join(", ");
  }
  return "";
}

export default function TaskActivity({ items, total, page, onPageChange }) {
  return (
    <Card title={`Activity History (${total})`}>
      {items.length === 0 ? (
        <p className="text-sm text-slate-500">No activity recorded yet.</p>
      ) : (
        <div>
          <ul className="divide-y divide-slate-100">
            {items.map((item) => {
              const detail = formatActivityDetail(item);
              return (
                <li key={item.id} className="py-3 first:pt-0 last:pb-0 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-medium text-slate-900">{item.actor_name}</span>
                      <Badge value={item.actor_role} label={ROLE_LABELS[item.actor_role]} />
                    </div>
                    <span className="text-xs text-slate-400">
                      {formatDateTime(item.created_at)}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-700">
                    {ACTION_LABELS[item.action] || item.action}
                    {detail ? `: ${detail}` : ""}
                  </p>
                </li>
              );
            })}
          </ul>
          <Pagination page={page} pageSize={10} total={total} onPageChange={onPageChange} />
        </div>
      )}
    </Card>
  );
}
