"use client";

import React, { useState } from "react";
import { CheckCircle2, Info, Settings } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { DemoBanner } from "@/components/shared/DemoBanner";

export default function SettingsPage() {
  const [displayName, setDisplayName] = useState("Dr. Demo Clinician");
  const [department, setDepartment] = useState("Ophthalmology Screening Desk");
  const [defaultBackbone, setDefaultBackbone] = useState("efficientnet_b0");
  const [themeMode, setThemeMode] = useState("light");
  const [notifyVtdr, setNotifyVtdr] = useState(true);
  const [notifyLowConf, setNotifyLowConf] = useState(true);
  const [savedNotice, setSavedNotice] = useState(false);

  const handleSave = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSavedNotice(true);
    window.setTimeout(() => setSavedNotice(false), 3000);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Workspace Settings"
        description="Configure local demonstration profile, screening defaults, and notification toggles."
        badgeText="Local State Only"
      />

      <DemoBanner
        title="No Backend Persistence"
        message="Changes made on this page update local component state only and are not saved to a database in Phase 1."
      />

      <form onSubmit={handleSave} className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card padding="md" className="lg:col-span-7 space-y-4">
          <div className="flex items-center gap-2 pb-3 border-b border-[#E2E8F0]">
            <Settings className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-base font-bold text-[#0F172A]">
              Profile &amp; Screening Preferences
            </h2>
          </div>

          <Input
            label="Clinician Display Name"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
          />

          <Input
            label="Clinical Unit / Department"
            value={department}
            onChange={(e) => setDepartment(e.target.value)}
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Select
              label="Preferred Model Variant"
              value={defaultBackbone}
              onChange={(e) => setDefaultBackbone(e.target.value)}
              options={[
                { value: "efficientnet_b0", label: "EfficientNet-B0 + CBAM" },
                { value: "densenet121", label: "DenseNet121 + CBAM" },
                { value: "resnet50", label: "ResNet50 + CBAM" },
              ]}
            />
            <Select
              label="Theme Preference"
              value={themeMode}
              onChange={(e) => setThemeMode(e.target.value)}
              options={[
                { value: "light", label: "Light Medical SaaS (Default)" },
              ]}
            />
          </div>

          <div className="pt-2 space-y-2.5">
            <p className="text-xs font-semibold text-[#334155]">
              Notification Preferences (UI Preview)
            </p>
            <label className="flex items-center gap-2.5 text-sm text-[#475569] cursor-pointer">
              <input
                type="checkbox"
                checked={notifyVtdr}
                onChange={(e) => setNotifyVtdr(e.target.checked)}
                className="h-4 w-4 rounded accent-[#2563EB]"
              />
              <span>Highlight Vision-Threatening DR (Grade ≥ 3) alerts</span>
            </label>
            <label className="flex items-center gap-2.5 text-sm text-[#475569] cursor-pointer">
              <input
                type="checkbox"
                checked={notifyLowConf}
                onChange={(e) => setNotifyLowConf(e.target.checked)}
                className="h-4 w-4 rounded accent-[#2563EB]"
              />
              <span>Flag predictions below 70% confidence for manual review</span>
            </label>
          </div>

          <div className="pt-3 flex items-center gap-3">
            <Button type="submit" variant="primary" size="md">
              Save Local Preferences
            </Button>
            {savedNotice && (
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#10B981]">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Updated in local session state
              </span>
            )}
          </div>
        </Card>

        <Card padding="md" className="lg:col-span-5 space-y-4">
          <div className="flex items-center gap-2 pb-3 border-b border-[#E2E8F0]">
            <Info className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-base font-bold text-[#0F172A]">
              Application Information
            </h2>
          </div>

          <div className="space-y-3 text-xs">
            <div className="flex justify-between py-1.5 border-b border-[#E2E8F0]">
              <span className="text-[#64748B]">Application</span>
              <span className="font-bold text-[#0F172A]">PredictRX Retina</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-[#E2E8F0]">
              <span className="text-[#64748B]">Frontend Phase</span>
              <Badge tone="primary">Phase 1 UI Foundation</Badge>
            </div>
            <div className="flex justify-between py-1.5 border-b border-[#E2E8F0]">
              <span className="text-[#64748B]">Backend Connection</span>
              <Badge tone="warning">Not Connected</Badge>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-[#64748B]">Framework</span>
              <span className="font-mono font-semibold text-[#0F172A]">
                Next.js App Router + Tailwind
              </span>
            </div>
          </div>
        </Card>
      </form>
    </div>
  );
}
