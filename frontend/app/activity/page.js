"use client";

import { useCallback, useEffect, useState } from "react";
import api, { getErrorMessage } from "@/lib/api";
import { ACTION_LABELS, ROLE_LABELS, formatDateTime } from "@/lib/formatters";
import AppShell from "@/components/layout/AppShell";
import RouteGuard from "@/components/layout/RouteGuard";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import Pagination from "@/components/ui/Pagination";
import Select from "@/components/ui/Select";
import { SkeletonRows } from "@/components/ui/Spinner";
import Table from "@/components/ui/Table";

export default function ActivityPage() {
  const [logs, setLogs] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [projectFilter, setProjectFilter] = useState("");
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/projects", { params: { page: 1, page_size: 100 } })
      .then((res) => setProjects(res.data.items))
      .catch(() => {});
  }, []);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, page_size: 20 };
      if (projectFilter) params.project_id = projectFilter;
      const res = await api.get("/activity", { params });
      setLogs(res.data.items);
      setTotal(res.data.total);
    } catch (err) {
      setError(getErrorMessage(err, "Could not load activity logs."));
    } finally {
      setLoading(false);
    }
  }, [page, projectFilter]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  const columns = [
    {
      key: "actor",
      header: "Actor",
      render: (row) => (
        <div className="flex items-center gap-2">
          <span className="font-medium text-slate-900">{row.actor_name}</span>
          <Badge value={row.actor_role} label={ROLE_LABELS[row.actor_role]} />
        </div>
      ),
    },
    {
      key: "action",
      header: "Action",
      render: (row) => <span>{ACTION_LABELS[row.action] || row.action}</span>,
    },
    {
      key: "change",
      header: "Details",
      render: (row) => {
        if (row.action === "status_changed" || row.action === "assignment_changed") {
          return (
            <span className="text-xs text-slate-600">
              {row.old_value ?? "Unassigned"} -&gt; {row.new_value ?? "Unassigned"}
            </span>
          );
        }
        const val = row.new_value || row.old_value;
        if (typeof val === "string") return <span className="text-xs text-slate-600">{val}</span>;
        if (val && typeof val === "object") {
          return <span className="text-xs text-slate-600">{Object.keys(val).join(", ")}</span>;
        }
        return <span className="text-xs text-slate-400">-</span>;
      },
    },
    {
      key: "created_at",
      header: "Timestamp",
      render: (row) => (
        <span className="text-xs text-slate-500">{formatDateTime(row.created_at)}</span>
      ),
    },
  ];

  return (
    <RouteGuard allowedRoles={["admin"]}>
      <AppShell title="Activity Log">
        <div className="space-y-4">
          <div className="bg-white p-4 rounded-xl border border-slate-200 max-w-sm">
            <Select
              label="Filter by Project"
              value={projectFilter}
              onChange={(e) => {
                setPage(1);
                setProjectFilter(e.target.value);
              }}
              placeholder="All projects"
              options={projects.map((p) => ({ value: p.id, label: p.name }))}
            />
          </div>

          {loading ? (
            <SkeletonRows rows={6} />
          ) : error ? (
            <EmptyState
              title="Could not load activity log"
              message={error}
              action={<Button onClick={loadLogs}>Retry</Button>}
            />
          ) : logs.length === 0 ? (
            <EmptyState title="No activity found" />
          ) : (
            <>
              <Table columns={columns} rows={logs} />
              <Pagination page={page} pageSize={20} total={total} onPageChange={setPage} />
            </>
          )}
        </div>
      </AppShell>
    </RouteGuard>
  );
}
