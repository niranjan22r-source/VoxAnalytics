import { useState } from 'react'
import { History, Trash2, Eye, AlertCircle } from 'lucide-react'
import { useApp } from '../context/AppContext'
import { api } from '../services/api'
import { formatDate } from '../utils/format'
import DataTable from '../components/DataTable'
import ChartRenderer from '../components/ChartRenderer'
import EmptyState from '../components/EmptyState'
import Spinner from '../components/Spinner'

export default function QueryHistory() {
  const { history, historyLoading, refreshHistory } = useApp()
  const [selected, setSelected] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const openItem = async (id) => {
    setLoading(true); setError('')
    try {
      const item = await api.getHistoryItem(id)
      setSelected(item)
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }

  const remove = async (id) => {
    if (!window.confirm('Delete this query from history?')) return
    try {
      await api.deleteHistoryItem(id)
      if (selected?.id === id) setSelected(null)
      await refreshHistory()
    } catch (e) { setError(e.message) }
  }

  const result = selected?.result || {}

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Query History</h1>
        <p className="text-sm text-ink-muted mt-1">Review previous questions, answers, and analysis results.</p>
      </div>

      {error && <div className="text-sm text-danger flex items-center gap-2"><AlertCircle size={15} />{error}</div>}

      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 panel overflow-hidden">
          <div className="px-4 py-3 border-b border-border font-medium text-sm">History</div>
          {historyLoading ? <div className="p-8 flex justify-center"><Spinner /></div> : history.length === 0 ? (
            <EmptyState icon={History} title="No query history" description="Run a query in Analytics to build your history." />
          ) : (
            <div className="divide-y divide-border max-h-[680px] overflow-auto">
              {history.map((h) => (
                <div key={h.id} className={`p-4 ${selected?.id === h.id ? 'bg-accent-soft/30' : 'hover:bg-surface/50'}`}>
                  <div className="flex items-start justify-between gap-3">
                    <button className="text-left min-w-0 flex-1" onClick={() => openItem(h.id)}>
                      <div className="text-sm font-medium line-clamp-2">{h.question}</div>
                      <div className="text-xs text-ink-muted mt-0.5 line-clamp-1">{h.answer || 'No answer'}</div>
                      <div className="text-[11px] text-ink-faint mt-1">{h.dataset_name ? `${h.dataset_name} · ` : ''}{formatDate(h.created_at)}</div>
                    </button>
                    <div className="flex gap-1 shrink-0">
                      <button className="btn-ghost p-1.5" onClick={() => openItem(h.id)} aria-label="View"><Eye size={15} /></button>
                      <button className="btn-ghost p-1.5 text-danger" onClick={() => remove(h.id)} aria-label="Delete"><Trash2 size={15} /></button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-7 space-y-6">
          {loading ? <div className="panel p-10 flex justify-center"><Spinner /></div> : !selected ? (
            <div className="panel"><EmptyState icon={History} title="Select a query" description="Choose a query from the list to view its full result." /></div>
          ) : (
            <>
              <div className="panel p-5 space-y-3">
                <div className="text-xs text-ink-faint uppercase tracking-wider">Question</div>
                <h2 className="text-lg font-semibold">{selected.question}</h2>
                <div className="text-sm text-ink-muted">{selected.dataset_name ? `Dataset: ${selected.dataset_name}` : ''}</div>
                <div className="text-sm"><span className="font-medium">Answer: </span>{result.answer || selected.explanation}</div>
                {result.explanation && <p className="text-sm text-ink-muted">{result.explanation}</p>}
              </div>
              {(result.chart || selected.chart) && (
                <div className="panel p-5">
                  <ChartRenderer chart={result.chart || selected.chart} alternatives={[]} />
                </div>
              )}
              {result.table?.columns?.length > 0 && (
                <div className="panel p-5">
                  <h3 className="font-medium mb-3">Result table</h3>
                  <DataTable columns={result.table.columns} rows={result.table.rows} />
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
