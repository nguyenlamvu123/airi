import type { InferOutput } from 'valibot'

import { defineStore } from 'pinia'
import { literal, nonEmpty, object, optional, pipe, safeParse, string, variant } from 'valibot'
import { ref } from 'vue'

import { findCommandKeywords } from './command-keywords'

/** `states.json` command name whose keywords (e.g. "gamelichsuviet") open the history game. */
export const HISTORY_GAME_COMMAND = 'history-game'

const MESSAGE_SOURCE = 'airi-history-game'

const narrateMessageSchema = object({
  source: literal(MESSAGE_SOURCE),
  version: literal(1),
  type: literal('narrate'),
  id: pipe(string(), nonEmpty()),
  text: string(),
  voiceUrl: optional(pipe(string(), nonEmpty())),
})

const stopMessageSchema = object({
  source: literal(MESSAGE_SOURCE),
  version: literal(1),
  type: literal('stop'),
})

const exitMessageSchema = object({
  source: literal(MESSAGE_SOURCE),
  version: literal(1),
  type: literal('exit'),
})

const historyGameMessageSchema = variant('type', [
  narrateMessageSchema,
  stopMessageSchema,
  exitMessageSchema,
])

/**
 * One `postMessage` envelope sent by the history game iframe to its AIRI host (protocol version 1).
 *
 * The game owns the narration text and the pre-rendered voice file; AIRI never sends anything back.
 * Contract source: `vir_pet/docs/superpowers/specs/2026-11-26-game-lich-su-design.md`, section 5.1.
 */
export type HistoryGameMessage = InferOutput<typeof historyGameMessageSchema>

/** A narrator line ready for Stage playback. */
export interface HistoryGameNarration {
  /** Game-side line id; also used as the playback item id so a repeated message plays once. */
  id: string
  /** Text shown as caption while the voice plays. */
  text: string
  /** Absolute URL of the pre-rendered voice file; absent when the game has no voice for this line. */
  voiceUrl?: string
}

/** Playback request forwarded from the game panel to whichever Stage is mounted. */
export type HistoryGamePlaybackEvent
  = | { type: 'narrate', narration: HistoryGameNarration }
    | { type: 'stop', reason: string }

type HistoryGamePlaybackListener = (event: HistoryGamePlaybackEvent) => void

/**
 * Validates untrusted `message` event data from the game iframe.
 *
 * Returns `undefined` for anything that is not a version 1 envelope, so callers can ignore
 * unrelated messages (browser extensions and dev tools also post into the window).
 */
export function parseHistoryGameMessage(data: unknown): HistoryGameMessage | undefined {
  const result = safeParse(historyGameMessageSchema, data)
  return result.success ? result.output : undefined
}

/**
 * State of the history game mode.
 *
 * - `available`: runtime flag set by a host app that can render the game panel (stage-web only).
 *   Chat inputs only treat the keyword as a command when it is true, so desktop keeps sending it
 *   to the LLM as plain text instead of entering a mode nothing renders.
 * - `active`: the game panel is shown and chat is hidden. Not persisted: a reload returns to chat.
 *
 * Narration is a fire-and-forget event stream to the mounted Stage; when no Stage listens
 * (e.g. while it is still loading) the line is dropped and the game text stays readable in the panel.
 */
export const useHistoryGameStore = defineStore('history-game', () => {
  const available = ref(false)
  const active = ref(false)
  const listeners = new Set<HistoryGamePlaybackListener>()

  // Keywords come from a build-time JSON import, so resolving them once per store is enough.
  const commandKeywords = findCommandKeywords(HISTORY_GAME_COMMAND).map(keyword => keyword.trim().toLowerCase())

  function emit(event: HistoryGamePlaybackEvent) {
    for (const listener of listeners)
      listener(event)
  }

  /** Whole-message match (trimmed, case-insensitive), so "gamelichsuviet là gì?" still goes to the LLM. */
  function matchCommand(text: string) {
    const normalized = text.trim().toLowerCase()
    return normalized.length > 0 && commandKeywords.includes(normalized)
  }

  function enter() {
    active.value = true
  }

  function exit() {
    if (!active.value)
      return

    active.value = false
    emit({ type: 'stop', reason: 'history-game-exit' })
  }

  /**
   * Enters the game when a chat message is exactly a history-game keyword.
   *
   * Returns `true` when the message was consumed, so the caller must not send it to the LLM.
   */
  function tryEnterFromChat(text: string) {
    if (!available.value || !matchCommand(text))
      return false

    enter()
    return true
  }

  /**
   * Applies one validated message from the game iframe.
   *
   * `baseUrl` is the iframe URL; relative `voiceUrl` values resolve against it because the game
   * server owns those paths. Messages arriving after exit belong to an unmounted iframe and are dropped.
   */
  function handleMessage(message: HistoryGameMessage, baseUrl: string) {
    if (!active.value)
      return

    switch (message.type) {
      case 'narrate':
        emit({
          type: 'narrate',
          narration: {
            id: message.id,
            text: message.text,
            voiceUrl: message.voiceUrl ? new URL(message.voiceUrl, baseUrl).href : undefined,
          },
        })
        return
      case 'stop':
        emit({ type: 'stop', reason: 'history-game-stop' })
        return
      case 'exit':
        exit()
    }
  }

  /** Registers a playback listener (Stage). Returns the unsubscribe function. */
  function onPlayback(listener: HistoryGamePlaybackListener) {
    listeners.add(listener)
    return () => {
      listeners.delete(listener)
    }
  }

  return {
    available,
    active,
    matchCommand,
    enter,
    exit,
    tryEnterFromChat,
    handleMessage,
    onPlayback,
  }
})
