// Copy the engine package into the plugin so the published bundle is self-contained.
import { cpSync, existsSync, rmSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const pluginDir = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const source = resolve(pluginDir, '..', 'src', 'spatial_memory')
const target = join(pluginDir, 'engine', 'spatial_memory')
if (!existsSync(join(source, '__init__.py'))) {
  console.error('Engine source not found at ' + source)
  process.exit(1)
}
rmSync(target, { recursive: true, force: true })
cpSync(source, target, {
  recursive: true,
  filter: (from) => !from.includes('__pycache__') && !from.endsWith('.pyc'),
})
console.log('Synced ' + source + ' -> ' + target)
