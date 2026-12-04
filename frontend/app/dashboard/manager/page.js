"use client";

import { useEffect, useState } from "react";
import api, { getErrorMessage } from "@/lib/api";
import AppShell from "@/components/layout/AppShell";
import RouteGuard from "@/components/layout/RouteGuard";
import DashboardView from "@/components/dashboard/DashboardView";
import { SkeletonRows } from "@/components/ui/Spinner";
import EmptyState from "@/components/ui/EmptyState";
import Button from "@/components/ui/Button";

export default function ManagerDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadDashboard() {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/dashboard/manager");
      setData(res.data);
    } catch (err) {
      setError(getErrorMessage(err, "Could not load dashboard metrics."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  return (
    <RouteGuard allowedRoles={["project_manager"]}>
      <AppShell title="Project Manager Dashboard">
        {loading ? (
          <SkeletonRows rows={6} />
        ) : error ? (
          <EmptyState
            title="Could not load dashboard"
            message={error}
            action={<Button onClick={loadDashboard}>Retry</Button>}
          />
        ) : (
          <DashboardView data={data} />
        )}
      </AppShell>
    </RouteGuard>
  );
}
