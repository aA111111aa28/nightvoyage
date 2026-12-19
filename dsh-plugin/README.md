# 夜航 · 空间记忆引擎（DSH 插件）

> 给 AI 装一个会遗忘、会记仇、能回放的长期记忆。

这是 [夜航 · 世界书](https://github.com/nightvoyage) 的空间记忆引擎的 DeepSeek Harness 插件版。引擎本体是纯 Python（只依赖 pydantic），插件侧是零 npm 依赖的 Node 模块；它把引擎的「相对坐标空间、单边双权重、事件流水可回放、按主体剪枝检索」做成 6 个 DSH 工具。

## 六个工具

| 工具 | 做什么 |
| --- | --- |
| `spatial_memory_status` | 看引擎/Python 路径、tick、空间/实体/事件/记忆/墓碑/边计数。排障先调它。 |
| `spatial_memory_remember` | 记一条记忆：追加一条不可变 INTERACT 事件 + 写入记忆树，可指定 owner、subject、空间路径、重要度。 |
| `spatial_memory_recall` | 按当前实体视角召回：空间子树剪枝、双向关系权重、迷雾、可选因果深度，支持关键词精排并返回省 token 统计。 |
| `spatial_memory_relate` | 给两个实体的唯一一条无向边写入两个独立方向权重 `w_ab` / `w_ba`（0–10，默认增量、可饱和；`absolute=true` 为设值）。 |
| `spatial_memory_inspect` | 看原始状态：`overview` / `spaces` / `entities` / `relations` / `events` / `memories` / `audit` / `state`。 |
| `spatial_memory_forget` | 给记忆打墓碑：召回不再返回，审计链和备份仍保留；再次遗忘是幂等空操作。 |

## 它和普通向量记忆的区别

- **事件溯源**：空间、实体的每次变更都来自不可变事件；`world.db` 只是快照，丢了可以从 JSONL + 骨架重建。
- **局部坐标**：空间只存相对父空间的 origin/yaw，世界坐标靠链式合成，不落库。
- **单边双权重**：a 对 b 的信任是 9，b 对 a 的信任可以是 2；同一条边两列权重，避免两条有向边互相矛盾。
- **记忆树**：每条记忆的当前权重 = `(0.45 * w_norm + 0.30 * recency + 0.25 * importance) * prominence / (1 + 0.5 * cause_depth)`，召回按空间子树、关系权重与迷雾过滤，而不是全量扫描。
- **精确因果**：记忆、审计、检索都带事件 id 与 `cause_ids`，可以回答「哪些记忆来自哪次事件」。

## 安装到 DSH（手动 link）

本插件按「package.json 依赖 + 手工 insert 行」挂载（本机这个 DSH profile 不会自动应用 bundle 自带 patch）。

1. 把仓库放到本机任意目录，例如 `C:/Users/you/spatial-memory`。插件目录是其中的 `dsh-plugin/`。
2. 在 `<DSH_HOME>/profiles/desktop/package.json` 的 `dependencies` 加入：

   ```json
   "@nightvoyage/dsh-spatial-memory": "link:C:/Users/you/spatial-memory/dsh-plugin"
   ```

3. 在 `profiles/desktop/node_modules/@nightvoyage/` 建目录链接指向 `dsh-plugin`（Windows 用 junction / `mklink /J`，其它系统用 symlink）。
4. 在 `profiles/desktop/cordis.patch.yml` 末尾加：

   ```yaml
   - insert:
       - id: spatial-memory
         name: '@nightvoyage/dsh-spatial-memory'
         config:
           enabled: true
   ```

5. **重启 DSH**——插件只在启动时装配，没有热加载入口。

> 如果 DSH 版本支持 bundle 层自动加载，也可以只安装 `@nightvoyage/dsh-spatial-memory` 并把包名加入 `dsh.profile.bundles`；此时 `cordis.patch.yml` 里的默认配置会自动生效。请勿在其它会话运行中直接重启 DSH，先确认不会打断正在工作的会话。

### Python 环境

插件需要 Python 3 和 `pydantic`（测试版本：Python 3.11.9 + pydantic 2.14.4）。引擎源码已随插件放在 `dsh-plugin/engine/spatial_memory/`，不需要额外安装引擎。

```bash
pip install pydantic
```

首次调用时插件会按顺序探测：`pythonPath` 配置 → 仓库的 `.venv311` → 仓库的 `.venv` → `python` → `py -3`（Windows）/ `python3`（其它系统），并实际 `import spatial_memory` 验证。也可用环境变量 `SPATIAL_MEMORY_PYTHON` 指定完整解释器路径。

## 配置项

都可写在 insert 行的 `config` 下，全部可选：

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `enabled` | `true` | 设为 `false` 只加载包、不注册工具。 |
| `world` | `main` | 工具调用未传 `world` 时使用的世界名（字母/数字/`_`/`-`，1–40 字符）。 |
| `dataDir` | `<DSH_HOME>/spatial-memory` | 各世界数据目录，自动创建。 |
| `pythonPath` | 自动探测 | 能导入 `pydantic` 与引擎的 Python 3。 |
| `enginePath` | 优先仓库 `../src`，否则 `dsh-plugin/engine` | 包含 `spatial_memory/` 的目录。 |
| `requestTimeoutMs` | `60000` | 单次调用超时。 |
| `startupTimeoutMs` | `25000` | 首次拉起 Python 桥的超时。 |
| `maxOutputChars` | `9000` | 工具输出裁剪长度。 |

也可用环境变量：`SPATIAL_MEMORY_DATA`、`SPATIAL_MEMORY_PYTHON`、`SPATIAL_MEMORY_ENGINE`；未设 `DSH_HOME` 时默认数据根是 `~/.dsh/spatial-memory`。

## 数据放在哪里

每个世界一个目录：

```text
<dataDir>/<world>/
  world.db          SQLite 快照，派生数据，可重建
  events.jsonl      追加式事件流水（真相来源）
  memories.jsonl    追加式记忆流水（真相来源）
  scaffold.json     空间/实体骨架 + 墓碑集合
```

- 正常写入：先写流水/骨架，再更新 `world.db`。
- 启动时若发现 `world.db` 损坏或为空，会把它改名为 `world.db.corrupt-<时间戳>`，再用流水与骨架重建。
- 备份：停止 DSH 后复制整个 `<world>/` 目录即可。
- 数据是本地明文，不要往记忆里写 API Key、密码、身份证号等秘密。

## 调用示例

记一条关于 Alice 的记忆（自动创建 `alice` 实体与 `people/alice` 空间）：

```json
{ "tool": "spatial_memory_remember", "args": { "text": "Alice 喜欢在雨夜喝红茶", "subject": "alice", "space": "people/alice", "importance": 0.9 } }
```

写入单边双权重（`me` 对 `alice` 信任 9，`alice` 对 `me` 信任 3）：

```json
{ "tool": "spatial_memory_relate", "args": { "from": "me", "to": "alice", "kind": "trust", "ab": 9, "ba": 3, "absolute": true } }
```

按关键词和空间子树召回：

```json
{ "tool": "spatial_memory_recall", "args": { "query": "红茶", "space": "people/alice" } }
```

看全部审计行（含墓碑）：

```json
{ "tool": "spatial_memory_inspect", "args": { "view": "audit", "include_tombstone": true } }
```

遗忘一条记忆：

```json
{ "tool": "spatial_memory_forget", "args": { "id": "m-000001", "reason": "用户要求删除" } }
```

### 语义约定

- **权重**：每条边是 `(min(entity_a, entity_b), max(...))` 唯一键；`ab` 表示排序后的 a→b，`ba` 表示 b→a。`from`/`to` 与 `a`/`b` 可能顺序相反，`inspect relations` 会按实际的 a、b 名字写出方向，避免歧义。
- **增量 vs 设值**：`absolute=false`（默认）把 `ab`/`ba` 当增量，加在旧值上并饱和在 0–10；`absolute=true` 直接覆盖。
- **召回**：`viewer` 默认 `me`，`space` 默认 `root`（整棵树）；传 `project/alpha` 只搜该子树。`query` 是关键词过滤/加分（中文自动拆相邻 bigram），全部不命中且仍有候选时回退到综合分最高的记忆并给出 `fallback: true`。无可召回记忆时返回空列表。
- **cause_ids**：`remember` 可带之前事件的 id；`recall` 的 `causality_depth` 会沿因果链补入记忆。

## 架构

```text
DSH 工具 (index.js, 6 个注册工具)
        │  JSON lines over stdio
        ▼
bridge.py (持久子进程)
   ├─ stdio 协议 + 参数校验
   ├─ WorldSession × N（按世界）
   └─ spatial_memory 引擎 (engine/spatial_memory)
            ├─ spaces.py    相对坐标空间树
            ├─ entities.py  实体状态/属性
            ├─ graph.py     单边双权重
            ├─ events.py    事件流水/DAG
            ├─ memory.py    记忆树/审计/剪枝
            └─ persistence.py SQLite 快照 + JSONL 流水
```

引擎源码与原始仓库 `src/spatial_memory/` 完全一致（同步命令见下）。Node 侧只做三项事：注册工具、参数 schema、维护桥进程。

## 开发与测试

```bash
# 只需 Node（DSH 自带或系统 Node 20+），不需要 npm install
node --test dsh-plugin/test/plugin.test.mjs

# 引擎或 bridge 改过之后，同步插件内嵌副本
node dsh-plugin/scripts/sync-engine.mjs

# Python 桥冒烟（需要 pydantic）
python dsh-plugin/bridge.py --help
```

测试会真实拉起 bridge.py，覆盖：6 个工具注册、参数 schema、记忆/召回/关系/遗忘/审计/重开、损坏 SQLite 重建、错误输出。没有 Python 或 pydantic 时，端到端用例会自动 skip 并提示原因。

## 已知边界

- 需要一个可用的 Python 3 + pydantic；插件本身不带独立 Python 发行版。
- 只有词法关键词/中文 bigram，没有向量嵌入；它不是通用 RAG 索引。
- 一个桥进程串行处理请求；不要并发用多个桥写同一个世界目录。
- 关系权重、空间内容、记忆正文是明文本地文件；没有加密和账号隔离。
- 已在 Windows + DSH 桌面版环境验证；Linux/macOS 的路径探测和进程关闭路径已实现，但尚未实机验证。

## 许可

MIT。引擎与插件源码可自由使用、修改、分发，请保留版权与许可声明。
