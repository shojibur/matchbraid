<script setup lang="ts">
import HeroBackdrop from './HeroBackdrop.vue'

withDefaults(
  defineProps<{
    image: string
    title: string
    description?: string
    eyebrow?: string
    position?: string
    compact?: boolean
    titleTestId?: string
  }>(),
  { description: '', eyebrow: '', position: 'center center', compact: false, titleTestId: undefined },
)
</script>

<template>
  <HeroBackdrop :image="image" :position="position" :compact="compact" :label="title">
    <div class="flex h-full flex-col justify-end gap-2 p-5 md:p-7">
      <p v-if="eyebrow" class="text-xs font-semibold uppercase tracking-[0.18em] text-brand-accent">
        {{ eyebrow }}
      </p>
      <h1 class="text-2xl font-semibold tracking-tight text-white md:text-3xl" :data-testid="titleTestId">
        {{ title }}
      </h1>
      <p v-if="description" class="max-w-3xl text-sm text-white/80 md:text-base">
        {{ description }}
      </p>
      <div class="mt-2 flex flex-wrap items-center gap-2">
        <slot name="actions" />
      </div>
      <slot />
    </div>
  </HeroBackdrop>
</template>
