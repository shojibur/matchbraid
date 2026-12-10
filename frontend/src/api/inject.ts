import { type InjectionKey, inject } from 'vue'

import { api, type Api } from './client'

export const apiKey: InjectionKey<Api> = Symbol('matchbraid-api')

/** The API client provided by the app (tests provide a client with a stubbed fetch). */
export function useApi(): Api {
  return inject(apiKey, api)
}
