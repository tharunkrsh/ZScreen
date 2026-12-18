import { Link } from 'react-router-dom';

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
      <h1 className="font-serif text-3xl font-semibold">Page not found</h1>
      <p className="mt-2 text-ink-2">There is nothing at this address.</p>
      <Link to="/" className="btn btn-primary mt-6">
        Search companies
      </Link>
    </div>
  );
}
