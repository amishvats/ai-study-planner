import { NavLink, Outlet } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { BrandMark, Icon } from './Icon'
import { ThemeToggle } from './ThemeToggle'

const NAV = [
  { to: '/', label: 'Today', icon: 'today', end: true },
  { to: '/week', label: 'Week', icon: 'week', end: false },
  { to: '/subjects', label: 'Subjects', icon: 'book', end: false },
  { to: '/setup', label: 'Setup', icon: 'setup', end: false },
] as const

function Brand() {
  return (
    <NavLink to="/" className="brand" aria-label="Study planner home">
      <BrandMark /> <span>Study<em>planner</em></span>
    </NavLink>
  )
}

function NavLinks() {
  return NAV.map((n) => (
    <NavLink key={n.to} to={n.to} end={n.end} className="nav-item">
      <Icon name={n.icon} /> <span>{n.label}</span>
    </NavLink>
  ))
}

export function Layout() {
  const { user, logout } = useAuth()
  const streak = user?.current_streak ?? 0

  return (
    <div className="shell">
      <aside className="sidebar">
        <Brand />
        <nav className="side-nav" aria-label="Main"><NavLinks /></nav>

        <div className="sidebar-foot">
          <div className="streak-card" title="Days in a row with a completed session">
            <Icon name="flame" />
            <div>
              <div className="streak-n num-serif">{streak}</div>
              <div className="streak-label">day streak · best {user?.longest_streak ?? 0}</div>
            </div>
          </div>
          <div className="user-row">
            <span className="avatar" aria-hidden="true">{(user?.name ?? '?').slice(0, 1).toUpperCase()}</span>
            <span className="user-name">{user?.name}</span>
            <ThemeToggle />
            <button className="btn btn-ghost icon-btn" onClick={logout} aria-label="Log out" title="Log out"><Icon name="logout" /></button>
          </div>
        </div>
      </aside>

      <div className="content">
        <header className="mobile-top">
          <Brand />
          <div className="row">
            <span className="chip" title="Days in a row with a completed session"><Icon name="flame" /> {streak}</span>
            <ThemeToggle />
            <button className="btn btn-ghost icon-btn" onClick={logout} aria-label="Log out"><Icon name="logout" /></button>
          </div>
        </header>
        <main className="main"><Outlet /></main>
      </div>

      <nav className="tabbar" aria-label="Main"><NavLinks /></nav>
    </div>
  )
}
