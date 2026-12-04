"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Trash2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import api, { getErrorMessage } from "@/lib/api";
import {
  ACTION_LABELS,
  ROLE_LABELS,
  formatDate,
  formatDateTime,
} from "@/lib/formatters";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import AppShell from "@/components/layout/AppShell";
import RouteGuard from "@/components/layout/RouteGuard";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";
import Pagination from "@/components/ui/Pagination";
import { SkeletonRows } from "@/components/ui/Spinner";
import Textarea from "@/components/ui/Textarea";

const commentSchema = z.object({
  content: z
    .string()
    .trim()
    .min(1, "Comment cannot be empty")
    .max(1000, "Comment cannot exceed 1000 characters"),
});

function formatActivityDetail(item) {
  if (item.action === "status_changed" || item.action === "assignment_changed") {
    const fromVal = item.old_value ?? "Unassigned";
    const toVal = item.new_value ?? "Unassigned";
    return `${fromVal} -> ${toVal}`;
  }
  if (typeof item.new_value === "string") return item.new_value;
  if (typeof item.old_value === "string") return item.old_value;
  if (item.new_value && typeof item.new_value === "object") {
    return Object.keys(item.new_value).join(", ");
  }
  return "";
}

export default function TaskDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { showToast } = useToast();

  const [task, setTask] = useState(null);
  const [comments, setComments] = useState([]);
  const [commentTotal, setCommentTotal] = useState(0);
  const [commentPage, setCommentPage] = useState(1);

  const [activity, setActivity] = useState([]);
  const [activityTotal, setActivityTotal] = useState(0);
  const [activityPage, setActivityPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [statusLoading, setStatusLoading] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(commentSchema),
    defaultValues: { content: "" },
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [taskRes, commentsRes, actRes] = await Promise.all([
        api.get(`/tasks/${id}`),
        api.get(`/tasks/${id}/comments`, { params: { page: commentPage, page_size: 20 } }),
        api.get(`/tasks/${id}/activity`, { params: { page: activityPage, page_size: 10 } }),
      ]);
      setTask(taskRes.data);
      setComments(commentsRes.data.items);
      setCommentTotal(commentsRes.data.total);
      setActivity(actRes.data.items);
      setActivityTotal(actRes.data.total);
    } catch (err) {
      setError(getErrorMessage(err, "Could not load task details."));
    } finally {
      setLoading(false);
    }
  }, [id, commentPage, activityPage]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleStatusChange(nextStatus) {
    setStatusLoading(true);
    try {
      await api.patch(`/tasks/${id}/status`, { status: nextStatus });
      showToast(`Status updated to ${nextStatus}`);
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, "Could not update status."), "error");
    } finally {
      setStatusLoading(false);
    }
  }

  async function onAddComment(values) {
    try {
      await api.post(`/tasks/${id}/comments`, { content: values.content });
      reset({ content: "" });
      showToast("Comment added");
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, "Could not add comment."), "error");
    }
  }

  async function onDeleteComment(commentId) {
    try {
      await api.delete(`/tasks/${id}/comments/${commentId}`);
      showToast("Comment deleted");
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, "Could not delete comment."), "error");
    }
  }

  const isDeveloper = user?.role === "developer";
  const devLocked =
    isDeveloper && task && (task.status === "In Review" || task.status === "Completed");
  const statusOptions = isDeveloper
    ? ["In Progress", "In Review"]
    : ["Pending", "In Progress", "In Review", "Completed"];

  return (
    <RouteGuard>
      <AppShell
        title={task ? task.title : "Task Details"}
        actions={
          <Link href="/tasks">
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
          <EmptyState title="Task unavailable" message={error} />
        ) : (
          <div className="space-y-6">
            <Card title="Task Information">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
                <div>
                  <p className="text-xs font-medium text-slate-500">Project</p>
                  <Link
                    href={`/projects/${task.project_id}`}
                    className="mt-1 inline-block font-medium text-indigo-600 hover:text-indigo-700"
                  >
                    {task.project_name}
                  </Link>
                </div>
                <div>
                  <p className="text-xs font-medium text-slate-500">Assigned Developer</p>
                  <p className="mt-1 font-medium text-slate-900">
                    {task.assigned_to_name || "Unassigned"}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-medium text-slate-500">Priority & Status</p>
                  <div className="mt-1 flex items-center gap-1.5 flex-wrap">
                    <Badge value={task.priority} />
                    <Badge value={task.status} />
                    {task.is_overdue && <Badge value="overdue" label="Overdue" />}
                  </div>
                </div>
                <div>
                  <p className="text-xs font-medium text-slate-500">Schedule</p>
                  <p className="mt-1 text-slate-800">
                    {formatDate(task.start_date)} – {formatDate(task.due_date)}
                  </p>
                </div>
              </div>

              {task.description && (
                <p className="mt-4 text-sm text-slate-700 whitespace-pre-line">{task.description}</p>
              )}

              <div className="mt-5 pt-4 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-medium text-slate-500">Update Status</p>
                  {devLocked && (
                    <p className="text-xs text-slate-500 mt-0.5">
                      Waiting on Project Manager or Admin review.
                    </p>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  {statusOptions.map((st) => (
                    <Button
                      key={st}
                      size="sm"
                      variant={task.status === st ? "primary" : "secondary"}
                      disabled={statusLoading || devLocked || task.status === st}
                      onClick={() => handleStatusChange(st)}
                    >
                      {st === "In Review" && isDeveloper ? "Submit for Review" : st}
                    </Button>
                  ))}
                </div>
              </div>

              <div className="mt-4 text-xs text-slate-400 flex flex-wrap gap-4">
                <span>Created: {formatDateTime(task.created_at)}</span>
                <span>Updated: {formatDateTime(task.updated_at)}</span>
              </div>
            </Card>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card title={`Comments (${commentTotal})`}>
                <div className="space-y-4">
                  {comments.length === 0 ? (
                    <p className="text-sm text-slate-500">No comments yet.</p>
                  ) : (
                    <div className="space-y-3">
                      {comments.map((comment) => {
                        const canDelete =
                          user?.role === "admin" || user?.id === comment.author_id;
                        return (
                          <div
                            key={comment.id}
                            className="rounded-lg border border-slate-100 bg-slate-50 p-3"
                          >
                            <div className="flex items-center justify-between gap-2 mb-1">
                              <div className="flex items-center gap-2">
                                <span className="text-sm font-medium text-slate-900">
                                  {comment.author_name}
                                </span>
                                <Badge
                                  value={comment.author_role}
                                  label={ROLE_LABELS[comment.author_role]}
                                />
                              </div>
                              <div className="flex items-center gap-2">
                                <span className="text-xs text-slate-400">
                                  {formatDateTime(comment.created_at)}
                                </span>
                                {canDelete && (
                                  <button
                                    type="button"
                                    aria-label="Delete comment"
                                    onClick={() => onDeleteComment(comment.id)}
                                    className="text-slate-400 hover:text-red-600"
                                  >
                                    <Trash2 className="h-3.5 w-3.5" />
                                  </button>
                                )}
                              </div>
                            </div>
                            <p className="text-sm text-slate-700 whitespace-pre-line">
                              {comment.content}
                            </p>
                          </div>
                        );
                      })}
                      <Pagination
                        page={commentPage}
                        pageSize={20}
                        total={commentTotal}
                        onPageChange={setCommentPage}
                      />
                    </div>
                  )}

                  <form
                    onSubmit={handleSubmit(onAddComment)}
                    className="space-y-3 pt-2 border-t border-slate-100"
                    noValidate
                  >
                    <Textarea
                      label="Add a comment"
                      placeholder="Write a progress update or review note..."
                      error={errors.content?.message}
                      {...register("content")}
                    />
                    <div className="flex justify-end">
                      <Button type="submit" size="sm" loading={isSubmitting}>
                        Post Comment
                      </Button>
                    </div>
                  </form>
                </div>
              </Card>

              <Card title={`Activity History (${activityTotal})`}>
                {activity.length === 0 ? (
                  <p className="text-sm text-slate-500">No activity recorded yet.</p>
                ) : (
                  <div>
                    <ul className="divide-y divide-slate-100">
                      {activity.map((item) => {
                        const detail = formatActivityDetail(item);
                        return (
                          <li key={item.id} className="py-3 first:pt-0 last:pb-0 text-sm">
                            <div className="flex items-center justify-between gap-2">
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="font-medium text-slate-900">
                                  {item.actor_name}
                                </span>
                                <Badge
                                  value={item.actor_role}
                                  label={ROLE_LABELS[item.actor_role]}
                                />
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
                    <Pagination
                      page={activityPage}
                      pageSize={10}
                      total={activityTotal}
                      onPageChange={setActivityPage}
                    />
                  </div>
                )}
              </Card>
            </div>
          </div>
        )}
      </AppShell>
    </RouteGuard>
  );
}
