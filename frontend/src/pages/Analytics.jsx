import { useEffect, useMemo, useRef, useState } from 'react'
import { Mic, MicOff, Send, Sparkles, AlertCircle, Database, Volume2, Square, Download, RotateCcw } from 'lucide-react'
import { useApp } from '../context/AppContext'
import { api, downloadBlob } from '../services/api'
import { useSpeechRecognition } from '../hooks/useSpeechRecognition'
import ChartRenderer from '../components/ChartRenderer'
import DataTable from '../components/DataTable'
import Spinner from '../components/Spinner'
import EmptyState from '../components/EmptyState'
import { formatDate } from '../utils/format'

const SUGGESTIONS = [
  'What is the total sales?',
  'Which region has the highest sales?',
  'Show monthly sales trends.',
  'What are the top 5 products by revenue?',
  'Find missing values in the dataset.',
  'Show the distribution of revenue.',
]

export default function Analytics() {
  const { activeDataset, datasets, selectDataset, history, refreshHistory } = useApp()
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [speaking, setSpeaking] = useState(false)
  const chartRef = useRef(null)

  const voiceLang = useMemo(() => { try { return localStorage.getItem('vox-voice-lang') || 'en-IN' } catch { return 'en-IN' } }, [])
  const { supported: speechSupported, listening, interim, error: speechError, start, stop, setError: setSpeechError } = useSpeechRecognition({
    lang: voiceLang,
    onResult: (text) => setQuestion((q) => (q ? `${q} ${text}` : text)),
  })

  useEffect(() => { return () => { try { window.speechSynthesis?.cancel() } catch {} } }, [])

  const activeHistory = useMemo(() => history.filter((h) => !activeDataset || h.dataset_id === activeDataset.id).slice(0, 10), [history, activeDataset])

  const submit = async (q) => {
    const text = (q ?? question).trim()
    if (!text) return
    if (!activeDataset) { setError('Select an active dataset first.'); return }
    setError('')
    setSpeechError('')
    setLoading(true)
    try {
      const res = await api.query(activeDataset.id, text)
      setResult(res)
      setQuestion(text)
      await refreshHistory()
    } catch (e) {
      setError(e.message || 'Query failed.')
    } finally {
      setLoading(false)
    }
  }

  const loadHistoryItem = async (id) => {
    setError('')
    setLoading(true)
    try {
      const item = await api.getHistoryItem(id)
      const r = item.result || {}
      setResult({
        query_id: item.id,
        dataset_id: item.dataset_id,
        question: item.question,
        operation: item.interpreted_operation,
        answer: r.answer || '',
        explanation: r.explanation || item.explanation || '',
        computed_facts: r.computed_facts || [],
        ai_interpretation: r.ai_interpretation || [],
        caveats: r.caveats || [],
        table: r.table || {},
        chart: r.chart || item.chart || null,
        alternative_charts: [],
        created_at: item.created_at,
        source: r.source || 'local',
      })
      setQuestion(item.question)
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }

  const speak = () => {
    if (!result?.explanation) return
    if (!('speechSynthesis' in window)) { setError('Text-to-speech is not supported in this browser.'); return }
    window.speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(result.explanation)
    u.onend = () => setSpeaking(false)
    u.onerror = () => setSpeaking(false)
    setSpeaking(true)
    window.speechSynthesis.speak(u)
  }

  const stopSpeak = () => { try { window.speechSynthesis.cancel() } catch {}; setSpeaking(false) }

  const exportCSV = async () => {
    if (!result?.query_id) return
    try {
      const { blob, filename } = await api.exportReport({ query_id: result.query_id, format: 'csv' })
      downloadBlob(blob, filename)
    } catch (e) { setError(e.message) }
  }

  const exportChartPNG = async () => {
    const svg = chartRef.current?.querySelector('svg')
    if (!svg) { setError('No chart available to export.'); return }
    try {
      const xml = new XMLSerializer().serializeToString(svg)
      const svgBlob = new Blob([xml], { type: 'image/svg+xml;charset=utf-8' })
      const url = URL.createObjectURL(svgBlob)
      const img = new Image()
      img.onload = () => {
        const canvas = document.createElement('canvas')
        canvas.width = img.width * 2
        canvas.height = img.height * 2
        const ctx = canvas.getContext('2d')
        ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--surface-alt').trim() || '#ffffff'
        ctx.fillRect(0, 0, canvas.width, canvas.height)
        ctx.scale(2, 2)
        ctx.drawImage(img, 0, 0)
        canvas.toBlob((blob) => {
          if (blob) downloadBlob(blob, `chart-${result?.query_id || 'export'}.png`)
          URL.revokeObjectURL(url)
        })
      }
      img.src = url
    } catch (e) { setError('Chart export failed.') }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Analytics</h1>
          <p className="text-sm text-ink-muted mt-1">Ask questions in plain language and get computed answers, charts, and explanations.</p>
        </div>
        <div className="flex items-center gap-2">
          <label className="text-xs text-ink-muted">Active dataset</label>
          <select className="input w-auto min-w-[200px]" value={activeDataset?.id || ''} onChange={(e) => selectDataset(e.target.value)}>
            <option value="">Select dataset</option>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </div>
      </div>

      <div className="grid xl:grid-cols-12 gap-6">
        <div className="xl:col-span-8 space-y-6">
          <div className="panel p-5">
            <div className="flex items-center gap-2 text-sm text-ink-muted mb-3">
              <Sparkles size={16} className="text-accent" />
              <span>{activeDataset ? `Querying: ${activeDataset.name}` : 'No active dataset selected'}</span>
            </div>
            <div className="flex gap-2">
              <div className="flex-1 relative">
                <textarea
                  className="input min-h-[88px] pr-12 resize-y"
                  placeholder={activeDataset ? 'Ask a question about your data...' : 'Upload and select a dataset to start asking questions'}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit() } }}
                />
                {interim && <div className="absolute left-3 bottom-2 text-xs text-accent">Listening: {interim}</div>}
              </div>
              <div className="flex flex-col gap-2">
                <button
                  className={`btn-secondary px-3 ${listening ? 'border-danger text-danger' : ''}`}
                  onClick={listening ? stop : start}
                  title={speechSupported ? (listening ? 'Stop listening' : 'Voice input') : 'Speech recognition not supported'}
                  disabled={!speechSupported}
                >
                  {listening ? <MicOff size={18} /> : <Mic size={18} />}
                </button>
                <button className="btn-primary px-3" onClick={() => submit()} disabled={loading || !question.trim()}>
                  {loading ? <Spinner size={16} className="text-accent-fg" /> : <Send size={18} />}
                </button>
              </div>
            </div>

            <div className="flex flex-wrap gap-2 mt-3">
              {SUGGESTIONS.map((s) => (
                <button key={s} className="text-xs px-2.5 py-1.5 rounded-full border border-border bg-surface hover:bg-surface-alt text-ink-muted hover:text-ink transition-colors" onClick={() => { setQuestion(s); submit(s) }}>
                  {s}
                </button>
              ))}
            </div>

            {listening && <div className="mt-3 flex items-center gap-2 text-sm text-accent"><span className="relative flex h-2.5 w-2.5"><span className="animate-pulse-ring absolute inline-flex h-full w-full rounded-full bg-accent opacity-75"></span><span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-accent"></span></span>Listening... speak your question</div>}
            {speechError && <div className="mt-3 text-sm text-danger flex items-center gap-2"><AlertCircle size={15} />{speechError}</div>}
            {error && <div className="mt-3 text-sm text-danger flex items-center gap-2"><AlertCircle size={15} />{error}</div>}
          </div>

          {loading && (
            <div className="panel p-10 flex flex-col items-center justify-center gap-3 text-ink-muted">
              <Spinner size={28} />
              <div className="text-sm">Analyzing your question...</div>
            </div>
          )}

          {!loading && !result && (
            <div className="panel">
              <EmptyState icon={Database} title="Ask your first question" description="Select a dataset, type a question, or use the microphone to start exploring your data." />
            </div>
          )}

          {!loading && result && (
            <>
              <div className="panel p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="text-xs text-ink-faint uppercase tracking-wider mb-1">Answer</div>
                    <h2 className="text-lg font-semibold">{result.answer}</h2>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs px-2 py-1 rounded-full bg-surface border border-border text-ink-muted">Source: {result.source}</span>
                    {speaking ? (
                      <button className="btn-secondary px-3 py-1.5" onClick={stopSpeak}><Square size={14} /> Stop</button>
                    ) : (
                      <button className="btn-secondary px-3 py-1.5" onClick={speak}><Volume2 size={14} /> Read aloud</button>
                    )}
                  </div>
                </div>

                <div>
                  <div className="text-xs text-ink-faint uppercase tracking-wider mb-1">Explanation</div>
                  <p className="text-sm text-ink leading-relaxed">{result.explanation}</p>
                </div>

                {result.computed_facts?.length > 0 && (
                  <div>
                    <div className="text-xs text-ink-faint uppercase tracking-wider mb-1">Computed facts</div>
                    <ul className="text-sm text-ink-muted space-y-1 list-disc pl-5">
                      {result.computed_facts.map((f, i) => <li key={i}>{f}</li>)}
                    </ul>
                  </div>
                )}
                {result.ai_interpretation?.length > 0 && (
                  <div>
                    <div className="text-xs text-ink-faint uppercase tracking-wider mb-1">AI interpretation</div>
                    <ul className="text-sm text-ink-muted space-y-1 list-disc pl-5">
                      {result.ai_interpretation.map((f, i) => <li key={i}>{f}</li>)}
                    </ul>
                  </div>
                )}
                {result.caveats?.length > 0 && (
                  <div className="text-xs text-ink-faint bg-surface border border-border rounded-lg p-3">
                    {result.caveats.join(' ')}
                  </div>
                )}
              </div>

              {result.chart && (
                <div className="panel p-5" ref={chartRef}>
                  <div className="flex justify-end mb-2">
                    <button className="btn-ghost px-2.5 py-1.5 text-xs" onClick={exportChartPNG}><Download size={14} /> Export PNG</button>
                  </div>
                  <ChartRenderer chart={result.chart} alternatives={result.alternative_charts || []} />
                </div>
              )}

              {result.table?.columns?.length > 0 && (
                <div className="panel p-5">
                  <div className="flex items-center justify-between mb-3">
                    <h3 className="font-medium">Result table</h3>
                    <button className="btn-secondary px-3 py-1.5 text-xs" onClick={exportCSV}><Download size={14} /> Export CSV</button>
                  </div>
                  <DataTable columns={result.table.columns} rows={result.table.rows} />
                </div>
              )}
            </>
          )}
        </div>

        <div className="xl:col-span-4 space-y-6">
          <div className="panel p-5">
            <h3 className="font-medium mb-3">Recent queries</h3>
            {activeHistory.length === 0 ? (
              <p className="text-sm text-ink-muted">No queries yet for this dataset.</p>
            ) : (
              <div className="space-y-2 max-h-[520px] overflow-auto">
                {activeHistory.map((h) => (
                  <button key={h.id} className="w-full text-left p-3 rounded-lg border border-border hover:bg-surface transition-colors" onClick={() => loadHistoryItem(h.id)}>
                    <div className="text-sm font-medium line-clamp-2">{h.question}</div>
                    <div className="text-xs text-ink-muted mt-1 line-clamp-1">{h.answer || 'No answer'}</div>
                    <div className="text-[11px] text-ink-faint mt-1">{formatDate(h.created_at)}</div>
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className="panel p-5">
            <h3 className="font-medium mb-3">Tips</h3>
            <ul className="text-sm text-ink-muted space-y-2">
              <li>Ask for totals, averages, counts, min/max, or trends.</li>
              <li>Use "by region/category..." for comparisons.</li>
              <li>Ask "show missing values" or "find duplicates" for data quality.</li>
              <li>Use the microphone in a supported browser, or type normally.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}
