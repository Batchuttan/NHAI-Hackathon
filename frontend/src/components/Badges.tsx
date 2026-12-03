import { cn } from "@/lib/utils";
import type { FindingStatus, Severity } from "@/types";
import { AlertOctagon, AlertTriangle, Info, ShieldAlert } from "lucide-react";

export function SeverityBadge({ severity }: { severity: Severity | string }) {
  const styles: Record<string, string> = {
    CRITICAL: "bg-red-50 text-red-800 border-red-200",
    MAJOR: "bg-amber-50 text-amber-800 border-amber-200",
    MINOR: "bg-sky-50 text-sky-800 border-sky-200",
    ADVISORY: "bg-slate-100 text-slate-700 border-slate-300",
  };
  const icons: Record<string, JSX.Element> = {
    CRITICAL: <AlertOctagon className="h-3.5 w-3.5 text-red-600" />,
    MAJOR: <ShieldAlert className="h-3.5 w-3.5 text-amber-600" />,
    MINOR: <AlertTriangle className="h-3.5 w-3.5 text-sky-600" />,
    ADVISORY: <Info className="h-3.5 w-3.5 text-slate-600" />,
  };

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold tracking-wide",
        styles[severity] || styles.ADVISORY
      )}
    >
      {icons[severity] || icons.ADVISORY}
      {severity}
    </span>
  );
}

export function StatusBadge({ status }: { status: FindingStatus | string }) {
  const styles: Record<string, string> = {
    New: "bg-blue-50 text-blue-700 border-blue-200",
    "Under Review": "bg-amber-50 text-amber-700 border-amber-200",
    Accepted: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Rejected: "bg-slate-100 text-slate-600 border-slate-300",
    Resolved: "bg-teal-50 text-teal-700 border-teal-200",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium",
        styles[status] || "bg-slate-100 text-slate-700 border-slate-200"
      )}
    >
      {status}
    </span>
  );
}

export function ConfidenceBadge({ confidence }: { confidence: number }) {
  const pct = Math.round(confidence <= 1 ? confidence * 100 : confidence);
  const color =
    pct >= 90
      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
      : pct >= 75
        ? "bg-sky-50 text-sky-800 border-sky-200"
        : "bg-amber-50 text-amber-800 border-amber-200";
  return (
    <span className={cn("inline-flex items-center rounded border px-2 py-0.5 font-mono text-xs font-medium", color)}>
      {pct}% conf.
    </span>
  );
}

export function ProcessingStatus({
  status,
  progress,
}: {
  status: string;
  progress?: number;
}) {
  const map: Record<string, string> = {
    completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
    parsing: "bg-blue-50 text-blue-700 border-blue-200",
    extracting: "bg-indigo-50 text-indigo-700 border-indigo-200",
    queued: "bg-slate-100 text-slate-700 border-slate-200",
    failed: "bg-red-50 text-red-700 border-red-200",
  };
  return (
    <div className="inline-flex items-center gap-2">
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs font-medium capitalize",
          map[status] || map.queued
        )}
      >
        <span
          className={cn(
            "h-1.5 w-1.5 rounded-full",
            status === "completed"
              ? "bg-emerald-500"
              : status === "failed"
                ? "bg-red-500"
                : "animate-pulse bg-blue-500"
          )}
        />
        {status}
      </span>
      {typeof progress === "number" && status !== "completed" && status !== "failed" && (
        <span className="font-mono text-xs text-slate-500">{progress}%</span>
      )}
    </div>
  );
}
