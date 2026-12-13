import type {
  ComponentEntry,
  GameId,
  ComponentInstance,
  FilterOption,
  Metric,
  Position,
  PredefinedToolEntry,
  SharedFilter,
  WorkspaceSpec,
} from '@/api/client'

export type DataMode = 'synthetic' | 'grid_metadata'
export type ParameterValue = string | number | boolean | null | (string | number)[]

const DRAFT_CAPABILITIES: Record<string, string[]> = {
  'draft.selection-board': [
    'CAP-RULE-001',
    'CAP-RULE-002',
    'CAP-RULE-003',
    'CAP-RULE-004',
    'CAP-RULE-005',
    'CAP-RULE-007',
  ],
  'draft.validation-summary': ['CAP-RULE-001', 'CAP-RULE-003', 'CAP-RULE-004', 'CAP-RULE-007'],
}

const FILTER_LABELS: Record<string, string> = {
  team: 'Team',
  opponent: 'Opponent',
  patch: 'Patch',
  comparison_team: 'Comparison team',
  comparison_player: 'Comparison player',
  comparison_patch: 'Comparison patch',
  player: 'Player',
  series_format: 'Series format',
}

export function cloneSpec<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

export function availabilityFor(
  availability: { synthetic: string; metadata?: string },
  mode: DataMode,
): string {
  return mode === 'grid_metadata' ? (availability.metadata ?? 'unavailable') : availability.synthetic
}

export function availableComponents(
  catalog: ComponentEntry[],
  game: GameId,
  mode: DataMode,
): ComponentEntry[] {
  return catalog.filter(
    (entry) => entry.games.includes(game) && availabilityFor(entry.availability, mode) === 'available',
  )
}

export function availableMetrics(metrics: Metric[], game: GameId, mode: DataMode): Metric[] {
  return metrics.filter(
    (metric) => metric.game === game && availabilityFor(metric.availability, mode) === 'available',
  )
}

export function metricsForComponent(
  componentId: string,
  metrics: Metric[],
  game: GameId,
  mode: DataMode,
): Metric[] {
  return availableMetrics(metrics, game, mode).filter((metric) =>
    metric.component_ids.includes(componentId),
  )
}

export function componentEntry(
  catalog: ComponentEntry[],
  componentId: string,
): ComponentEntry | undefined {
  return catalog.find((entry) => entry.component_id === componentId)
}

export function metricEntry(metrics: Metric[], metricId: string | null): Metric | undefined {
  return metricId === null ? undefined : metrics.find((metric) => metric.metric_id === metricId)
}

export function filterLabel(kind: string): string {
  return FILTER_LABELS[kind] ?? kind.replaceAll('_', ' ')
}

export function nextLocalId(spec: WorkspaceSpec, base: string): string {
  const existing = new Set(spec.components.map((component) => component.instance_id))
  const root = base.replaceAll('.', '-').replace(/[^a-z0-9-]/g, '-').replace(/^-+|-+$/g, '') || 'component'
  let candidate = root
  let index = 2
  while (existing.has(candidate)) {
    candidate = `${root}-${index}`
    index += 1
  }
  return candidate
}

export function nextFilterId(spec: WorkspaceSpec, kind: string): string {
  const existing = new Set(spec.shared_filters.map((filter) => filter.filter_id))
  const root = kind.replaceAll('_', '-')
  let candidate = root
  let index = 2
  while (existing.has(candidate)) {
    candidate = `${root}-${index}`
    index += 1
  }
  return candidate
}

function propertyVariant(property: Record<string, unknown>): Record<string, unknown> {
  const variants = property.anyOf
  if (Array.isArray(variants)) {
    const nonNull = variants.find(
      (variant) => typeof variant === 'object' && variant !== null && (variant as { type?: string }).type !== 'null',
    )
    if (typeof nonNull === 'object' && nonNull !== null) return nonNull as Record<string, unknown>
  }
  return property
}

export function propertyKind(property: Record<string, unknown>): string {
  const variant = propertyVariant(property)
  if (Array.isArray(variant.enum) || 'const' in variant) return 'enum'
  if (variant.type === 'boolean') return 'boolean'
  if (variant.type === 'integer' || variant.type === 'number') return 'number'
  if (variant.type === 'array') return 'array'
  if (variant.type === 'string') return 'string'
  return 'unknown'
}

export function enumValues(property: Record<string, unknown>): (string | number)[] {
  const variant = propertyVariant(property)
  if (Array.isArray(variant.enum)) return variant.enum as (string | number)[]
  if ('const' in variant && (typeof variant.const === 'string' || typeof variant.const === 'number')) {
    return [variant.const]
  }
  return []
}

export function arrayEnumValues(property: Record<string, unknown>): (string | number)[] {
  const variant = propertyVariant(property)
  const items = variant.items
  if (typeof items === 'object' && items !== null && Array.isArray((items as { enum?: unknown }).enum)) {
    return (items as { enum: (string | number)[] }).enum
  }
  return []
}

export function propertyTitle(name: string, property: Record<string, unknown>): string {
  return typeof property.title === 'string' ? property.title : name.replaceAll('_', ' ')
}

export function defaultParameters(
  component: ComponentEntry,
  metricId: string | null,
): Record<string, ParameterValue> {
  const schema = component.parameter_schema
  const properties = (schema.properties ?? {}) as Record<string, Record<string, unknown>>
  const required = new Set((schema.required as string[] | undefined) ?? [])
  const result: Record<string, ParameterValue> = {}
  for (const [name, property] of Object.entries(properties)) {
    const kind = propertyKind(property)
    if (name === 'measure') {
      result[name] = component.component_id === 'chart.comparison' ? 'eligible_outcome_count' : 'count'
    } else if (name === 'group_by') result[name] = ['map', 'side']
    else if (name === 'split_by') {
      result[name] = metricId === 'lol.draft.observed-counts.v1' ? ['pick', 'ban'] : ['observed_game']
    } else if (name === 'sort') result[name] = 'count_desc'
    else if (name === 'show_sample_status') result[name] = true
    else if (name === 'best_of') result[name] = 3
    else if (name === 'rules_profile_id') result[name] = 'lol-fst-2025-fearless-v1'
    else if (name === 'champion_catalog_version') result[name] = 'synthetic-fearless-champions-v1'
    else if (name === 'pool_source') result[name] = 'coach_authored'
    else if (name === 'show_rule_sources') result[name] = true
    else if (name === 'marker_size') result[name] = 6
    else if (name === 'density_bins') result[name] = 10
    else if (name === 'region_id') result[name] = null
    else if (kind === 'enum') result[name] = enumValues(property)[0] ?? null
    else if (kind === 'boolean') result[name] = false
    else if (kind === 'number') {
      const variant = propertyVariant(property)
      result[name] = typeof variant.minimum === 'number' ? variant.minimum : 0
    }
    else if (kind === 'array') result[name] = []
    else if (required.has(name)) result[name] = ''
  }
  return result
}

export function templateComponent(
  tools: PredefinedToolEntry[],
  componentId: string,
): ComponentInstance | undefined {
  for (const tool of tools) {
    const found = tool.spec.components.find((component) => component.component_id === componentId)
    if (found) return found
  }
  return undefined
}

export function newComponent(
  spec: WorkspaceSpec,
  component: ComponentEntry,
  metrics: Metric[],
  tools: PredefinedToolEntry[],
  metricId: string | null,
  position: Position,
  instanceId?: string,
): ComponentInstance {
  const template = templateComponent(tools, component.component_id)
  const metric = metricEntry(metrics, metricId)
  const requiredCapabilities = metric
    ? [...metric.required_capabilities]
    : (template?.required_capabilities ?? DRAFT_CAPABILITIES[component.component_id] ?? [])
  return {
    instance_id: instanceId ?? nextLocalId(spec, component.component_id),
    component_id: component.component_id,
    component_version: component.version,
    metric_id: metricId,
    parameters: defaultParameters(component, metricId),
    position,
    required_capabilities: requiredCapabilities,
    evidence_policy: {
      required: true,
      allowed_classifications: [...component.evidence_classifications],
    },
  }
}

export function findFreePosition(spec: WorkspaceSpec, w: number, h: number): Position {
  const columns = spec.layout.columns
  for (let y = 0; y + h <= 200; y += 1) {
    for (let x = 0; x + w <= columns; x += 1) {
      const candidate = { x, y, w, h }
      if (
        !spec.components.some((component) =>
          rectanglesOverlap(candidate, component.position),
        )
      ) {
        return candidate
      }
    }
  }
  return { x: 0, y: 0, w: Math.min(w, columns), h }
}

export function rectanglesOverlap(a: Position, b: Position): boolean {
  return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h
}

export function validPosition(spec: WorkspaceSpec, index: number, position: Position): boolean {
  if (
    position.x < 0 ||
    position.y < 0 ||
    position.w < 1 ||
    position.h < 1 ||
    position.x + position.w > spec.layout.columns ||
    position.y + position.h > 200
  ) {
    return false
  }
  return !spec.components.some(
    (component, otherIndex) => otherIndex !== index && rectanglesOverlap(position, component.position),
  )
}

export function compatibleFilterKinds(
  instance: ComponentInstance,
  catalog: ComponentEntry[],
  metrics: Metric[],
): string[] {
  if (instance.metric_id !== null) {
    return metricEntry(metrics, instance.metric_id)?.filter_kinds ?? []
  }
  return componentEntry(catalog, instance.component_id)?.filter_kinds ?? []
}

export function syncRequirements(spec: WorkspaceSpec): void {
  const metricIds = new Set<string>()
  const capabilityIds = new Set<string>()
  for (const component of spec.components) {
    if (component.metric_id !== null) metricIds.add(component.metric_id)
    for (const capability of component.required_capabilities) capabilityIds.add(capability)
  }
  spec.data_requirements = {
    metrics: [...metricIds].sort(),
    capabilities: [...capabilityIds].sort(),
    coverage_policy: 'require_all',
  }
}

export function syncFilters(
  spec: WorkspaceSpec,
  catalog: ComponentEntry[],
  metrics: Metric[],
  availableFilterKinds: Set<string>,
): string[] {
  const removed: string[] = []
  const components = new Map(spec.components.map((component) => [component.instance_id, component]))
  for (const filter of [...spec.shared_filters]) {
    const compatible = new Set(
      spec.components
        .filter((component) =>
          compatibleFilterKinds(component, catalog, metrics).includes(filter.kind),
        )
        .map((component) => component.instance_id),
    )
    const nextScope = filter.component_scope.filter(
      (instanceId) => compatible.has(instanceId) && components.has(instanceId),
    )
    if (nextScope.length === 0 || !availableFilterKinds.has(filter.kind)) {
      removed.push(filter.filter_id)
      spec.shared_filters.splice(spec.shared_filters.indexOf(filter), 1)
    } else {
      filter.component_scope = nextScope
    }
  }
  spec.interactions = spec.shared_filters.map((filter) => ({
    interaction_id: `${filter.filter_id}-filter`,
    source_filter_id: filter.filter_id,
    event: 'filter.changed',
    targets: [...filter.component_scope],
    action: 'requery',
  }))
  return removed
}

export function blankSpec(game: string): WorkspaceSpec {
  return {
    schema_version: 1,
    workspace: {
      id: null,
      title: 'Untitled workspace',
      description: '',
      game: game as WorkspaceSpec['workspace']['game'],
      revision: 1,
      origin: { kind: 'predefined_tool', template_id: null },
    },
    data_requirements: { capabilities: [], metrics: [], coverage_policy: 'require_all' },
    layout: { columns: 12, row_height: 24, gap: 16 },
    components: [],
    shared_filters: [],
    interactions: [],
    evidence_references: [],
    scenarios: [],
  }
}

export function resetSpecFromTool(tool: PredefinedToolEntry): WorkspaceSpec {
  const spec = cloneSpec(tool.spec)
  spec.workspace.id = null
  spec.workspace.revision = 1
  return spec
}

export function sharedFilterDefaultOptions(
  filter: SharedFilter,
  options: Record<string, FilterOption[]>,
): FilterOption[] {
  const available = options[filter.kind] ?? []
  if (filter.default !== null && !available.some((option) => option.value === filter.default)) {
    return [{ value: filter.default, label: filter.default }, ...available]
  }
  return available
}
