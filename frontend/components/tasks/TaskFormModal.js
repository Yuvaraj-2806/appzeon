"use client";

import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import api, { getErrorMessage } from "@/lib/api";
import { toInputDate } from "@/lib/formatters";
import { useToast } from "@/hooks/useToast";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import Select from "@/components/ui/Select";
import Textarea from "@/components/ui/Textarea";

const taskSchema = z
  .object({
    title: z.string().trim().min(2, "Title must be at least 2 characters").max(200),
    description: z.string().max(4000).optional(),
    project_id: z.string().min(1, "Project is required"),
    assigned_to: z.string().optional(),
    priority: z.enum(["Low", "Medium", "High", "Critical"]),
    status: z.enum(["Pending", "In Progress", "In Review", "Completed"]),
    start_date: z.string().min(1, "Start date is required"),
    due_date: z.string().min(1, "Due date is required"),
  })
  .refine((data) => data.due_date >= data.start_date, {
    message: "Due date cannot be earlier than start date",
    path: ["due_date"],
  });

export default function TaskFormModal({ isOpen, onClose, onSaved, task, projects = [] }) {
  const { showToast } = useToast();
  const [serverError, setServerError] = useState("");

  const {
    register,
    handleSubmit,
    reset,
    watch,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(taskSchema),
  });

  const selectedProjectId = watch("project_id");
  const activeProject = projects.find((p) => p.id === selectedProjectId);
  const projectMembers = activeProject?.members || [];

  useEffect(() => {
    if (!isOpen) return;
    setServerError("");
    if (task) {
      reset({
        title: task.title,
        description: task.description || "",
        project_id: task.project_id,
        assigned_to: task.assigned_to || "",
        priority: task.priority,
        status: task.status,
        start_date: toInputDate(task.start_date),
        due_date: toInputDate(task.due_date),
      });
    } else {
      const today = new Date().toISOString().slice(0, 10);
      reset({
        title: "",
        description: "",
        project_id: projects[0]?.id || "",
        assigned_to: "",
        priority: "Medium",
        status: "Pending",
        start_date: today,
        due_date: today,
      });
    }
  }, [isOpen, task, projects, reset]);

  async function onSubmit(values) {
    setServerError("");
    const payload = {
      title: values.title,
      description: values.description || "",
      project_id: values.project_id,
      assigned_to: values.assigned_to || null,
      priority: values.priority,
      status: values.status,
      start_date: values.start_date,
      due_date: values.due_date,
    };

    try {
      if (task) {
        await api.put(`/tasks/${task.id}`, payload);
        showToast("Task updated");
      } else {
        await api.post("/tasks", payload);
        showToast("Task created");
      }
      onSaved();
      onClose();
    } catch (err) {
      setServerError(getErrorMessage(err, "Could not save task."));
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={task ? "Edit Task" : "New Task"}
      maxWidth="max-w-xl"
    >
      {serverError && (
        <div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {serverError}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <Input label="Task Title" error={errors.title?.message} {...register("title")} />
        <Textarea
          label="Description"
          error={errors.description?.message}
          {...register("description")}
        />

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Select
            label="Project"
            placeholder="Select project"
            error={errors.project_id?.message}
            options={projects.map((p) => ({ value: p.id, label: p.name }))}
            {...register("project_id", {
              onChange: () => setValue("assigned_to", ""),
            })}
          />
          <Select
            label="Assign Developer"
            placeholder="Unassigned"
            error={errors.assigned_to?.message}
            options={projectMembers.map((m) => ({ value: m.id, label: m.name }))}
            {...register("assigned_to")}
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Select
            label="Priority"
            error={errors.priority?.message}
            options={[
              { value: "Low", label: "Low" },
              { value: "Medium", label: "Medium" },
              { value: "High", label: "High" },
              { value: "Critical", label: "Critical" },
            ]}
            {...register("priority")}
          />
          <Select
            label="Status"
            error={errors.status?.message}
            options={[
              { value: "Pending", label: "Pending" },
              { value: "In Progress", label: "In Progress" },
              { value: "In Review", label: "In Review" },
              { value: "Completed", label: "Completed" },
            ]}
            {...register("status")}
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Input
            label="Start Date"
            type="date"
            error={errors.start_date?.message}
            {...register("start_date")}
          />
          <Input
            label="Due Date"
            type="date"
            error={errors.due_date?.message}
            {...register("due_date")}
          />
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={isSubmitting}>
            {task ? "Save Changes" : "Create Task"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
