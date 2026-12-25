import React, { useId } from "react";

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  hint?: string;
  leftAddon?: React.ReactNode;
  rightAddon?: React.ReactNode;
}

export function Input({
  label,
  error,
  hint,
  leftAddon,
  rightAddon,
  id,
  className = "",
  ...props
}: InputProps) {
  const generatedId = useId();
  const inputId = id ?? props.name ?? generatedId;
  const feedbackId = `${inputId}-feedback`;

  return (
    <div className="w-full">
      {label && (
        <label
          htmlFor={inputId}
          className="block text-xs font-semibold text-[#334155] mb-1.5"
        >
          {label}
        </label>
      )}
      <div
        className={`flex items-center rounded-xl border bg-white transition-colors ${
          error
            ? "border-[#EF4444] focus-within:ring-2 focus-within:ring-[#EF4444]/20"
            : "border-[#E2E8F0] focus-within:border-[#2563EB] focus-within:ring-2 focus-within:ring-[#2563EB]/15"
        }`}
      >
        {leftAddon && (
          <span className="pl-3 text-[#64748B] flex items-center shrink-0">
            {leftAddon}
          </span>
        )}
        <input
          id={inputId}
          aria-invalid={error ? true : undefined}
          aria-describedby={error || hint ? feedbackId : undefined}
          className={`w-full h-10 px-3 bg-transparent text-sm text-[#0F172A] placeholder:text-[#64748B] outline-none focus:outline-none focus-visible:outline-none disabled:opacity-50 ${className}`}
          {...props}
        />
        {rightAddon && (
          <span className="pr-3 text-[#64748B] flex items-center shrink-0">
            {rightAddon}
          </span>
        )}
      </div>
      {error ? (
        <p id={feedbackId} role="alert" className="mt-1 text-xs font-medium text-[#B91C1C]">
          {error}
        </p>
      ) : hint ? (
        <p id={feedbackId} className="mt-1 text-xs text-[#64748B]">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
