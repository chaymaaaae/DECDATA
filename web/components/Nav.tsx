"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Claims" },
  { href: "/submit/", label: "Submit claim" },
  { href: "/review/", label: "Review queue" },
  { href: "/upload/", label: "Legacy ZIP" },
  { href: "/clauses/", label: "Clauses" },
  { href: "/metrics/", label: "Metrics" },
];

export function Nav() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-2.5">
          <span className="relative grid h-10 w-10 place-items-center overflow-hidden rounded-xl bg-brand-900 text-sm font-black text-white shadow-sm">
            <span className="absolute -right-1 -top-1 h-5 w-5 rounded-full bg-axared" />
            <span className="relative">VC</span>
          </span>
          <span className="leading-tight">
            <span className="block text-sm font-semibold text-slate-900">VeriClaim</span>
            <span className="block text-[11px] text-slate-500">Claims intelligence</span>
          </span>
        </Link>

        <nav className="flex max-w-[calc(100vw-9rem)] items-center gap-1 overflow-x-auto sm:max-w-none">
          {LINKS.map((link) => {
            const active =
              link.href === "/"
                ? pathname === "/" || pathname === ""
                : pathname.startsWith(link.href.replace(/\/$/, ""));
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`rounded-lg px-3 py-2 text-sm font-medium transition ${
                  active
                    ? "bg-brand-50 text-brand-700"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
