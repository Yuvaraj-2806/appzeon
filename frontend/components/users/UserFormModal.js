"use client";

import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import api, { getErrorMessage } from "@/lib/api";
import { useToast } from "@/hooks/useToast";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import Select from "@/components/ui/Select";

const createSchema = z.object({
  name: z.string().trim().min(2, "Name must be at least 2 characters").max(100),
  email: z.string().email("Enter a valid email"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  role: z.enum(["admin", "project_manager", "developer"]),
});

const editSchema = z.object({
  name: z.string().trim().min(2, "Name must be at least 2 characters").max(100),
  email: z.string().email("Enter a valid email"),
  role: z.enum(["admin", "project_manager", "developer"]),
  is_active: z.enum(["true", "false"]),
});

export default function UserFormModal({ isOpen, onClose, onSaved, targetUser, isSelf }) {
  const { showToast } = useToast();
  const [serverError, setServerError] = useState("");
  const isEditing = Boolean(targetUser);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(isEditing ? editSchema : createSchema),
  });

  useEffect(() => {
    if (!isOpen) return;
    setServerError("");
    if (targetUser) {
      reset({
        name: targetUser.name,
        email: targetUser.email,
        role: targetUser.role,
        is_active: String(targetUser.is_active),
      });
    } else {
      reset({ name: "", email: "", password: "", role: "developer" });
    }
  }, [isOpen, targetUser, reset]);

  async function onSubmit(values) {
    setServerError("");
    try {
      if (isEditing) {
        await api.put(`/users/${targetUser.id}`, {
          name: values.name,
          email: values.email,
          role: values.role,
          is_active: values.is_active === "true",
        });
        showToast("User updated");
      } else {
        await api.post("/users", values);
        showToast("User created");
      }
      onSaved();
      onClose();
    } catch (err) {
      setServerError(getErrorMessage(err, "Could not save user."));
    }
  }

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={isEditing ? "Edit User" : "Create User"}>
      {serverError && (
        <div className="mb-3 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">
          {serverError}
        </div>
      )}
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <Input label="Name" error={errors.name?.message} {...register("name")} />
        <Input label="Email" type="email" error={errors.email?.message} {...register("email")} />
        {!isEditing && (
          <Input
            label="Password"
            type="password"
            error={errors.password?.message}
            {...register("password")}
          />
        )}
        <Select
          label="Role"
          error={errors.role?.message}
          options={[
            { value: "developer", label: "Developer" },
            { value: "project_manager", label: "Project Manager" },
            { value: "admin", label: "Admin" },
          ]}
          {...register("role")}
        />
        {isEditing && (
          <Select
            label="Account Status"
            disabled={isSelf}
            options={[
              { value: "true", label: "Active" },
              { value: "false", label: "Inactive" },
            ]}
            {...register("is_active")}
          />
        )}
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={isSubmitting}>
            {isEditing ? "Save Changes" : "Create User"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
