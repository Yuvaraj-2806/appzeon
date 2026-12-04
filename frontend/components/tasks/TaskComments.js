"use client";

import { Trash2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ROLE_LABELS, formatDateTime } from "@/lib/formatters";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Pagination from "@/components/ui/Pagination";
import Textarea from "@/components/ui/Textarea";

const commentSchema = z.object({
  content: z
    .string()
    .trim()
    .min(1, "Comment cannot be empty")
    .max(1000, "Comment cannot exceed 1000 characters"),
});

export default function TaskComments({
  comments,
  total,
  page,
  onPageChange,
  currentUser,
  onAdd,
  onDelete,
}) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(commentSchema),
    defaultValues: { content: "" },
  });

  async function submitComment(values) {
    const ok = await onAdd(values.content);
    if (ok) reset({ content: "" });
  }

  return (
    <Card title={`Comments (${total})`}>
      <div className="space-y-4">
        {comments.length === 0 ? (
          <p className="text-sm text-slate-500">No comments yet.</p>
        ) : (
          <div className="space-y-3">
            {comments.map((comment) => {
              const canDelete =
                currentUser?.role === "admin" || currentUser?.id === comment.author_id;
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
                          onClick={() => onDelete(comment.id)}
                          className="text-slate-400 hover:text-red-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </div>
                  <p className="text-sm text-slate-700 whitespace-pre-line">{comment.content}</p>
                </div>
              );
            })}
            <Pagination page={page} pageSize={20} total={total} onPageChange={onPageChange} />
          </div>
        )}

        <form
          onSubmit={handleSubmit(submitComment)}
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
  );
}
