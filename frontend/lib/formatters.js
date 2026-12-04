export const ROLE_LABELS = {
  admin: "Admin",
  project_manager: "Project Manager",
  developer: "Developer",
};

export const ACTION_LABELS = {
  project_created: "Created project",
  project_updated: "Updated project",
  project_deleted: "Deleted project",
  task_created: "Created task",
  task_updated: "Updated task",
  task_deleted: "Deleted task",
  status_changed: "Changed status",
  assignment_changed: "Changed assignee",
  comment_added: "Added comment",
};

export function getRoleHomePath(role) {
  if (role === "admin") return "/dashboard/admin";
  if (role === "project_manager") return "/dashboard/manager";
  return "/dashboard/developer";
}

export function formatDate(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function formatDateTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function toInputDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toISOString().slice(0, 10);
}
