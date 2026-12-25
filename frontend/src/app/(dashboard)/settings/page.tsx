"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Info, Settings } from "lucide-react";
import { formatRoleLabel, useOptionalAuth } from "@/components/auth/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { fetchBackendHealth } from "@/lib/api/analysis";
import { ApiClientError } from "@/lib/api/client";
import type { HealthResponse } from "@/lib/api/types";
import {
  DEFAULT_WORKSPACE_PREFERENCES,
  normalizeModelVariant,
  saveWorkspacePreferences,
  useWorkspacePreferences,
} from "@/lib/workspace-prefs";

export default function SettingsPage() {
  const auth = useOptionalAuth();
  const storedPrefs = useWorkspacePreferences();

  const [customDisplayName, setCustomDisplayName] = useState<string | null>(null);
  const [departmentDraft, setDepartmentDraft] = useState<string | null>(null);
  const [backboneDraft, setBackboneDraft] = useState<string | null>(null);
  const [themeDraft, setThemeDraft] = useState<string | null>(null);
  const [notifyVtdrDraft, setNotifyVtdrDraft] = useState<boolean | null>(null);
  const [notifyLowConfDraft, setNotifyLowConfDraft] = useState<boolean | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);

  const department = departmentDraft ?? storedPrefs.department;
  const defaultBackbone = backboneDraft ?? storedPrefs.defaultBackbone;
  const themeMode = themeDraft ?? storedPrefs.themeMode;
  const notifyVtdr = notifyVtdrDraft ?? storedPrefs.notifyVtdr;
  const notifyLowConf = notifyLowConfDraft ?? storedPrefs.notifyLowConf;

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchBackendHealth(controller.signal)
      .then((res) => {
        setHealth(res);
        setHealthError(null);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setHealthError(
          err instanceof Error ? err.message : "Backend health check failed."
        );
      })
      .finally(() => setHealthLoading(false));

    return () => controller.abort();
  }, []);

  const displayName =
    customDisplayName ??
    storedPrefs.displayName ??
    auth?.user?.full_name ??
    "PredictRX Clinician";

  const handleSave = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    saveWorkspacePreferences({
      displayName: displayName.trim() || undefined,
      department:
        department.trim() || DEFAULT_WORKSPACE_PREFERENCES.department,
      defaultBackbone: normalizeModelVariant(defaultBackbone),
      themeMode,
      notifyVtdr,
      notifyLowConf,
    });
    setSavedNotice(true);
    window.setTimeout(() => setSavedNotice(false), 3000);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Workspace Settings"
        description="Manage browser screening preferences and inspect live FastAPI, model, and PostgreSQL telemetry."
        badgeText={health?.model.ready ? "Connected Workspace" : "Workspace Preferences"}
      />

      <form onSubmit={handleSave} className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card padding="md" className="lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between gap-2 pb-3 border-b border-[#E2E8F0]">
            <div className="flex items-center gap-2">
              <Settings className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              <h2 className="text-base font-bold text-[#0F172A]">
                Profile &amp; Screening Preferences
              </h2>
            </div>
            <Badge tone="neutral">Saved in Browser</Badge>
          </div>

          <Input
            label="Display Name"
            value={displayName}
            onChange={(e) => setCustomDisplayName(e.target.value)}
          />

          <Input
            label="Clinical Unit / Department"
            value={department}
            onChange={(e) => setDepartmentDraft(e.target.value)}
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Select
              label="Preferred AI Model Variant"
              value={defaultBackbone}
              onChange={(e) =>
                setBackboneDraft(normalizeModelVariant(e.target.value))
              }
              options={[
                { value: "efficientnet_b0", label: "EfficientNet-B0 + CBAM" },
                { value: "densenet121", label: "DenseNet121 + CBAM" },
                { value: "resnet50", label: "ResNet50 + CBAM" },
              ]}
            />
            <Select
              label="Theme Preference"
              value={themeMode}
              onChange={(e) => setThemeDraft(e.target.value)}
              options={[
                { value: "light", label: "Light Medical SaaS (Default)" },
              ]}
            />
          </div>

          <div className="pt-2 space-y-2.5">
            <p className="text-xs font-semibold text-[#334155]">
              Clinical Alert Preferences
            </p>
            <label className="flex items-center gap-2.5 text-sm text-[#475569] cursor-pointer">
              <input
                type="checkbox"
                checked={notifyVtdr}
                onChange={(e) => setNotifyVtdrDraft(e.target.checked)}
                className="h-4 w-4 rounded accent-[#2563EB]"
              />
              <span>Highlight Vision-Threatening DR (Grade ≥ 3) alerts</span>
            </label>
            <label className="flex items-center gap-2.5 text-sm text-[#475569] cursor-pointer">
              <input
                type="checkbox"
                checked={notifyLowConf}
                onChange={(e) => setNotifyLowConfDraft(e.target.checked)}
                className="h-4 w-4 rounded accent-[#2563EB]"
              />
              <span>Flag predictions below 70% confidence for manual review</span>
            </label>
          </div>

          <div className="pt-3 flex flex-wrap items-center gap-3">
            <Button type="submit" variant="primary" size="md">
              Save Preferences
            </Button>
            {savedNotice && (
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#10B981]">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Preferences saved in browser storage
              </span>
            )}
          </div>
        </Card>

        <Card padding="md" className="lg:col-span-5 space-y-4">
          <div className="flex items-center gap-2 pb-3 border-b border-[#E2E8F0]">
            <Info className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-base font-bold text-[#0F172A]">
              Application &amp; Live Account Status
            </h2>
          </div>

          <div className="space-y-3 text-xs">
            <div className="flex justify-between items-center py-1.5 border-b border-[#E2E8F0]">
              <span className="text-[#64748B]">Application</span>
              <span className="font-bold text-[#0F172A]">
                {health?.app_name || "PredictRX Retina"}
              </span>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-[#E2E8F0]">
              <span className="text-[#64748B]">Signed-In Account</span>
              <span className="font-semibold text-[#0F172A]">
                {auth?.user ? auth.user.email : "Guest Session"}
              </span>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-[#E2E8F0]">
              <span className="text-[#64748B]">Assigned Role</span>
              <Badge tone="primary">
                {auth?.user?.roles?.length
                  ? auth.user.roles.map(formatRoleLabel).join(", ")
                  : "Public"}
              </Badge>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-[#E2E8F0]">
              <span className="text-[#64748B]">Backend Connection</span>
              <Badge
                tone={
                  healthLoading
                    ? "neutral"
                    : health?.model.ready
                      ? "success"
                      : healthError
                        ? "danger"
                        : "warning"
                }
              >
                {healthLoading
                  ? "Checking..."
                  : health?.model.ready
                    ? `Connected (v${health.version})`
                    : healthError
                      ? "Unavailable"
                      : "Degraded"}
              </Badge>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-[#E2E8F0]">
              <span className="text-[#64748B]">PostgreSQL Database</span>
              <Badge tone={health?.database?.connected ? "success" : "neutral"}>
                {healthLoading
                  ? "Checking..."
                  : health?.database?.connected
                    ? "Railway DB Connected"
                    : "Not Reported"}
              </Badge>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-[#E2E8F0]">
              <span className="text-[#64748B]">Active AI Model</span>
              <span className="font-mono font-semibold text-[#0F172A]">
                {health?.model.active_variant || "efficientnet_b0"}
              </span>
            </div>
            <div className="flex justify-between items-center py-1.5">
              <span className="text-[#64748B]">Stack</span>
              <span className="font-mono font-semibold text-[#0F172A]">
                Next.js 16 + FastAPI v1
              </span>
            </div>
          </div>

          <div className="pt-2 border-t border-[#E2E8F0] flex flex-wrap gap-2">
            <Link
              href="/patients/me"
              className="text-xs font-semibold text-[#2563EB] hover:underline"
            >
              Manage Patient Profile →
            </Link>
            <Link
              href="/patients/me/consents"
              className="text-xs font-semibold text-[#2563EB] hover:underline"
            >
              Manage Consents →
            </Link>
          </div>
        </Card>
      </form>
    </div>
  );
}
