/// <reference types="vite/client" />
/// <reference types="../../vite-env.d.ts" />

interface ImportMetaEnv {
  readonly VITE_APP_TARGET_HUGGINGFACE_SPACE: string
  /**
   * URL of the history game page embedded by the game mode panel.
   *
   * @default '/game' (same origin: the Python game server also serves this build)
   */
  readonly VITE_HISTORY_GAME_URL?: string
  // more env variables...
}
