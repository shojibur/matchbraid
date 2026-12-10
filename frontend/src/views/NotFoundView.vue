<script setup lang="ts">
import EmptyState from '@/components/EmptyState.vue'
</script>

<template>
  <EmptyState title="Page not found" description="This route is not part of the implemented application.">
    <RouterLink to="/" class="text-sm underline">Return to the Command Center</RouterLink>
  </EmptyState>
</template>
