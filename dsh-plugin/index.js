/**
 * Spatial Memory for DeepSeek Harness.
 *
 * This Host plugin exposes six tools into the shared DSH tool registry and
 * keeps the Python engine behind one long-lived JSON-lines bridge process
 * (bridge.py). The plugin has zero npm dependencies: the engine copy under
 * engine/spatial_memory is pure Python plus pydantic, and bridge.py owns the
 * SQLite snapshot + events.jsonl + memories.jsonl journals.
 *
 * Design notes:
 * - The bridge process is started lazily on the first tool call, so loading
 *   the bundle never stalls when Python is missing. A failed call returns a
 *   readable error instead of taking the plugin loader down.
 * - One undirected edge stores two directional weights (w_ab / w_ba), each
 *   0..10. spatial_memory_relate adds deltas by default and can set exact
 *   values with absolute=true.
 * - Every write is an immutable INTERACT event; retrieval prunes by space
 *   subtree, relation weight, fog of war and optional causality depth.
 * @module @nightvoyage/dsh-spatial-memory
 */
import { spawn, spawnSync } from 'node:child_process'
import { existsSync, mkdirSync } from 'node:fs'
import { homedir } from 'node:os'
import { basename, dirname, isAbsolute, join, resolve } from 'node:path'
import { createInterface } from 'node:readline'
import { fileURLToPath } from 'node:url'

/** Plugin name, shown in Loader diagnostics. */
export const name = 'spatial-memory'

/** This plugin registers tools into the shared registry. */
export const inject = ['tools']

const PLUGIN_DIR = dirname(fileURLToPath(import.meta.url))
const WORLD_RE = /^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$/
const PROBE_SCRIPT =
  'import sys; sys.path.insert(0, sys.argv[1]); import pydantic, spatial_memory; ' +
  'print("OK", sys.version.split()[0], getattr(pydantic, "__version__", "?"))'

const DEFAULTS = {
  enabled: true,
  world: 'main',
  requestTimeoutMs: 60_000,
  startupTimeoutMs: 25_000,
  maxOutputChars: 9000,
  pythonPath: '',
  enginePath: '',
  dataDir: '',
}

/** Contexts already wired, so a double load cannot register every tool twice. */
const APPLIED_CONTEXTS = new WeakSet()

/** Normalise the loader row config into effective settings. */
export function readConfig(config) {
  const source = config !== null && typeof config === 'object' ? config : {}
  const text = (value, fallback) =>
    typeof value === 'string' && value.trim() !== '' ? value.trim() : fallback
  const size = (value, fallback) =>
    Number.isFinite(value) && value > 0 ? value : fallback
  return {
    enabled: source.enabled !== false,
    world: text(source.world, DEFAULTS.world),
    requestTimeoutMs: size(source.requestTimeoutMs, DEFAULTS.requestTimeoutMs),
    startupTimeoutMs: size(source.startupTimeoutMs, DEFAULTS.startupTimeoutMs),
    maxOutputChars: size(source.maxOutputChars, DEFAULTS.maxOutputChars),
    pythonPath: text(source.pythonPath, DEFAULTS.pythonPath),
    enginePath: text(source.enginePath, DEFAULTS.enginePath),
    dataDir: text(source.dataDir, DEFAULTS.dataDir),
  }
}

/** Resolve the per-world data directory, creating it when needed. */
export function resolveDataDir(settings) {
  const explicit = settings.dataDir || process.env.SPATIAL_MEMORY_DATA || ''
  const dshHome = process.env.DSH_HOME || join(homedir(), '.dsh')
  const chosen = explicit !== ''
    ? (isAbsolute(explicit) ? explicit : resolve(process.cwd(), explicit))
    : join(dshHome, 'spatial-memory')
  mkdirSync(chosen, { recursive: true })
  return chosen
}

function looksLikeEngine(dir) {
  return existsSync(join(dir, 'spatial_memory', '__init__.py'))
}

function normaliseEngine(candidate) {
  const target = resolve(candidate)
  if (looksLikeEngine(target)) return target
  if (basename(target) === 'spatial_memory' && existsSync(join(target, '__init__.py'))) {
    return dirname(target)
  }
  return null
}

/** Find the Python package directory that contains spatial_memory/. */
export function resolveEngine(settings) {
  const explicit = settings.enginePath || process.env.SPATIAL_MEMORY_ENGINE || ''
  if (explicit !== '') {
    const found = normaliseEngine(explicit)
    if (found === null) {
      throw new Error(
        'Spatial Memory engine not found at configured path "' + explicit + '" ' +
        '(expected spatial_memory/__init__.py). Fix config.enginePath or SPATIAL_MEMORY_ENGINE.',
      )
    }
    return found
  }
  const candidates = [
    resolve(PLUGIN_DIR, '..', 'src'),
    join(PLUGIN_DIR, 'engine'),
  ]
  for (const candidate of candidates) {
    const found = normaliseEngine(candidate)
    if (found !== null) return found
  }
  throw new Error(
    'Spatial Memory engine is missing: expected engine/spatial_memory/ or a source checkout at ../src. ' +
    'Reinstall the plugin or set config.enginePath.',
  )
}

function probePython(command, prefixArgs, enginePath) {
  const result = spawnSync(command, [...prefixArgs, '-c', PROBE_SCRIPT, enginePath], {
    encoding: 'utf8',
    timeout: 15_000,
    windowsHide: true,
    env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' },
  })
  if (result.error) {
    return { ok: false, reason: String(result.error.code || result.error.message || result.error) }
  }
  if (result.status !== 0) {
    const lines = String(result.stderr || result.stdout || '').trim().split(/\r?\n/).filter(Boolean)
    const last = lines.length > 0 ? lines[lines.length - 1] : ''
    return { ok: false, reason: last !== '' ? last : 'exit ' + String(result.status) }
  }
  const line = String(result.stdout || '').split(/\r?\n/).find((row) => row.startsWith('OK '))
  if (line === undefined) return { ok: false, reason: 'probe printed no OK line' }
  return { ok: true, detail: line }
}

function pythonCandidates(settings) {
  const explicit = settings.pythonPath || process.env.SPATIAL_MEMORY_PYTHON || ''
  if (explicit !== '') {
    return [{ label: explicit, command: explicit, prefixArgs: [] }]
  }
  const repo = resolve(PLUGIN_DIR, '..')
  const list = []
  if (process.platform === 'win32') {
    list.push({ label: 'repo .venv311', command: join(repo, '.venv311', 'Scripts', 'python.exe'), prefixArgs: [] })
    list.push({ label: 'repo .venv', command: join(repo, '.venv', 'Scripts', 'python.exe'), prefixArgs: [] })
    list.push({ label: 'python', command: 'python', prefixArgs: [] })
    list.push({ label: 'py -3', command: 'py', prefixArgs: ['-3'] })
  } else {
    list.push({ label: 'repo .venv311', command: join(repo, '.venv311', 'bin', 'python'), prefixArgs: [] })
    list.push({ label: 'repo .venv', command: join(repo, '.venv', 'bin', 'python'), prefixArgs: [] })
    list.push({ label: 'python3', command: 'python3', prefixArgs: [] })
    list.push({ label: 'python', command: 'python', prefixArgs: [] })
  }
  return list
}

function isExplicitPath(command) {
  return command.includes('/') || command.includes('\\') || isAbsolute(command)
}

/** Find a Python 3 interpreter that can import pydantic and the engine. */
export function resolvePython(settings, enginePath) {
  const candidates = pythonCandidates(settings)
  const failures = []
  for (const candidate of candidates) {
    if (isExplicitPath(candidate.command) && !existsSync(candidate.command)) {
      failures.push(candidate.label + ': not found')
      continue
    }
    const probe = probePython(candidate.command, candidate.prefixArgs, enginePath)
    if (probe.ok) {
      return {
        command: candidate.command,
        prefixArgs: candidate.prefixArgs,
        label: candidate.label,
        detail: probe.detail,
      }
    }
    failures.push(candidate.label + ': ' + probe.reason)
  }
  const configured = settings.pythonPath || process.env.SPATIAL_MEMORY_PYTHON || ''
  const hint = configured !== ''
    ? 'The configured Python interpreter could not import pydantic or spatial_memory. Install pydantic for it or point config.pythonPath / SPATIAL_MEMORY_PYTHON at a working Python 3.'
    : 'Install pydantic (pip install pydantic) in a Python 3 environment, or set config.pythonPath / SPATIAL_MEMORY_PYTHON to an interpreter that has it.'
  throw new Error('Spatial Memory needs a Python 3 environment with pydantic. Tried: ' + failures.join('; ') + '. ' + hint)
}

function abortError() {
  const error = new Error('cancelled')
  error.name = 'AbortError'
  return error
}

function tailOf(text) {
  const trimmed = String(text || '').trim()
  return trimmed === '' ? '' : ' | ' + trimmed.slice(-600)
}

/**
 * One long-lived bridge.py child. Calls are serialised JSON lines and matched
 * back by id; a dead child is restarted by the next call. Lazy by design:
 * constructing the client touches no process and no filesystem.
 */
export class SpatialBridgeClient {
  constructor(settings) {
    this.settings = settings
    this.proc = null
    this.reader = null
    this.pending = new Map()
    this.nextId = 1
    this.ready = false
    this.starting = null
    this.disposed = false
    this.stderrTail = ''
    this.resolved = null
  }

  /** Resolve engine, data directory and Python once; retry after a failure. */
  resolveOnce() {
    if (this.resolved !== null) return this.resolved
    const enginePath = resolveEngine(this.settings)
    const dataDir = resolveDataDir(this.settings)
    const python = resolvePython(this.settings, enginePath)
    const bridgePath = join(PLUGIN_DIR, 'bridge.py')
    if (!existsSync(bridgePath)) {
      throw new Error('Spatial Memory bridge.py is missing next to index.js; reinstall the plugin.')
    }
    this.resolved = { enginePath, dataDir, python, bridgePath }
    return this.resolved
  }

  async ensureReady() {
    if (this.disposed) throw new Error('Spatial Memory bridge is shut down')
    if (this.proc !== null && this.ready) return
    if (this.starting !== null) return this.starting
    this.starting = this.start().finally(() => {
      this.starting = null
    })
    return this.starting
  }

  start() {
    let resolved
    try {
      resolved = this.resolveOnce()
    } catch (error) {
      return Promise.reject(error)
    }
    this.ready = false
    this.stderrTail = ''
    return new Promise((resolveReady, rejectReady) => {
      let settled = false
      const finishOk = () => {
        if (settled) return
        settled = true
        clearTimeout(timer)
        this.ready = true
        resolveReady()
      }
      const finishErr = (error) => {
        if (settled) return
        settled = true
        clearTimeout(timer)
        rejectReady(error)
      }
      const proc = spawn(
        resolved.python.command,
        [...resolved.python.prefixArgs, resolved.bridgePath, '--engine', resolved.enginePath, '--data', resolved.dataDir],
        {
          cwd: resolved.enginePath,
          env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' },
          windowsHide: true,
          stdio: ['pipe', 'pipe', 'pipe'],
        },
      )
      this.proc = proc
      const timer = setTimeout(() => {
        const error = new Error(
          'Spatial Memory bridge did not start within ' +
          String(Math.round(this.settings.startupTimeoutMs / 1000)) + 's' + tailOf(this.stderrTail),
        )
        finishErr(error)
        if (this.proc === proc) {
          this.proc = null
          this.ready = false
        }
        try {
          proc.kill()
        } catch {
          // already gone
        }
      }, this.settings.startupTimeoutMs)
      if (typeof timer.unref === 'function') timer.unref()

      proc.on('error', (error) => {
        finishErr(new Error('Failed to start Python for Spatial Memory: ' + error.message + tailOf(this.stderrTail)))
        this.handleExit(proc, null, null)
      })
      proc.on('exit', (code, signal) => {
        finishErr(new Error(
          'Spatial Memory bridge exited before it was ready (code=' + String(code) +
          ', signal=' + String(signal) + ')' + tailOf(this.stderrTail),
        ))
        this.handleExit(proc, code, signal)
      })
      proc.stderr.on('data', (chunk) => {
        this.stderrTail = (this.stderrTail + String(chunk)).slice(-2000)
      })
      const reader = createInterface({ input: proc.stdout })
      this.reader = reader
      reader.on('line', (line) => {
        const trimmed = line.trim()
        if (trimmed === '') return
        let message
        try {
          message = JSON.parse(trimmed)
        } catch {
          this.stderrTail = (this.stderrTail + ' [protocol] ' + trimmed.slice(0, 200)).slice(-2000)
          return
        }
        if (message !== null && typeof message === 'object' && message.ready === true) {
          finishOk()
          return
        }
        if (message !== null && typeof message === 'object' && message.id !== undefined) {
          this.settle(message)
        }
      })
    })
  }

  settle(message) {
    const entry = this.pending.get(message.id)
    if (entry === undefined) return
    this.pending.delete(message.id)
    clearTimeout(entry.timer)
    entry.cleanup()
    if (message.ok === true) {
      entry.resolve(message.value)
    } else {
      entry.reject(new Error(String(message.error || 'Spatial Memory bridge error')))
    }
  }

  handleExit(proc, code, signal) {
    if (this.proc === proc) {
      this.proc = null
      this.ready = false
    }
    if (this.reader !== null) {
      try {
        this.reader.close()
      } catch {
        // ignore
      }
      this.reader = null
    }
    if (this.pending.size === 0) return
    const error = new Error(
      'Spatial Memory bridge exited (code=' + String(code) + ', signal=' + String(signal) + ')' + tailOf(this.stderrTail),
    )
    for (const [, entry] of this.pending) {
      clearTimeout(entry.timer)
      entry.cleanup()
      entry.reject(error)
    }
    this.pending.clear()
  }

  async request(command, args, signal) {
    await this.ensureReady()
    return new Promise((resolveCall, rejectCall) => {
      if (signal !== undefined && signal.aborted) {
        rejectCall(abortError())
        return
      }
      const proc = this.proc
      if (proc === null || proc.stdin === null || !proc.stdin.writable) {
        rejectCall(new Error('Spatial Memory bridge is not running'))
        return
      }
      const id = this.nextId
      this.nextId += 1
      const onAbort = () => {
        const entry = this.pending.get(id)
        if (entry === undefined) return
        this.pending.delete(id)
        clearTimeout(entry.timer)
        entry.cleanup()
        rejectCall(abortError())
      }
      const cleanup = () => {
        if (signal !== undefined) signal.removeEventListener('abort', onAbort)
      }
      const timer = setTimeout(() => {
        const entry = this.pending.get(id)
        if (entry === undefined) return
        this.pending.delete(id)
        cleanup()
        rejectCall(new Error(
          'Spatial Memory call timed out after ' + String(this.settings.requestTimeoutMs) + 'ms: ' + command,
        ))
      }, this.settings.requestTimeoutMs)
      this.pending.set(id, { resolve: resolveCall, reject: rejectCall, timer, cleanup })
      if (signal !== undefined) signal.addEventListener('abort', onAbort, { once: true })
      try {
        proc.stdin.write(JSON.stringify({ id, command, args: args !== null && typeof args === 'object' ? args : {} }) + '\n')
      } catch (error) {
        const entry = this.pending.get(id)
        if (entry !== undefined) {
          this.pending.delete(id)
          clearTimeout(timer)
          cleanup()
        }
        rejectCall(error)
      }
    })
  }

  dispose() {
    if (this.disposed) return
    this.disposed = true
    const error = new Error('Spatial Memory bridge is shut down')
    for (const [, entry] of this.pending) {
      clearTimeout(entry.timer)
      entry.cleanup()
      entry.reject(error)
    }
    this.pending.clear()
    const proc = this.proc
    this.proc = null
    this.ready = false
    if (this.reader !== null) {
      try {
        this.reader.close()
      } catch {
        // ignore
      }
      this.reader = null
    }
    if (proc !== null) {
      try {
        proc.stdin.end()
      } catch {
        // ignore
      }
      const timer = setTimeout(() => {
        try {
          proc.kill()
        } catch {
          // already gone
        }
      }, 1500)
      if (typeof timer.unref === 'function') timer.unref()
    }
  }
}

/** Build the object-rooted JSON Schema a DSH tool must declare. */
export function parameters(properties) {
  const required = []
  const compiled = {}
  for (const [key, spec] of Object.entries(properties)) {
    const { required: isRequired, ...schema } = spec
    if (isRequired === true) required.push(key)
    compiled[key] = schema
  }
  return { type: 'object', properties: compiled, ...(required.length > 0 ? { required } : {}) }
}

/** Render a result as text; a failed attempt maps to one error line. */
function textOutput(format) {
  return {
    schema: {},
    render: (_args, value) => [{
      type: 'text',
      text: value !== null && typeof value === 'object' && value.ok === false
        ? 'error: ' + value.error
        : format(value),
    }],
  }
}

async function attempt(fn) {
  try {
    return await fn()
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') return { ok: false, error: 'cancelled' }
    return { ok: false, error: error instanceof Error ? error.message : String(error) }
  }
}

function clip(value, max) {
  const text = String(value === undefined || value === null ? '' : value)
  if (text.length <= max) return text
  return text.slice(0, max) + '… [truncated ' + String(text.length - max) + ' chars]'
}

function compact(value) {
  try {
    return JSON.stringify(value)
  } catch {
    return String(value)
  }
}

/* ----------------------------- output formatting ---------------------------- */

function formatStatus(v) {
  return [
    'Spatial Memory v' + String(v.plugin_version || '?') + ' · world "' + String(v.world) + '" · tick ' + String(v.tick),
    'spaces ' + String(v.spaces) + ' · entities ' + String(v.entities) + ' · events ' + String(v.events) +
      ' · memories ' + String(v.memories) + ' active · tombstones ' + String(v.tombstones) + ' · edges ' + String(v.edges),
    'data: ' + String(v.world_dir),
    'engine: ' + String(v.engine_path),
    'python: ' + String(v.python) + ' · plugin data root: ' + String(v.data_dir),
  ].join('\n')
}

function formatRemember(v) {
  const bits = ['space ' + String(v.space), 'owner ' + String(v.owner)]
  if (v.subject !== null && v.subject !== undefined && v.subject !== '') bits.push('subject ' + String(v.subject))
  if (v.relation_kind !== undefined) bits.push('kind ' + String(v.relation_kind))
  if (v.importance !== undefined) bits.push('importance ' + String(v.importance))
  if (v.prominence !== undefined) bits.push('prominence ' + String(v.prominence))
  return 'Remembered ' + String(v.id) + ' (tick ' + String(v.tick) + ', event ' + String(v.event_id) + ')\n' +
    bits.join(' · ') + '\n' + String(v.text)
}

function formatRecall(v) {
  const lines = []
  const queryPart = v.query ? ' · query "' + String(v.query) + '"' : ''
  lines.push('Recall for viewer "' + String(v.viewer) + '" in space "' + String(v.space) + '"' + queryPart)
  if (v.fallback) lines.push('No keyword match; fell back to general scores.')
  const stats = v.stats !== null && typeof v.stats === 'object' ? v.stats : {}
  const keys = [
    'returned', 'total_nodes', 'space_pruned', 'tombstone_filtered', 'fog_filtered',
    'low_weight_filtered', 'low_score_filtered', 'causal_added', 'query_hits',
    'baseline_tokens', 'candidate_tokens', 'returned_tokens', 'token_saving_ratio',
  ]
  const parts = []
  for (const key of keys) {
    if (stats[key] !== undefined && stats[key] !== null) parts.push(key + ' ' + String(stats[key]))
  }
  if (parts.length > 0) lines.push('stats: ' + parts.join(' · '))
  const items = Array.isArray(v.items) ? v.items : []
  if (items.length === 0) {
    lines.push('No memories matched.')
    return lines.join('\n')
  }
  for (let i = 0; i < items.length; i += 1) {
    const item = items[i]
    const meta = []
    if (item.weight !== undefined) meta.push('w ' + String(item.weight))
    if (item.base_score !== undefined && item.base_score !== item.score) meta.push('base ' + String(item.base_score))
    if (item.depth !== undefined && item.depth !== 0) meta.push('depth ' + String(item.depth))
    if (item.matches !== undefined && item.matches !== 0) meta.push('hits ' + String(item.matches))
    if (item.space) meta.push('space ' + String(item.space))
    if (item.owner) meta.push('owner ' + String(item.owner))
    if (item.subject) meta.push('subject ' + String(item.subject))
    if (item.tick !== undefined) meta.push('tick ' + String(item.tick))
    if (item.event_id) meta.push('event ' + String(item.event_id))
    lines.push(String(i + 1) + '. ' + String(item.id) + ' · score ' + String(item.score) +
      (meta.length > 0 ? ' · ' + meta.join(' · ') : ''))
    lines.push('   ' + String(item.text === undefined ? '' : item.text).replace(/\r?\n/g, ' '))
  }
  return lines.join('\n')
}

function formatRelate(v) {
  return [
    'Relation "' + String(v.kind) + '" · ' + String(v.from) + ' ↔ ' + String(v.to) +
      (v.absolute ? ' (absolute)' : ' (delta)'),
    String(v.from) + ' → ' + String(v.to) + ' = ' + String(v.from_to) + ' · ' +
      String(v.to) + ' → ' + String(v.from) + ' = ' + String(v.to_from),
    'tick ' + String(v.tick) + ' · event ' + String(v.event_id),
  ].join('\n')
}

function formatMemoryRow(item) {
  const flag = item.is_tombstone || item.tombstone ? ' [tombstone]' : ''
  const bits = []
  const space = item.space_id !== undefined ? item.space_id : item.space
  const owner = item.owner_id !== undefined ? item.owner_id : item.owner
  const subject = item.subject_id !== undefined ? item.subject_id : item.subject
  if (space) bits.push('space ' + String(space))
  if (owner) bits.push('owner ' + String(owner))
  if (subject) bits.push('subject ' + String(subject))
  if (item.kind) bits.push('kind ' + String(item.kind))
  if (item.tick !== undefined) bits.push('tick ' + String(item.tick))
  if (item.event_id) bits.push('event ' + String(item.event_id))
  if (item.prominence !== undefined) bits.push('prom ' + String(item.prominence))
  if (item.importance !== undefined) bits.push('imp ' + String(item.importance))
  if (item.cause_depth !== undefined && item.cause_depth !== 0) bits.push('depth ' + String(item.cause_depth))
  const text = item.summary !== undefined ? item.summary : (item.text !== undefined ? item.text : '')
  return '- ' + String(item.id) + flag + (bits.length > 0 ? ' · ' + bits.join(' · ') : '') + ': ' + String(text)
}

function formatEventRow(event) {
  const bits = []
  bits.push('tick ' + String(event.tick))
  if (event.action) bits.push(String(event.action))
  if (event.actor) bits.push('actor ' + String(event.actor))
  if (event.target) bits.push('target ' + String(event.target))
  if (Array.isArray(event.cause_ids) && event.cause_ids.length > 0) bits.push('causes ' + event.cause_ids.join(','))
  let line = '- ' + String(event.event_id) + ' · ' + bits.join(' · ')
  if (event.payload && Object.keys(event.payload).length > 0) line += ' · payload ' + compact(event.payload)
  if (event.relations && Object.keys(event.relations).length > 0) line += ' · relations ' + compact(event.relations)
  if (Array.isArray(event.effects) && event.effects.length > 0) line += ' · effects ' + compact(event.effects)
  return line
}

function formatInspect(v) {
  if (v === null || typeof v !== 'object') return String(v)
  const view = String(v.view || 'overview')
  if (view === 'overview') {
    const lines = [
      'Overview · world "' + String(v.world) + '" · tick ' + String(v.tick) + ' · v' + String(v.plugin_version || '?'),
      'spaces ' + String(v.spaces) + ' · entities ' + String(v.entities) + ' · events ' + String(v.events) +
        ' · memories ' + String(v.memories) + ' active · tombstones ' + String(v.tombstones) + ' · edges ' + String(v.edges),
      'data: ' + String(v.data_dir) + ' · engine: ' + String(v.engine_path) + ' · python ' + String(v.python),
    ]
    if (v.last_stats && Object.keys(v.last_stats).length > 0) lines.push('last recall stats: ' + compact(v.last_stats))
    return lines.join('\n')
  }
  if (view === 'spaces') {
    const items = Array.isArray(v.items) ? v.items : []
    if (items.length === 0) return 'No spaces.'
    return ['Spaces (' + String(v.total) + '):'].concat(items.map((sp) => {
      const children = Array.isArray(sp.children) && sp.children.length > 0
        ? ' · children ' + sp.children.join(', ')
        : ''
      return '- ' + String(sp.id) + ' · parent ' + String(sp.parent === null || sp.parent === undefined ? 'none' : sp.parent) + children
    })).join('\n')
  }
  if (view === 'entities') {
    const items = Array.isArray(v.items) ? v.items : []
    if (items.length === 0) return 'No entities.'
    return ['Entities (' + String(v.total) + '):'].concat(items.map((ent) => {
      const bits = ['[' + String(ent.type) + ']', 'space ' + String(ent.space), 'visibility ' + String(ent.visibility)]
      if (ent.state && Object.keys(ent.state).length > 0) bits.push('state ' + compact(ent.state))
      if (ent.attributes && Object.keys(ent.attributes).length > 0) bits.push('attrs ' + compact(ent.attributes))
      if (ent.position) bits.push('pos ' + compact(ent.position))
      return '- ' + String(ent.id) + ' · ' + bits.join(' · ')
    })).join('\n')
  }
  if (view === 'relations') {
    const items = Array.isArray(v.items) ? v.items : []
    if (items.length === 0) return 'No relations.'
    return ['Relations (' + String(v.total) + '):'].concat(items.map((edge) => {
      const parts = []
      for (const [kind, pair] of Object.entries(edge.relations || {})) {
        parts.push(String(kind) + ': ' + String(edge.a) + '→' + String(edge.b) + ' ' + String(pair.ab) +
          ', ' + String(edge.b) + '→' + String(edge.a) + ' ' + String(pair.ba))
      }
      return '- ' + String(edge.a) + ' ↔ ' + String(edge.b) + ' · ' + parts.join(' ; ') +
        ' · updated tick ' + String(edge.updated_tick)
    })).join('\n')
  }
  if (view === 'events') {
    const items = Array.isArray(v.items) ? v.items : []
    if (items.length === 0) return 'No events.'
    return ['Events (' + String(v.total) + ', newest first):'].concat(items.map(formatEventRow)).join('\n')
  }
  if (view === 'memories' || view === 'audit') {
    const items = Array.isArray(v.items) ? v.items : []
    if (items.length === 0) return view === 'audit' ? 'No audit rows.' : 'No memories.'
    return [view === 'audit' ? 'Audit (' + String(v.total) + '):' : 'Memories (' + String(v.total) + ', newest first):']
      .concat(items.map(formatMemoryRow)).join('\n')
  }
  if (view === 'state') {
    return [
      'State at ' + String(v.event && v.event.event_id) + ':',
      'event: ' + compact(v.event),
      'state: ' + compact(v.state),
    ].join('\n')
  }
  return compact(v)
}

function formatForget(v) {
  if (v.already) return 'Memory ' + String(v.id) + ' is already a tombstone; nothing changed.'
  return 'Forgot ' + String(v.id) + ' · tombstone=true · tick event ' + String(v.event_id)
}

/* ------------------------------ tool declarations --------------------------- */

const WORLD = {
  type: 'string',
  description: 'World name (letters, digits, _ or -; default: the configured world, usually "main").',
}

const SPACE_HINT = 'Space path such as "project/alpha" or "people/alice"; nested spaces are created on demand.'

const TOOL_SPECS = [
  {
    name: 'spatial_memory_status',
    description:
      'Check the Spatial Memory plugin: engine and Python paths, world data directory, current tick, and counts of spaces, ' +
      'entities, events, memories, tombstones and weighted edges. Call first when you need to know whether memory exists or why a call failed.',
    parameters: parameters({ world: WORLD }),
    command: 'status',
    format: formatStatus,
  },
  {
    name: 'spatial_memory_remember',
    description:
      'Store a durable memory in the Spatial Memory engine. Each memory is anchored to a new immutable INTERACT event and filed ' +
      'under a space subtree. Use it for facts, user preferences, decisions and events that should survive later sessions. ' +
      'Never store secrets (API keys, passwords): the world directory is plain local files.',
    parameters: parameters({
      text: {
        type: 'string',
        description: 'Memory text to store (1-4000 chars). Make it self-contained: who, what, where, when.',
        required: true,
      },
      world: WORLD,
      owner: {
        type: 'string',
        description: 'Entity that owns the memory (auto-created). Default "me".',
      },
      subject: {
        type: 'string',
        description: 'Optional counterpart entity the memory is about (auto-created). Relation weights between viewer and subject scale its recall score.',
      },
      space: {
        type: 'string',
        description: SPACE_HINT + ' Default "root".',
      },
      importance: {
        type: 'number',
        description: 'Long-term importance 0..1 (default 1). Higher values survive longer before fading.',
        minimum: 0,
        maximum: 1,
      },
      prominence: {
        type: 'number',
        description: 'Current salience 0..1 (default 1). Lower values decay faster.',
        minimum: 0,
        maximum: 1,
      },
      relation_kind: {
        type: 'string',
        description: 'Relation kind whose directional weight scales this memory (default "trust").',
      },
      cause_ids: {
        type: 'array',
        description: 'Optional earlier event ids that causally led to this memory (used by causality_depth recall).',
        items: { type: 'string' },
      },
    }),
    command: 'remember',
    format: formatRemember,
  },
  {
    name: 'spatial_memory_recall',
    description:
      'Retrieve memories for a viewer using the Spatial Memory engine. It prunes by space subtree, asymmetric relation weights ' +
      '(w_ab), fog of war and optional causal depth, then can filter/rank by query keywords. Returns effective scores, weights, ' +
      'and last-recall token-saving stats. Use viewer="me" and space="root" for a broad recall; narrow with space or query.',
    parameters: parameters({
      world: WORLD,
      viewer: {
        type: 'string',
        description: 'Entity whose perspective and directional weights are used. Must exist; default "me".',
      },
      space: {
        type: 'string',
        description: 'Space root whose subtree is searched (default "root" = whole world). Pass a nested path to prune by location.',
      },
      query: {
        type: 'string',
        description: 'Optional keywords to filter and rank results. Chinese bigrams are supported. Falls back to top general scores when no keyword matches.',
      },
      limit: {
        type: 'integer',
        description: 'Maximum memories to return, 1..50 (default 8).',
        minimum: 1,
        maximum: 50,
      },
      min_weight: {
        type: 'number',
        description: 'Only keep memories whose directional weight from the viewer is >= this value (0..10).',
        minimum: 0,
        maximum: 10,
      },
      min_score: {
        type: 'number',
        description: 'Only keep memories with an effective score >= this value (default 0).',
        minimum: 0,
        maximum: 10,
      },
      causality_depth: {
        type: 'integer',
        description: 'Optional causal expansion depth 0..8; adds memories reachable through cause_ids.',
        minimum: 0,
        maximum: 8,
      },
      include_hidden: {
        type: 'boolean',
        description: 'Include memories owned by entities the viewer cannot see (default false).',
      },
      audit_mode: {
        type: 'boolean',
        description: 'Bypass space pruning, relation-weight and fog thresholds for audit (default false).',
      },
      materialize: {
        type: 'boolean',
        description: 'Persist decayed prominence/tick after retrieval (default false).',
      },
      owner: {
        type: 'string',
        description: 'Optional exact-owner filter applied to results.',
      },
      subject: {
        type: 'string',
        description: 'Optional exact-subject filter applied to results.',
      },
    }),
    command: 'recall',
    format: formatRecall,
  },
  {
    name: 'spatial_memory_relate',
    description:
      'Create or update one undirected edge between two entities carrying two independent directed weights (w_ab for from→to and w_ba for ' +
      'to→from), each 0..10. This is how a one-sided feeling (e.g. 9 vs 2) stays internally consistent. Default absolute=false adds deltas ' +
      'with saturation at 0/10; absolute=true sets exact values. At least one of ab/ba is required. Entities and the optional space are auto-created.',
    parameters: parameters({
      world: WORLD,
      from: {
        type: 'string',
        description: 'Source entity id (auto-created).',
        required: true,
      },
      to: {
        type: 'string',
        description: 'Target entity id, different from from (auto-created).',
        required: true,
      },
      kind: {
        type: 'string',
        description: 'Relation kind such as trust, fear or love (letters/_/-; default "trust").',
      },
      ab: {
        type: 'number',
        description: 'from→to weight. Delta range -10..10 when absolute=false; exact range 0..10 when absolute=true.',
      },
      ba: {
        type: 'number',
        description: 'to→from weight, independent of ab. Same range rules.',
      },
      absolute: {
        type: 'boolean',
        description: 'true sets exact weights; false (default) adds deltas with saturation.',
      },
      space: {
        type: 'string',
        description: SPACE_HINT + ' Optional payload label.',
      },
      note: {
        type: 'string',
        description: 'Optional note stored in the event payload.',
      },
    }),
    command: 'relate',
    format: formatRelate,
  },
  {
    name: 'spatial_memory_inspect',
    description:
      'Inspect raw Spatial Memory state. Views: overview (default), spaces, entities, relations, events, memories, audit, state. ' +
      'Use id for one event/memory (or the event id for state), space to filter memories (subtree) or audit (exact), limit 1..100, ' +
      'and include_tombstone to see forgotten memories. Events and memories are newest-first.',
    parameters: parameters({
      world: WORLD,
      view: {
        type: 'string',
        enum: ['overview', 'spaces', 'entities', 'relations', 'events', 'memories', 'audit', 'state'],
        description: 'Which view to inspect (default "overview").',
      },
      id: {
        type: 'string',
        description: 'Event id or memory id to fetch a single row; required for view=state.',
      },
      space: {
        type: 'string',
        description: 'Space filter: memories uses the subtree, audit matches the exact space id.',
      },
      limit: {
        type: 'integer',
        description: 'Maximum rows to return, 1..100 (default 20).',
        minimum: 1,
        maximum: 100,
      },
      include_tombstone: {
        type: 'boolean',
        description: 'Include tombstoned (forgotten) memories (default false).',
      },
    }),
    command: 'inspect',
    format: formatInspect,
  },
  {
    name: 'spatial_memory_forget',
    description:
      'Tombstone a memory by id: it stops appearing in recall but stays in the audit trail and JSONL/SQLite history, and a new INTERACT ' +
      'event records the reason. Repeating on a tombstoned memory is a no-op (already=true). Use audit to confirm the tombstone.',
    parameters: parameters({
      world: WORLD,
      id: {
        type: 'string',
        description: 'Memory id to tombstone, e.g. "m-000001".',
        required: true,
      },
      reason: {
        type: 'string',
        description: 'Why the memory is being forgotten; stored in the event payload.',
      },
    }),
    command: 'forget',
    format: formatForget,
  },
]

export const TOOL_NAMES = TOOL_SPECS.map((spec) => spec.name)

/**
 * Register the six Spatial Memory tools.
 * @param ctx - plugin context, must provide ctx.tools.register
 * @param config - the loader row's config
 */
export function apply(ctx, config) {
  const settings = readConfig(config)
  if (!settings.enabled) return
  if (ctx === null || typeof ctx !== 'object' || ctx.tools === undefined || typeof ctx.tools.register !== 'function') {
    throw new Error('spatial-memory plugin requires ctx.tools.register')
  }
  if (APPLIED_CONTEXTS.has(ctx)) return
  APPLIED_CONTEXTS.add(ctx)

  const client = new SpatialBridgeClient(settings)
  if (typeof ctx.effect === 'function') {
    ctx.effect(() => () => {
      client.dispose()
    })
  } else {
    process.once('exit', () => {
      client.dispose()
    })
  }

  for (const spec of TOOL_SPECS) {
    ctx.tools.register({
      name: spec.name,
      description: spec.description,
      parameters: spec.parameters,
      output: textOutput((value) => clip(spec.format(value), settings.maxOutputChars)),
      execute: (args, exec) => attempt(async () => {
        const input = args !== null && typeof args === 'object' ? { ...args } : {}
        if (input.world === undefined || input.world === null || input.world === '') input.world = settings.world
        if (!WORLD_RE.test(String(input.world))) {
          throw new Error('invalid world name: use letters, digits, _ or - (1-40 chars)')
        }
        return client.request(spec.command, input, exec !== null && isinstanceSignal(exec) ? exec.signal : undefined)
      }),
    })
  }
}

function isinstanceSignal(exec) {
  return exec !== null && typeof exec === 'object' && exec.signal !== undefined
}
