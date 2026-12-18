import { Skeleton, SkeletonLines } from './Skeleton';

/** Placeholder for the company page while the profile loads. */
export function CompanySkeleton() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6" aria-busy="true" aria-live="polite">
      <span className="sr-only">Loading company data…</span>
      <Skeleton className="h-10 w-2/3 max-w-md" />
      <div className="mt-4 flex flex-wrap gap-x-8 gap-y-3">
        {Array.from({ length: 5 }, (_, i) => (
          <Skeleton key={i} className="h-8 w-28" />
        ))}
      </div>
      <div className="panel mt-8 grid gap-8 p-6 md:grid-cols-[1.4fr_1fr]">
        <div>
          <Skeleton className="h-9 w-32" />
          <Skeleton className="mt-4 h-6 w-full" />
          <SkeletonLines lines={3} className="mt-5" />
        </div>
        <div>
          <Skeleton className="h-5 w-24" />
          <Skeleton className="mt-6 h-10 w-full" />
          <SkeletonLines lines={2} className="mt-5" />
        </div>
      </div>
      <div className="panel mt-6 p-6">
        {Array.from({ length: 6 }, (_, i) => (
          <div key={i} className="flex items-center gap-4 border-b border-rule py-3 last:border-0">
            <Skeleton className="h-4 w-40" />
            <Skeleton className="h-4 w-14" />
            <Skeleton className="h-5 w-20 rounded-full" />
            <Skeleton className="ml-auto hidden h-6 w-24 sm:block" />
          </div>
        ))}
      </div>
    </div>
  );
}
