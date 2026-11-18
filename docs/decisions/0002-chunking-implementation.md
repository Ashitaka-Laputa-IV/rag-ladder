# 决策 0002：切分的实现约定

日期：2026-11-19 · 状态：已决定 · 依赖：[决策 0001](0001-chunking.md)（选定 `SentenceChunker`）

0001 回答"用哪个库"，本文回答"怎么把它接进项目"。

## 参数（冻结）

```python
CHUNK_SIZE = 512
CHUNK_OVERLAP = 64
ENCODING = "cl100k_base"
DELIM = ["。", "！", "？", "；", "\n"]
INCLUDE_DELIM = "prev"
```

- 放在**业务层** `scripts/build_chunks.py` 顶部；库不持有实验参数
- CLI 不暴露 `--chunk-size` / `--overlap`，避免随手改参数导致 `gold_chunk_ids` 失效
- `INCLUDE_DELIM="prev"`：句子结尾的标点留在前一块末尾，两块都能独立阅读

## 代码分工

| 位置 | 职责 | 约束 |
|---|---|---|
| `src/ragladder/chunking.py` | `DocumentChunker`（包装 `SentenceChunker`，提供 `chunk_document(doc)`） | 纯逻辑：不读文件、不打印、不解析参数、不定义实验参数 |
| `scripts/build_chunks.py` | 持有实验参数；读语料、循环调用、统计、自检、写文件、退出码 | 不含切分算法 |

业务层直接 `DocumentChunker(chunk_size=..., ...)` 构造一次，然后反复调用 `chunk_document`；不提供额外的工厂函数。

## 输出

`data/chunks.jsonl`，字段保持 10 个，不增减：

```json
{"chunk_id":"person-744074a4bc14901f:000","doc_id":"person-744074a4bc14901f",
 "title":"增禄","theme":"person","seq":0,"text":"增禄，字学亭……",
 "start":0,"end":384,"tokens":490,"chars":384}
```

| 字段 | 为何保留 |
|---|---|
| `chunk_id` | 引用时只写一个字符串（`gold_chunk_ids`、检索结果、日志） |
| `doc_id` + `seq` | 分组、排序、统计，不必解析字符串 |
| `text` | chunk 自包含，embedding 可直接使用；也是偏移合法性的物证 |
| `start` / `end` | 溯源与切块校验 |
| `tokens` | 每次重算要调 tiktoken，有开销 |
| `title` / `theme` | 检索时可按主题过滤、按标题展示 |
| `chars` | 报告统计用 |

`chunk_id = {doc_id}:{seq:03d}`。

`data/manifest-chunks.json` 记录：切分参数、文档数、块数、token 分布、超标数、偏移错误数、未覆盖数、重叠统计、耗时。

## 自检

放在脚本里（库只负责切，脚本负责验）。任一条不通过即**中止，退出码 1，不写文件**。

| # | 检查 | 判据 |
|---|---|---|
| 1 | 偏移还原 | `doc.text[start:end] == chunk.text` |
| 2 | 覆盖完整 | 每篇第一块 `start == 0`，最后一块 `end == len(doc.text)` |
| 3 | 无空洞 / 不倒序 | `prev.end >= next.start` 且 `next.start >= prev.start` |
| 4 | 序号连续 | 每篇 `seq` 从 0 连续递增 |
| 5 | token 上限 | 每块 `tokens <= 512` |
| 6 | id 唯一 | `chunk_id` 无重复；`doc_id` 全局唯一 |
| 7 | 文档数一致 | 处理文档数 == 输入文档数 |
| 8 | 重叠统计 | 记录正重叠对数/总对数与重叠 token 中位数，不阻断 |

输入文件缺失时返回退出码 2；任一项自检不通过返回退出码 1，均不写文件。

## 边界处理

| 情况 | 行为 |
|---|---|
| 空文本 | 返回空列表，计入"未覆盖" |
| 空的语料文件 | 直接报错退出（退出码 1），不写任何文件 |
| 单句短于 `chunk_size` | 1 个 chunk |
| 单句长于 `chunk_size` | **不硬切**：chonkie 会返回超大块（实测 3000 字 → 1 块 6000 token），由超标自检中止构建 |
| 每篇第 1 块 | 无重叠（前面没有内容可回退），属正常 |
| 长句导致的中间块 | 可能无重叠，原因见 `docs/open-questions.md` 第 3 条 |
| 块首尾空白 | 不裁剪（裁剪会破坏"chunk 等于原文切片"的简洁性） |

## 产物与提交

- `data/chunks.jsonl`、`data/manifest-chunks.json` 位于 `data/`，**不入库**
- 只提交代码与文档，单独一个 commit

## 验收标准

| 项 | 标准 |
|---|---|
| 偏移错误 | 0 |
| 超标块 | 0 |
| 未覆盖文档 | 0 |
| 耗时 | < 5 秒 |

## 明确不做

- 不加自补固定 64 重叠（理由见 0001）
- 不做语义分块
- 不做块内二次清洗
- 不建向量、不调 API
- 不改 `data/corpus.jsonl`
