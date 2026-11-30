import { Link } from 'react-router-dom'
import { Database, MessageSquareText, Upload, History, FileText, ArrowRight, Mic2 } from 'lucide-react'
import { useApp } from '../context/AppContext'
import { formatBytes, formatDate } from '../utils/format'
import EmptyState from '../components/EmptyState'
import Spinner from '../components/Spinner'

export default function Overview() {
  const { datasets, datasetsLoading, history, historyLoading, activeDataset } = useApp()
  const recentDatasets = datasets.slice(0, 5)
  const recentHistory = history.slice(0, 5)

  return (
    <div className="space-y-6">
      <div className="panel p-6 sm:p-8">
        <div className="max-w-3xl">
          <div className="inline-flex items-center gap-2 text-xs font-medium text-accent bg-accent-soft px-2.5 py-1 rounded-full mb-4">
            <Mic2 size={14} /> Voice-first analytics
          </div>
          <h1 className="text-3xl font-semibold tracking-tight">Understand your data by asking.</h1>
          <p className="text-ink-muted mt-3 max-w-2xl">
            VoxAnalytics lets you upload datasets, ask questions in plain language or by voice, and get computed answers with charts and explanations.
          </p>
          <div className="mt-5 flex flex-wrap gap-3">
            <Link to="/datasets" className="btn-primary"><Upload size={16} /> Upload dataset</Link>
            <Link to="/analytics" className="btn-secondary"><MessageSquareText size={16} /> Open analytics</Link>
          </div>
        </div>
      </div>

      <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {[
          { label: 'Datasets', value: datasetsLoading ? '…' : String(datasets.length), icon: Database },
          { label: 'Active dataset', value: activeDataset ? activeDataset.name : 'None selected', icon: Database },
          { label: 'Queries run', value: historyLoading ? '…' : String(history.length), icon: History },
          { label: 'Workspace', value: 'Ready', icon: FileText },
        ].map(({ label, value, icon: Icon }) => (
          <div key={label} className="panel p-4">
            <div className="flex items-center justify-between text-ink-muted mb-2">
              <span className="text-xs font-medium uppercase tracking-wider">{label}</span>
              <Icon size={16} />
            </div>
            <div className="text-lg font-semibold truncate" title={value}>{value}</div>
          </div>
        ))}
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="panel">
          <div className="px-5 py-4 border-b border-border flex items-center justify-between">
            <h2 className="font-medium">Recent datasets</h2>
            <Link to="/datasets" className="text-sm text-accent hover:underline flex items-center gap-1">View all <ArrowRight size={14} /></Link>
          </div>
          {datasetsLoading ? <div className="p-8 flex justify-center"><Spinner /></div> : recentDatasets.length === 0 ? (
            <EmptyState icon={Database} title="No datasets yet" description="Upload a CSV or Excel file to start analyzing your data." action={<Link to="/datasets" className="btn-primary">Upload dataset</Link>} />
          ) : (
            <div className="divide-y divide-border">
              {recentDatasets.map((ds) => (
                <div key={ds.id} className="px-5 py-4 flex items-center justify-between gap-4">
                  <div className="min-w-0">
                    <div className="font-medium text-sm truncate">{ds.name}</div>
                    <div className="text-xs text-ink-muted mt-0.5">{ds.row_count?.toLocaleString()} rows · {ds.column_count} cols · {formatBytes(ds.file_size)}</div>
                  </div>
                  <div className="text-xs text-ink-faint shrink-0">{formatDate(ds.created_at)}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="panel">
          <div className="px-5 py-4 border-b border-border flex items-center justify-between">
            <h2 className="font-medium">Recent queries</h2>
            <Link to="/history" className="text-sm text-accent hover:underline flex items-center gap-1">View all <ArrowRight size={14} /></Link>
          </div>
          {historyLoading ? <div className="p-8 flex justify-center"><Spinner /></div> : recentHistory.length === 0 ? (
            <EmptyState icon={MessageSquareText} title="No queries yet" description="Ask a question in the Analytics workspace to see results here." action={<Link to="/analytics" className="btn-primary">Go to analytics</Link>} />
          ) : (
            <div className="divide-y divide-border">
              {recentHistory.map((h) => (
                <div key={h.id} className="px-5 py-4">
                  <div className="text-sm font-medium line-clamp-1">{h.question}</div>
                  <div className="text-xs text-ink-muted mt-0.5 line-clamp-1">{h.answer || 'No answer'}</div>
                  <div className="text-[11px] text-ink-faint mt-1">{formatDate(h.created_at)}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="panel p-5">
        <h2 className="font-medium mb-3">Quick actions</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {[
            { to: '/datasets', icon: Upload, title: 'Upload data', desc: 'Add a CSV or Excel dataset' },
            { to: '/analytics', icon: MessageSquareText, title: 'Ask a question', desc: 'Query your active dataset' },
            { to: '/history', icon: History, title: 'Review history', desc: 'See previous analyses' },
            { to: '/reports', icon: FileText, title: 'Export report', desc: 'Download results and summaries' },
          ].map(({ to, icon: Icon, title, desc }) => (
            <Link key={to} to={to} className="p-4 rounded-lg border border-border hover:bg-surface transition-colors">
              <Icon size={18} className="text-accent mb-2" />
              <div className="text-sm font-medium">{title}</div>
              <div className="text-xs text-ink-muted mt-0.5">{desc}</div>
            </Link>
          ))}
        </div>
      </div>
    </div>
  )
}
