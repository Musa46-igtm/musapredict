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
        interactive && "hover:bg-card/60 hover:border-primary/50 cursor-pointer transition-all duration-300 hover:shadow-[0_0_30px_-5px_hsl(var(--primary)/0.25)]",
        className
      )}
      {...props}
    >
      {/* Subtle top glare */}
      <div className="absolute top-0 inset-x-0 h-px bg-gradient-to-r from-transparent via-foreground/10 to-transparent" />
      {children}
    </motion.div>
  );
}
