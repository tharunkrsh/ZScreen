import { Link } from 'react-router-dom';
import { describeError } from '../lib/api';
import { ApiError } from '../lib/apiError';
import { IconAlert } from './Icons';

export function ErrorState({ error, onRetry: retry, compact = false }: { error: unknown; onRetry?: () => void; compact?: boolean }) {
  const { title, message, hint } = describeError(error);
  // Retrying can't help when the company doesn't exist or isn't covered.
  const final = error instanceof ApiError && (error.code === 'not_found' || error.code === 'not_covered');
  const onRetry = final ? undefined : retry;
  return (
    <div role="alert" className={`panel flex gap-4 ${compact ? 'p-4' : 'p-6 sm:p-8'}`}>
      <span className="mt-1 shrink-0 text-weak">
        <IconAlert width={22} height={22} />
      </span>
      <div className="min-w-0 max-w-prose">
        <h2 className={`font-serif font-semibold text-ink ${compact ? 'text-lg' : 'text-2xl'}`}>{title}</h2>
        <p className="mt-1 text-ink-2">{message}</p>
        {hint && <p className="mt-2 text-ink-2">{hint}</p>}
        {!compact && (
          <div className="mt-4 flex flex-wrap gap-2">
            {onRetry && (
              <button type="button" className="btn btn-primary" onClick={onRetry}>
                Try again
              </button>
            )}
            <Link to="/" className="btn">
              Back to search
            </Link>
          </div>
        )}
        {compact && onRetry && (
          <button type="button" className="btn mt-3" onClick={onRetry}>
            Try again
          </button>
        )}
      </div>
    </div>
  );
}
