import { useEffect, useRef, useState } from 'react'
import { Upload, FileSpreadsheet, Trash2, Eye, Database, AlertCircle, CheckCircle2 } from 'lucide-react'
import { useApp } from '../context/AppContext'
import { api } from '../services/api'
import { formatBytes, formatDate } from '../utils/format'
import DataTable from '../components/DataTable'
import EmptyState from '../components/EmptyState'
import Spinner from '../components/Spinner'

export default function Datasets() {
  const { datasets, datasetsLoading, refreshDatasets, activeDatasetId, selectDataset, removeDataset } = useApp()
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [uploadError, setUploadError] = useState('')
  const [uploadSuccess, setUploadSuccess] = useState('')
  const [preview, setPreview] = useState(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [profile, setProfile] = useState(null)
  const [selectedId, setSelectedId] = useState('')
  const fileRef = useRef()

  useEffect(() => {
    if (!selectedId && activeDatasetId) setSelectedId(activeDatasetId)
    else if (!selectedId && datasets.length) setSelectedId(datasets[0].id)
  }, [activeDatasetId, datasets, selectedId])

  useEffect(() => {
    if (!selectedId) { setPreview(null); setProfile(null); return }
    let cancelled = false
    setPreviewLoading(true)
    Promise.all([api.getPreview(selectedId, 20), api.getProfile(selectedId)])
      .then(([p, pr]) => { if (!cancelled) { setPreview(p); setProfile(pr.profile); } })
      .catch((e) => { if (!cancelled) setUploadError(e.message); })
      .finally(() => { if (!cancelled) setPreviewLoading(false) })
    return () => { cancelled = true }
  }, [selectedId])

  const handleFiles = async (files) => {
    const file = files?.[0]
    if (!file) return
    const ext = file.name.split('.').pop()?.toLowerCase()
    if (!['csv', 'xlsx', 'xls'].includes(ext)) {
      setUploadError('Unsupported file type. Please upload a CSV, XLSX, or XLS file.')
      return
    }
    if (file.size > 20 * 1024 * 1024) {
      setUploadError('File is too large. Maximum size is 20 MB.')
      return
    }
    setUploadError('')
    setUploadSuccess('')
    setUploading(true)
    setProgress(0)
    try {
      const res = await api.uploadDataset(file, setProgress)
      setUploadSuccess(`Uploaded "${res.dataset?.original_filename || file.name}" successfully.`)
      await refreshDatasets()
      if (res.dataset?.id) {
        setSelectedId(res.dataset.id)
        selectDataset(res.dataset.id)
      }
    } catch (e) {
      setUploadError(e.message || 'Upload failed.')
    } finally {
      setUploading(false)
      setProgress(0)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const onDrop = (e) => {
    e.preventDefault(); setDragging(false)
    handleFiles(e.dataTransfer.files)
  }

  const onDelete = async (id) => {
    if (!window.confirm('Delete this dataset? This will also remove its query history.')) return
    try {
      await removeDataset(id)
      if (selectedId === id) { setSelectedId(''); setPreview(null); setProfile(null) }
    } catch (e) { setUploadError(e.message) }
  }

  const selected = datasets.find((d) => d.id === selectedId)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Datasets</h1>
        <p className="text-sm text-ink-muted mt-1">Upload, inspect, and manage the datasets used for analytics.</p>
      </div>

      <div
        className={`panel p-8 border-dashed text-center transition-colors ${dragging ? 'border-accent bg-accent-soft/30' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <div className="w-12 h-12 rounded-xl bg-surface border border-border flex items-center justify-center mx-auto text-ink-muted mb-4">
          <Upload size={22} />
        </div>
        <p className="text-sm font-medium">Drop a CSV or Excel file here</p>
        <p className="text-xs text-ink-muted mt-1">Supported: CSV, XLSX, XLS · Max 20 MB</p>
        <div className="mt-4 flex items-center justify-center gap-3">
          <button className="btn-primary" onClick={() => fileRef.current?.click()} disabled={uploading}>
            {uploading ? <><Spinner size={16} className="text-accent-fg" /> Uploading {progress}%</> : 'Choose file'}
          </button>
        </div>
        <input ref={fileRef} type="file" accept=".csv,.xlsx,.xls" className="hidden" onChange={(e) => handleFiles(e.target.files)} />
        {uploading && (
          <div className="mt-4 max-w-sm mx-auto bg-surface rounded-full h-2 overflow-hidden border border-border">
            <div className="h-full bg-accent transition-all" style={{ width: `${progress}%` }} />
          </div>
        )}
        {uploadError && <div className="mt-4 text-sm text-danger flex items-center justify-center gap-2"><AlertCircle size={16} />{uploadError}</div>}
        {uploadSuccess && <div className="mt-4 text-sm text-success flex items-center justify-center gap-2"><CheckCircle2 size={16} />{uploadSuccess}</div>}
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-4 panel overflow-hidden">
          <div className="px-4 py-3 border-b border-border font-medium text-sm">Your datasets</div>
          {datasetsLoading ? (
            <div className="p-8 flex justify-center"><Spinner /></div>
          ) : datasets.length === 0 ? (
            <div className="p-6 text-sm text-ink-muted text-center">No datasets uploaded yet.</div>
          ) : (
            <div className="divide-y divide-border max-h-[520px] overflow-auto">
              {datasets.map((ds) => (
                <div key={ds.id} className={`p-4 cursor-pointer transition-colors ${selectedId === ds.id ? 'bg-accent-soft/40' : 'hover:bg-surface/60'}`} onClick={() => setSelectedId(ds.id)}>
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="font-medium text-sm truncate">{ds.name}</div>
                      <div className="text-xs text-ink-muted mt-0.5">{ds.row_count?.toLocaleString()} rows · {ds.column_count} cols · {formatBytes(ds.file_size)}</div>
                      <div className="text-xs text-ink-faint mt-0.5">{formatDate(ds.created_at)}</div>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      {activeDatasetId === ds.id ? (
                        <span className="text-[11px] px-2 py-0.5 rounded-full bg-accent-soft text-accent font-medium">Active</span>
                      ) : (
                        <button className="btn-ghost px-2 py-1 text-xs" onClick={(e) => { e.stopPropagation(); selectDataset(ds.id) }}>Set active</button>
                      )}
                      <button className="btn-ghost p-1.5 text-danger" onClick={(e) => { e.stopPropagation(); onDelete(ds.id) }} aria-label="Delete dataset"><Trash2 size={15} /></button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-8 space-y-6">
          {!selected ? (
            <div className="panel"><EmptyState icon={Database} title="No dataset selected" description="Upload a dataset or select one from the list to inspect its structure, quality, and preview." /></div>
          ) : (
            <>
              <div className="panel p-5">
                <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
                  <div>
                    <h2 className="font-semibold text-lg">{selected.name}</h2>
                    <p className="text-sm text-ink-muted">{selected.original_filename}</p>
                  </div>
                  {activeDatasetId !== selected.id && (
                    <button className="btn-secondary" onClick={() => selectDataset(selected.id)}>Set as active dataset</button>
                  )}
                </div>
                {profile && (
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    {[
                      ['Rows', profile.row_count?.toLocaleString()],
                      ['Columns', profile.column_count],
                      ['Missing values', profile.missing_values_total?.toLocaleString()],
                      ['Duplicate rows', profile.duplicate_rows?.toLocaleString()],
                    ].map(([label, value]) => (
                      <div key={label} className="bg-surface rounded-lg p-3 border border-border">
                        <div className="text-xs text-ink-muted">{label}</div>
                        <div className="text-lg font-semibold mt-0.5">{value}</div>
                      </div>
                    ))}
                  </div>
                )}
                {profile && (
                  <div className="mt-4 flex flex-wrap gap-2 text-xs">
                    <span className="px-2.5 py-1 rounded-full bg-surface border border-border text-ink-muted">Numeric: {profile.numeric_columns?.length || 0}</span>
                    <span className="px-2.5 py-1 rounded-full bg-surface border border-border text-ink-muted">Categorical: {profile.categorical_columns?.length || 0}</span>
                    <span className="px-2.5 py-1 rounded-full bg-surface border border-border text-ink-muted">Date: {profile.date_columns?.length || 0}</span>
                  </div>
                )}
              </div>

              <div className="panel p-5">
                <h3 className="font-medium mb-3 flex items-center gap-2"><Eye size={16} /> Data preview</h3>
                {previewLoading ? <div className="py-8 flex justify-center"><Spinner /></div> : <DataTable columns={preview?.columns || []} rows={preview?.rows || []} maxHeight="360px" />}
              </div>

              {profile?.columns?.length > 0 && (
                <div className="panel p-5">
                  <h3 className="font-medium mb-3">Column profile</h3>
                  <div className="overflow-auto border border-border rounded-lg max-h-[360px]">
                    <table className="w-full text-sm min-w-[640px]">
                      <thead className="bg-surface sticky top-0">
                        <tr>
                          {['Column', 'Type', 'Missing', 'Unique', 'Sample'].map((h) => (
                            <th key={h} className="text-left px-3 py-2.5 font-medium text-ink-muted border-b border-border">{h}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {profile.columns.map((c) => (
                          <tr key={c.name} className="border-b border-border last:border-b-0">
                            <td className="px-3 py-2.5 font-medium">{c.name}</td>
                            <td className="px-3 py-2.5"><span className="px-2 py-0.5 rounded-full bg-surface border border-border text-xs text-ink-muted">{c.inferred_type}</span></td>
                            <td className="px-3 py-2.5">{c.missing}</td>
                            <td className="px-3 py-2.5">{c.unique}</td>
                            <td className="px-3 py-2.5 text-ink-muted truncate max-w-[200px]">{(c.sample_values || []).map((v) => v === null ? 'NULL' : String(v)).join(', ')}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
