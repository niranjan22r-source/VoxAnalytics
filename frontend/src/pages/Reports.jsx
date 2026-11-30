import { useState } from 'react'
import { FileDown, FileText, Table2, AlertCircle } from 'lucide-react'
import { useApp } from '../context/AppContext'
import { api, downloadBlob } from '../services/api'
import { formatDate } from '../utils/format'
import EmptyState from '../components/EmptyState'
import Spinner from '../components/Spinner'

export default function Reports() {
  const { history, datasets } = useApp()
  const [selectedQuery, setSelectedQuery] = useState('')
  const [selectedDataset, setSelectedDataset] = useState('')
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const runExport = async (payload, label) => {
    setError(''); setSuccess(''); setBusy(label)
    try {
      const { blob, filename } = await api.exportReport(payload)
      downloadBlob(blob, filename)
      setSuccess(`Exported ${filename}`)
    } catch (e) { setError(e.message) }
    finally { setBusy('') }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Reports</h1>
        <p className="text-sm text-ink-muted mt-1">Export query results, analytical reports, and dataset summaries.</p>
      </div>

      {error && <div className="text-sm text-danger flex items-center gap-2"><AlertCircle size={15} />{error}</div>}
      {success && <div className="text-sm text-success">{success}</div>}

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="panel p-5 space-y-4">
          <div className="flex items-center gap-2 font-medium"><Table2 size={18} className="text-accent" /> Query result export</div>
          <p className="text-sm text-ink-muted">Export a query result as CSV, or generate a PDF report with the question, answer, computed facts, and result table.</p>
          <div>
            <label className="label">Query</label>
            <select className="input" value={selectedQuery} onChange={(e) => setSelectedQuery(e.target.value)}>
              <option value="">Select a query</option>
              {history.map((h) => (
                <option key={h.id} value={h.id}>{h.question.slice(0, 80)} — {formatDate(h.created_at)}</option>
              ))}
            </select>
          </div>
          <div className="flex flex-wrap gap-3">
            <button className="btn-primary" disabled={!selectedQuery || !!busy} onClick={() => runExport({ query_id: selectedQuery, format: 'csv' }, 'csv')}>
              {busy === 'csv' ? <><Spinner size={16} className="text-accent-fg" /> Exporting...</> : <><FileDown size={16} /> Export CSV</>}
            </button>
            <button className="btn-secondary" disabled={!selectedQuery || !!busy} onClick={() => runExport({ query_id: selectedQuery, format: 'pdf', title: 'VoxAnalytics Query Report' }, 'pdf')}>
              {busy === 'pdf' ? <><Spinner size={16} /> Exporting...</> : <><FileText size={16} /> Export PDF</>}
            </button>
          </div>
          {history.length === 0 && <p className="text-xs text-ink-faint">Run queries in Analytics to enable exports.</p>}
        </div>

        <div className="panel p-5 space-y-4">
          <div className="flex items-center gap-2 font-medium"><FileDown size={18} className="text-accent" /> Dataset summary export</div>
          <p className="text-sm text-ink-muted">Export a dataset column profile summary as CSV for documentation or sharing.</p>
          <div>
            <label className="label">Dataset</label>
            <select className="input" value={selectedDataset} onChange={(e) => setSelectedDataset(e.target.value)}>
              <option value="">Select a dataset</option>
              {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
          <button className="btn-primary" disabled={!selectedDataset || !!busy} onClick={() => runExport({ dataset_id: selectedDataset, format: 'csv' }, 'summary')}>
            {busy === 'summary' ? <><Spinner size={16} className="text-accent-fg" /> Exporting...</> : <><FileDown size={16} /> Export summary CSV</>}
          </button>
          {datasets.length === 0 && <p className="text-xs text-ink-faint">Upload a dataset to enable summary export.</p>}
        </div>
      </div>

      <div className="panel p-5">
        <h2 className="font-medium mb-2">Export notes</h2>
        <ul className="text-sm text-ink-muted space-y-1.5 list-disc pl-5">
          <li>Query CSV exports include the result table returned by the analytics engine.</li>
          <li>PDF reports include the question, computed answer, facts, explanation, and result table.</li>
          <li>Chart PNG export is available directly in the Analytics workspace when a chart is displayed.</li>
          <li>Dataset summary CSV exports column metadata, types, missing values, and uniqueness counts.</li>
        </ul>
      </div>
    </div>
  )
}
