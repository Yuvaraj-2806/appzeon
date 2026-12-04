"use client";

import { useCallback, useEffect, useState } from "react";
import { Plus, Pencil, Trash2 } from "lucide-react";
import api, { getErrorMessage } from "@/lib/api";
import { ROLE_LABELS, formatDate } from "@/lib/formatters";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import AppShell from "@/components/layout/AppShell";
import RouteGuard from "@/components/layout/RouteGuard";
import UserFormModal from "@/components/users/UserFormModal";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import Pagination from "@/components/ui/Pagination";
import Select from "@/components/ui/Select";
import { SkeletonRows } from "@/components/ui/Spinner";
import Table from "@/components/ui/Table";

export default function UsersPage() {
  const { user: currentUser } = useAuth();
  const { showToast } = useToast();
  const [users, setUsers] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [activeFilter, setActiveFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [editingUser, setEditingUser] = useState(null);
  const [deletingUser, setDeletingUser] = useState(null);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, page_size: 10 };
      if (search.trim()) params.search = search.trim();
      if (roleFilter) params.role = roleFilter;
      if (activeFilter) params.is_active = activeFilter === "true";
      const res = await api.get("/users", { params });
      setUsers(res.data.items);
      setTotal(res.data.total);
    } catch (err) {
      setError(getErrorMessage(err, "Could not load users. Please try again."));
    } finally {
      setLoading(false);
    }
  }, [page, search, roleFilter, activeFilter]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  async function onConfirmDelete() {
    if (!deletingUser) return;
    try {
      await api.delete(`/users/${deletingUser.id}`);
      showToast("User deleted");
      setDeletingUser(null);
      loadUsers();
    } catch (err) {
      showToast(getErrorMessage(err, "Could not delete user."), "error");
    }
  }

  const columns = [
    {
      key: "name",
      header: "User",
      render: (row) => (
        <div>
          <p className="font-medium text-slate-900">{row.name}</p>
          <p className="text-xs text-slate-500">{row.email}</p>
        </div>
      ),
    },
    {
      key: "role",
      header: "Role",
      render: (row) => <Badge value={row.role} label={ROLE_LABELS[row.role]} />,
    },
    {
      key: "is_active",
      header: "Status",
      render: (row) => (
        <Badge
          value={row.is_active ? "active" : "inactive"}
          label={row.is_active ? "Active" : "Inactive"}
        />
      ),
    },
    {
      key: "created_at",
      header: "Joined",
      render: (row) => <span className="text-xs text-slate-600">{formatDate(row.created_at)}</span>,
    },
    {
      key: "actions",
      header: "",
      className: "text-right",
      render: (row) => {
        const isSelf = currentUser?.id === row.id;
        return (
          <div className="flex items-center justify-end gap-1">
            <Button
              variant="ghost"
              size="sm"
              aria-label={`Edit ${row.name}`}
              onClick={() => {
                setEditingUser(row);
                setFormOpen(true);
              }}
            >
              <Pencil className="h-3.5 w-3.5" />
            </Button>
            {!isSelf && (
              <Button
                variant="ghost"
                size="sm"
                aria-label={`Delete ${row.name}`}
                onClick={() => setDeletingUser(row)}
                className="text-red-600 hover:bg-red-50"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </Button>
            )}
          </div>
        );
      },
    },
  ];

  return (
    <RouteGuard allowedRoles={["admin"]}>
      <AppShell
        title="Users"
        actions={
          <Button
            onClick={() => {
              setEditingUser(null);
              setFormOpen(true);
            }}
          >
            <Plus className="h-4 w-4" />
            <span>New User</span>
          </Button>
        }
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-white p-4 rounded-xl border border-slate-200">
            <Input
              aria-label="Search users"
              placeholder="Search by name or email..."
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
            />
            <Select
              aria-label="Filter by role"
              value={roleFilter}
              onChange={(e) => {
                setPage(1);
                setRoleFilter(e.target.value);
              }}
              placeholder="All roles"
              options={[
                { value: "admin", label: "Admin" },
                { value: "project_manager", label: "Project Manager" },
                { value: "developer", label: "Developer" },
              ]}
            />
            <Select
              aria-label="Filter by status"
              value={activeFilter}
              onChange={(e) => {
                setPage(1);
                setActiveFilter(e.target.value);
              }}
              placeholder="All statuses"
              options={[
                { value: "true", label: "Active" },
                { value: "false", label: "Inactive" },
              ]}
            />
          </div>

          {loading ? (
            <SkeletonRows rows={5} />
          ) : error ? (
            <EmptyState
              title="Could not load users"
              message={error}
              action={<Button onClick={loadUsers}>Retry</Button>}
            />
          ) : users.length === 0 ? (
            <EmptyState title="No users found" message="Try clearing your search or filters." />
          ) : (
            <>
              <Table columns={columns} rows={users} />
              <Pagination page={page} pageSize={10} total={total} onPageChange={setPage} />
            </>
          )}
        </div>

        <UserFormModal
          isOpen={formOpen}
          onClose={() => setFormOpen(false)}
          onSaved={loadUsers}
          targetUser={editingUser}
          isSelf={editingUser?.id === currentUser?.id}
        />

        <Modal
          isOpen={Boolean(deletingUser)}
          onClose={() => setDeletingUser(null)}
          title="Delete User"
        >
          <p className="text-sm text-slate-600">
            Delete <span className="font-semibold text-slate-900">{deletingUser?.name}</span>?
            Their task assignments will be cleared.
          </p>
          <div className="mt-5 flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setDeletingUser(null)}>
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
