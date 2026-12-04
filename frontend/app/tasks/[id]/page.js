"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import api, { getErrorMessage } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/formatters";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import AppShell from "@/components/layout/AppShell";
import RouteGuard from "@/components/layout/RouteGuard";
import TaskActivity from "@/components/tasks/TaskActivity";
import TaskComments from "@/components/tasks/TaskComments";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";
import { SkeletonRows } from "@/components/ui/Spinner";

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

  async function handleAddComment(content) {
    try {
      await api.post(`/tasks/${id}/comments`, { content });
      showToast("Comment added");
      await loadAll();
      return true;
    } catch (err) {
      showToast(getErrorMessage(err, "Could not add comment."), "error");
      return false;
    }
  }

  async function handleDeleteComment(commentId) {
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
              <TaskComments
                comments={comments}
                total={commentTotal}
                page={commentPage}
                onPageChange={setCommentPage}
                currentUser={user}
                onAdd={handleAddComment}
                onDelete={handleDeleteComment}
              />
              <TaskActivity
                items={activity}
                total={activityTotal}
                page={activityPage}
                onPageChange={setActivityPage}
              />
            </div>
          </div>
        )}
      </AppShell>
    </RouteGuard>
  );
}
