<script setup lang="ts">
import { computed } from 'vue'

import { arrayEnumValues, enumValues, propertyKind, propertyTitle } from '@/builder/spec'
import { Label } from '@/components/ui/label'

const props = defineProps<{
  schema: Record<string, unknown>
  modelValue: Record<string, unknown>
}>()
const emit = defineEmits<{ 'update:modelValue': [value: Record<string, unknown>] }>()

const properties = computed(() => (props.schema.properties ?? {}) as Record<string, Record<string, unknown>>)
const required = computed(() => new Set((props.schema.required as string[] | undefined) ?? []))

function valueFor(name: string): unknown {
  return props.modelValue[name]
}

function update(name: string, value: unknown): void {
  emit('update:modelValue', { ...props.modelValue, [name]: value })
}

function optionValue(value: string | number): string {
  return String(value)
}

function onEnum(name: string, raw: string, property: Record<string, unknown>): void {
  if (raw === '') {
    update(name, null)
    return
  }
  const match = enumValues(property).find((value) => String(value) === raw)
  update(name, match ?? raw)
}

function onArrayToggle(name: string, option: string | number, event: Event): void {
  const checked = (event.target as HTMLInputElement).checked
  const current = Array.isArray(valueFor(name)) ? [...(valueFor(name) as (string | number)[])] : []
  const index = current.findIndex((value) => String(value) === String(option))
  if (checked && index < 0) current.push(option)
  if (!checked && index >= 0) {
    if (current.length <= 1) return
    current.splice(index, 1)
  }
  update(name, current)
}
</script>

<template>
  <div class="grid gap-3 sm:grid-cols-2">
    <div v-for="(property, name) in properties" :key="String(name)" class="flex flex-col gap-1">
      <Label :for="`param-${String(name)}`">
        {{ propertyTitle(String(name), property) }}
        <span v-if="required.has(String(name))" aria-hidden="true"> *</span>
      </Label>
      <template v-if="propertyKind(property) === 'enum'">
        <select
          :id="`param-${String(name)}`"
          class="h-9 rounded-md border bg-transparent px-2 text-sm"
          :value="valueFor(String(name)) === null ? '' : String(valueFor(String(name)) ?? '')"
          :data-testid="`param-${String(name)}`"
          @change="onEnum(String(name), ($event.target as HTMLSelectElement).value, property)"
        >
          <option v-if="!required.has(String(name))" value="">Not set</option>
          <option v-for="option in enumValues(property)" :key="String(option)" :value="optionValue(option)">
            {{ option }}
          </option>
        </select>
      </template>
      <template v-else-if="propertyKind(property) === 'array'">
        <div class="flex flex-wrap gap-3 rounded-md border p-2" :data-testid="`param-${String(name)}`">
          <label
            v-for="option in arrayEnumValues(property)"
            :key="String(option)"
            class="flex items-center gap-1 text-sm"
          >
            <input
              type="checkbox"
              :checked="Array.isArray(valueFor(String(name))) && (valueFor(String(name)) as unknown[]).some((value) => String(value) === String(option))"
              @change="onArrayToggle(String(name), option, $event)"
            />
            {{ option }}
          </label>
          <span v-if="arrayEnumValues(property).length === 0" class="text-xs text-text-secondary">
            {{ JSON.stringify(valueFor(String(name)) ?? []) }}
          </span>
        </div>
      </template>
      <template v-else-if="propertyKind(property) === 'boolean'">
        <input
          :id="`param-${String(name)}`"
          type="checkbox"
          class="size-4"
          :checked="valueFor(String(name)) === true"
          :data-testid="`param-${String(name)}`"
          @change="update(String(name), ($event.target as HTMLInputElement).checked)"
        />
      </template>
      <template v-else-if="propertyKind(property) === 'number'">
        <input
          :id="`param-${String(name)}`"
          type="number"
          class="h-9 rounded-md border bg-transparent px-2 text-sm"
          :value="valueFor(String(name)) ?? ''"
          :data-testid="`param-${String(name)}`"
          @change="update(String(name), Number(($event.target as HTMLInputElement).value))"
        />
      </template>
      <template v-else-if="propertyKind(property) === 'string'">
        <input
          :id="`param-${String(name)}`"
          type="text"
          class="h-9 rounded-md border bg-transparent px-2 text-sm"
          :value="valueFor(String(name)) ?? ''"
          :data-testid="`param-${String(name)}`"
          @input="update(String(name), ($event.target as HTMLInputElement).value)"
        />
      </template>
      <p v-else class="text-xs text-text-secondary">{{ JSON.stringify(valueFor(String(name))) }}</p>
    </div>
  </div>
</template>
