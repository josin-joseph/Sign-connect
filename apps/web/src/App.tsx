import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {
  ArrowDownLeft, ArrowRight, Bell, Check, ChevronDown, CircleHelp,
  Home, Languages, LogOut, Mic, MoreHorizontal, Phone, Settings, ShieldCheck,
  Sparkles, UserRound, Video, Volume2, X,
} from 'lucide-react'
import { api, clearSession, hasSession, type Profile } from './api'

type Page = 'home' | 'profile' | 'settings'
type FormMode = 'login' | 'register'

function roomCodeFromLocation() {
  return window.location.pathname.match(/^\/meet\/([^/]+)\/?$/)?.[1] ?? ''
}

const MeetingRoom = lazy(() => import('./MeetingRoom'))

function Brand({ small = false }: { small?: boolean }) {
  return <div className={`brand ${small ? 'brand-small' : ''}`}><span className="brand-mark"><Video size={18} strokeWidth={2.6} /></span>{!small && <span>Sign<span className="brand-connect"> Connect</span></span>}</div>
}

function AuthScreen({ onLogin }: { onLogin: (profile: Profile) => void }) {
  const [mode, setMode] = useState<FormMode>('login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      if (mode === 'register') {
        await api.register({ email, full_name: name, password, password_confirm: confirm })
        setNotice('Your account is ready. Sign in to continue.')
        setMode('login'); setPassword(''); setConfirm('')
      } else onLogin(await api.login(email, password))
    } catch (err) { setError(err instanceof Error ? err.message : 'Something went wrong.') }
    finally { setBusy(false) }
  }

  return <main className="auth-page">
    <header className="auth-top"><Brand /><span className="secure-note"><ShieldCheck size={15} /> Private and secure</span></header>
    <section className="auth-body">
      <div className="auth-copy">
        <div className="eyebrow"><span className="eyebrow-dot" /> Conversations, made more accessible</div>
        <h1>Every voice.<br /><span>Every sign.</span><br />Together.</h1>
        <p>A calmer space to connect, communicate, and make room for everyone.</p>
        <div className="auth-art" aria-hidden="true">
          <div className="orbit orbit-one" /><div className="orbit orbit-two" />
          <div className="art-person person-one"><span>അ</span></div>
          <div className="art-person person-two"><span>J</span></div>
          <div className="art-person person-three"><span>R</span></div>
          <div className="art-bubble bubble-one">നമസ്കാരം!</div><div className="art-bubble bubble-two">Hello there</div>
          <div className="art-sparkle"><Sparkles size={19} /></div>
        </div>
        <div className="auth-proof"><span className="proof-avatars"><i>A</i><i>M</i><i>J</i></span><span>Designed for communication without barriers</span></div>
      </div>
      <div className="auth-card-wrap">
        <div className="auth-card">
          <div className="card-kicker">WELCOME TO SIGN CONNECT</div>
          <h2>{mode === 'login' ? 'Good to see you' : 'Create your account'}</h2>
          <p className="auth-subtitle">{mode === 'login' ? 'Sign in to continue to your workspace.' : 'A few details and you’re ready to connect.'}</p>
          <form onSubmit={submit} className="auth-form">
            {mode === 'register' && <label>Full name<input autoComplete="name" value={name} onChange={e => setName(e.target.value)} placeholder="Your name" required /></label>}
            <label>Email address<input type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" required /></label>
            <label>Password<input type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={password} onChange={e => setPassword(e.target.value)} placeholder={mode === 'register' ? 'At least 10 characters' : 'Enter your password'} minLength={mode === 'register' ? 10 : undefined} required /></label>
            {mode === 'register' && <label>Confirm password<input type="password" autoComplete="new-password" value={confirm} onChange={e => setConfirm(e.target.value)} placeholder="Enter it once more" minLength={10} required /></label>}
            {error && <p role="alert" className="form-message form-error">{error}</p>}
            {notice && <p role="status" className="form-message form-success"><Check size={15} />{notice}</p>}
            <button className="button button-primary auth-submit" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}<ArrowRight size={17} /></button>
          </form>
          <p className="auth-switch">{mode === 'login' ? 'New to Sign Connect?' : 'Already have an account?'} <button onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError(''); setNotice('') }}>{mode === 'login' ? 'Create an account' : 'Sign in'}</button></p>
        </div>
        <div className="auth-caption"><span>⌘</span> Accessible by design <i /> Built for connection</div>
      </div>
    </section>
    <footer className="auth-footer"><span>© 2026 Sign Connect</span><span><CircleHelp size={15} /> Need help?</span></footer>
  </main>
}

function Switch({ checked, onChange, label }: { checked: boolean; onChange: () => void; label: string }) {
  return <button type="button" role="switch" aria-checked={checked} aria-label={label} className={`toggle ${checked ? 'toggle-on' : ''}`} onClick={onChange}><span /></button>
}

function App() {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [authLoading, setAuthLoading] = useState(true)
  const [page, setPage] = useState<Page>('home')
  const [roomCode, setRoomCode] = useState(roomCodeFromLocation)
  const [roomInput, setRoomInput] = useState('')
  const [roomBusy, setRoomBusy] = useState(false)
  const [toast, setToast] = useState('')

  useEffect(() => {
    if (!hasSession()) { setAuthLoading(false); return }
    api.me().then(setProfile).catch(() => { clearSession(); setProfile(null) }).finally(() => setAuthLoading(false))
  }, [])

  useEffect(() => {
    const syncPath = () => setRoomCode(roomCodeFromLocation())
    window.addEventListener('popstate', syncPath)
    return () => window.removeEventListener('popstate', syncPath)
  }, [])

  useEffect(() => { if (!toast) return; const timer = window.setTimeout(() => setToast(''), 3500); return () => clearTimeout(timer) }, [toast])

  const beginMeeting = useCallback(async () => {
    setRoomBusy(true)
    try { const room = await api.createMeeting(); window.history.pushState({}, '', `/meet/${room.code}`); setRoomCode(room.code) }
    catch (err) { setToast(err instanceof Error ? err.message : 'Could not create a room.') }
    finally { setRoomBusy(false) }
  }, [])

  const joinMeeting = useCallback(async (event: FormEvent) => {
    event.preventDefault(); const code = roomInput.trim().replace(/\/+$/, '').split('/').pop() ?? ''
    if (!code) return
    setRoomBusy(true)
    try { const room = await api.meeting(code); window.history.pushState({}, '', `/meet/${room.code}`); setRoomCode(room.code) }
    catch (err) { setToast(err instanceof Error ? err.message : 'Could not join this room.') }
    finally { setRoomBusy(false) }
  }, [roomInput])

  async function signOut() {
    try { await api.logout() } catch { clearSession() }
    setProfile(null); setRoomCode(''); window.history.pushState({}, '', '/'); setToast('You are signed out.')
  }

  if (authLoading) return <div className="boot-screen"><Brand /><span className="spinner" /></div>
  if (!profile) return <AuthScreen onLogin={setProfile} />
  if (roomCode) return <Suspense fallback={<div className="boot-screen"><Brand /><span className="spinner" /><span>Loading your meeting…</span></div>}><MeetingRoom code={roomCode} profile={profile} onLeave={() => { setRoomCode(''); window.history.pushState({}, '', '/') }} /></Suspense>

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="sidebar-brand"><Brand /></div>
      <div className="workspace-label">WORKSPACE <MoreHorizontal size={17} /></div>
      <nav className="side-nav" aria-label="Main navigation">
        <button className={page === 'home' ? 'nav-item nav-active' : 'nav-item'} onClick={() => setPage('home')}><Home size={18} />Home</button>
        <button className={page === 'profile' ? 'nav-item nav-active' : 'nav-item'} onClick={() => setPage('profile')}><UserRound size={18} />My profile</button>
        <button className={page === 'settings' ? 'nav-item nav-active' : 'nav-item'} onClick={() => setPage('settings')}><Settings size={18} />Preferences</button>
      </nav>
      <div className="sidebar-spacer" />
      <div className="sidebar-help"><div className="help-icon"><CircleHelp size={18} /></div><strong>Need a hand?</strong><p>We’re here to help you get connected.</p><button onClick={() => setToast('Support information is coming soon.')}>Visit help centre <ArrowRight size={14} /></button></div>
      <div className="sidebar-user"><span className="avatar avatar-small">{initials(profile.full_name)}</span><span className="user-meta"><strong>{profile.full_name}</strong><small>{profile.email}</small></span><button title="Sign out" aria-label="Sign out" onClick={signOut}><LogOut size={17} /></button></div>
    </aside>
    <main className="main-area">
      <header className="topbar"><div className="breadcrumb">Workspace <span>/</span> <strong>{pageTitle(page)}</strong></div><div className="top-actions"><span className="online-status"><i /> All systems ready</span><button className="icon-button" aria-label="Notifications" onClick={() => setToast('You’re all caught up.')}><Bell size={18} /></button><button className="top-profile" onClick={() => setPage('profile')}><span className="avatar avatar-top">{initials(profile.full_name)}</span><ChevronDown size={14} /></button></div></header>
      <div className="main-content">
        {page === 'home' && <HomePage profile={profile} roomInput={roomInput} setRoomInput={setRoomInput} onCreate={beginMeeting} onJoin={joinMeeting} busy={roomBusy} setPage={setPage} />}
        {page === 'profile' && <ProfilePage profile={profile} onSaved={(next) => { setProfile(next); setToast('Your profile is up to date.') }} />}
        {page === 'settings' && <SettingsPage profile={profile} onSaved={(next) => { setProfile(next); setToast('Preferences saved.') }} />}
      </div>
      <footer className="app-footer"><span>Sign Connect <i /> Module 1</span><span>Made for everyone <span className="footer-heart">♥</span></span></footer>
    </main>
    {toast && <div role="status" className="toast"><Check size={16} />{toast}<button onClick={() => setToast('')} aria-label="Dismiss"><X size={15} /></button></div>}
  </div>
}

function HomePage({ profile, roomInput, setRoomInput, onCreate, onJoin, busy, setPage }: {
  profile: Profile; roomInput: string; setRoomInput: (value: string) => void;
  onCreate: () => void; onJoin: (event: FormEvent) => void; busy: boolean; setPage: (page: Page) => void;
}) {
  return <div className="home-page">
    <section className="welcome-row"><div><div className="eyebrow"><span className="eyebrow-dot" /> YOUR SPACE TO CONNECT</div><h1>Hello, {profile.full_name.split(' ')[0]} <span className="wave">✳</span></h1><p>Good conversations start with feeling at home.</p></div><button className="date-chip"><span className="date-dot" /> Your space is ready</button></section>
    <section className="meeting-hero">
      <div className="hero-decoration hero-decoration-one" /><div className="hero-decoration hero-decoration-two" />
      <div className="hero-copy"><div className="hero-pill"><span /> READY WHEN YOU ARE</div><h2>Make room<br />for connection.</h2><p>Start a welcoming video conversation or join someone who’s already there.</p>
        <div className="hero-actions"><button className="button button-light" onClick={onCreate} disabled={busy}><Video size={17} />{busy ? 'Creating…' : 'Start a meeting'}<ArrowRight size={16} /></button><span className="hero-note"><ShieldCheck size={15} /> Your call stays private</span></div>
      </div>
      <div className="hero-illustration" aria-hidden="true"><div className="hero-arc" /><div className="hero-orbit-dot" /><div className="hero-window"><div className="window-top"><i /><i /><i /><span>your next conversation</span></div><div className="window-stage"><span className="hero-avatar hero-avatar-main">{initials(profile.full_name)}</span><span className="float-card float-card-one"><i>✓</i> ISL support ready</span><span className="float-card float-card-two"><Volume2 size={14} /> Voice on</span></div><div className="window-controls"><i><Mic size={14} /></i><i><Video size={14} /></i><i className="window-call"><Phone size={13} /></i><i><MoreHorizontal size={15} /></i></div></div><div className="illustration-star star-one">✦</div><div className="illustration-star star-two">✧</div></div>
    </section>
    <section className="action-section"><div className="section-heading"><div><h3>Join a meeting</h3><p>Have a room code? You can join in a moment.</p></div><span className="section-step">01 <i /> 02</span></div>
      <form className="join-card" onSubmit={onJoin}><div className="join-input-wrap"><div className="join-icon"><ArrowDownLeft size={19} /></div><label htmlFor="room-code">Meeting code or link</label><input id="room-code" value={roomInput} onChange={e => setRoomInput(e.target.value)} placeholder="Paste a link or enter a room code" /></div><button disabled={busy || !roomInput.trim()} className="button button-dark">{busy ? 'Checking…' : 'Join room'}<ArrowRight size={16} /></button></form>
    </section>
    <section className="quick-row"><div className="quick-copy"><div className="quick-icon"><Languages size={19} /></div><div><strong>Your conversation, your way</strong><p>Set language and accessibility preferences for your next call.</p></div></div><button className="text-button" onClick={() => setPage('settings')}>Set preferences <ArrowRight size={15} /></button></section>
    <div className="home-footnote"><span><ShieldCheck size={15} /> Private rooms are protected by your account</span><button onClick={() => setPage('profile')}>Manage your profile <ArrowRight size={13} /></button></div>
  </div>
}

function ProfilePage({ profile, onSaved }: { profile: Profile; onSaved: (next: Profile) => void }) {
  const [name, setName] = useState(profile.full_name)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  async function save(event: FormEvent) {
    event.preventDefault(); setBusy(true); setMessage('')
    try { onSaved(await api.updateProfile({ full_name: name, preferred_language: profile.preferred_language, isl_enabled: profile.isl_enabled, voice_output: profile.voice_output })) }
    catch (e) { setMessage(e instanceof Error ? e.message : 'Could not save your profile.') }
    finally { setBusy(false) }
  }
  return <div className="settings-page"><div className="page-heading"><div className="eyebrow"><span className="eyebrow-dot" /> YOUR ACCOUNT</div><h1>My profile</h1><p>Keep your account details current so people know it’s you.</p></div>
    <form className="settings-card profile-card" onSubmit={save}><div className="profile-banner"><div className="avatar avatar-large">{initials(profile.full_name)}</div><div><strong>{profile.full_name}</strong><span>Sign Connect member</span></div><span className="member-badge"><Check size={13} /> Active</span></div>
      <div className="form-grid"><label>Full name<input value={name} onChange={e => setName(e.target.value)} required /></label><label>Email address<input value={profile.email} readOnly /><small>Email is linked to your sign-in.</small></label></div>
      {message && <p role="alert" className="form-message form-error">{message}</p>}<div className="save-row"><span>Your account is protected with secure sign-in.</span><button className="button button-dark" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}<Check size={16} /></button></div>
    </form>
    <div className="profile-note"><ShieldCheck size={18} /><div><strong>Your information belongs to you</strong><p>Your profile is only available when you’re signed in. In meetings, other participants see the display name you choose before joining.</p></div></div>
  </div>
}

function SettingsPage({ profile, onSaved }: { profile: Profile; onSaved: (next: Profile) => void }) {
  const [language, setLanguage] = useState<'ml' | 'en'>(profile.preferred_language)
  const [isl, setIsl] = useState(profile.isl_enabled)
  const [voice, setVoice] = useState(profile.voice_output)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  async function save() {
    setBusy(true); setMessage('')
    try { onSaved(await api.updateProfile({ full_name: profile.full_name, preferred_language: language, isl_enabled: isl, voice_output: voice })) }
    catch (e) { setMessage(e instanceof Error ? e.message : 'Could not save preferences.') }
    finally { setBusy(false) }
  }
  return <div className="settings-page"><div className="page-heading"><div className="eyebrow"><span className="eyebrow-dot" /> MAKE IT YOURS</div><h1>Preferences</h1><p>Choose the settings that make every conversation work for you.</p></div>
    <section className="settings-card"><div className="settings-card-title"><div className="settings-symbol"><Languages size={20} /></div><div><h2>Language & accessibility</h2><p>These preferences are saved to your account.</p></div></div>
      <div className="preference-row"><div className="preference-icon"><Languages size={18} /></div><div className="preference-text"><strong>Preferred language</strong><span>Choose the language for your experience.</span></div><select value={language} onChange={e => setLanguage(e.target.value as 'ml' | 'en')} aria-label="Preferred language"><option value="ml">മലയാളം · Malayalam</option><option value="en">English</option></select></div>
      <div className="preference-row"><div className="preference-icon"><span className="isl-glyph">ISL</span></div><div className="preference-text"><strong>Indian Sign Language support</strong><span>Keep sign language support enabled in your experience.</span></div><Switch checked={isl} onChange={() => setIsl(!isl)} label="Indian Sign Language support" /></div>
      <div className="preference-row"><div className="preference-icon"><Volume2 size={18} /></div><div className="preference-text"><strong>Voice output</strong><span>Allow spoken audio output where available.</span></div><Switch checked={voice} onChange={() => setVoice(!voice)} label="Voice output" /></div>
      {message && <p role="alert" className="form-message form-error">{message}</p>}
      <div className="save-row"><span><ShieldCheck size={15} /> You can change these any time.</span><button className="button button-dark" onClick={save} disabled={busy}>{busy ? 'Saving…' : 'Save preferences'}<Check size={16} /></button></div>
    </section>
    <div className="settings-tip"><Sparkles size={17} /><span><strong>A note about sign language</strong> ISL video interpretation and live translation are planned for a future update. This preference records your choice for the experience.</span></div>
  </div>
}

function initials(name: string) { return name.split(/\s+/).filter(Boolean).slice(0, 2).map(part => part[0]?.toUpperCase()).join('') || 'IS' }
function pageTitle(page: Page) { return page === 'home' ? 'Home' : page === 'profile' ? 'My profile' : 'Preferences' }


export default App
