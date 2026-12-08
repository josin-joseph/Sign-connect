import { useEffect, useState } from 'react'
import { ArrowRight, Copy, DoorOpen, Video } from 'lucide-react'
import { ConnectionState, LiveKitRoom, PreJoin, RoomAudioRenderer, VideoConference } from '@livekit/components-react'
import type { LocalUserChoices } from '@livekit/components-react'
import '@livekit/components-styles'
import { api, type Profile } from './api'

function Brand() {
  return <div className="brand"><span className="brand-mark"><Video size={18} strokeWidth={2.6} /></span><span>Sign<span className="brand-connect"> Connect</span></span></div>
}

function MeetingRoom({ code, profile, onLeave }: { code: string; profile: Profile; onLeave: () => void }) {
  const [meeting, setMeeting] = useState<Awaited<ReturnType<typeof api.meeting>> | null>(null)
  const [choices, setChoices] = useState<LocalUserChoices | null>(null)
  const [roomAccess, setRoomAccess] = useState<Awaited<ReturnType<typeof api.meetingToken>> | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [ended, setEnded] = useState(false)
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    api.meeting(code).then(info => { if (active) setMeeting(info) })
      .catch(err => { if (active) setError(err instanceof Error ? err.message : 'This meeting could not be opened.') })
    return () => { active = false }
  }, [code])

  useEffect(() => {
    if (!roomAccess || !meeting || meeting.status === 'ended') return
    const timer = window.setInterval(() => {
      api.meeting(code).then(info => {
        setMeeting(info)
        if (info.status === 'ended') {
          setEnded(true)
          void api.leaveMeeting(code)
        }
      }).catch(() => undefined)
    }, 3000)
    return () => window.clearInterval(timer)
  }, [code, meeting, roomAccess])

  useEffect(() => {
    if (!notice) return
    const timer = window.setTimeout(() => setNotice(''), 3000)
    return () => window.clearTimeout(timer)
  }, [notice])

  async function enterMeeting(userChoices: LocalUserChoices) {
    setBusy(true); setError('')
    try {
      await api.joinMeeting(code, userChoices.username)
      const access = await api.meetingToken(code)
      setChoices(userChoices)
      setRoomAccess(access)
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not join this meeting.') }
    finally { setBusy(false) }
  }

  async function leaveMeeting() {
    await api.leaveMeeting(code).catch(() => undefined)
    setRoomAccess(null)
    onLeave()
  }

  async function copyInvite() {
    if (!meeting) return
    try { await navigator.clipboard.writeText(meeting.join_url); setNotice('Meeting link copied.') }
    catch { setNotice(meeting.join_url) }
  }

  async function endMeeting() {
    setBusy(true); setError('')
    try { await api.endMeeting(code); setMeeting(current => current ? { ...current, status: 'ended' } : current); setEnded(true); await api.leaveMeeting(code).catch(() => undefined) }
    catch (err) { setError(err instanceof Error ? err.message : 'Only the host can end this meeting.') }
    finally { setBusy(false) }
  }

  if (error && !meeting && !roomAccess) return <main className="meeting-lobby"><div className="lobby-card"><Brand /><h1>Meeting unavailable</h1><p role="alert">{error}</p><button className="button button-dark" onClick={onLeave}>Back to Sign Connect</button></div></main>
  if (!meeting) return <div className="boot-screen"><Brand /><span className="spinner" /><span className="sr-only">Checking meeting access</span></div>
  if (ended || meeting.status === 'ended') return <main className="meeting-lobby"><div className="lobby-card"><Brand /><div className="eyebrow"><span className="eyebrow-dot" /> {meeting.status === 'ended' ? 'MEETING ENDED' : 'DISCONNECTED'}</div><h1>{meeting.title || 'Your meeting has ended'}</h1><p>{meeting.status === 'ended' ? 'The host ended this meeting. It is no longer accepting participants.' : 'You are disconnected from this meeting. Return home and use the invite link to rejoin.'}</p><button className="button button-dark" onClick={onLeave}>Back to Sign Connect</button></div></main>
  if (!roomAccess || !choices) return <main className="meeting-lobby">
    <header className="lobby-topbar"><Brand /><button className="text-button" onClick={onLeave}>Back to home <ArrowRight size={15} /></button></header>
    <section className="lobby-content"><div className="lobby-copy"><div className="eyebrow"><span className="eyebrow-dot" /> BEFORE YOU JOIN</div><h1>Check your camera<br />and microphone.</h1><p>Choose your devices and the name people will see in this meeting.</p><div className="lobby-meeting-card"><span className="lobby-code">{meeting.code}</span><strong>{meeting.title || 'Sign Connect meeting'}</strong><small>Hosted by {meeting.host_name}</small></div></div>
      <div className="lobby-form-wrap">{error && <p role="alert" className="form-message form-error">{error}</p>}{busy ? <div className="lobby-loading"><span className="spinner" /> Preparing your secure room…</div> : <PreJoin defaults={{ username: profile.full_name, videoEnabled: true, audioEnabled: true }} joinLabel="Join meeting" userLabel="Name shown to others" onError={err => setError(`Device access needs attention: ${err.message}`)} onSubmit={values => void enterMeeting(values)} />}</div>
    </section>
  </main>

  return <main className="livekit-page">
    <LiveKitRoom token={roomAccess.token} serverUrl={roomAccess.server_url} connect audio={choices.audioEnabled ? { deviceId: choices.audioDeviceId } : false} video={choices.videoEnabled ? { deviceId: choices.videoDeviceId } : false} onError={err => setError(`Meeting connection issue: ${err.message}`)} onDisconnected={() => { void api.leaveMeeting(code); setEnded(true) }}>
      <header className="livekit-topbar"><Brand /><div className="livekit-room-title"><strong>{meeting.title || 'Sign Connect meeting'}</strong><span>{meeting.code}</span></div><span className="livekit-connection" role="status"><ConnectionState /></span><div className="livekit-room-actions"><button className="button button-light" onClick={() => void copyInvite()}><Copy size={15} /> Copy invite link</button>{roomAccess.role === 'host' && <button className="button button-leave" disabled={busy} onClick={() => void endMeeting()}><DoorOpen size={15} /> End meeting</button>}<button className="button button-leave" onClick={() => void leaveMeeting()}><DoorOpen size={15} /> Leave</button></div></header>
      {error && <div role="alert" className="livekit-error">{error}</div>}
      {notice && <div role="status" className="livekit-notice">{notice}</div>}
      <section className="livekit-conference" aria-label="Live meeting"><VideoConference /><RoomAudioRenderer /></section>
    </LiveKitRoom>
  </main>
}

export default MeetingRoom

