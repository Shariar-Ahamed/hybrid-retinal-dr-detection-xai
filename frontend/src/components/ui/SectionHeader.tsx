import React from "react";
import { Badge } from "@/components/ui/Badge";

export interface SectionHeaderProps {
  eyebrow: string;
  title: string;
  description: string;
  align?: "left" | "center";
}

export function SectionHeader({
  eyebrow,
  title,
  description,
  align = "center",
}: SectionHeaderProps) {
  const alignClasses =
    align === "center" ? "text-center mx-auto items-center" : "text-left items-start";

  return (
    <div className={`flex flex-col max-w-2xl ${alignClasses} mb-10 sm:mb-12`}>
      <Badge tone="primary" className="mb-3">
        {eyebrow}
      </Badge>
      <h2 className="text-2xl sm:text-3xl lg:text-[2rem] font-bold tracking-tight text-[#0F172A] leading-tight">
        {title}
      </h2>
      <p className="mt-3 text-base sm:text-[1.03rem] text-[#64748B] leading-relaxed">
        {description}
      </p>
    </div>
  );
}
