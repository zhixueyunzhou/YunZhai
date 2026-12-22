import hljs from 'highlight.js/lib/common'
import katex from 'katex'

export type FrontmatterValue = string | string[]

export interface ReadmeDocument {
  body: string
  metadata: Record<string, FrontmatterValue>
}

export interface MetadataItem {
  key: string
  label: string
  value: string
}

const FRONTMATTER_LABELS: Record<string, string> = {
  license: '许可证',
  pipeline_tag: '任务类型',
  library_name: '推理库',
  language: '语言',
  languages: '语言',
  datasets: '数据集',
  base_model: '基座模型',
  tags: '标签',
  task_categories: '任务分类',
  task_ids: '任务标识',
  model_type: '模型类型',
  quantization: '量化',
}

const CONFIG_FIELD_LABELS: Array<[string, string]> = [
  ['model_type', '模型类型'],
  ['architectures', '模型架构'],
  ['torch_dtype', '权重精度'],
  ['vocab_size', '词表大小'],
  ['hidden_size', '隐藏维度'],
  ['num_hidden_layers', '网络层数'],
  ['num_attention_heads', '注意力头数'],
  ['intermediate_size', '中间维度'],
  ['max_position_embeddings', '最大位置'],
]

function normalizeLineEndings(value: string): string {
  return value.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n')
}

function parseYamlValue(raw: string): FrontmatterValue {
  const value = raw.trim()
  if (!value) return ''

  if (value.startsWith('[') && value.endsWith(']')) {
    return value
      .slice(1, -1)
      .split(',')
      .map((item) => stripQuotes(item.trim()))
      .filter(Boolean)
  }

  return stripQuotes(value)
}

function stripQuotes(value: string): string {
  if (
    value.length >= 2 &&
    ((value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'")))
  ) {
    return value.slice(1, -1)
  }
  return value
}

function parseSimpleYaml(lines: string[]): Record<string, FrontmatterValue> {
  const metadata: Record<string, FrontmatterValue> = {}
  let activeArrayKey: string | null = null

  for (const line of lines) {
    const trimmed = line.trim()
    if (!trimmed || trimmed.startsWith('#')) continue

    const listMatch = line.match(/^\s+-\s+(.+)$/)
    if (listMatch && activeArrayKey) {
      const existing = metadata[activeArrayKey]
      const values = Array.isArray(existing) ? existing : []
      values.push(stripQuotes(listMatch[1]?.trim() ?? ''))
      metadata[activeArrayKey] = values.filter(Boolean)
      continue
    }

    const pairMatch = line.match(/^([A-Za-z0-9_-]+):(?:\s*(.*))?$/)
    if (!pairMatch) continue

    const key = pairMatch[1] ?? ''
    const rawValue = pairMatch[2]?.trim() ?? ''
    if (!rawValue) {
      activeArrayKey = key
      metadata[key] = []
      continue
    }

    activeArrayKey = null
    metadata[key] = parseYamlValue(rawValue)
  }

  return metadata
}

export function extractReadmeDocument(source: string): ReadmeDocument {
  const normalized = normalizeLineEndings(source)
  if (!normalized.startsWith('---\n')) {
    return { body: normalized, metadata: {} }
  }

  const lines = normalized.split('\n')
  let closingIndex = -1
  for (let index = 1; index < lines.length; index += 1) {
    if ((lines[index] ?? '').trim() === '---') {
      closingIndex = index
      break
    }
  }

  if (closingIndex < 0) {
    return { body: normalized, metadata: {} }
  }

  return {
    body: lines.slice(closingIndex + 1).join('\n').replace(/^\n+/, ''),
    metadata: parseSimpleYaml(lines.slice(1, closingIndex)),
  }
}

function metadataLabel(key: string): string {
  return (
    FRONTMATTER_LABELS[key] ??
    key
      .replaceAll('_', ' ')
      .replace(/\b\w/g, (character) => character.toUpperCase())
  )
}

function metadataValue(value: unknown): string {
  if (Array.isArray(value)) {
    return value.map((item) => String(item)).filter(Boolean).join(' · ')
  }
  if (value === null || value === undefined) return ''
  if (typeof value === 'object') {
    try {
      return JSON.stringify(value)
    } catch {
      return ''
    }
  }
  return String(value).trim()
}

export function frontmatterMetadataItems(
  metadata: Record<string, FrontmatterValue>,
): MetadataItem[] {
  const priority = Object.keys(FRONTMATTER_LABELS)
  const keys = Object.keys(metadata).sort((left, right) => {
    const leftIndex = priority.indexOf(left)
    const rightIndex = priority.indexOf(right)
    if (leftIndex === -1 && rightIndex === -1) return left.localeCompare(right)
    if (leftIndex === -1) return 1
    if (rightIndex === -1) return -1
    return leftIndex - rightIndex
  })

  return keys
    .filter((key) => !['configs', 'widgets'].includes(key))
    .map((key) => ({
      key,
      label: metadataLabel(key),
      value: metadataValue(metadata[key]),
    }))
    .filter((item) => Boolean(item.value))
    .slice(0, 10)
}

export function configMetadataItems(rawConfig: string): MetadataItem[] {
  let payload: unknown
  try {
    payload = JSON.parse(rawConfig)
  } catch {
    return []
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return []

  const config = payload as Record<string, unknown>
  return CONFIG_FIELD_LABELS.map(([key, label]) => ({
    key: `config.${key}`,
    label,
    value: metadataValue(config[key]),
  })).filter((item) => Boolean(item.value))
}

function escapeHtml(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;')
}

function escapeAttribute(value: string): string {
  return escapeHtml(value)
}

interface MathFormula {
  expression: string
  displayMode: boolean
}

interface MarkdownRenderContext {
  mathTokenPrefix: string
  formulas: Map<string, MathFormula>
}

interface DelimitedMath {
  expression: string
  end: number
  displayMode: boolean
}

interface DisplayMathBlock {
  expression: string
  next: number
}

let markdownRenderSequence = 0

function createMarkdownRenderContext(source: string): MarkdownRenderContext {
  let prefix = ''
  do {
    markdownRenderSequence += 1
    prefix = `YUNZHAI_KATEX_${markdownRenderSequence}_`
  } while (source.includes(prefix))

  return {
    mathTokenPrefix: prefix,
    formulas: new Map(),
  }
}

function registerMathFormula(
  context: MarkdownRenderContext,
  expression: string,
  displayMode: boolean,
): string {
  const token = `${context.mathTokenPrefix}${context.formulas.size}_`
  context.formulas.set(token, {
    expression: expression.trim(),
    displayMode,
  })
  return token
}

function renderMathPlaceholder(
  context: MarkdownRenderContext,
  expression: string,
  displayMode: boolean,
  block = false,
): string {
  const token = registerMathFormula(context, expression, displayMode)
  return block ? `<div>${token}</div>` : `<span>${token}</span>`
}

function precedingBackslashCount(source: string, index: number): number {
  let count = 0
  for (let cursor = index - 1; cursor >= 0 && source[cursor] === '\\'; cursor -= 1) {
    count += 1
  }
  return count
}

function findUnescapedDelimiter(
  source: string,
  delimiter: string,
  from: number,
): number {
  let index = from
  while (index < source.length) {
    const found = source.indexOf(delimiter, index)
    if (found < 0) return -1

    // A delimiter is escaped when preceded by an odd number of backslashes.
    if (precedingBackslashCount(source, found) % 2 === 0) return found
    index = found + delimiter.length
  }
  return -1
}

function matchDollarMath(source: string, start: number): DelimitedMath | null {
  if (source[start] !== '$') return null

  if (source[start + 1] === '$') {
    const closing = findUnescapedDelimiter(source, '$$', start + 2)
    if (closing < 0) return null
    const expression = source.slice(start + 2, closing).trim()
    if (!expression) return null
    return {
      expression,
      end: closing + 2,
      displayMode: true,
    }
  }

  const firstCharacter = source[start + 1] ?? ''
  if (!firstCharacter || /\s/.test(firstCharacter)) return null

  let index = start + 1
  while (index < source.length) {
    const character = source[index] ?? ''
    if (character === '\n') return null
    if (character === '`') return null
    if (character === '\\') {
      index += 2
      continue
    }
    if (character === '$') {
      const previous = source[index - 1] ?? ''
      const next = source[index + 1] ?? ''
      if (/\s/.test(previous) || /\d/.test(next)) return null

      const expression = source.slice(start + 1, index).trim()
      if (expression) {
        return {
          expression,
          end: index + 1,
          displayMode: false,
        }
      }
      return null
    }
    index += 1
  }

  return null
}

function matchLatexDelimitedMath(source: string, start: number): DelimitedMath | null {
  if (source[start] !== '\\') return null

  const opening = source.slice(start, start + 2)
  if (opening !== '\\(' && opening !== '\\[') return null

  const closingDelimiter = opening === '\\(' ? '\\)' : '\\]'
  const closing = findUnescapedDelimiter(source, closingDelimiter, start + 2)
  if (closing < 0) return null

  const expression = source.slice(start + 2, closing).trim()
  if (!expression) return null

  return {
    expression,
    end: closing + 2,
    displayMode: opening === '\\[',
  }
}

function isDisplayMathStart(line: string): boolean {
  const trimmed = line.trimStart()
  return trimmed.startsWith('$$') || trimmed.startsWith('\\[')
}

function matchDisplayMathBlock(
  lines: string[],
  start: number,
): DisplayMathBlock | null {
  const firstLine = lines[start] ?? ''
  const trimmed = firstLine.trimStart()
  const opening = trimmed.startsWith('$$')
    ? '$$'
    : trimmed.startsWith('\\[')
      ? '\\['
      : null
  if (!opening) return null

  const closingDelimiter = opening === '$$' ? '$$' : '\\]'
  const firstRemainder = trimmed.slice(opening.length)
  const sameLineClosing = findUnescapedDelimiter(firstRemainder, closingDelimiter, 0)

  if (sameLineClosing >= 0) {
    const trailing = firstRemainder.slice(sameLineClosing + closingDelimiter.length)
    if (trailing.trim()) return null

    const expression = firstRemainder.slice(0, sameLineClosing).trim()
    if (!expression) return null
    return { expression, next: start + 1 }
  }

  const contentLines = [firstRemainder]
  for (let index = start + 1; index < lines.length; index += 1) {
    const line = lines[index] ?? ''
    const closing = findUnescapedDelimiter(line, closingDelimiter, 0)
    if (closing < 0) {
      contentLines.push(line)
      continue
    }

    const trailing = line.slice(closing + closingDelimiter.length)
    if (trailing.trim()) return null

    contentLines.push(line.slice(0, closing))
    const expression = contentLines.join('\n').trim()
    if (!expression) return null
    return { expression, next: index + 1 }
  }

  return null
}

interface BracketTarget {
  label: string
  destination: string
  title: string
  end: number
}

function parseBracketTarget(source: string, start: number): BracketTarget | null {
  let bracketDepth = 0
  let closingBracket = -1

  for (let index = start; index < source.length; index += 1) {
    const character = source[index]
    if (character === '\\') {
      index += 1
      continue
    }
    if (character === '[') bracketDepth += 1
    if (character === ']') {
      bracketDepth -= 1
      if (bracketDepth === 0) {
        closingBracket = index
        break
      }
    }
  }

  if (closingBracket < 0 || source[closingBracket + 1] !== '(') return null

  let parenthesisDepth = 0
  let closingParenthesis = -1
  for (let index = closingBracket + 2; index < source.length; index += 1) {
    const character = source[index]
    if (character === '\\') {
      index += 1
      continue
    }
    if (character === '(') parenthesisDepth += 1
    if (character === ')') {
      if (parenthesisDepth === 0) {
        closingParenthesis = index
        break
      }
      parenthesisDepth -= 1
    }
  }

  if (closingParenthesis < 0) return null

  const label = source.slice(start + 1, closingBracket)
  const destinationAndTitle = source
    .slice(closingBracket + 2, closingParenthesis)
    .trim()
  const titleMatch = destinationAndTitle.match(/^(\S+)\s+["'](.+)["']$/)
  const destination = titleMatch?.[1] ?? destinationAndTitle
  const title = titleMatch?.[2] ?? ''
  if (!destination) return null

  return {
    label,
    destination,
    title,
    end: closingParenthesis + 1,
  }
}

function findClosingDelimiter(source: string, delimiter: string, from: number): number {
  let index = from
  while (index < source.length) {
    const found = source.indexOf(delimiter, index)
    if (found < 0) return -1
    if (source[found - 1] !== '\\') return found
    index = found + delimiter.length
  }
  return -1
}

function renderInline(
  source: string,
  context: MarkdownRenderContext,
  allowLinks = true,
): string {
  let output = ''
  let index = 0

  while (index < source.length) {
    const character = source[index] ?? ''

    if (character === '\u0000' && source[index + 1] === '\n') {
      output += '<br>'
      index += 2
      continue
    }
    if (character === '\n') {
      output += ' '
      index += 1
      continue
    }
    if (character === '\\' && index + 1 < source.length) {
      const math = matchLatexDelimitedMath(source, index)
      if (math) {
        output += renderMathPlaceholder(context, math.expression, math.displayMode)
        index = math.end
        continue
      }
      output += escapeHtml(source[index + 1] ?? '')
      index += 2
      continue
    }
    if (character === '`') {
      const end = source.indexOf('`', index + 1)
      if (end > index + 1) {
        output += `<code>${escapeHtml(source.slice(index + 1, end))}</code>`
        index = end + 1
        continue
      }
    }
    if (character === '$') {
      const math = matchDollarMath(source, index)
      if (math) {
        output += renderMathPlaceholder(context, math.expression, math.displayMode)
        index = math.end
        continue
      }
    }
    if (character === '!' && source[index + 1] === '[') {
      const target = parseBracketTarget(source, index + 1)
      if (target) {
        const title = target.title
          ? ` title="${escapeAttribute(target.title)}"`
          : ''
        output += `<img src="${escapeAttribute(target.destination)}" alt="${escapeAttribute(target.label)}"${title}>`
        index = target.end
        continue
      }
    }
    if (character === '[' && allowLinks) {
      const target = parseBracketTarget(source, index)
      if (target) {
        const title = target.title
          ? ` title="${escapeAttribute(target.title)}"`
          : ''
        output += `<a href="${escapeAttribute(target.destination)}"${title}>${renderInline(target.label, context, false)}</a>`
        index = target.end
        continue
      }
    }
    if (source.startsWith('**', index) || source.startsWith('__', index)) {
      const delimiter = source.slice(index, index + 2)
      const end = findClosingDelimiter(source, delimiter, index + 2)
      if (end > index + 2) {
        output += `<strong>${renderInline(source.slice(index + 2, end), context, allowLinks)}</strong>`
        index = end + 2
        continue
      }
    }
    if (source.startsWith('~~', index)) {
      const end = findClosingDelimiter(source, '~~', index + 2)
      if (end > index + 2) {
        output += `<del>${renderInline(source.slice(index + 2, end), context, allowLinks)}</del>`
        index = end + 2
        continue
      }
    }
    if (character === '*' || character === '_') {
      const previous = source[index - 1] ?? ''
      const next = source[index + 1] ?? ''
      const canOpen =
        character === '*' || (!/[A-Za-z0-9]/.test(previous) && !/\s/.test(next))
      if (canOpen) {
        const end = findClosingDelimiter(source, character, index + 1)
        if (end > index + 1) {
          output += `<em>${renderInline(source.slice(index + 1, end), context, allowLinks)}</em>`
          index = end + 1
          continue
        }
      }
    }
    if (character === '<') {
      if (source.startsWith('<!--', index)) {
        const commentEnd = source.indexOf('-->', index + 4)
        if (commentEnd >= 0) {
          index = commentEnd + 3
          continue
        }
      }
      const closing = source.indexOf('>', index + 1)
      if (closing > index) {
        const inner = source.slice(index + 1, closing)
        if (/^(https?:\/\/|mailto:)[^\s<>]+$/i.test(inner)) {
          output += `<a href="${escapeAttribute(inner)}">${escapeHtml(inner)}</a>`
        } else if (/^\/?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?\/?$/.test(inner)) {
          output += `<${inner}>`
        } else {
          output += '&lt;'
        }
        index = closing + 1
        continue
      }
    }
    if (character === '&') {
      const entity = source
        .slice(index)
        .match(/^&(?:#\d+|#x[\da-fA-F]+|[A-Za-z][A-Za-z0-9]+);/)?.[0]
      if (entity) {
        output += entity
        index += entity.length
        continue
      }
    }

    output += escapeHtml(character)
    index += 1
  }

  return output
}

interface ListMarker {
  indent: number
  ordered: boolean
  text: string
}

function matchListMarker(line: string): ListMarker | null {
  const match = line.match(/^(\s*)([-*+]|\d+\.)\s+(.*)$/)
  if (!match) return null
  return {
    indent: match[1]?.length ?? 0,
    ordered: /\d/.test(match[2] ?? ''),
    text: match[3] ?? '',
  }
}

function dedentLines(lines: string[], baseIndent: number): string[] {
  const nonEmpty = lines.filter((line) => line.trim())
  const minimumIndent = nonEmpty.reduce((minimum, line) => {
    const indent = line.match(/^\s*/)?.[0].length ?? 0
    return Math.min(minimum, indent)
  }, baseIndent + 4)
  return lines.map((line) => (line.trim() ? line.slice(minimumIndent) : ''))
}

function parseList(
  lines: string[],
  start: number,
  context: MarkdownRenderContext,
): { html: string; next: number } {
  const first = matchListMarker(lines[start] ?? '')
  if (!first) return { html: '', next: start }

  const baseIndent = first.indent
  const ordered = first.ordered
  const items: Array<{ text: string; extra: string[] }> = []
  let index = start

  while (index < lines.length) {
    const line = lines[index] ?? ''
    const marker = matchListMarker(line)

    if (marker && marker.indent === baseIndent) {
      if (marker.ordered !== ordered) break
      items.push({ text: marker.text, extra: [] })
      index += 1
      continue
    }

    const currentItem = items.at(-1)
    if (!currentItem) break

    if (!line.trim()) {
      let nextIndex = index + 1
      while (nextIndex < lines.length && !(lines[nextIndex] ?? '').trim()) {
        nextIndex += 1
      }
      const nextMarker = matchListMarker(lines[nextIndex] ?? '')
      if (nextIndex < lines.length && nextMarker && nextMarker.indent >= baseIndent) {
        currentItem.extra.push('')
        index += 1
        continue
      }
      break
    }

    if (marker && marker.indent > baseIndent) {
      currentItem.extra.push(line)
      index += 1
      continue
    }

    const indent = line.match(/^\s*/)?.[0].length ?? 0
    if (indent > baseIndent) {
      currentItem.extra.push(line)
      index += 1
      continue
    }

    break
  }

  const tag = ordered ? 'ol' : 'ul'
  const content = items
    .map((item) => {
      const extra = item.extra.join('\n').trim()
      const nested = extra
        ? parseBlocks(dedentLines(item.extra, baseIndent), context)
        : ''
      return `<li>${renderInline(item.text, context)}${nested}</li>`
    })
    .join('')

  return { html: `<${tag}>${content}</${tag}>`, next: index }
}

function isTableSeparator(line: string): boolean {
  return /^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line)
}

function splitTableRow(line: string): string[] {
  let value = line.trim()
  if (value.startsWith('|')) value = value.slice(1)
  if (value.endsWith('|')) value = value.slice(0, -1)
  return value.split('|').map((cell) => cell.trim())
}

function tableAlignment(value: string): string {
  if (/^:-{3,}:$/.test(value)) return 'center'
  if (/^:/.test(value)) return 'left'
  if (/:$/.test(value)) return 'right'
  return ''
}

function isRawHtmlLine(line: string): boolean {
  return /^<\/?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?\/?>$/.test(line.trim())
}

function isBlockStarter(lines: string[], index: number): boolean {
  const line = lines[index] ?? ''
  const trimmed = line.trim()
  if (!trimmed) return true
  if (/^(```+|~~~+)/.test(trimmed)) return true
  if (isDisplayMathStart(line)) return true
  if (/^#{1,6}\s+/.test(trimmed)) return true
  if (/^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/.test(line)) return true
  if (/^>\s?/.test(line)) return true
  if (matchListMarker(line)) return true
  if (isRawHtmlLine(line)) return true
  if (
    trimmed.includes('|') &&
    isTableSeparator(lines[index + 1] ?? '')
  ) {
    return true
  }
  return false
}

function parseBlocks(lines: string[], context: MarkdownRenderContext): string {
  let html = ''
  let index = 0

  while (index < lines.length) {
    const line = lines[index] ?? ''
    const trimmed = line.trim()
    if (!trimmed) {
      index += 1
      continue
    }

    if (trimmed.startsWith('<!--')) {
      while (index < lines.length) {
        const candidate = lines[index] ?? ''
        index += 1
        if (candidate.includes('-->')) break
      }
      continue
    }

    const mathBlock = matchDisplayMathBlock(lines, index)
    if (mathBlock) {
      html += renderMathPlaceholder(context, mathBlock.expression, true, true)
      index = mathBlock.next
      continue
    }

    const fenceMatch = line.match(/^\s*(```+|~~~+)\s*([\w+-]*)\s*$/)
    if (fenceMatch) {
      const fence = fenceMatch[1] ?? '```'
      const language = fenceMatch[2] ?? ''
      const codeLines: string[] = []
      index += 1
      while (index < lines.length) {
        const candidate = lines[index] ?? ''
        if (candidate.trim().startsWith(fence.slice(0, 3))) break
        codeLines.push(candidate)
        index += 1
      }
      if (index < lines.length) index += 1
      const languageAttribute = language
        ? ` data-lang="${escapeAttribute(language)}"`
        : ''
      html += `<pre${languageAttribute}><code>${escapeHtml(codeLines.join('\n'))}</code></pre>`
      continue
    }

    const headingMatch = trimmed.match(/^(#{1,6})\s+(.+?)\s*#*$/)
    if (headingMatch) {
      const level = headingMatch[1]?.length ?? 1
      html += `<h${level}>${renderInline(headingMatch[2] ?? '', context)}</h${level}>`
      index += 1
      continue
    }

    if (/^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/.test(line)) {
      html += '<hr>'
      index += 1
      continue
    }

    if (/^>\s?/.test(line)) {
      const quoteLines: string[] = []
      while (index < lines.length) {
        const candidate = lines[index] ?? ''
        if (!/^>\s?/.test(candidate) && candidate.trim() !== '>') break
        quoteLines.push(candidate.replace(/^>\s?/, ''))
        index += 1
      }
      html += `<blockquote>${parseBlocks(quoteLines, context)}</blockquote>`
      continue
    }

    if (trimmed.includes('|') && isTableSeparator(lines[index + 1] ?? '')) {
      const headers = splitTableRow(line)
      const separators = splitTableRow(lines[index + 1] ?? '')
      const rows: string[][] = []
      index += 2
      while (index < lines.length) {
        const rowLine = lines[index] ?? ''
        if (!rowLine.trim() || !rowLine.includes('|')) break
        rows.push(splitTableRow(rowLine))
        index += 1
      }

      const headerHtml = headers
        .map((header, cellIndex) => {
          const align = tableAlignment(separators[cellIndex] ?? '')
          return `<th${align ? ` align="${align}"` : ''}>${renderInline(header, context)}</th>`
        })
        .join('')
      const bodyHtml = rows
        .map((row) => {
          const cells = headers
            .map((_, cellIndex) => {
              const align = tableAlignment(separators[cellIndex] ?? '')
              return `<td${align ? ` align="${align}"` : ''}>${renderInline(row[cellIndex] ?? '', context)}</td>`
            })
            .join('')
          return `<tr>${cells}</tr>`
        })
        .join('')
      html += `<table><thead><tr>${headerHtml}</tr></thead><tbody>${bodyHtml}</tbody></table>`
      continue
    }

    if (matchListMarker(line)) {
      const parsed = parseList(lines, index, context)
      html += parsed.html
      index = parsed.next
      continue
    }

    if (isRawHtmlLine(line)) {
      const rawLines: string[] = []
      while (index < lines.length && (lines[index] ?? '').trim()) {
        rawLines.push(lines[index] ?? '')
        index += 1
      }
      html += rawLines.join('\n')
      continue
    }

    const paragraphLines: string[] = [line]
    index += 1
    while (index < lines.length && !isBlockStarter(lines, index)) {
      paragraphLines.push(lines[index] ?? '')
      index += 1
    }
    const paragraph = paragraphLines.reduce((result, paragraphLine, lineIndex) => {
      const hardBreak = /(?: {2,}|\\)$/.test(paragraphLine)
      const cleaned = paragraphLine.trim().replace(/\\$/, '')
      const separator =
        lineIndex === paragraphLines.length - 1 ? '' : hardBreak ? '\u0000\n' : '\n'
      return `${result}${cleaned}${separator}`
    }, '')
    html += `<p>${renderInline(paragraph, context)}</p>`
  }

  return html
}

const DROP_TAGS = new Set([
  'script',
  'style',
  'iframe',
  'object',
  'embed',
  'form',
  'input',
  'button',
  'textarea',
  'select',
  'option',
  'meta',
  'link',
  'base',
  'video',
  'audio',
  'source',
])

const ALLOWED_TAGS = new Set([
  'a',
  'p',
  'br',
  'hr',
  'img',
  'code',
  'pre',
  'strong',
  'em',
  'del',
  'blockquote',
  'ul',
  'ol',
  'li',
  'table',
  'thead',
  'tbody',
  'tr',
  'th',
  'td',
  'h1',
  'h2',
  'h3',
  'h4',
  'h5',
  'h6',
  'span',
  'div',
  'details',
  'summary',
  'sub',
  'sup',
  'figure',
  'figcaption',
])

const TAG_ATTRIBUTES: Record<string, Set<string>> = {
  a: new Set(['href', 'title']),
  img: new Set(['src', 'alt', 'title', 'width', 'height']),
  th: new Set(['align', 'colspan', 'rowspan']),
  td: new Set(['align', 'colspan', 'rowspan']),
  ol: new Set(['start']),
  details: new Set(['open']),
  pre: new Set(['data-lang']),
  code: new Set(['data-lang']),
}

function resolveModelUrl(
  rawValue: string,
  modelId: string,
  resourceType: 'model' | 'database',
): string | null {
  const value = rawValue.trim()
  if (!value) return null
  if (value.startsWith('#')) return value
  if (/^https?:\/\//i.test(value)) return value
  if (/^mailto:/i.test(value)) return value
  if (value.startsWith('//')) return `https:${value}`
  if (/^[A-Za-z][A-Za-z0-9+.-]*:/.test(value)) return null
  if (value.startsWith('/')) return value

  const relativePath = value.replace(/^\.?\//, '')
  const encodedPath = relativePath
    .split('/')
    .map((segment) => encodeURIComponent(segment))
    .join('/')
  const endpoint = resourceType === 'database' ? 'databases' : 'models'
  return `/api/${endpoint}/${encodeURIComponent(modelId)}/files/${encodedPath}`
}

function sanitizeNode(
  node: Node,
  modelId: string,
  resourceType: 'model' | 'database',
  documentRef: Document,
): Node | null {
  if (node.nodeType === Node.TEXT_NODE) {
    return documentRef.createTextNode(node.textContent ?? '')
  }
  if (node.nodeType !== Node.ELEMENT_NODE) {
    return null
  }

  const element = node as HTMLElement
  const tag = element.localName.toLowerCase()
  if (DROP_TAGS.has(tag)) return null

  if (!ALLOWED_TAGS.has(tag)) {
    const fragment = documentRef.createDocumentFragment()
    for (const child of Array.from(element.childNodes)) {
      const sanitized = sanitizeNode(child, modelId, resourceType, documentRef)
      if (sanitized) fragment.append(sanitized)
    }
    return fragment
  }

  const clean = documentRef.createElement(tag)
  const allowedAttributes = new Set([
    'title',
    'align',
    ...(TAG_ATTRIBUTES[tag] ?? []),
  ])
  for (const attribute of Array.from(element.attributes)) {
    const name = attribute.name.toLowerCase()
    if (!allowedAttributes.has(name)) continue
    if (name === 'title' || name === 'alt') {
      clean.setAttribute(name, attribute.value)
      continue
    }
    if (name === 'href' || name === 'src') {
      const resolved = resolveModelUrl(attribute.value, modelId, resourceType)
      if (resolved) clean.setAttribute(name, resolved)
      continue
    }
    if (name === 'width' || name === 'height') {
      const size = attribute.value.match(/^\d{1,4}$/)?.[0]
      if (size) clean.setAttribute(name, size)
      continue
    }
    if (name === 'align') {
      const align = attribute.value.toLowerCase()
      if (['left', 'center', 'right'].includes(align)) {
        clean.setAttribute(name, align)
      }
      continue
    }
    if (name === 'open') {
      clean.setAttribute(name, '')
      continue
    }
    clean.setAttribute(name, attribute.value)
  }

  if (tag === 'a' && clean.hasAttribute('href')) {
    const href = clean.getAttribute('href') ?? ''
    if (!href.startsWith('#')) {
      clean.setAttribute('target', '_blank')
      clean.setAttribute('rel', 'noopener noreferrer')
    }
  }
  if (tag === 'img') {
    clean.setAttribute('loading', 'lazy')
    clean.setAttribute('decoding', 'async')
    clean.setAttribute('referrerpolicy', 'no-referrer')
  }

  for (const child of Array.from(element.childNodes)) {
    const sanitized = sanitizeNode(child, modelId, resourceType, documentRef)
    if (sanitized) clean.append(sanitized)
  }
  return clean
}

function hydrateMathFormulas(
  fragment: DocumentFragment,
  context: MarkdownRenderContext,
  documentRef: Document,
): void {
  const wrappers = Array.from(fragment.querySelectorAll<HTMLElement>('span, div'))

  for (const wrapper of wrappers) {
    if (wrapper.childElementCount > 0) continue

    const formula = context.formulas.get(wrapper.textContent ?? '')
    if (!formula) continue

    const target = documentRef.createElement(
      formula.displayMode && wrapper.localName === 'div' ? 'div' : 'span',
    )
    target.className = formula.displayMode ? 'math-block' : 'math-inline'

    try {
      katex.render(formula.expression, target, {
        displayMode: formula.displayMode,
        throwOnError: false,
        strict: 'ignore',
        trust: false,
        output: 'htmlAndMathml',
      })
    } catch {
      target.textContent = formula.displayMode
        ? `$$${formula.expression}$$`
        : `$${formula.expression}$`
    }

    wrapper.replaceWith(target)
  }
}

function highlightCodeBlocks(fragment: DocumentFragment): void {
  const codeBlocks = Array.from(
    fragment.querySelectorAll<HTMLElement>('pre > code'),
  )

  for (const code of codeBlocks) {
    const source = code.textContent ?? ''
    const language = (
      code.parentElement?.getAttribute('data-lang') ??
      code.getAttribute('data-lang') ??
      ''
    )
      .trim()
      .toLowerCase()

    code.classList.add('hljs')

    try {
      const result =
        language && hljs.getLanguage(language)
          ? hljs.highlight(source, {
              language,
              ignoreIllegals: true,
            })
          : hljs.highlightAuto(source)

      if (language) {
        code.classList.add(`language-${language}`)
      } else if (result.language) {
        code.classList.add(`language-${result.language}`)
      }
      code.innerHTML = result.value
    } catch {
      code.textContent = source
    }
  }
}

export function createMarkdownFragment(
  source: string,
  modelId: string,
  resourceType: 'model' | 'database' = 'model',
): DocumentFragment {
  const { body } = extractReadmeDocument(source)
  const normalizedBody = normalizeLineEndings(body)
  const context = createMarkdownRenderContext(normalizedBody)
  const html = parseBlocks(normalizedBody.split('\n'), context)
  const parsed = new DOMParser().parseFromString(html, 'text/html')
  const fragment = document.createDocumentFragment()

  for (const child of Array.from(parsed.body.childNodes)) {
    const sanitized = sanitizeNode(child, modelId, resourceType, document)
    if (sanitized) fragment.append(sanitized)
  }

  hydrateMathFormulas(fragment, context, document)
  highlightCodeBlocks(fragment)

  return fragment
}
