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

const projectSchema = z
  .object({
    name: z.string().trim().min(2, "Project name must be at least 2 characters").max(150),
    description: z.string().max(2000).optional(),
    status: z.enum(["Planning", "Active", "On Hold", "Completed"]),
    start_date: z.string().min(1, "Start date is required"),
    end_date: z.string().min(1, "End date is required"),
    manager_id: z.string().min(1, "Project manager is required"),
  })
  .refine((data) => data.end_date >= data.start_date, {
    message: "End date cannot be earlier than start date",
    path: ["end_date"],
  });

export default function ProjectFormModal({
  isOpen,
  onClose,
  onSaved,
  project,
  userRole,
  managers = [],
  developers = [],
}) {
  const { showToast } = useToast();
  const [selectedMembers, setSelectedMembers] = useState([]);
  const [serverError, setServerError] = useState("");
  const isAdmin = userRole === "admin";

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(projectSchema),
  });

  useEffect(() => {
    if (!isOpen) return;
    setServerError("");
    if (project) {
      reset({
        name: project.name,
        description: project.description || "",
        status: project.status,
        start_date: toInputDate(project.start_date),
        end_date: toInputDate(project.end_date),
        manager_id: project.manager_id,
      });
      setSelectedMembers(project.member_ids || []);
    } else {
      const today = new Date().toISOString().slice(0, 10);
      reset({
        name: "",
        description: "",
        status: "Planning",
        start_date: today,
        end_date: today,
        manager_id: managers[0]?.id || "",
      });
      setSelectedMembers([]);
    }
  }, [isOpen, project, managers, reset]);

  function toggleMember(devId) {
    setSelectedMembers((prev) =>
      prev.includes(devId) ? prev.filter((id) => id !== devId) : [...prev, devId]
    );
  }

  async function onSubmit(values) {
    setServerError("");
    const payload = {
      name: values.name,
      description: values.description || "",
      status: values.status,
      start_date: values.start_date,
      end_date: values.end_date,
      member_ids: selectedMembers,
    };
    if (isAdmin) {
      payload.manager_id = values.manager_id;
    }

    try {
      if (project) {
        await api.put(`/projects/${project.id}`, payload);
        showToast("Project updated");
      } else {
        await api.post("/projects", payload);
        showToast("Project created");
      }
      onSaved();
      onClose();
    } catch (err) {
      setServerError(getErrorMessage(err, "Could not save project."));
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={project ? "Edit Project" : "New Project"}
      maxWidth="max-w-xl"
    >
      {serverError && (
        <div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {serverError}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <Input label="Project Name" error={errors.name?.message} {...register("name")} />
        <Textarea
          label="Description"
          error={errors.description?.message}
          {...register("description")}
        />
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Select
            label="Status"
            error={errors.status?.message}
            options={[
              { value: "Planning", label: "Planning" },
              { value: "Active", label: "Active" },
              { value: "On Hold", label: "On Hold" },
              { value: "Completed", label: "Completed" },
            ]}
            {...register("status")}
          />
          {isAdmin ? (
            <Select
              label="Project Manager"
              placeholder="Select manager"
              error={errors.manager_id?.message}
              options={managers.map((m) => ({ value: m.id, label: m.name }))}
              {...register("manager_id")}
            />
          ) : (
            <Input
              label="Project Manager"
              value={project?.manager_name || ""}
              disabled
              readOnly
            />
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Input
            label="Start Date"
            type="date"
            error={errors.start_date?.message}
            {...register("start_date")}
          />
          <Input
            label="End Date"
            type="date"
            error={errors.end_date?.message}
            {...register("end_date")}
          />
        </div>

        <div>
          <p className="text-sm font-medium text-slate-700 mb-2">Team Developers</p>
          {developers.length === 0 ? (
            <p className="text-xs text-slate-500">No active developers available.</p>
          ) : (
            <div className="max-h-36 overflow-y-auto rounded-lg border border-slate-200 p-2.5 grid grid-cols-1 sm:grid-cols-2 gap-2">
              {developers.map((dev) => (
                <label
                  key={dev.id}
                  className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer"
                >
                  <input
                    type="checkbox"
                    checked={selectedMembers.includes(dev.id)}
                    onChange={() => toggleMember(dev.id)}
                    className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                  />
                  <span className="truncate">{dev.name}</span>
                </label>
              ))}
            </div>
          )}
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={isSubmitting}>
            {project ? "Save Changes" : "Create Project"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
