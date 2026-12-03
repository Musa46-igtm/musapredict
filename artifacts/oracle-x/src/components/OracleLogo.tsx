import React from "react";
import { cn } from "@/lib/utils";

interface OracleLogoProps {
  className?: string;
  size?: number;
}

export function OracleLogoIcon({ className, size = 28 }: OracleLogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn("text-primary", className)}
    >
      {/* Outer circle */}
      <circle cx="20" cy="20" r="14" stroke="currentColor" strokeWidth="2" opacity="0.5" />
      {/* Inner circle */}
      <circle cx="20" cy="20" r="8" stroke="currentColor" strokeWidth="2" />
      {/* Center dot */}
      <circle cx="20" cy="20" r="2.5" fill="currentColor" />
      {/* Crosshair lines */}
      <line x1="20" y1="2" x2="20" y2="10" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      <line x1="20" y1="30" x2="20" y2="38" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      <line x1="2" y1="20" x2="10" y2="20" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      <line x1="30" y1="20" x2="38" y2="20" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}
