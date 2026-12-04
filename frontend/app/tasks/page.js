"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Pencil, Plus, Trash2 } from "lucide-react";
import api, { getErrorMessage } from "@/lib/api";
import { formatDate } from "@/lib/formatters";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import AppShell from "@/components/layout/AppShell";
import RouteGuard from "@/components/layout/RouteGuard";
import TaskFormModal from "@/components/tasks/TaskFormModal";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import Pagination from "@/components/ui/Pagination";
import Select from "@/components/ui/Select";
import { SkeletonRows } from "@/components/ui/Spinner";
import Table from "@/components/ui/Table";

export default function TasksPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [tasks, setTasks] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [projectFilter, setProjectFilter] = useState("");
  const [overdueFilter, setOverdueFilter] = useState("");
  const [sortOrder, setSortOrder] = useState("asc");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [projects, setProjects] = useState([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingTask, setEditingTask] = useState(null);
  const [deletingTask, setDeletingTask] = useState(null);

  const canManage = user?.role === "admin" || user?.role === "project_manager";

  useEffect(() => {
    if (!user) return;
    api
      .get("/projects", { params: { page: 1, page_size: 100 } })
      .then((res) => setProjects(res.data.items))
      .catch(() => {});
  }, [user]);

  const loadTasks = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, page_size: 10, sort_by: "due_date", sort_order: sortOrder };
      if (search.trim()) params.search = search.trim();
      if (statusFilter) params.status = statusFilter;
      if (priorityFilter) params.priority = priorityFilter;
      if (projectFilter) params.project_id = projectFilter;
      if (overdueFilter === "true") params.overdue = true;
      if (overdueFilter === "false") params.overdue = false;

      const res = await api.get("/tasks", { params });
      setTasks(res.data.items);
      setTotal(res.data.total);
    } catch (err) {
      setError(getErrorMessage(err, "Could not load tasks. Please try again."));
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, priorityFilter, projectFilter, overdueFilter, sortOrder]);

  useEffect(() => {
    loadTasks();
  }, [loadTasks]);

  async function onConfirmDelete() {
    if (!deletingTask) return;
    try {
      await api.delete(`/tasks/${deletingTask.id}`);
      showToast("Task deleted");
      setDeletingTask(null);
      loadTasks();
    } catch (err) {
      showToast(getErrorMessage(err, "Could not delete task."), "error");
    }
  }

  const columns = [
    {
      key: "title",
      header: "Task",
      render: (row) => (
        <div>
          <Link
            href={`/tasks/${row.id}`}
            className="font-medium text-indigo-600 hover:text-indigo-700"
          >
            {row.title}
          </Link>
          <p className="text-xs text-slate-500">{row.project_name}</p>
        </div>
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
        <div className="flex items-center gap-1.5 flex-wrap">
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
    ...(canManage
      ? [
          {
            key: "actions",
            header: "",
            className: "text-right",
            render: (row) => (
              <div className="flex items-center justify-end gap-1">
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Edit ${row.title}`}
                  onClick={() => {
                    setEditingTask(row);
                    setModalOpen(true);
                  }}
                >
                  <Pencil className="h-3.5 w-3.5" />
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Delete ${row.title}`}
                  onClick={() => setDeletingTask(row)}
                  className="text-red-600 hover:bg-red-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            ),
          },
        ]
      : []),
  ];

  return (
    <RouteGuard>
      <AppShell
        title="Tasks"
        actions={
          canManage && (
            <Button
              onClick={() => {
                setEditingTask(null);
                setModalOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              <span>New Task</span>
            </Button>
          )
        }
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 bg-white p-4 rounded-xl border border-slate-200">
            <Input
              aria-label="Search tasks"
              placeholder="Search by title..."
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
            />
            <Select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => {
                setPage(1);
                setStatusFilter(e.target.value);
              }}
              placeholder="All statuses"
              options={[
                { value: "Pending", label: "Pending" },
                { value: "In Progress", label: "In Progress" },
                { value: "In Review", label: "In Review" },
                { value: "Completed", label: "Completed" },
              ]}
            />
            <Select
              aria-label="Filter by priority"
              value={priorityFilter}
              onChange={(e) => {
                setPage(1);
                setPriorityFilter(e.target.value);
              }}
              placeholder="All priorities"
              options={[
                { value: "Low", label: "Low" },
                { value: "Medium", label: "Medium" },
                { value: "High", label: "High" },
                { value: "Critical", label: "Critical" },
              ]}
            />
            <Select
              aria-label="Filter by project"
              value={projectFilter}
              onChange={(e) => {
                setPage(1);
                setProjectFilter(e.target.value);
              }}
              placeholder="All projects"
              options={projects.map((p) => ({ value: p.id, label: p.name }))}
            />
            <Select
              aria-label="Filter by overdue status"
              value={overdueFilter}
              onChange={(e) => {
                setPage(1);
                setOverdueFilter(e.target.value);
              }}
              placeholder="All due states"
              options={[
                { value: "true", label: "Overdue only" },
                { value: "false", label: "On track" },
              ]}
            />
            <Select
              aria-label="Sort by due date"
              value={sortOrder}
              onChange={(e) => setSortOrder(e.target.value)}
              options={[
                { value: "asc", label: "Due date: Earliest" },
                { value: "desc", label: "Due date: Latest" },
              ]}
            />
          </div>

          {loading ? (
            <SkeletonRows rows={5} />
          ) : error ? (
            <EmptyState
              title="Could not load tasks"
              message={error}
              action={<Button onClick={loadTasks}>Retry</Button>}
            />
          ) : tasks.length === 0 ? (
            <EmptyState title="No tasks found" message="Try adjusting your search or filters." />
          ) : (
            <>
              <Table columns={columns} rows={tasks} />
              <Pagination page={page} pageSize={10} total={total} onPageChange={setPage} />
            </>
          )}
        </div>

        <TaskFormModal
          isOpen={modalOpen}
          onClose={() => setModalOpen(false)}
          onSaved={loadTasks}
          task={editingTask}
          projects={projects}
        />

        <Modal
          isOpen={Boolean(deletingTask)}
          onClose={() => setDeletingTask(null)}
          title="Delete Task"
        >
          <p className="text-sm text-slate-600">
            Delete <span className="font-semibold text-slate-900">{deletingTask?.title}</span>?
          </p>
          <div className="mt-5 flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setDeletingTask(null)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={onConfirmDelete}>
              Delete
            </Button>
          </div>
        </Modal>
      </AppShell>
    </RouteGuard>
  );
}
