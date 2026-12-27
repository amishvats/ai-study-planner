import { Navigate, Outlet } from 'react-router'
import { useAuth } from '../auth/useAuth'

/** Wraps every page that needs a logged-in user. */
export function ProtectedRoute() {
  const { isLoggedIn, isLoading, loadError, retry, logout } = useAuth()

  if (!isLoggedIn) return <Navigate to="/login" replace />
  if (isLoading) return <div className="page-center muted">Loading…</div>
  if (loadError) {
    return (
      <div className="page-center">
        <div className="card stack">
          <p>{loadError.message}</p>
          <div className="row">
            <button className="btn" onClick={retry}>Try again</button>
            <button className="btn btn-ghost" onClick={logout}>Log out</button>
          </div>
        </div>
      </div>
    )
  }
  return <Outlet />
}
