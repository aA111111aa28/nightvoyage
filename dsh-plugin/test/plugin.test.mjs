import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import * as plugin from '../index.js'

function makeCtx() {
  const tools = new Map()
  const disposers = []
  const ctx = {
    tools: {
      register(def) {
        if (tools.has(def.name)) throw new Error('duplicate tool ' + def.name)
        tools.set(def.name, def)
      },
    },
    effect(factory) {
      const dispose = factory()
      if (typeof dispose === 'function') disposers.push(dispose)
      return dispose
    },
  }
  return {
    ctx,
    tools,
    dispose() {
      while (disposers.length > 0) disposers.pop()()
    },
  }
}

const call = (tools, name, args, exec) => tools.get(name).execute(args, exec)
const render = (tools, name, value) => tools.get(name).output.render({}, value)[0].text
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const cleanDir = (dir) => rmSync(dir, { recursive: true, force: true, maxRetries: 30, retryDelay: 100 })

test('manifest registers six tools with object-rooted schemas', () => {
  const harness = makeCtx()
  try {
    plugin.apply(harness.ctx, { enabled: true })
    assert.deepEqual([...harness.tools.keys()].sort(), [...plugin.TOOL_NAMES].sort())
    assert.equal(harness.tools.size, 6)
    for (const def of harness.tools.values()) {
      assert.equal(def.parameters.type, 'object')
      assert.ok(def.description.length > 60)
      assert.equal(def.output.schema && typeof def.output.schema, 'object')
      assert.equal(typeof def.output.render, 'function')
      assert.equal(typeof def.execute, 'function')
    }
    assert.deepEqual(harness.tools.get('spatial_memory_remember').parameters.required, ['text'])
    assert.deepEqual(harness.tools.get('spatial_memory_relate').parameters.required, ['from', 'to'])
    assert.deepEqual(harness.tools.get('spatial_memory_forget').parameters.required, ['id'])
    assert.equal(harness.tools.get('spatial_memory_status').parameters.required, undefined)
    // A second apply on the same context must not double-register or throw.
    plugin.apply(harness.ctx, { enabled: true })
    assert.equal(harness.tools.size, 6)
    // The loader row's default world is what a call omitting world uses.
    assert.equal(plugin.readConfig({ world: '  work  ' }).world, 'work')
    assert.equal(plugin.readConfig({}).world, 'main')
    assert.equal(plugin.readConfig({ enabled: false }).enabled, false)
  } finally {
    harness.dispose()
  }
})

test('disabled config registers nothing', () => {
  const harness = makeCtx()
  try {
    plugin.apply(harness.ctx, { enabled: false })
    assert.equal(harness.tools.size, 0)
  } finally {
    harness.dispose()
  }
})

test('error results render as one error line', () => {
  const harness = makeCtx()
  try {
    plugin.apply(harness.ctx, { enabled: true })
    const def = harness.tools.get('spatial_memory_recall')
    assert.equal(def.output.render({}, { ok: false, error: 'boom' })[0].text, 'error: boom')
  } finally {
    harness.dispose()
  }
})

test('six tools work end to end against the Python bridge', async (t) => {
  const dataDir = mkdtempSync(join(tmpdir(), 'spatial-memory-plugin-'))
  const config = { enabled: true, dataDir }
  const settings = plugin.readConfig(config)
  try {
    plugin.resolvePython(settings, plugin.resolveEngine(settings))
  } catch (error) {
    cleanDir(dataDir)
    t.skip('No Python 3 with pydantic available: ' + error.message)
    return
  }
  let harness = makeCtx()
  try {
    plugin.apply(harness.ctx, config)
    const { tools } = harness

    const status = await call(tools, 'spatial_memory_status', {})
    assert.equal(status.world, 'main')
    assert.equal(status.tick, 0)
    assert.equal(status.spaces, 1)
    assert.equal(status.entities, 1)
    assert.match(render(tools, 'spatial_memory_status', status), /Spatial Memory v1\.0\.0 · world "main" · tick 0/)

    const first = await call(tools, 'spatial_memory_remember', {
      text: 'Alice 喜欢在雨夜喝红茶',
      subject: 'alice',
      space: 'people/alice',
      importance: 0.9,
      prominence: 0.8,
    })
    assert.equal(first.id, 'm-000001')
    assert.equal(first.tick, 1)
    assert.equal(first.space, 'people/alice')
    assert.equal(first.subject, 'alice')
    assert.match(render(tools, 'spatial_memory_remember', first), /Remembered m-000001 \(tick 1, event interact-00001\)/)

    const second = await call(tools, 'spatial_memory_remember', {
      text: '项目截止日期是周五',
      space: 'project/alpha',
    })
    assert.equal(second.id, 'm-000002')
    assert.equal(second.tick, 2)

    const recall1 = await call(tools, 'spatial_memory_recall', { query: '红茶', space: 'root' })
    assert.equal(recall1.items.length, 1)
    assert.equal(recall1.items[0].id, 'm-000001')
    assert.equal(recall1.items[0].weight, 0)
    assert.equal(recall1.fallback, false)
    assert.match(render(tools, 'spatial_memory_recall', recall1), /1\. m-000001 · score/)

    const spaceScoped = await call(tools, 'spatial_memory_recall', { query: '红茶', space: 'people' })
    assert.equal(spaceScoped.items.length, 1)
    assert.equal(spaceScoped.stats.space_pruned, 1)
    const alphaOnly = await call(tools, 'spatial_memory_recall', { space: 'project' })
    assert.deepEqual(alphaOnly.items.map((item) => item.id), ['m-000002'])

    const related = await call(tools, 'spatial_memory_relate', {
      from: 'me',
      to: 'alice',
      kind: 'trust',
      ab: 9,
      ba: 3,
      absolute: true,
    })
    assert.equal(related.from_to, 9)
    assert.equal(related.to_from, 3)
    assert.equal(related.tick, 3)
    assert.match(render(tools, 'spatial_memory_relate', related), /me → alice = 9 · alice → me = 3/)

    const recallWeighted = await call(tools, 'spatial_memory_recall', { query: '红茶', space: 'people/alice' })
    assert.equal(recallWeighted.items[0].weight, 9)
    assert.ok(recallWeighted.items[0].score > recall1.items[0].score)

    const otherKind = await call(tools, 'spatial_memory_relate', {
      from: 'me', to: 'alice', kind: 'fear', ab: 2, absolute: true,
    })
    assert.equal(otherKind.to_from, 0)

    const overview = await call(tools, 'spatial_memory_inspect', { view: 'overview' })
    assert.equal(overview.spaces, 5)
    assert.equal(overview.entities, 2)
    assert.equal(overview.events, 4)
    assert.equal(overview.memories, 2)
    assert.equal(overview.edges, 1)

    const spaces = await call(tools, 'spatial_memory_inspect', { view: 'spaces' })
    assert.equal(spaces.total, 5)
    assert.ok(spaces.items.some((sp) => sp.id === 'people/alice' && sp.parent === 'people'))
    assert.match(render(tools, 'spatial_memory_inspect', spaces), /Spaces \(5\):/)

    const entities = await call(tools, 'spatial_memory_inspect', { view: 'entities' })
    assert.deepEqual(entities.items.map((item) => item.id), ['alice', 'me'])
    assert.equal(entities.items.find((item) => item.id === 'alice').visibility, true)

    const relations = await call(tools, 'spatial_memory_inspect', { view: 'relations' })
    assert.equal(relations.items.length, 1)
    assert.deepEqual(relations.items[0].relations.trust, { ab: 3, ba: 9 })
    assert.deepEqual(relations.items[0].relations.fear, { ab: 0, ba: 2 })
    const relationsText = render(tools, 'spatial_memory_inspect', relations)
    assert.match(relationsText, /alice→me 3, me→alice 9/)
    assert.match(relationsText, /alice→me 0, me→alice 2/)

    const events = await call(tools, 'spatial_memory_inspect', { view: 'events', limit: 2 })
    assert.equal(events.total, 4)
    assert.equal(events.items.length, 2)
    const eventOne = await call(tools, 'spatial_memory_inspect', { view: 'events', id: 'interact-00001' })
    assert.equal(eventOne.items[0].event_id, 'interact-00001')
    assert.equal(eventOne.items[0].payload.kind, 'spatial.remember')

    const memories = await call(tools, 'spatial_memory_inspect', { view: 'memories' })
    assert.deepEqual(memories.items.map((item) => item.id), ['m-000002', 'm-000001'])
    assert.match(render(tools, 'spatial_memory_inspect', memories), /Memories \(2, newest first\):/)

    const stateAt = await call(tools, 'spatial_memory_inspect', { view: 'state', id: 'interact-00001' })
    assert.equal(stateAt.view, 'state')
    assert.equal(stateAt.event.event_id, 'interact-00001')
    assert.match(render(tools, 'spatial_memory_inspect', stateAt), /State at interact-00001:/)

    const stateError = await call(tools, 'spatial_memory_inspect', { view: 'state' })
    assert.equal(stateError.ok, false)
    assert.match(stateError.error, /requires id/)

    const forgot = await call(tools, 'spatial_memory_forget', { id: 'm-000001', reason: 'test cleanup' })
    assert.equal(forgot.tombstone, true)
    assert.equal(forgot.already, false)
    assert.match(render(tools, 'spatial_memory_forget', forgot), /Forgot m-000001 · tombstone=true/)
    const forgotAgain = await call(tools, 'spatial_memory_forget', { id: 'm-000001' })
    assert.equal(forgotAgain.already, true)
    assert.match(render(tools, 'spatial_memory_forget', forgotAgain), /already a tombstone/)

    const recallAfterForget = await call(tools, 'spatial_memory_recall', { query: '红茶', space: 'people/alice' })
    assert.equal(recallAfterForget.items.length, 0)
    assert.equal(recallAfterForget.fallback, false)

    const audit = await call(tools, 'spatial_memory_inspect', { view: 'audit', include_tombstone: true, limit: 50 })
    const audited = audit.items.find((item) => item.id === 'm-000001')
    assert.ok(audited)
    assert.ok(audited.is_tombstone === true || audited.tombstone === true)
    assert.equal(audit.items.filter((item) => item.is_tombstone === true || item.tombstone === true).length, 1)
    assert.match(render(tools, 'spatial_memory_inspect', audit), /\[tombstone\]/)

    // Release the bridge, then reopen the same world directory from scratch.
    harness.dispose()
    harness = makeCtx()
    plugin.apply(harness.ctx, config)
    const reopened = await call(harness.tools, 'spatial_memory_recall', { space: 'project/alpha' })
    assert.deepEqual(reopened.items.map((item) => item.id), ['m-000002'])
    const reopenedRelations = await call(harness.tools, 'spatial_memory_inspect', { view: 'relations' })
    assert.deepEqual(reopenedRelations.items[0].relations.trust, { ab: 3, ba: 9 })
    const reopenedMemories = await call(harness.tools, 'spatial_memory_inspect', { view: 'memories', include_tombstone: true })
    assert.equal(reopenedMemories.total, 2)
    const reopenedStatus = await call(harness.tools, 'spatial_memory_status', {})
    assert.equal(reopenedStatus.tick, 5)

    // Corrupt the SQLite snapshot: the bridge must quarantine it and rebuild from JSONL + scaffold.
    harness.dispose()
    const worldDir = join(dataDir, 'main')
    writeFileSync(join(worldDir, 'world.db'), 'not a sqlite database', 'utf8')
    harness = makeCtx()
    plugin.apply(harness.ctx, config)
    const rebuilt = await call(harness.tools, 'spatial_memory_recall', { space: 'project/alpha' })
    assert.deepEqual(rebuilt.items.map((item) => item.id), ['m-000002'])
    const rebuiltRelations = await call(harness.tools, 'spatial_memory_inspect', { view: 'relations' })
    assert.deepEqual(rebuiltRelations.items[0].relations.trust, { ab: 3, ba: 9 })
    const rebuiltAudit = await call(harness.tools, 'spatial_memory_inspect', { view: 'audit', include_tombstone: true, limit: 50 })
    assert.equal(rebuiltAudit.items.filter((item) => item.is_tombstone === true || item.tombstone === true).length, 1)
    assert.ok(readdirSync(worldDir).some((name) => name.startsWith('world.db.corrupt-')))
    assert.ok(existsSync(join(worldDir, 'events.jsonl')))

    const unknownForget = await call(harness.tools, 'spatial_memory_forget', { id: 'm-999999' })
    assert.equal(unknownForget.ok, false)
    assert.match(unknownForget.error, /unknown memory/)
    assert.equal(render(harness.tools, 'spatial_memory_forget', unknownForget), 'error: ' + unknownForget.error)

    const badWorld = await call(harness.tools, 'spatial_memory_status', { world: '../evil' })
    assert.equal(badWorld.ok, false)
    assert.match(badWorld.error, /invalid world name/)

    const badRelate = await call(harness.tools, 'spatial_memory_relate', { from: 'me', to: 'alice', kind: 'trust' })
    assert.equal(badRelate.ok, false)
    assert.match(badRelate.error, /at least one of ab \/ ba/)
  } finally {
    try {
      harness.dispose()
    } catch {
      // ignore double dispose
    }
    await sleep(250)
    cleanDir(dataDir)
  }
})
