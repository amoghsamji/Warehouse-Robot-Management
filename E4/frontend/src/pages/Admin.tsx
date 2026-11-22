// Admin: the pages a normal user never needs, kept together (analytics, settings, project info).
import { useState } from 'react'
import { About } from './About'
import { Analytics } from './Analytics'
import { Settings } from './Settings'

const TABS = [['analytics', 'Analytics'], ['settings', 'Settings'], ['about', 'About the project']] as const

export function Admin() {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('analytics')
  return (
    <div className="page" style={{ display: 'flex', flexDirection: 'column' }}>
      <div className="subtabs" style={{ padding: '14px 28px 0', margin: 0 }}>
        {TABS.map(([id, label]) => <button key={id} className={tab === id ? 'on' : ''} onClick={() => setTab(id)}>{label}</button>)}
      </div>
      {tab === 'analytics' && <Analytics />}
      {tab === 'settings' && <Settings />}
      {tab === 'about' && <About />}
    </div>
  )
}
