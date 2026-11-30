import { useEffect, useState } from 'react'
import { Sun, Moon, Info, Shield, Database, Mic } from 'lucide-react'
import { useTheme } from '../context/ThemeContext'
import { useApp } from '../context/AppContext'
import { api } from '../services/api'

export default function Settings() {
  const { theme, setTheme } = useTheme()
  const { settings, refreshSettings } = useApp()
  const [local, setLocal] = useState(settings)
  const [voiceLang, setVoiceLang] = useState(() => { try { return localStorage.getItem('vox-voice-lang') || 'en-IN' } catch { return 'en-IN' } })

  useEffect(() => { refreshSettings() }, [refreshSettings])
  useEffect(() => { setLocal(settings) }, [settings])
  useEffect(() => { try { localStorage.setItem('vox-voice-lang', voiceLang) } catch {} }, [voiceLang])

  const s = local || {}

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
        <p className="text-sm text-ink-muted mt-1">Configure appearance, review AI status, and view application information.</p>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="panel p-5 space-y-4">
          <div className="flex items-center gap-2 font-medium"><Sun size={18} className="text-accent" /> Appearance</div>
          <div>
            <label className="label">Theme</label>
            <div className="flex gap-2">
              <button className={`btn ${theme === 'light' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setTheme('light')}><Sun size={16} /> Light</button>
              <button className={`btn ${theme === 'dark' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setTheme('dark')}><Moon size={16} /> Dark</button>
            </div>
            <p className="text-xs text-ink-muted mt-2">Theme preference is saved locally and respects system preference on first visit.</p>
          </div>
        </div>

        <div className="panel p-5 space-y-4">
          <div className="flex items-center gap-2 font-medium"><Mic size={18} className="text-accent" /> Voice</div>
          <div>
            <label className="label">Voice recognition language</label>
            <select className="input" value={voiceLang} onChange={(e) => setVoiceLang(e.target.value)}>
              <option value="en-IN">English (India) - en-IN</option>
              <option value="en-US">English (US) - en-US</option>
              <option value="en-GB">English (UK) - en-GB</option>
            </select>
            <p className="text-xs text-ink-muted mt-2">Used as the default language for browser speech recognition. Browser support varies.</p>
          </div>
        </div>

        <div className="panel p-5 space-y-4">
          <div className="flex items-center gap-2 font-medium"><Info size={18} className="text-accent" /> AI configuration</div>
          <div className="space-y-3 text-sm">
            <div className="flex justify-between gap-4 py-2 border-b border-border"><span className="text-ink-muted">Provider</span><span className="font-medium">{s.ai_provider || 'openai-compatible'}</span></div>
            <div className="flex justify-between gap-4 py-2 border-b border-border"><span className="text-ink-muted">Configured</span><span className={`font-medium ${s.ai_configured ? 'text-success' : 'text-warn'}`}>{s.ai_configured ? 'Yes' : 'No (local fallback active)'}</span></div>
            <div className="flex justify-between gap-4 py-2 border-b border-border"><span className="text-ink-muted">Active model</span><span className="font-medium">{s.ai_model || 'Not configured'}</span></div>
            <div className="flex justify-between gap-4 py-2"><span className="text-ink-muted">Base URL configured</span><span className="font-medium">{s.ai_base_url_configured ? 'Yes' : 'No'}</span></div>
          </div>
          <div className="bg-surface border border-border rounded-lg p-3 text-xs text-ink-muted space-y-1">
            <p className="font-medium text-ink">Configure via backend environment variables:</p>
            <p><code>AI_API_KEY</code> — your provider API key (never exposed to frontend)</p>
            <p><code>AI_BASE_URL</code> — e.g. https://integrate.api.nvidia.com/v1</p>
            <p><code>AI_MODEL</code> — e.g. meta/llama-3.1-70b-instruct</p>
            <p>Restart the backend after changing environment variables.</p>
          </div>
        </div>

        <div className="panel p-5 space-y-4">
          <div className="flex items-center gap-2 font-medium"><Database size={18} className="text-accent" /> Application info</div>
          <div className="space-y-3 text-sm">
            <div className="flex justify-between gap-4 py-2 border-b border-border"><span className="text-ink-muted">Application</span><span className="font-medium">{s.app_name || 'VoxAnalytics'}</span></div>
            <div className="flex justify-between gap-4 py-2 border-b border-border"><span className="text-ink-muted">Version</span><span className="font-medium">{s.version || '1.0.0'}</span></div>
            <div className="flex justify-between gap-4 py-2 border-b border-border"><span className="text-ink-muted">Max upload size</span><span className="font-medium">{s.max_upload_mb || 20} MB</span></div>
            <div className="flex justify-between gap-4 py-2"><span className="text-ink-muted">Supported formats</span><span className="font-medium">{(s.supported_formats || ['csv','xlsx','xls']).join(', ').toUpper()}</span></div>
          </div>
          <div className="flex items-start gap-2 text-xs text-ink-muted bg-surface border border-border rounded-lg p-3">
            <Shield size={14} className="mt-0.5 shrink-0" />
            <p>Datasets are stored locally in the backend storage volume. API keys are loaded from environment variables and never exposed to the frontend. Analytics operations are validated and executed safely without running arbitrary model-generated code.</p>
          </div>
        </div>
      </div>
    </div>
  )
}
