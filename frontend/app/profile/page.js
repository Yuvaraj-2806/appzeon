"use client";

import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import api, { getErrorMessage } from "@/lib/api";
import { ROLE_LABELS, formatDate } from "@/lib/formatters";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import AppShell from "@/components/layout/AppShell";
import RouteGuard from "@/components/layout/RouteGuard";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Input from "@/components/ui/Input";

const nameSchema = z.object({
  name: z.string().trim().min(2, "Name must be at least 2 characters").max(100),
});

const passwordSchema = z
  .object({
    current_password: z.string().min(1, "Current password is required"),
    new_password: z.string().min(8, "New password must be at least 8 characters").max(128),
    confirm_password: z.string().min(1, "Please confirm your new password"),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "Passwords do not match",
    path: ["confirm_password"],
  });

export default function ProfilePage() {
  const { user, setUser } = useAuth();
  const { showToast } = useToast();
  const [nameError, setNameError] = useState("");
  const [passwordError, setPasswordError] = useState("");

  const nameForm = useForm({
    resolver: zodResolver(nameSchema),
    defaultValues: { name: "" },
  });

  const passwordForm = useForm({
    resolver: zodResolver(passwordSchema),
    defaultValues: { current_password: "", new_password: "", confirm_password: "" },
  });

  useEffect(() => {
    if (user) {
      nameForm.reset({ name: user.name });
    }
  }, [user, nameForm]);

  async function onUpdateName(values) {
    setNameError("");
    try {
      const res = await api.put("/auth/me", { name: values.name });
      setUser(res.data);
      showToast("Profile updated");
    } catch (err) {
      setNameError(getErrorMessage(err, "Could not update profile."));
    }
  }

  async function onChangePassword(values) {
    setPasswordError("");
    try {
      await api.post("/auth/change-password", {
        current_password: values.current_password,
        new_password: values.new_password,
      });
      passwordForm.reset();
      showToast("Password updated");
    } catch (err) {
      setPasswordError(getErrorMessage(err, "Could not update password."));
    }
  }

  return (
    <RouteGuard>
      <AppShell title="Profile">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 max-w-4xl">
          <Card title="Account Details">
            <div className="mb-4 space-y-1 text-sm">
              <p className="text-slate-500">
                Email: <span className="font-medium text-slate-900">{user?.email}</span>
              </p>
              <div className="flex items-center gap-2 text-slate-500">
                <span>Role:</span>
                {user && <Badge value={user.role} label={ROLE_LABELS[user.role]} />}
              </div>
              <p className="text-slate-500">
                Member since:{" "}
                <span className="text-slate-800">{formatDate(user?.created_at)}</span>
              </p>
            </div>

            {nameError && (
              <div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {nameError}
              </div>
            )}

            <form onSubmit={nameForm.handleSubmit(onUpdateName)} className="space-y-4" noValidate>
              <Input
                label="Display Name"
                error={nameForm.formState.errors.name?.message}
                {...nameForm.register("name")}
              />
              <Button type="submit" loading={nameForm.formState.isSubmitting}>
                Save Name
              </Button>
            </form>
          </Card>

          <Card title="Change Password">
            {passwordError && (
              <div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {passwordError}
              </div>
            )}

            <form
              onSubmit={passwordForm.handleSubmit(onChangePassword)}
              className="space-y-4"
              noValidate
            >
              <Input
                label="Current Password"
                type="password"
                error={passwordForm.formState.errors.current_password?.message}
                {...passwordForm.register("current_password")}
              />
              <Input
                label="New Password"
                type="password"
                error={passwordForm.formState.errors.new_password?.message}
                {...passwordForm.register("new_password")}
              />
              <Input
                label="Confirm New Password"
                type="password"
                error={passwordForm.formState.errors.confirm_password?.message}
                {...passwordForm.register("confirm_password")}
              />
              <Button type="submit" loading={passwordForm.formState.isSubmitting}>
                Update Password
              </Button>
            </form>
          </Card>
        </div>
      </AppShell>
    </RouteGuard>
  );
}
