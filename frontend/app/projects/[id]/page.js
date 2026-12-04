"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import api, { getErrorMessage } from "@/lib/api";
import { formatDate } from "@/lib/formatters";
import AppShell from "@/components/layout/AppShell";
import RouteGuard from "@/components/layout/RouteGuard";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";
import Pagination from "@/components/ui/Pagination";
import { SkeletonRows } from "@/components/ui/Spinner";
import Table from "@/components/ui/Table";

export default function ProjectDetailPage() {
  const { id } = useParams();
  const [project, setProject] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [taskTotal, setTaskTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [projRes, tasksRes] = await Promise.all([
        api.get(`/projects/${id}`),
        api.get("/tasks", { params: { project_id: id, page, page_size: 10 } }),
      ]);
      setProject(projRes.data);
      setTasks(tasksRes.data.items);
      setTaskTotal(tasksRes.data.total);
    } catch (err) {
      setError(getErrorMessage(err, "Could not load project details."));
    } finally {
      setLoading(false);
    }
  }, [id, page]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const taskColumns = [
    {
      key: "title",
      header: "Task",
      render: (row) => (
        <Link href={`/tasks/${row.id}`} className="font-medium text-indigo-600 hover:text-indigo-700">
          {row.title}
        </Link>
      ),
    },
    {
      key: "assigned_to_name",
      header: "Assignee",
      render: (row) => <span>{row.assigned_to_name || "Unassigned"}</span>,
    },
    {
      key: "priority",
      header: "Priority",
      render: (row) => <Badge value={row.priority} />,
    },
    {
      key: "status",
      header: "Status",
      render: (row) => (
        <div className="flex items-center gap-1.5">
          <Badge value={row.status} />
          {row.is_overdue && <Badge value="overdue" label="Overdue" />}
        </div>
      ),
    },
    {
      key: "due_date",
      header: "Due Date",
      render: (row) => <span className="text-xs text-slate-600">{formatDate(row.due_date)}</span>,
    },
  ];

  return (
    <RouteGuard>
      <AppShell
        title={project ? project.name : "Project Details"}
        actions={
          <Link href="/projects">
            <Button variant="secondary" size="sm">
              <ArrowLeft className="h-4 w-4" />
              <span>Back</span>
            </Button>
          </Link>
        }
      >
        {loading ? (
          <SkeletonRows rows={6} />
        ) : error ? (
          <EmptyState title="Project unavailable" message={error} />
        ) : (
          <div className="space-y-6">
            <Card title="Project Overview">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
                <div>
                  <p className="text-xs font-medium text-slate-500">Status</p>
                  <div className="mt-1">
                    <Badge value={project.status} />
                  </div>
                </div>
                <div>
                  <p className="text-xs font-medium text-slate-500">Project Manager</p>
                  <p className="mt-1 font-medium text-slate-900">{project.manager_name}</p>
                </div>
                <div>
                  <p className="text-xs font-medium text-slate-500">Timeline</p>
                  <p className="mt-1 text-slate-800">
                    {formatDate(project.start_date)} – {formatDate(project.end_date)}
                  </p>
                </div>
              </div>

              {project.description && (
                <p className="mt-4 text-sm text-slate-600">{project.description}</p>
              )}

              <div className="mt-4 pt-4 border-t border-slate-100">
                <p className="text-xs font-medium text-slate-500 mb-2">Assigned Developers</p>
                {project.members.length === 0 ? (
                  <p className="text-sm text-slate-500">No developers assigned yet.</p>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {project.members.map((member) => (
                      <span
                        key={member.id}
                        className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700"
                      >
                        {member.name}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </Card>

            <Card title={`Tasks (${taskTotal})`}>
              {tasks.length === 0 ? (
                <EmptyState title="No tasks in this project" />
              ) : (
                <>
                  <Table columns={taskColumns} rows={tasks} />
                  <Pagination page={page} pageSize={10} total={taskTotal} onPageChange={setPage} />
                </>
              )}
            </Card>
          </div>
        )}
      </AppShell>
    </RouteGuard>
  );
}
