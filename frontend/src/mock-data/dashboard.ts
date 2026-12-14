import type { IcdrGrade } from "@/types/retinal";

export interface DashboardDemoUser {
  name: string;
  shortName: string;
  role: string;
  email: string;
}

export interface DashboardActivityItem {
  id: string;
  stage: string;
  title: string;
  detail: string;
  timeAgo: string;
  tone: "primary" | "success" | "warning" | "neutral";
}

export interface DashboardModelCapability {
  id: string;
  label: string;
  statusLabel: string;
  tone: "success" | "warning" | "neutral";
}

export interface DashboardQuickAction {
  id: string;
  title: string;
  description: string;
  href: string;
  badgeText: string;
}

export const DASHBOARD_DEMO_USER: DashboardDemoUser = {
  name: "Dr. Demo Clinician",
  shortName: "Clinician Demo",
  role: "Ophthalmology Screening Desk",
  email: "clinician@predictrx.demo",
};

export const DASHBOARD_STAGE_COLORS: Record<IcdrGrade, string> = {
  0: "#10B981",
  1: "#2563EB",
  2: "#F59E0B",
  3: "#EA580C",
  4: "#EF4444",
};

export const DASHBOARD_RECENT_ACTIVITIES: DashboardActivityItem[] = [
  {
    id: "act-1",
    stage: "Upload",
    title: "Scan uploaded (Sample)",
    detail: "Fundus scan queued for PT-1042 (Right Eye OD).",
    timeAgo: "18m ago",
    tone: "neutral",
  },
  {
    id: "act-2",
    stage: "Quality",
    title: "Image quality check completed (Sample)",
    detail: "Simulated OOD and focus verification passed.",
    timeAgo: "16m ago",
    tone: "success",
  },
  {
    id: "act-3",
    stage: "Analysis",
    title: "Analysis demonstration completed (Sample)",
    detail: "ANL-2041 generated mock ICDR Grade 2 preview.",
    timeAgo: "14m ago",
    tone: "primary",
  },
  {
    id: "act-4",
    stage: "Review",
    title: "Doctor review pending (Sample)",
    detail: "ANL-2039 flagged for urgent VTDR specialist sign-off.",
    timeAgo: "12m ago",
    tone: "warning",
  },
  {
    id: "act-5",
    stage: "Report",
    title: "Report demonstration generated (Sample)",
    detail: "RPT-3102 layout preview ready in Reports queue.",
    timeAgo: "1h ago",
    tone: "success",
  },
];

export const DASHBOARD_MODEL_CAPABILITIES: DashboardModelCapability[] = [
  {
    id: "cap-frontend",
    label: "Frontend UI",
    statusLabel: "Available",
    tone: "success",
  },
  {
    id: "cap-backend",
    label: "Backend integration",
    statusLabel: "Not connected",
    tone: "warning",
  },
  {
    id: "cap-inference",
    label: "Live inference",
    statusLabel: "Not available in frontend-only phase",
    tone: "warning",
  },
  {
    id: "cap-cnn",
    label: "CNN-CBAM & 5-Stage ICDR",
    statusLabel: "UI Ready (Demo)",
    tone: "neutral",
  },
  {
    id: "cap-gradcam",
    label: "Grad-CAM & Clinical RAG",
    statusLabel: "UI Placeholder / Demo",
    tone: "neutral",
  },
];

export const DASHBOARD_QUICK_ACTIONS: DashboardQuickAction[] = [
  {
    id: "qa-analyze",
    title: "Analyze Image",
    description: "Upload a retinal scan and preview OOD + screening flow.",
    href: "/analyze",
    badgeText: "Workspace",
  },
  {
    id: "qa-patients",
    title: "View Patients",
    description: "Inspect demonstration patient roster and scan counts.",
    href: "/patients",
    badgeText: "Directory",
  },
  {
    id: "qa-history",
    title: "Review History",
    description: "Filter screening logs by date, patient, or ICDR grade.",
    href: "/history",
    badgeText: "Logs",
  },
  {
    id: "qa-kb",
    title: "Explore Knowledge Base",
    description: "Search curated ICDR & PredictRx clinical guidelines.",
    href: "/knowledge-base",
    badgeText: "Guidelines",
  },
];
