import { Link } from "wouter";
import { BrandLink } from "@/components/BrandLink";
import { ThemeToggle } from "@/components/ThemeToggle";

export default function NotFound() {
  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-border">
        <div className="section-wrap flex min-h-17 items-center justify-between gap-3"><BrandLink /><ThemeToggle /></div>
      </header>
      <main className="section-wrap py-20">
        <h1 className="font-display text-4xl font-extrabold tracking-tight">Page not found</h1>
        <Link href="/" className="mt-5 inline-flex min-h-11 items-center rounded-xl bg-primary px-4 font-bold text-primary-foreground">Back to home</Link>
      </main>
    </div>
  );
}
