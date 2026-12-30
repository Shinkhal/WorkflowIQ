import Link from "next/link";
import { Compass } from "lucide-react";

import { buttonStyles } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
        <Compass className="h-6 w-6" aria-hidden="true" />
      </span>
      <p className="mt-5 text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">
        404
      </p>
      <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">
        Page not found
      </h1>
      <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">
        The dashboard route you requested does not exist. Return to the approved
        report runs to continue.
      </p>
      <Link
        href="/"
        className={buttonStyles({ variant: "primary", size: "md", className: "mt-5" })}
      >
        Browse report runs
      </Link>
    </div>
  );
}
