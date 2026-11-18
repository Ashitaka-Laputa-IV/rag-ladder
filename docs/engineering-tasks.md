# 工程性改进项

> 记录代码层面的健壮性与可复现性改进。与 `open-questions.md` 分开：那里是"要不要做"，这里是"怎么做"。

---

## E1 空语料守卫

**文件**：`scripts/build_chunks.py` · **优先级**：高

**问题**：corpus 为空或全为空白行时，脚本会先写出空的 `chunks.jsonl`，然后在取统计下标时抛 `IndexError`，留下半成品且退出码矛盾。

**要求**：检测到 0 篇文档时直接报错退出（退出码 1），不写任何文件。

---

## E2 除零守卫

**文件**：`scripts/build_chunks.py` · **优先级**：高

**问题**：当文档都只有 1 块时，相邻块对为空，重叠统计做除法会崩溃；此时文件已写入，进程却以 1 退出。

**要求**：无相邻对时按 `0/0` 输出，不做除法，不抛异常。

---

## E3 自检覆盖不全

**文件**：`scripts/build_chunks.py` · **优先级**：高

**现状**：只检查最后一块是否覆盖到文末，若中间丢了一段但末尾仍到位，会漏检。

**要求**：新增

- 每篇第一块 `start == 0`
- 相邻块无空洞且不倒序：`prev.end >= next.start` 且 `next.start >= prev.start`
- 每篇 `seq` 从 0 连续递增
- `doc_id` 全局唯一（错误信息要指明是重复文档）
- 处理文档数 == 输入文档数

---

## E4 manifest 使用实际值

**文件**：`scripts/build_chunks.py` · **优先级**：中

**问题**：`oversize_chunks`、`offset_mismatches`、`uncovered_docs` 目前写死为 0，将来逻辑变化后 manifest 会与事实不符。

**要求**：从统计变量取实际长度。

---

## E5 可复现性字段

**文件**：`scripts/build_chunks.py` · **优先级**：中

**要求**：manifest 增加

- `corpus_sha256`
- `python_version`、`chonkie_version`、`tiktoken_version`
- `corpus` 记录 `resolve()` 后的绝对路径

---

## E6 读取健壮性

**文件**：`scripts/build_chunks.py` · **优先级**：中

**问题**：`splitlines()` 遇到 `U+2028`/`U+2029` 会把一条 JSON 记录切断；未处理 UTF-8 BOM。

**要求**：改用 `encoding="utf-8-sig"` 并逐行读取文件对象。

---

## E7 重叠统计补 token 中位数

**文件**：`scripts/build_chunks.py` · **优先级**：低

**现状**：只统计字符级"有重叠的对数/总对数"，与 `0002` 的描述不完全一致。

**要求**：额外记录正重叠对的 token 中位数，写入 manifest 并打印。

---

## 当前状态

以上 E1–E7 已由子智能体在 `scripts/build_chunks.py` 中实现，**但尚未运行验证**（未重跑产物、未做空语料用例）。验证通过后才能提交。
