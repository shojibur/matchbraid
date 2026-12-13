<script setup lang="ts">
withDefaults(
  defineProps<{
    image: string
    position?: string
    compact?: boolean
    label?: string
  }>(),
  { position: 'center center', compact: false, label: '' },
)
</script>

<template>
  <section
    class="relative isolate overflow-hidden rounded-xl border bg-elevated print:hidden"
    :class="compact ? 'min-h-28' : 'min-h-48 md:min-h-56'"
    :aria-label="label || undefined"
  >
    <img
      :src="image"
      alt=""
      aria-hidden="true"
      class="absolute inset-0 -z-20 h-full w-full object-cover"
      :style="{ objectPosition: position }"
      loading="eager"
      decoding="async"
    />
    <div
      class="absolute inset-0 -z-10"
      style="background: linear-gradient(90deg, rgba(3, 5, 12, 0.96) 0%, rgba(3, 5, 12, 0.86) 42%, rgba(3, 5, 12, 0.55) 72%, rgba(3, 5, 12, 0.35) 100%);"
      aria-hidden="true"
    />
    <div class="relative h-full">
      <slot />
    </div>
  </section>
</template>
