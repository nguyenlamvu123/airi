<script setup lang="ts">
import { parseHistoryGameMessage, useHistoryGameStore } from '@proj-airi/stage-ui/stores/history-game'
import { Button } from '@proj-airi/ui'
import { useEventListener } from '@vueuse/core'
import { computed, useTemplateRef } from 'vue'
import { useI18n } from 'vue-i18n'

/**
 * Game URL when `VITE_HISTORY_GAME_URL` is unset: the Python game server serves this
 * build at `/` and the game at `/game`, so the iframe stays same-origin.
 */
const DEFAULT_GAME_URL = '/game'

const historyGameStore = useHistoryGameStore()
const { t } = useI18n()
const gameFrame = useTemplateRef<HTMLIFrameElement>('gameFrame')

// `embed=airi` tells the game that AIRI reads the narration, so the game page does not
// play the same voice file a second time.
const gameUrl = computed(() => {
  const url = new URL(import.meta.env.VITE_HISTORY_GAME_URL || DEFAULT_GAME_URL, window.location.href)
  url.searchParams.set('embed', 'airi')
  return url
})

useEventListener(window, 'message', (event: MessageEvent) => {
  // Only the iframe mounted here, served from the configured game origin, may drive narration.
  // Other windows (browser extensions, dev tools, a stale iframe) also post into this window.
  if (!gameFrame.value || event.source !== gameFrame.value.contentWindow)
    return
  if (event.origin !== gameUrl.value.origin)
    return

  const message = parseHistoryGameMessage(event.data)
  if (!message)
    return

  historyGameStore.handleMessage(message, gameUrl.value.href)
})
</script>

<template>
  <div :class="['relative flex flex-col', 'overflow-hidden rounded-xl', 'bg-white/60 dark:bg-black/40 backdrop-blur-md']">
    <div :class="['absolute right-2 top-2 z-10']">
      <Button
        icon="i-solar:close-circle-bold-duotone"
        variant="secondary"
        size="sm"
        shape="square"
        :title="t('stage.history-game.exit')"
        :aria-label="t('stage.history-game.exit')"
        @click="historyGameStore.exit()"
      />
    </div>
    <iframe
      ref="gameFrame"
      :src="gameUrl.href"
      :title="t('stage.history-game.title')"
      allow="autoplay"
      :class="['h-full w-full flex-1', 'border-none']"
    />
  </div>
</template>
