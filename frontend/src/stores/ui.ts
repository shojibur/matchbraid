import { defineStore } from 'pinia'
import { ref } from 'vue'

import type { GameId } from '@/api/client'

/** Transient UI state only. Server data is fetched per view and never cached here. */
export const useUiStore = defineStore('ui', () => {
  const selectedGame = ref<GameId>('lol')

  function selectGame(game: GameId): void {
    selectedGame.value = game
  }

  return { selectedGame, selectGame }
})
