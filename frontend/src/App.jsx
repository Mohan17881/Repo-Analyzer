import { useState, useCallback, useRef } from 'react'
import axios from 'axios'
import ReactMarkdown from 'react-markdown'
import {
  Star, GitFork, Code2, Cpu, Package,
  Terminal, FileCode2, AlertTriangle, RefreshCw,
  Zap, ExternalLink, ArrowRight, Search, ChevronRight
} from 'lucide-react'

// Backend base URL comes from VITE_API_URL (see frontend/.env.example):
// .env.development for `npm run dev`, .env.production for `npm run build`.
// Real environment variables (e.g. set in Netlify) take precedence over files.
const API_BASE = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '')

if (!API_BASE) {
  throw new Error(
    'VITE_API_URL is not configured. Set VITE_API_URL in frontend/.env.development ' +
    '(local development), frontend/.env.production (production builds), or in your ' +
    'hosting provider environment (for example Netlify). See frontend/.env.example.'
  )
}
const EXAMPLE_URL = 'https://github.com/koolkishan/chat-app-react-nodejs'

/* ─────────────────────────────────────────────────────────────────────────────
   SKELETON
───────────────────────────────────────────────────────────────────────────── */
function Skeleton({ h = 'h-4', w = 'w-full', className = '' }) {
  return <div className={`shimmer ${h} ${w} ${className}`} />
}

function LoadingSkeleton() {
  return (
    <div className="space-y-5 mt-10 max-w-3xl mx-auto">
      <div className="bg-white border-3 border-black shadow-[6px_6px_0px_black] p-6 space-y-3">
        <Skeleton h="h-7" w="w-1/2" />
        <Skeleton h="h-4" w="w-full" />
        <Skeleton h="h-4" w="w-4/5" />
        <div className="flex gap-3 pt-1">
          <Skeleton h="h-8" w="w-24" />
          <Skeleton h="h-8" w="w-24" />
          <Skeleton h="h-8" w="w-28" />
        </div>
      </div>
      <div className="bg-white border-3 border-black shadow-[6px_6px_0px_black] p-6 space-y-3">
        <Skeleton h="h-5" w="w-48" />
        <div className="flex gap-2 flex-wrap">
          {[1,2,3,4].map(i => <Skeleton key={i} h="h-7" w="w-20" />)}
        </div>
      </div>
      <div className="bg-white border-3 border-black shadow-[6px_6px_0px_black] p-6 space-y-2">
        <Skeleton h="h-5" w="w-40" />
        {[1,2,3,4,5,6].map(i => (
          <Skeleton key={i} h="h-4" w={i % 3 === 0 ? 'w-3/4' : 'w-full'} />
        ))}
      </div>
    </div>
  )
}

/* ─────────────────────────────────────────────────────────────────────────────
   RATE LIMIT DOTS
───────────────────────────────────────────────────────────────────────────── */
function RateDots({ remaining, total }) {
  const color =
    remaining === 0 ? 'bg-[#FF6B6B]' :
    remaining === 1 ? 'bg-orange-400' :
    'bg-[#FFE600]'
  return (
    <div className="flex items-center gap-2 font-mono text-xs font-bold">
      <span className="uppercase tracking-wide text-gray-500">REQUESTS</span>
      <div className="flex gap-1">
        {Array.from({ length: total }).map((_, i) => (
          <div
            key={i}
            className={`w-4 h-4 border-2 border-black ${i < remaining ? color : 'bg-white'}`}
          />
        ))}
      </div>
      <span className="font-bold">{remaining}/{total}</span>
    </div>
  )
}

/* ─────────────────────────────────────────────────────────────────────────────
   SECTION HEADING
───────────────────────────────────────────────────────────────────────────── */
function SectionHead({ icon: Icon, label, badge, badgeColor = 'bg-[#FFE600]' }) {
  return (
    <div className="flex items-center gap-3 mb-5">
      <div className="bg-[#FFE600] border-2 border-black p-1.5 shadow-[2px_2px_0px_black]">
        <Icon size={16} strokeWidth={2.5} />
      </div>
      <h3 className="text-sm font-bold uppercase tracking-wider">{label}</h3>
      {badge && (
        <span className={`font-mono text-[0.65rem] font-bold tracking-[0.08em] uppercase border-2 border-black px-[10px] py-[3px] ${badgeColor}`}>{badge}</span>
      )}
    </div>
  )
}

/* ─────────────────────────────────────────────────────────────────────────────
   REPO CARD
───────────────────────────────────────────────────────────────────────────── */
function RepoCard({ repo, remaining, total }) {
  return (
    <div className="bg-white border-3 border-black shadow-[6px_6px_0px_black] p-6">
      <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="font-mono text-[0.65rem] font-bold tracking-[0.08em] uppercase border-2 border-black px-[10px] py-[3px] bg-[#C4B5FD] text-xs">REPO</span>
          </div>
          <h2 className="text-2xl font-bold uppercase tracking-tight leading-none">
            {repo.name}
          </h2>
          <p className="font-mono text-xs text-gray-500 mt-1">{repo.full_name}</p>
        </div>
        <div className="flex flex-col items-end gap-3">
          <a
            href={repo.html_url}
            target="_blank"
            rel="noreferrer"
            className="font-grotesk font-bold border-2 border-black shadow-[4px_4px_0px_#FFE600] cursor-pointer transition-all hover:-translate-y-[2px] hover:-translate-x-[2px] hover:shadow-[6px_6px_0px_#FFE600] active:translate-y-[2px] active:translate-x-[2px] active:shadow-[2px_2px_0px_#FFE600] inline-flex items-center gap-[6px] bg-black color-[#FFE600] text-[#FFE600] px-4 py-2 text-xs font-mono"
          >
            <ExternalLink size={13} />
            OPEN REPO
          </a>
          {remaining !== undefined && (
            <RateDots remaining={remaining} total={total} />
          )}
        </div>
      </div>

      {repo.description && (
        <p className="font-mono text-sm border-l-4 border-[#FFE600] pl-3 py-1 mb-4 text-gray-700">
          {repo.description}
        </p>
      )}

      <div className="flex flex-wrap gap-3">
        <div className="font-mono text-[0.65rem] font-bold tracking-[0.08em] uppercase border-2 border-black px-[10px] py-[3px] bg-[#FFE600] flex items-center gap-1.5">
          <Star size={12} />
          {repo.stars?.toLocaleString()} STARS
        </div>
        <div className="font-mono text-[0.65rem] font-bold tracking-[0.08em] uppercase border-2 border-black px-[10px] py-[3px] bg-white flex items-center gap-1.5">
          <GitFork size={12} />
          {repo.forks?.toLocaleString()} FORKS
        </div>
        {repo.language && (
          <div className="font-mono text-[0.65rem] font-bold tracking-[0.08em] uppercase border-2 border-black px-[10px] py-[3px] bg-black text-[#FFE600] flex items-center gap-1.5">
            <Code2 size={12} />
            {repo.language}
          </div>
        )}
        <div className="font-mono text-[0.65rem] font-bold tracking-[0.08em] uppercase border-2 border-black px-[10px] py-[3px] bg-white flex items-center gap-1.5">
          <ChevronRight size={12} />
          {repo.default_branch}
        </div>
      </div>
    </div>
  )
}

/* ─────────────────────────────────────────────────────────────────────────────
   TECH STACK
───────────────────────────────────────────────────────────────────────────── */
const COL_COLORS = ['bg-[#FFE600]', 'bg-[#FF6B6B]', 'bg-[#C4B5FD]']

function StackBadge({ label, color = 'bg-[#FFE600]' }) {
  return <span className={`font-mono text-[0.65rem] font-bold tracking-[0.08em] uppercase border-2 border-black px-[10px] py-[3px] ${color} text-xs`}>{label}</span>
}

function TechStack({ detected }) {
  return (
    <div className="bg-white border-3 border-black shadow-[6px_6px_0px_black] p-6">
      <SectionHead icon={Cpu} label="DETECTED TECH STACK" />

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-4">
        {[
          { title: 'LANGUAGES',  items: detected.languages,  col: 0 },
          { title: 'FRAMEWORKS', items: detected.frameworks, col: 1 },
          { title: 'MANIFESTS',  items: detected.manifests,  col: 2 },
        ].map(({ title, items, col }) => (
          <div key={title} className={`border-2 border-black p-3 ${COL_COLORS[col]} shadow-[2px_2px_0px_black]`}>
            <p className="text-xs font-bold uppercase tracking-wider border-b-2 border-black pb-1 mb-2">
              {title}
            </p>
            <div className="flex flex-wrap gap-1.5">
              {items.length > 0
                ? items.map((item, i) => (
                    <StackBadge key={i} label={item} color="bg-white" />
                  ))
                : <span className="text-xs font-mono opacity-60 bg-white border-2 border-black px-2 py-0.5">none detected</span>
              }
            </div>
          </div>
        ))}
      </div>

      {detected.package_manager && (
        <div className="flex items-center gap-2 text-sm font-mono mt-6">
          <Package size={14} />
          <span className="font-bold uppercase text-xs tracking-wider">PKG MANAGER:</span>
          <span className="font-mono text-[0.65rem] font-bold tracking-[0.08em] uppercase border-2 border-black px-[10px] py-[3px] bg-[#FFE600] text-xs">{detected.package_manager}</span>
        </div>
      )}
    </div>
  )
}

/* ─────────────────────────────────────────────────────────────────────────────
   RUN LOCALLY
───────────────────────────────────────────────────────────────────────────── */
function RunLocally({ steps }) {
  const [copied, setCopied] = useState(null)

  const copy = useCallback(async (text, i) => {
    await navigator.clipboard.writeText(text).catch(() => {})
    setCopied(i)
    setTimeout(() => setCopied(null), 2000)
  }, [])

  return (
    <div className="bg-white border-3 border-black shadow-[6px_6px_0px_black] p-6">
      <SectionHead icon={Terminal} label="HOW TO RUN LOCALLY" />
      <ol className="space-y-2">
        {steps.map((step, i) => (
          <li key={i} className="flex gap-3 items-stretch">
            <div className="font-mono text-[0.65rem] font-bold tracking-[0.08em] uppercase border-2 border-black px-[10px] py-[3px] bg-black text-[#FFE600] w-8 shrink-0 flex items-center justify-center text-xs">
              {String(i + 1).padStart(2, '0')}
            </div>
            <div className="flex-1 bg-[#111] text-[#FFE600] border-2 border-black px-3 py-2 font-mono text-xs flex items-center justify-between gap-2 group shadow-[2px_2px_0px_black]">
              <code className="flex-1 break-all">{step}</code>
              <button
                onClick={() => copy(step, i)}
                className="shrink-0 opacity-0 group-hover:opacity-100 transition-opacity text-[#FFE600] border border-[#FFE600] px-2 py-0.5 text-xs font-bold hover:bg-[#FFE600] hover:text-black"
              >
                {copied === i ? 'OK!' : 'COPY'}
              </button>
            </div>
          </li>
        ))}
      </ol>
    </div>
  )
}

/* ─────────────────────────────────────────────────────────────────────────────
   FOLDER STRUCTURE
───────────────────────────────────────────────────────────────────────────── */
function FolderTree({ paths }) {
  const [expanded, setExpanded] = useState(false)
  const display = expanded ? paths : paths.slice(0, 35)

  return (
    <div className="bg-white border-3 border-black shadow-[6px_6px_0px_black] p-6">
      <SectionHead
        icon={FileCode2}
        label="FOLDER STRUCTURE"
        badge={`${paths.length} FILES`}
        badgeColor="bg-[#C4B5FD]"
      />

      <div className="bg-[#111] text-[#FFE600] border-2 border-black p-4 font-mono text-xs overflow-x-auto max-h-72 overflow-y-auto leading-6 shadow-[4px_4px_0px_black]">
        {display.map((p, i) => {
          const depth = (p.match(/\//g) || []).length
          const name = p.split('/').pop()
          const isDir = !name.includes('.')
          return (
            <div key={i} style={{ paddingLeft: `${depth * 14}px` }}>
              <span className="opacity-30 mr-1 select-none">{depth > 0 ? '└─' : ''}</span>
              <span className={isDir ? 'text-[#C4B5FD] font-bold' : 'text-green-400'}>
                {isDir ? '▸ ' : '  '}{name}
              </span>
            </div>
          )
        })}
        {!expanded && paths.length > 35 && (
          <div className="text-gray-400 mt-2 opacity-70">
            ... and {paths.length - 35} more files
          </div>
        )}
      </div>

      {paths.length > 35 && (
        <button
          onClick={() => setExpanded(!expanded)}
          className="font-grotesk font-bold border-2 border-black shadow-[4px_4px_0px_black] cursor-pointer transition-all hover:-translate-y-[2px] hover:-translate-x-[2px] hover:shadow-[6px_6px_0px_black] active:translate-y-[2px] active:translate-x-[2px] active:shadow-[2px_2px_0px_black] inline-flex items-center gap-[6px] bg-[#FFE600] mt-4 px-4 py-1.5 text-xs font-mono font-bold uppercase"
        >
          {expanded ? '▲ COLLAPSE' : `▼ SHOW ALL ${paths.length} FILES`}
        </button>
      )}
    </div>
  )
}

/* ─────────────────────────────────────────────────────────────────────────────
   AI REPORT
───────────────────────────────────────────────────────────────────────────── */
function AIReport({ report }) {
  return (
    <div className="bg-white border-3 border-black shadow-[6px_6px_0px_black] p-6">
      <SectionHead
        icon={Zap}
        label="AI CODEBASE DOSSIER"
        badge="GROQ · llama-3.1"
        badgeColor="bg-[#C4B5FD]"
      />
      <div className="border-2 border-black bg-white p-5 report-prose max-h-[640px] overflow-y-auto shadow-[4px_4px_0px_black]">
        <ReactMarkdown>{report}</ReactMarkdown>
      </div>
    </div>
  )
}

/* ─────────────────────────────────────────────────────────────────────────────
   NOTES
───────────────────────────────────────────────────────────────────────────── */
function Notes({ notes }) {
  if (!notes?.length) return null
  return (
    <div className="bg-[#FFE600] border-3 border-black shadow-[6px_6px_0px_black] p-4">
      <p className="font-bold text-xs uppercase tracking-wider flex items-center gap-2 mb-2">
        <AlertTriangle size={14} /> ANALYSIS NOTES
      </p>
      <ul className="space-y-1">
        {notes.map((n, i) => (
          <li key={i} className="font-mono text-xs">• {n}</li>
        ))}
      </ul>
    </div>
  )
}

/* ─────────────────────────────────────────────────────────────────────────────
   MAIN APP
───────────────────────────────────────────────────────────────────────────── */
export default function App() {
  const [url, setUrl]           = useState('')
  const [loading, setLoading]   = useState(false)
  const [result, setResult]     = useState(null)
  const [error, setError]       = useState(null)
  const inputRef                = useRef(null)

  /* ── analyze ──────────────────────────────────────────────────────────── */
  const analyze = async (targetUrl) => {
    const finalUrl = (targetUrl || url).trim()
    if (!finalUrl) return
    setUrl(finalUrl)
    setLoading(true)
    setError(null)
    setResult(null)

    try {
      const { data } = await axios.post(`${API_BASE}/analyze`, { url: finalUrl }, {
        timeout: 90000,
      })
      setResult(data)
    } catch (err) {
      if (err.response?.status === 429) {
        const detail = err.response.data?.detail || {}
        setError({
          type: 'rate_limit',
          retry_after: detail.retry_after_seconds || 3600,
        })
      } else if (err.response?.status === 404) {
        setError({ type: 'not_found' })
      } else if (err.code === 'ECONNABORTED') {
        setError({ type: 'timeout' })
      } else {
        setError({
          type: 'generic',
          message: err.response?.data?.detail || err.message || 'Unknown error',
        })
      }
    } finally {
      setLoading(false)
    }
  }

  const handleKey = (e) => {
    if (e.key === 'Enter') analyze()
  }

  const fmtSeconds = (s) => {
    const m = Math.floor(s / 60)
    return m > 0 ? `${m}m ${s % 60}s` : `${s}s`
  }

  /* ── render ───────────────────────────────────────────────────────────── */
  return (
    <div className="min-h-screen" style={{ fontFamily: "'Space Grotesk', sans-serif" }}>

      {/* ════════════════════════════════════════════ HEADER */}
      <header className="px-4 sm:px-6 py-4 sm:py-6 flex flex-wrap items-center justify-between gap-4 max-w-5xl mx-auto">
        {/* Logo */}
        <div className="flex items-center gap-2">
          <div
            className="bg-[#FFE600] border-2 border-black p-1 shadow-[2px_2px_0px_black]"
          >
            <ArrowRight size={16} sm:size={20} strokeWidth={3} className="-rotate-45" />
          </div>
          <span className="font-black text-lg sm:text-xl uppercase tracking-tight ml-1">REPO ANALYZER</span>
        </div>

        {/* Docs button */}
        <a
          href={`${API_BASE}/docs`}
          target="_blank"
          rel="noreferrer"
          className="font-grotesk font-bold border-2 border-black shadow-[4px_4px_0px_black] cursor-pointer transition-all hover:-translate-y-[2px] hover:-translate-x-[2px] hover:shadow-[6px_6px_0px_black] active:translate-y-[2px] active:translate-x-[2px] active:shadow-[2px_2px_0px_black] inline-flex items-center gap-[6px] bg-white px-4 sm:px-5 py-1.5 sm:py-2 text-xs sm:text-sm"
        >
          <ExternalLink size={14} />
          DOCS
        </a>
      </header>

      {/* ════════════════════════════════════════════ HERO */}
      <main>
        <section className="max-w-4xl mx-auto px-4 sm:px-6 pt-10 sm:pt-16 pb-8 sm:pb-12 text-center">

          {/* Pill badge */}
          <div className="inline-block mb-8 sm:mb-10 -rotate-1">
            <span className="border-2 border-black bg-[#C4B5FD] font-mono text-[10px] sm:text-xs tracking-[0.05em] px-3 sm:px-4 py-1.5 sm:py-2 font-bold shadow-[2px_2px_0px_black]">
              ✦ AI-GENERATED REPOSITORY DOSSIER
            </span>
          </div>

          {/* Main heading */}
          <h1
            className="text-4xl sm:text-5xl md:text-7xl font-black uppercase leading-[1.1] tracking-tighter mb-6 sm:mb-8"
            style={{ letterSpacing: '-0.02em' }}
          >
            KNOW ANY REPOSITORY<br />
            IN{' '}
            <span
              className="inline-block bg-[#FF6B6B] border-[3px] border-black px-2 sm:px-4 rotate-2 shadow-[3px_3px_0px_black] sm:shadow-[4px_4px_0px_black] ml-1 sm:ml-2 mt-2 sm:mt-0"
            >
              SECONDS.
            </span>
          </h1>

          {/* Sub-text */}
          <p className="font-mono text-xs sm:text-[0.85rem] text-gray-600 max-w-2xl mx-auto mb-8 sm:mb-12 leading-relaxed px-2">
            Paste a public GitHub URL — get the stack, the structure, and how to run it, written up like a proper briefing.
          </p>

          {/* ── Terminal Input Bar ── */}
          <div
            className="bg-white flex flex-col sm:flex-row items-stretch sm:items-center gap-0 mb-6 max-w-3xl mx-auto"
            style={{
              border: '3px solid #000',
              boxShadow: '6px 6px 0px 0px #000',
            }}
          >
            <div className="flex items-center flex-1 w-full border-b-2 sm:border-b-0 border-black sm:border-none">
              {/* Prompt prefix */}
              <div className="pl-4 sm:pl-5 pr-2 sm:pr-3 py-4 sm:py-5 font-mono text-sm sm:text-base font-bold shrink-0 select-none whitespace-nowrap text-black">
                $ analyze
              </div>

              {/* Actual input */}
              <div className="flex-1 flex items-center relative overflow-hidden">
                 <input
                  ref={inputRef}
                  id="repo-url"
                  type="url"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  onKeyDown={handleKey}
                  placeholder="paste-github-url"
                  className="font-mono text-sm sm:text-base outline-none border-none bg-transparent color-black w-full py-4 sm:py-5 placeholder:text-gray-400 min-w-0"
                  disabled={loading}
                  autoComplete="off"
                  spellCheck={false}
                />
                {/* Blinking cursor */}
                {!url && !loading && <span className="cursor-blink absolute left-[150px] sm:left-[165px] top-[16px] sm:top-[18px] hidden md:inline-block" />}
              </div>
            </div>

            {/* RUN button */}
            <button
              id="analyze-btn"
              onClick={() => analyze()}
              disabled={loading || !url.trim()}
              className="font-grotesk font-bold border-2 border-black cursor-pointer transition-all hover:-translate-y-[2px] hover:-translate-x-[2px] hover:shadow-[4px_4px_0px_black] active:translate-y-[2px] active:translate-x-[2px] active:shadow-[2px_2px_0px_black] inline-flex items-center justify-center gap-[6px] bg-[#FFE600] m-2 px-6 sm:px-8 py-3 text-sm disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none"
              style={{
                boxShadow: loading ? '2px 2px 0px #000' : '4px 4px 0px #000',
              }}
            >
              {loading ? (
                <RefreshCw size={16} className="animate-spin" />
              ) : (
                <>
                  <Search size={16} />
                  RUN
                </>
              )}
            </button>
          </div>

          {/* Example link */}
          <button
            onClick={() => analyze(EXAMPLE_URL)}
            disabled={loading}
            className="font-mono text-xs sm:text-[0.8rem] text-gray-500 hover:text-black transition-colors underline decoration-dashed underline-offset-4 disabled:opacity-40"
          >
            try an example repo →
          </button>
        </section>

        {/* ════════════════════════════════════════════ LOADING */}
        {loading && (
          <div className="max-w-3xl mx-auto px-4 sm:px-6">
            <div className="bg-white border-3 border-black shadow-[6px_6px_0px_black] p-4 mb-6 flex flex-col sm:flex-row items-center gap-3 text-center sm:text-left">
              <RefreshCw size={16} className="animate-spin text-[#FF6B6B]" strokeWidth={2.5} />
              <span className="font-mono text-[10px] sm:text-xs font-bold uppercase tracking-wider text-gray-600">
                CRAWLING REPOSITORY — ANALYZING STACK — GENERATING DOSSIER…
              </span>
            </div>
            <LoadingSkeleton />
          </div>
        )}

        {/* ════════════════════════════════════════════ ERROR */}
        {error && !loading && (
          <div className="max-w-3xl mx-auto px-4 sm:px-6 mb-12">
            <div
              className="bg-[#FF6B6B] border-3 border-black p-4 sm:p-6"
              style={{ border: '3px solid #000', boxShadow: '6px 6px 0px #000' }}
            >
              <div className="flex flex-col sm:flex-row items-start sm:items-center gap-3 sm:gap-4">
                <AlertTriangle size={24} strokeWidth={2.5} className="shrink-0" />
                <div>
                  <p className="font-black text-lg sm:text-xl uppercase mb-1 sm:mb-2 tracking-wide">
                    {error.type === 'rate_limit' && 'RATE LIMIT EXCEEDED'}
                    {error.type === 'not_found'  && 'REPOSITORY NOT FOUND'}
                    {error.type === 'timeout'    && 'REQUEST TIMED OUT'}
                    {error.type === 'generic'    && 'SOMETHING WENT WRONG'}
                  </p>
                  <p className="font-mono text-xs sm:text-sm opacity-90 leading-relaxed">
                    {error.type === 'rate_limit' &&
                      `You've used all requests. Try again in ${fmtSeconds(error.retry_after)}.`}
                    {error.type === 'not_found'  && 'Check the URL — repo must be public and spelled correctly.'}
                    {error.type === 'timeout'    && 'The repository is too large or API is slow. Try again.'}
                    {error.type === 'generic'    && (error.message || 'Unknown error occurred.')}
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ════════════════════════════════════════════ RESULTS */}
        {result && !loading && (
          <div className="max-w-3xl mx-auto px-4 sm:px-6 pb-20 space-y-6 sm:space-y-8 mt-2 sm:mt-4">

            {/* Separator */}
            <div className="flex items-center gap-3 sm:gap-4 py-2 sm:py-4 opacity-50">
              <div className="flex-1 border-t-2 border-dashed border-black" />
              <span className="font-mono text-[10px] sm:text-[0.65rem] font-bold uppercase text-black tracking-[0.2em] whitespace-nowrap">
                DOSSIER READY
              </span>
              <div className="flex-1 border-t-2 border-dashed border-black" />
            </div>

            {/* Repo card (includes rate dots) */}
            <RepoCard
              repo={result.repo}
              remaining={result.remaining_requests}
              total={result.rate_limit}
            />

            {/* Tech stack */}
            <TechStack detected={result.detected} />

            {/* Run locally */}
            {result.run_locally?.length > 0 && <RunLocally steps={result.run_locally} />}

            {/* Folder structure */}
            {result.folder_structure?.length > 0 && <FolderTree paths={result.folder_structure} />}

            {/* AI Report */}
            {result.ai_report && <AIReport report={result.ai_report} />}

            {/* Notes */}
            <Notes notes={result.notes} />

            {/* Footer stamp */}
            <div className="font-mono text-[10px] sm:text-xs text-gray-500 text-center pt-6 sm:pt-8 border-t-2 border-dashed border-black opacity-60">
              ANALYZED {result.contents?.length} FILES · GROQ LLM + GITHUB API
            </div>
          </div>
        )}
      </main>

      {/* ════════════════════════════════════════════ FOOTER */}
      <footer className="border-t-3 border-black bg-white mt-12 sm:mt-20">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-6 sm:py-8 flex flex-col md:flex-row items-center justify-between gap-6">
          {/* Brand */}
          <div className="flex items-center gap-2">
            <div className="bg-[#FFE600] border-2 border-black p-1 shadow-[2px_2px_0px_black]">
              <ArrowRight size={14} strokeWidth={3} className="-rotate-45" />
            </div>
            <span className="font-black text-xs sm:text-sm uppercase">REPO ANALYZER</span>
          </div>

          {/* Creator info */}
          <div className="font-mono text-[10px] sm:text-xs text-black text-center border-2 border-black px-3 sm:px-4 py-2 shadow-[2px_2px_0px_black] bg-[#FFFBF2] flex flex-wrap justify-center items-center gap-y-2">
            <span className="font-bold mr-2 uppercase tracking-wider text-[8px] sm:text-[10px]">CREATED BY</span>
            <span className="font-bold text-[10px] sm:text-sm bg-black text-[#FFE600] px-1.5 sm:px-2 py-0.5 mr-2">MOHAN</span>
            <div className="flex items-center">
              <a
                href="https://github.com/Mohan17881"
                target="_blank"
                rel="noreferrer"
                className="underline hover:bg-black hover:text-[#FFE600] transition-colors px-1"
              >
                GitHub
              </a>
              <span className="mx-1 sm:mx-1.5 opacity-40">·</span>
              <a
                href="https://www.linkedin.com/in/mohana-krishna-doddi-620108379/"
                target="_blank"
                rel="noreferrer"
                className="underline hover:bg-black hover:text-[#FFE600] transition-colors px-1"
              >
                LinkedIn
              </a>
            </div>
          </div>

          {/* Tech stack note */}
          <div className="font-mono text-[8px] sm:text-[0.65rem] font-bold uppercase tracking-widest text-gray-500">
            FastAPI · React · Groq
          </div>
        </div>
      </footer>
    </div>
  )
}
