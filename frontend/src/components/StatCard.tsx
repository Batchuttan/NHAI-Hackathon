import React from "react";
import { cn } from "@/lib/utils";

export function StatCard({
  label,
  value,
  subtext,
  icon,
  tone = "neutral",
}: {
  label: string;
  value: string | number;
  subtext?: string;
  icon?: React.ReactNode;
  tone?: "neutral" | "critical" | "major" | "minor" | "success";
}) {
  const accentMap = {
    neutral: "border-t-slate-700",
    critical: "border-t-red-600",
    major: "border-t-amber-500",
    minor: "border-t-sky-600",
    success: "border-t-emerald-600",
  };

  return (
    <div
      className={cn(
        "rounded-lg border border-slate-200 border-t-4 bg-white p-4 shadow-xs",
        accentMap[tone]
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{label}</p>
          <p className="mt-1.5 font-mono text-2xl font-bold text-slate-900">{value}</p>
          {subtext && <p className="mt-1 text-xs text-slate-500">{subtext}</p>}
        </div>
        {icon && <div className="rounded-md bg-slate-100 p-2 text-slate-600">{icon}</div>}
      </div>
    </div>
  );
}

export function ChartCard({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
      <div className="mb-4">
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
      </div>
      {children}
    </div>
  );
}
