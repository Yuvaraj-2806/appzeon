"use client";

import Link from "next/link";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";
import ChartCard from "@/components/ui/ChartCard";
import EmptyState from "@/components/ui/EmptyState";
import StatCard from "@/components/ui/StatCard";
import { formatDate } from "@/lib/formatters";

const STATUS_COLORS = {
  Pending: "#94a3b8",
  "In Progress": "#4f46e5",
  "In Review": "#f59e0b",
  Completed: "#10b981",
};

const PRIORITY_COLORS = {
  Low: "#94a3b8",
  Medium: "#0284c7",
  High: "#f97316",
  Critical: "#dc2626",
};

export default function DashboardView({ data }) {
  const hasTasks = data.total_tasks > 0;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Total Projects" value={data.total_projects} />
        <StatCard label="Total Tasks" value={data.total_tasks} />
        <StatCard
          label="Completion Rate"
          value={`${data.completion_percentage}%`}
          hint={`${data.completed} of ${data.total_tasks} completed`}
          accent="indigo"
        />
        <StatCard
          label="Overdue Tasks"
          value={data.overdue}
          accent={data.overdue > 0 ? "red" : "default"}
        />
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Pending" value={data.pending} />
        <StatCard label="In Progress" value={data.in_progress} accent="indigo" />
        <StatCard label="In Review" value={data.in_review} accent="amber" />
        <StatCard label="Completed" value={data.completed} accent="emerald" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ChartCard title="Tasks by Status">
          {!hasTasks ? (
            <div className="flex h-full items-center justify-center text-sm text-slate-500">
              No tasks found
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.tasks_by_status}
                  dataKey="count"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={85}
                  paddingAngle={2}
                >
                  {data.tasks_by_status.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={STATUS_COLORS[entry.name] || "#64748b"}
                    />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          )}
        </ChartCard>

        <ChartCard title="Tasks by Priority">
          {!hasTasks ? (
            <div className="flex h-full items-center justify-center text-sm text-slate-500">
              No tasks found
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.tasks_by_priority}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {data.tasks_by_priority.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={PRIORITY_COLORS[entry.name] || "#4f46e5"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </ChartCard>
      </div>

      {(data.tasks_per_developer || data.tasks_per_project) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {data.tasks_per_developer && (
            <ChartCard title="Workload by Developer">
              {data.tasks_per_developer.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-slate-500">
                  No assigned tasks yet
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.tasks_per_developer}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          )}

          {data.tasks_per_project && (
            <ChartCard title="Tasks by Project">
              {data.tasks_per_project.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-slate-500">
                  No projects with tasks yet
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.tasks_per_project}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#0284c7" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          )}
        </div>
      )}

      {data.upcoming_deadlines && (
        <Card title="Upcoming Deadlines">
          {data.upcoming_deadlines.length === 0 ? (
            <EmptyState
              title="No open deadlines"
              message="All assigned tasks are completed."
            />
          ) : (
            <div className="divide-y divide-slate-100">
              {data.upcoming_deadlines.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-3 first:pt-0 last:pb-0"
                >
                  <div>
                    <Link
                      href={`/tasks/${item.id}`}
                      className="text-sm font-medium text-indigo-600 hover:text-indigo-700"
                    >
                      {item.title}
                    </Link>
                    <p className="text-xs text-slate-500">{item.project_name}</p>
                  </div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <Badge value={item.priority} />
                    <Badge value={item.status} />
                    {item.is_overdue && <Badge value="overdue" label="Overdue" />}
                    <span className="text-xs text-slate-600">{formatDate(item.due_date)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
