import { Link } from "wouter";
import { OracleLogoIcon } from "@/components/OracleLogo";

export function BrandLink() {
  return (
    <Link href="/" className="inline-flex min-w-0 items-center gap-2.5" aria-label="Musa Predict home">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-primary/10">
        <OracleLogoIcon size={22} />
      </span>
      <span className="truncate text-lg font-bold tracking-tight text-foreground sm:text-xl">Musa Predict</span>
    </Link>
  );
}
