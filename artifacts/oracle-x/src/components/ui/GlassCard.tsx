import React from "react";
import { cn } from "@/lib/utils";
import { motion, HTMLMotionProps } from "framer-motion";

interface GlassCardProps extends HTMLMotionProps<"div"> {
  className?: string;
  children: React.ReactNode;
  interactive?: boolean;
}

export function GlassCard({ className, children, interactive = false, ...props }: GlassCardProps) {
  return (
    <motion.div
      className={cn(
        "glass-panel rounded-2xl relative overflow-hidden",
        interactive && "hover:bg-muted hover:border-primary/40 cursor-pointer transition-colors",
        className
      )}
      {...props}
    >
      {children}
    </motion.div>
  );
}
