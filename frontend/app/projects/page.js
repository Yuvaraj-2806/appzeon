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
import ProjectFormModal from "@/components/projects/ProjectFormModal";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import Pagination from "@/components/ui/Pagination";
import Select from "@/components/ui/Select";
import { SkeletonRows } from "@/components/ui/Spinner";
import Table from "@/components/ui/Table";

export default function ProjectsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [projects, setProjects] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [managerFilter, setManagerFilter] = useState("");
  const [startFrom, setStartFrom] = useState("");
  const [endTo, setEndTo] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [managers, setManagers] = useState([]);
  const [developers, setDevelopers] = useState([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingProject, setEditingProject] = useState(null);
  const [deletingProject, setDeletingProject] = useState(null);

  const isAdmin = user?.role === "admin";
  const canEdit = user?.role === "admin" || user?.role === "project_manager";

  useEffect(() => {
    if (!user) return;
    if (user.role === "admin" || user.role === "project_manager") {
      api
        .get("/users/developers")
        .then((res) => setDevelopers(res.data))
        .catch(() => {});
    }
    if (user.role === "admin") {
      api
        .get("/users", { params: { role: "project_manager", is_active: true, page_size: 100 } })
        .then((res) => setManagers(res.data.items))
        .catch(() => {});
    }
  }, [user]);

  const loadProjects = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, page_size: 10, sort_by: sortBy, sort_order: "desc" };
      if (search.trim()) params.search = search.trim();
      if (statusFilter) params.status = statusFilter;
      if (managerFilter) params.manager_id = managerFilter;
      if (startFrom) params.start_from = startFrom;
      if (endTo) params.end_to = endTo;

      const res = await api.get("/projects", { params });
      setProjects(res.data.items);
      setTotal(res.data.total);
    } catch (err) {
      setError(getErrorMessage(err, "Could not load projects. Please try again."));
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, managerFilter, startFrom, endTo, sortBy]);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  async function onConfirmDelete() {
    if (!deletingProject) return;
    try {
      await api.delete(`/projects/${deletingProject.id}`);
      showToast("Project deleted");
      setDeletingProject(null);
      loadProjects();
    } catch (err) {
      showToast(getErrorMessage(err, "Could not delete project."), "error");
    }
  }

  const columns = [
    {
      key: "name",
      header: "Project",
      render: (row) => (
        <div>
          <Link
            href={`/projects/${row.id}`}
            className="font-medium text-indigo-600 hover:text-indigo-700"
          >
            {row.name}
          </Link>
          {row.description && (
            <p className="text-xs text-slate-500 line-clamp-1">{row.description}</p>
          )}
        </div>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => <Badge value={row.status} />,
    },
    {
      key: "manager_name",
      header: "Manager",
      render: (row) => <span>{row.manager_name || "-"}</span>,
    },
    {
      key: "members",
      header: "Team",
      render: (row) => <span>{row.member_ids.length} developers</span>,
    },
    {
      key: "dates",
      header: "Timeline",
      render: (row) => (
        <span className="text-xs text-slate-600">
          {formatDate(row.start_date)} – {formatDate(row.end_date)}
        </span>
      ),
    },
    ...(canEdit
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
                  aria-label={`Edit ${row.name}`}
                  onClick={() => {
                    setEditingProject(row);
                    setModalOpen(true);
                  }}
                >
                  <Pencil className="h-3.5 w-3.5" />
                </Button>
                {isAdmin && (
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={`Delete ${row.name}`}
                    onClick={() => setDeletingProject(row)}
                    className="text-red-600 hover:bg-red-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                )}
              </div>
            ),
          },
        ]
      : []),
  ];

  return (
    <RouteGuard>
      <AppShell
        title="Projects"
        actions={
          isAdmin && (
            <Button
              onClick={() => {
                setEditingProject(null);
                setModalOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              <span>New Project</span>
            </Button>
          )
        }
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 bg-white p-4 rounded-xl border border-slate-200">
            <Input
              aria-label="Search projects"
              placeholder="Search by name..."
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
                { value: "Planning", label: "Planning" },
                { value: "Active", label: "Active" },
                { value: "On Hold", label: "On Hold" },
                { value: "Completed", label: "Completed" },
              ]}
            />
            {isAdmin && (
              <Select
                aria-label="Filter by manager"
                value={managerFilter}
                onChange={(e) => {
                  setPage(1);
                  setManagerFilter(e.target.value);
                }}
                placeholder="All managers"
                options={managers.map((m) => ({ value: m.id, label: m.name }))}
              />
            )}
            <Input
              aria-label="Start date from"
              type="date"
              value={startFrom}
              onChange={(e) => {
                setPage(1);
                setStartFrom(e.target.value);
              }}
            />
            <Input
              aria-label="End date to"
              type="date"
              value={endTo}
              onChange={(e) => {
                setPage(1);
                setEndTo(e.target.value);
              }}
            />
            <Select
              aria-label="Sort projects"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              options={[
                { value: "created_at", label: "Sort: Newest" },
                { value: "end_date", label: "Sort: End Date" },
                { value: "start_date", label: "Sort: Start Date" },
                { value: "name", label: "Sort: Name" },
              ]}
            />
          </div>

          {loading ? (
            <SkeletonRows rows={5} />
          ) : error ? (
            <EmptyState
              title="Could not load projects"
              message={error}
              action={<Button onClick={loadProjects}>Retry</Button>}
            />
          ) : projects.length === 0 ? (
            <EmptyState title="No projects found" message="Try adjusting your search or filters." />
          ) : (
            <>
              <Table columns={columns} rows={projects} />
              <Pagination page={page} pageSize={10} total={total} onPageChange={setPage} />
            </>
          )}
        </div>

        <ProjectFormModal
          isOpen={modalOpen}
          onClose={() => setModalOpen(false)}
          onSaved={loadProjects}
          project={editingProject}
          userRole={user?.role}
          managers={managers}
          developers={developers}
        />

        <Modal
          isOpen={Boolean(deletingProject)}
          onClose={() => setDeletingProject(null)}
          title="Delete Project"
        >
          <p className="text-sm text-slate-600">
            Delete <span className="font-semibold text-slate-900">{deletingProject?.name}</span>?
            All tasks inside this project will also be deleted.
          </p>
          <div className="mt-5 flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setDeletingProject(null)}>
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
