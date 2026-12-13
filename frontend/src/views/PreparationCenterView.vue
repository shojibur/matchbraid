<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import { ApiError, type Game, type GameId, type PreparationCreateRequest } from '@/api/client'
import { useApi } from '@/api/inject'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import PageHero from '@/components/hero/PageHero.vue'
import TeamIdentity from '@/components/TeamIdentity.vue'
import StatusIndicator from '@/components/StatusIndicator.vue'
import { gameNames } from '@/components/status'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { usePreparationStore } from '@/stores/preparation'
import { useUiStore } from '@/stores/ui'

const api = useApi()
const router = useRouter()
const store = usePreparationStore()
const ui = useUiStore()

const games = ref<Game[]>([])
const gamesError = ref<ApiError | null>(null)
const creating = ref(false)
const createError = ref<ApiError | null>(null)

const form = reactive({
  game: ui.selectedGame as GameId,
  our_team: '',
  opponent: '',
  planned_match_date: '',
  best_of: 3 as 1 | 3 | 5,
  title: '',
  coach_notes: '',
  historical_period: 'Unavailable',
  tournament_context: 'Unavailable',
  objectives: '',
})

const canCreate = computed(
  () =>
    !creating.value &&
    form.title.trim().length > 0 &&
    form.our_team.trim().length > 0 &&
    form.opponent.trim().length > 0 &&
    form.planned_match_date.length > 0,
)

function asError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

function explicitContext(value: string): string {
  return value.trim() || 'Unavailable'
}

async function loadGames(): Promise<void> {
  gamesError.value = null
  try {
    games.value = await api.games()
    if (!games.value.some((game) => game.game_id === form.game)) {
      form.game = games.value[0]?.game_id ?? 'lol'
    }
  } catch (caught) {
    gamesError.value = asError(caught)
  }
}

async function createPreparation(): Promise<void> {
  if (!canCreate.value) return
  creating.value = true
  createError.value = null
  const body: PreparationCreateRequest = {
    game: form.game,
    our_team: form.our_team.trim(),
    opponent: form.opponent.trim(),
    planned_match_date: form.planned_match_date,
    best_of: form.best_of,
    title: form.title.trim(),
    coach_notes: form.coach_notes,
    historical_period: explicitContext(form.historical_period),
    tournament_context: explicitContext(form.tournament_context),
    objectives: form.objectives
      .split('\n')
      .map((item) => item.trim())
      .filter(Boolean),
  }
  try {
    const session = await store.createSession(api, body)
    await router.push({ name: 'preparation', params: { id: session.session_id } })
  } catch (caught) {
    createError.value = asError(caught)
  } finally {
    creating.value = false
  }
}

onMounted(() => {
  void loadGames()
  void store.loadSessions(api)
})
</script>

<template>
  <div class="flex flex-col gap-6">
    <PageHero
      image="/assets/matchbraid/match-preparation.webp"
      position="center 55%"
      eyebrow="Plan · scout · brief"
      title="Match Preparation"
      description="Create a match-specific session, attach validated workspaces, and prepare a Coach Brief. Unavailable context is stored explicitly, never replaced with an invented catalog."
    />

    <div class="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>New preparation</CardTitle>
          <CardDescription>Minimum context: game, teams, date, series format, and a title.</CardDescription>
        </CardHeader>
        <CardContent>
          <form class="flex flex-col gap-3" data-testid="preparation-create-form" @submit.prevent="createPreparation">
            <div class="flex flex-col gap-1.5">
              <Label for="preparation-game">Game</Label>
              <select
                id="preparation-game"
                v-model="form.game"
                class="h-9 rounded-md border bg-transparent px-3 text-sm"
                data-testid="preparation-game"
              >
                <option v-for="game in games" :key="game.game_id" :value="game.game_id" class="bg-elevated">
                  {{ game.name }}
                </option>
                <option v-if="games.length === 0" value="lol" class="bg-elevated">League of Legends</option>
              </select>
              <p v-if="gamesError" class="text-xs text-error">Games could not be loaded; the stored game may be unavailable.</p>
            </div>

            <div class="grid gap-3 sm:grid-cols-2">
              <div class="flex flex-col gap-1.5">
                <Label for="preparation-our-team">Our team</Label>
                <Input
                  id="preparation-our-team"
                  v-model="form.our_team"
                  maxlength="80"
                  placeholder="Team name"
                  data-testid="preparation-our-team"
                />
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="preparation-opponent">Opponent</Label>
                <Input
                  id="preparation-opponent"
                  v-model="form.opponent"
                  maxlength="80"
                  placeholder="Opponent name"
                  data-testid="preparation-opponent"
                />
              </div>
            </div>

            <div class="grid gap-3 sm:grid-cols-2">
              <div class="flex flex-col gap-1.5">
                <Label for="preparation-date">Planned match date</Label>
                <Input
                  id="preparation-date"
                  v-model="form.planned_match_date"
                  type="date"
                  data-testid="preparation-date"
                />
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="preparation-best-of">Series format</Label>
                <select
                  id="preparation-best-of"
                  v-model="form.best_of"
                  class="h-9 rounded-md border bg-transparent px-3 text-sm"
                  data-testid="preparation-best-of"
                >
                  <option v-for="format in [1, 3, 5]" :key="format" :value="format" class="bg-elevated">
                    Best of {{ format }}
                  </option>
                </select>
              </div>
            </div>

            <div class="flex flex-col gap-1.5">
              <Label for="preparation-title">Preparation title</Label>
              <Input
                id="preparation-title"
                v-model="form.title"
                maxlength="120"
                placeholder="e.g. Semifinal opponent preparation"
                data-testid="preparation-title"
              />
            </div>

            <div class="flex flex-col gap-1.5">
              <Label for="preparation-notes">Coach notes</Label>
              <Textarea
                id="preparation-notes"
                v-model="form.coach_notes"
                maxlength="4000"
                placeholder="Context for the staff; these notes are coach-authored."
                data-testid="preparation-notes"
              />
            </div>

            <div class="grid gap-3 sm:grid-cols-2">
              <div class="flex flex-col gap-1.5">
                <Label for="preparation-historical-period">Historical period</Label>
                <Input
                  id="preparation-historical-period"
                  v-model="form.historical_period"
                  maxlength="160"
                  data-testid="preparation-historical-period"
                />
                <p class="text-xs text-text-secondary">Leave as “Unavailable” when the period is unknown.</p>
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="preparation-tournament-context">Tournament context</Label>
                <Input
                  id="preparation-tournament-context"
                  v-model="form.tournament_context"
                  maxlength="160"
                  data-testid="preparation-tournament-context"
                />
                <p class="text-xs text-text-secondary">Leave as “Unavailable” when the tournament context is unknown.</p>
              </div>
            </div>

            <div class="flex flex-col gap-1.5">
              <Label for="preparation-objectives">Objectives (one per line)</Label>
              <Textarea
                id="preparation-objectives"
                v-model="form.objectives"
                placeholder="Review opponent draft tendencies\nConfirm Fearless branch plan"
                data-testid="preparation-objectives"
              />
            </div>

            <Button type="submit" :disabled="!canCreate" data-testid="create-preparation">
              {{ creating ? 'Creating…' : 'Create preparation' }}
            </Button>
            <ErrorState v-if="createError" title="The preparation was not created" :error="createError">
              <ul class="list-disc pl-5 text-xs text-text-secondary">
                <li v-for="issue in createError.issues" :key="`${issue.code}:${issue.field_path}`">{{ issue.message }}</li>
              </ul>
            </ErrorState>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Preparation sessions</CardTitle>
          <CardDescription>Sessions are stored by the API and can be reopened without AI.</CardDescription>
        </CardHeader>
        <CardContent>
          <LoadingState v-if="store.status === 'loading'" label="Loading preparation sessions" />
          <ErrorState
            v-else-if="store.status === 'error'"
            title="Preparation sessions could not be loaded"
            :error="store.error"
            :retry="() => store.loadSessions(api)"
          />
          <EmptyState
            v-else-if="store.sessions.length === 0"
            title="No preparation sessions yet"
            description="Create one with the form to begin a match-specific workflow."
          />
          <ul v-else class="divide-y" data-testid="preparation-list">
            <li
              v-for="session in store.sessions"
              :key="session.session_id"
              class="flex flex-wrap items-center justify-between gap-2 py-3"
              :data-testid="`preparation-item-${session.session_id}`"
            >
              <div class="min-w-0">
                <RouterLink
                  :to="{ name: 'preparation', params: { id: session.session_id } }"
                  class="font-medium hover:underline"
                  :data-testid="`preparation-link-${session.session_id}`"
                >
                  {{ session.title }}
                </RouterLink>
                <p class="text-xs text-text-secondary">
                  {{ gameNames[session.game] ?? session.game }} ·
                  <TeamIdentity :name="session.our_team" /> vs
                  <TeamIdentity :name="session.opponent" /> ·
                  Bo{{ session.best_of }} · {{ session.planned_match_date }}
                </p>
                <p class="font-mono text-xs text-text-secondary">
                  revision {{ session.revision }} · updated {{ session.updated_at }}
                </p>
              </div>
              <StatusIndicator
                :tone="session.status === 'ready' ? 'success' : 'neutral'"
                :label="session.status === 'ready' ? 'Ready' : 'Draft'"
              />
            </li>
          </ul>
        </CardContent>
      </Card>
    </div>
  </div>
</template>