<script setup lang="ts">
import type { Live2DLipSync, Live2DLipSyncOptions } from '@proj-airi/model-driver-lipsync'
import type { Profile } from '@proj-airi/model-driver-lipsync/shared/wlipsync'
import type { VrmInteractionTarget } from '@proj-airi/stage-ui-three'
import type { SpeechProviderWithExtraOptions } from '@xsai-ext/providers/utils'
import type { UnElevenLabsOptions } from 'unspeech'

import type { EmotionPayload } from '../../constants/emotions'
import type { SpeechTransport, StageTtsSession, StreamingSessionSnapshot } from '../../libs/speech/tts-session'
import type { HistoryGameNarration } from '../../stores/history-game'

import { sleep } from '@moeru/std'
import { createLive2DLipSync } from '@proj-airi/model-driver-lipsync'
import { wlipsyncProfile } from '@proj-airi/model-driver-lipsync/shared/wlipsync'
import { createPlaybackManager, createPriorityResolver, createSpeechPipeline, normalizeActPayload } from '@proj-airi/pipelines-audio'
import { Live2DScene, useLive2dParams } from '@proj-airi/stage-ui-live2d'
import { MMDScene } from '@proj-airi/stage-ui-mmd'
import { SpineScene } from '@proj-airi/stage-ui-spine'
import { ThreeScene } from '@proj-airi/stage-ui-three'
import { animations } from '@proj-airi/stage-ui-three/assets/vrm'
import { createQueue } from '@proj-airi/stream-kit'
import { Callout } from '@proj-airi/ui'
import { useBroadcastChannel, useElementBounding } from '@vueuse/core'
// import { createTransformers } from '@xsai-transformers/embed'
// import embedWorkerURL from '@xsai-transformers/embed/worker?worker&url'
// import { embed } from '@xsai/embed'
import { generateSpeech } from '@xsai/generate-speech'
import { storeToRefs } from 'pinia'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

import { useSettingsLive2d } from '../../../../stage-ui-live2d/src/composables/live2d/live2d'
import { useAnalytics } from '../../composables/use-analytics'
import { useDuckDb } from '../../composables/use-duck-db'
import { useIOTraceBridge } from '../../composables/use-io-trace-bridge'
import { initIOTracer } from '../../composables/use-io-tracer'
import { useSpeechPipelineAnalytics } from '../../composables/use-speech-pipeline-analytics'
import { Emotion, EMOTION_EmotionMotionName_value, EMOTION_VRMExpressionName_value, EmotionThinkMotionName } from '../../constants/emotions'
import { getDefaultStreamingModel, getDefinedProvider } from '../../libs/providers/providers'
import { OFFICIAL_SPEECH_PROVIDER_ID, OFFICIAL_SPEECH_STREAMING_PROVIDER_ID } from '../../libs/providers/providers/official'
import { bindSpeakingStateToPlaybackManager } from '../../libs/speech/playback-speaking-state'
import { createStageTtsSession } from '../../libs/speech/tts-session'
import { useAudioContext, useSpeakingStore } from '../../stores/audio'
import { useBackgroundStore } from '../../stores/background'
import { useCharacterStatesStore } from '../../stores/character-states'
import { useChatOrchestratorStore } from '../../stores/chat'
import { useHistoryGameStore } from '../../stores/history-game'
import { useImageViewControl } from '../../stores/image-view-control'
import { useKeywordReactionsStore } from '../../stores/keyword-reactions'
import { useLlmStreamingControlStore } from '../../stores/llm-streaming-control'
import { useAiriCardStore } from '../../stores/modules'
import { useSpeechStore } from '../../stores/modules/speech'
import { useProvidersStore } from '../../stores/providers'
import { useSettings } from '../../stores/settings'
import { useSpeechOutputControlStore } from '../../stores/speech-output-control'
import { useSpeechRuntimeStore } from '../../stores/speech-runtime'

const props = withDefaults(defineProps<{
  cursorPosition?: { x: number, y: number }
  enableOrbitControls?: boolean
  paused?: boolean
}>(), {
  enableOrbitControls: true,
  paused: false,
})

const componentState = defineModel<'pending' | 'loading' | 'mounted'>('state', { default: 'pending' })

const { getDb } = useDuckDb()
// const transformersProvider = createTransformers({ embedWorkerURL })

const vrmViewerRef = ref<InstanceType<typeof ThreeScene>>()
const live2dSceneRef = ref<InstanceType<typeof Live2DScene>>()
const spineSceneRef = ref<InstanceType<typeof SpineScene>>()
const mmdSceneRef = ref<InstanceType<typeof MMDScene>>()

const settingsStore = useSettings()
const {
  stageModelRenderer,
  stageViewControlsEnabled,
  stageModelSelectedUrl,
  stageModelSelected,
  themeColorsHue,
  themeColorsHueDynamic,

} = storeToRefs(settingsStore)
const {
  live2dShadowEnabled,
  live2dMaxFps,
  live2dRenderScale,
} = storeToRefs(useSettingsLive2d())
const {
  spinePremultipliedAlpha,
  spineDefaultMixDuration,
  spineIdleAnimationEnabled,
  spineMaxFps,
  spineRenderScale,
} = storeToRefs(settingsStore)
const { mouthOpenSize, nowSpeaking } = storeToRefs(useSpeakingStore())
const { audioContext } = useAudioContext()
const currentAudioSource = ref<AudioBufferSourceNode>()
const { latestStopRequest } = storeToRefs(useSpeechOutputControlStore())
const lastVrmInteractionAt = new Map<VrmInteractionTarget, number>()
const VRM_INTERACTION_COOLDOWN_MS = 450

function getVrmInteractionExpression(target: VrmInteractionTarget) {
  if (target === 'head')
    return 'happy'
  if (target === 'leftFoot' || target === 'rightFoot')
    return 'relaxed'
  return 'surprised'
}

function onVRMInteract(target: VrmInteractionTarget) {
  const now = Date.now()
  const lastTriggeredAt = lastVrmInteractionAt.get(target) ?? 0
  if (now - lastTriggeredAt < VRM_INTERACTION_COOLDOWN_MS)
    return
  lastVrmInteractionAt.set(target, now)
  vrmViewerRef.value?.setExpression(getVrmInteractionExpression(target), 1)
}

const { onBeforeMessageComposed, onBeforeSend, onTokenLiteral, onTokenSpecial, onStreamEnd, onAssistantResponseEnd } = useChatOrchestratorStore()
const chatHookCleanups: Array<() => void> = []
// WORKAROUND: clear previous handlers on unmount to avoid duplicate calls when this component remounts.
//             We keep per-hook disposers instead of wiping the global chat hooks to play nicely with
//             cross-window broadcast wiring.

const providersStore = useProvidersStore()
const live2dStore = useLive2dParams()
const showStage = ref(true)
const viewUpdateCleanups: Array<() => void> = []

// Caption + Presentation broadcast channels
type CaptionChannelEvent
  = | { type: 'caption-speaker', text: string }
    | { type: 'caption-assistant', text: string }
const { post: postCaption } = useBroadcastChannel<CaptionChannelEvent, CaptionChannelEvent>({ name: 'airi-caption-overlay' })
const assistantCaption = ref('')

type PresentEvent
  = | { type: 'assistant-reset' }
    | { type: 'assistant-append', text: string }
const { post: postPresent } = useBroadcastChannel<PresentEvent, PresentEvent>({ name: 'airi-chat-present' })

viewUpdateCleanups.push(live2dStore.onShouldUpdateView(async () => {
  showStage.value = false
  await settingsStore.updateStageModel()
  setTimeout(() => {
    showStage.value = true
  }, 100)
}))

const audioAnalyser = ref<AnalyserNode>()
const lipSyncStarted = ref(false)
const lipSyncLoopId = ref<number>()
const live2dLipSync = ref<Live2DLipSync>()
const live2dLipSyncOptions: Live2DLipSyncOptions = { mouthUpdateIntervalMs: 50, mouthLerpWindowMs: 50 }

function resetAssistantSpeechSurface(source: string) {
  nowSpeaking.value = false
  mouthOpenSize.value = 0
  assistantCaption.value = ''

  try {
    postCaption({ type: 'caption-assistant', text: '' })
  }
  catch (error) {
    console.warn(`[Stage] Failed to post caption reset for ${source} (channel may be closed)`, { error })
  }

  try {
    postPresent({ type: 'assistant-reset' })
  }
  catch (error) {
    console.warn(`[Stage] Failed to post present reset for ${source} (channel may be closed)`, { error })
  }
}

const { activeCard } = storeToRefs(useAiriCardStore())
const speechStore = useSpeechStore()
const { ssmlEnabled, activeSpeechProvider, activeSpeechModel, activeSpeechVoice, pitch } = storeToRefs(speechStore)
const activeCardId = computed(() => activeCard.value?.name ?? 'default')
const speechRuntimeStore = useSpeechRuntimeStore()
const { trackOfficialTtsAutoEnabled } = useAnalytics()
let officialAutoTtsTrackedForTurn = false
const backgroundStore = useBackgroundStore()
const { activeBackgroundUrl } = storeToRefs(backgroundStore)

const { currentMotion } = storeToRefs(useLive2dParams())

const imageStageRef = ref<HTMLElement>()
const imageStageRect = useElementBounding(imageStageRef)
const { position: imagePosition, scale: imageScale } = useImageViewControl()
const keywordReactionsStore = useKeywordReactionsStore()
const characterStatesStore = useCharacterStatesStore()
const { activeReaction } = storeToRefs(keywordReactionsStore)
const { activeState } = storeToRefs(characterStatesStore)
const imageTransformStyle = computed(() => {
  const x = (imagePosition.value.x / 100) * imageStageRect.width.value
  const y = -(imagePosition.value.y / 100) * imageStageRect.height.value
  return { transform: `translate(calc(-50% + ${x}px), calc(-50% + ${y}px)) scale(${imageScale.value})` }
})

interface HeartParticle {
  id: number
  x: number
  y: number
  drift: number
  size: number
  rotation: number
  delay: number
  duration: number
}

interface SwirlParticle {
  id: number
  x: number
  y: number
}

// Touch feedback for the static character: small hearts burst upward from the
// click point while a light swirl spins in place and collapses back, so the dot
// reads as "poked, then returned to normal". Pure DOM/CSS overlay, no capture.
const heartParticles = ref<HeartParticle[]>([])
const swirlParticles = ref<SwirlParticle[]>([])
let touchEffectId = 0
const touchHeartCount = 7

function onCharacterImageClick(event: MouseEvent) {
  const stage = imageStageRef.value
  const image = event.currentTarget as HTMLImageElement
  if (!stage || !image)
    return
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches)
    return

  // offsetX/Y stay valid in the image's own (untransformed) coordinate space
  // even though the img carries a translate/scale view-control transform, so
  // map the click point into the wrapper's coordinate space with the rect gaps.
  const stageRect = stage.getBoundingClientRect()
  const imageRect = image.getBoundingClientRect()
  const x = event.offsetX + (imageRect.left - stageRect.left)
  const y = event.offsetY + (imageRect.top - stageRect.top)

  spawnTouchSwirl(x, y)
  spawnTouchHearts(x, y)
}

function spawnTouchSwirl(x: number, y: number) {
  const id = ++touchEffectId
  swirlParticles.value.push({ id, x, y })
  window.setTimeout(() => {
    swirlParticles.value = swirlParticles.value.filter(p => p.id !== id)
  }, 700)
}

function spawnTouchHearts(x: number, y: number) {
  for (let i = 0; i < touchHeartCount; i++) {
    const id = ++touchEffectId
    const delay = Math.random() * 120
    const duration = 950 + Math.random() * 550
    heartParticles.value.push({
      id,
      x: x + (Math.random() - 0.5) * 24,
      y: y + (Math.random() - 0.5) * 18,
      drift: (Math.random() - 0.5) * 72,
      size: 9 + Math.random() * 8,
      rotation: (Math.random() - 0.5) * 60,
      delay,
      duration,
    })
    window.setTimeout(() => {
      heartParticles.value = heartParticles.value.filter(p => p.id !== id)
    }, delay + duration + 60)
  }
}

const emotionsQueue = createQueue<EmotionPayload>({
  handlers: [
    async (ctx) => {
      if (stageModelRenderer.value === 'vrm') {
        // console.debug('VRM emotion anime: ', ctx.data)
        const value = EMOTION_VRMExpressionName_value[ctx.data.name]
        if (!value)
          return

        await vrmViewerRef.value!.setExpression(value, ctx.data.intensity)
      }
      else if (stageModelRenderer.value === 'live2d') {
        currentMotion.value = { group: EMOTION_EmotionMotionName_value[ctx.data.name] }
      }
      else if (stageModelRenderer.value === 'spine') {
        spineSceneRef.value?.setEmotion(ctx.data.name, ctx.data.intensity)
      }
      else if (stageModelRenderer.value === 'mmd') {
        mmdSceneRef.value?.setEmotion(ctx.data.name, ctx.data.intensity)
      }
    },
  ],
})

const streamingControl = useLlmStreamingControlStore()

function toStageEmotionPayload(payload: { name: string, intensity: number }): EmotionPayload | undefined {
  switch (payload.name) {
    case 'happy':
      return { name: Emotion.Happy, intensity: payload.intensity }
    case 'sad':
      return { name: Emotion.Sad, intensity: payload.intensity }
    case 'angry':
      return { name: Emotion.Angry, intensity: payload.intensity }
    case 'think':
      return { name: Emotion.Think, intensity: payload.intensity }
    case 'surprised':
      return { name: Emotion.Surprise, intensity: payload.intensity }
    case 'awkward':
      return { name: Emotion.Awkward, intensity: payload.intensity }
    case 'question':
      return { name: Emotion.Question, intensity: payload.intensity }
    case 'curious':
      return { name: Emotion.Curious, intensity: payload.intensity }
    case 'neutral':
      return { name: Emotion.Neutral, intensity: payload.intensity }
    default:
      return undefined
  }
}

chatHookCleanups.push(streamingControl.onSignal(async (signal) => {
  if (signal.type === 'act') {
    const act = normalizeActPayload(signal.payload)
    if (act.motion && stageModelRenderer.value === 'live2d') {
      currentMotion.value = { group: act.motion }
      return
    }
    if (act.emotion) {
      const emotion = toStageEmotionPayload(act.emotion)
      if (!emotion)
        return

      // eslint-disable-next-line no-console
      console.debug('emotion detected', emotion)
      emotionsQueue.enqueue(emotion)
    }
    return
  }

  if (signal.type === 'delay') {
    // eslint-disable-next-line no-console
    console.debug('delay detected', signal.seconds)
    await sleep(signal.seconds * 1000)
  }
}))

// Play special token: plugin CALL, delay, or emotion.
async function playSpecialToken(
  special: string,
  options?: {
    turnId?: string
    intentId?: string
    streamId?: string
  },
) {
  await streamingControl.dispatchWith(special, {
    turnId: options?.turnId,
    intentId: options?.intentId,
    streamId: options?.streamId,
  })
}
const lipSyncNode = ref<AudioNode>()

async function playFunction(item: Parameters<Parameters<typeof createPlaybackManager<AudioBuffer>>[0]['play']>[0], signal: AbortSignal): Promise<void> {
  if (!audioContext || !item.audio)
    return

  // Ensure audio context is resumed (browsers suspend it by default until user interaction)
  if (audioContext.state === 'suspended') {
    try {
      await audioContext.resume()
    }
    catch {
      return
    }
  }

  if (stageModelRenderer.value === 'live2d' && !lipSyncStarted.value) {
    // NOTICE: Playback can be triggered by non-chat speech intents, so initialize
    // the wLipSync graph here before connecting the AudioBufferSourceNode.
    setupAnalyser()
    await setupLipSync()
  }

  const source = audioContext.createBufferSource()
  currentAudioSource.value = source
  source.buffer = item.audio

  source.connect(audioContext.destination)
  if (audioAnalyser.value)
    source.connect(audioAnalyser.value)
  if (lipSyncNode.value)
    source.connect(lipSyncNode.value)

  return new Promise<void>((resolve) => {
    let settled = false
    const resolveOnce = () => {
      if (settled)
        return
      settled = true
      resolve()
    }

    const stopPlayback = () => {
      try {
        source.stop()
        source.disconnect()
      }
      catch {}
      if (currentAudioSource.value === source)
        currentAudioSource.value = undefined
      resolveOnce()
    }

    if (signal.aborted) {
      stopPlayback()
      return
    }

    signal.addEventListener('abort', stopPlayback, { once: true })
    source.onended = () => {
      signal.removeEventListener('abort', stopPlayback)
      stopPlayback()
    }

    try {
      source.start(0)
      if (item.intentId.startsWith('stream-')) {
        const model = resolveStreamingSessionModel()
        if (model)
          trackOfficialAutoTtsForTurn(model)
      }
    }
    catch {
      stopPlayback()
    }
  })
}

const playbackManager = createPlaybackManager<AudioBuffer>({
  play: playFunction,
  maxVoices: 1,
  maxVoicesPerOwner: 1,
  overflowPolicy: 'queue',
  ownerOverflowPolicy: 'steal-oldest',
})

/**
 * Classifies chat auto-TTS voice usage before forwarding analytics to the server.
 */
function resolveStageVoiceType(): 'official_selected' | 'custom_configured' {
  return activeSpeechProvider.value === OFFICIAL_SPEECH_PROVIDER_ID || activeSpeechProvider.value === OFFICIAL_SPEECH_STREAMING_PROVIDER_ID ? 'official_selected' : 'custom_configured'
}

/**
 * Tracks official auto-TTS once per assistant turn when chat audio is actually used.
 */
function trackOfficialAutoTtsForTurn(modelId: string) {
  if (officialAutoTtsTrackedForTurn)
    return
  if (activeSpeechProvider.value !== OFFICIAL_SPEECH_PROVIDER_ID && activeSpeechProvider.value !== OFFICIAL_SPEECH_STREAMING_PROVIDER_ID)
    return

  officialAutoTtsTrackedForTurn = true
  trackOfficialTtsAutoEnabled({
    tts_provider_id: activeSpeechProvider.value,
    tts_model_id: modelId,
    source: 'chat_auto_tts',
    enabled: true,
  })
}

const speechPipeline = createSpeechPipeline<AudioBuffer>({
  tts: async (request, signal) => {
    if (signal.aborted)
      return null

    if (activeSpeechProvider.value === 'speech-noop')
      return null

    if (!activeSpeechProvider.value)
      return null

    // Streaming provider must NEVER reach this per-segment callback. The
    // streaming code path opens its own ws at `onBeforeMessageComposed`
    // and bypasses speech-pipeline entirely. If we got here while the
    // streaming provider is active, the open path failed (most often:
    // voice catalog hadn't finished loading when the user sent the
    // message). The old fallback would silently re-open a fresh ws per
    // segment — exactly the behavior the refactor is meant to delete.
    // Codex review MEDIUM #3: refuse loudly instead.
    if (resolveSpeechTransport(activeSpeechProvider.value) === 'bidirectional-ws') {
      console.warn('[Speech Pipeline] bidirectional-ws provider reached per-segment fallback', {
        reason: 'streaming session was not opened at intent start (voice unset?)',
        provider: activeSpeechProvider.value,
        segment: request.text?.slice(0, 40),
      })
      return null
    }

    const provider = await providersStore.getProviderInstance(activeSpeechProvider.value) as SpeechProviderWithExtraOptions<string, UnElevenLabsOptions>
    if (!provider) {
      console.error('Failed to initialize speech provider')
      return null
    }

    if (!request.text && !request.special)
      return null

    const providerConfig = providersStore.getProviderConfig(activeSpeechProvider.value)

    // For OpenAI Compatible providers, always use provider config for model and voice
    // since these are manually configured in provider settings
    let model = activeSpeechModel.value
    let voice = activeSpeechVoice.value

    if (activeSpeechProvider.value === 'openai-compatible-audio-speech') {
      // Always prefer provider config for OpenAI Compatible (user configured it there)
      if (providerConfig?.model) {
        model = providerConfig.model as string
      }
      else {
        // Fallback to default if not in provider config
        model = 'tts-1'
        console.warn('[Speech Pipeline] OpenAI Compatible: No model in provider config, using default', { providerConfig })
      }

      if (providerConfig?.voice) {
        voice = {
          id: providerConfig.voice as string,
          name: providerConfig.voice as string,
          description: providerConfig.voice as string,
          previewURL: '',
          languages: [{ code: 'en', title: 'English' }],
          provider: activeSpeechProvider.value,
          gender: 'neutral',
        }
      }
      else {
        // Fallback to default if not in provider config
        voice = {
          id: 'alloy',
          name: 'alloy',
          description: 'alloy',
          previewURL: '',
          languages: [{ code: 'en', title: 'English' }],
          provider: activeSpeechProvider.value,
          gender: 'neutral',
        }
        console.warn('[Speech Pipeline] OpenAI Compatible: No voice in provider config, using default', { providerConfig })
      }
    }

    if (!model || !voice)
      return null

    try {
      const speechRequest = speechStore.resolveSpeechInput({
        text: request.text,
        voice,
        providerConfig: {
          ...providerConfig,
          pitch: ssmlEnabled.value ? pitch.value : undefined,
        },
        forceSSML: ssmlEnabled.value,
        supportsSSML: speechStore.supportsSSML,
      })

      // Non-streaming providers only: synth via REST. Streaming provider
      // was already early-returned above; it owns its own ws path opened
      // in `onBeforeMessageComposed`.
      const providerConfigWithAnalytics = activeSpeechProvider.value === OFFICIAL_SPEECH_PROVIDER_ID
        ? {
            ...speechRequest.providerConfig,
            extraBody: {
              ...(speechRequest.providerConfig.extraBody as Record<string, unknown> | undefined),
              airi_analytics: {
                trigger: 'auto',
                source: 'chat_auto_tts',
                voice_type: resolveStageVoiceType(),
              },
            },
          }
        : speechRequest.providerConfig
      const res = await generateSpeech({
        ...provider.speech(model, providerConfigWithAnalytics),
        input: speechRequest.input,
        voice: voice.id,
      })

      if (signal.aborted || !res || res.byteLength === 0)
        return null

      const audioBuffer = await audioContext.decodeAudioData(res)
      trackOfficialAutoTtsForTurn(model)
      return audioBuffer
    }
    catch (err) {
      // Surface the error with context. Pipeline still drops the segment
      // (returning null) so the conversation keeps going, but operators see
      // the failure in devtools instead of silent truncation. Streaming
      // failures (truncated session, network drop, billing rejection) now
      // produce visible diagnostic lines — see codex review item #6.
      if (!signal.aborted) {
        console.error('[Speech Pipeline] tts() failed', {
          provider: activeSpeechProvider.value,
          model,
          voice: voice?.id,
          error: err,
        })
      }
      return null
    }
  },
  playback: playbackManager,
})

initIOTracer()
useIOTraceBridge(speechPipeline)
useSpeechPipelineAnalytics()
void speechRuntimeStore.registerHost(speechPipeline)

speechPipeline.on('onSpecial', (segment) => {
  if (segment.special) {
    void playSpecialToken(segment.special, {
      turnId: segment.turnId,
      intentId: segment.intentId,
      streamId: segment.streamId,
    })
  }
})

speechPipeline.on('onTurnEnd', (turnId) => {
  streamingControl.completeTurn(turnId)
})

speechPipeline.on('onTurnCancel', ({ turnId }) => {
  streamingControl.cancelTurn(turnId)
})

function resetSpeakingState() {
  nowSpeaking.value = false
  mouthOpenSize.value = 0
}

bindSpeakingStateToPlaybackManager(playbackManager, {
  setSpeaking: (speaking) => {
    if (!speaking)
      resetSpeakingState()
    else
      nowSpeaking.value = true
  },
  onStart: ({ item }) => {
    // NOTICE: postCaption and postPresent may throw errors if the BroadcastChannel is closed
    // (e.g., when navigating away from the page). We wrap these in try-catch to prevent
    // breaking playback when the channel is unavailable.
    assistantCaption.value += ` ${item.text}`
    try {
      postCaption({ type: 'caption-assistant', text: item.text })
    }
    catch {
      // BroadcastChannel may be closed - don't break playback
    }
    try {
      postPresent({ type: 'assistant-append', text: item.text })
    }
    catch {
      // BroadcastChannel may be closed - don't break playback
    }
  },
})

function startLipSyncLoop() {
  if (lipSyncLoopId.value)
    return

  const tick = () => {
    if (!nowSpeaking.value || !live2dLipSync.value) {
      mouthOpenSize.value = 0
    }
    else {
      mouthOpenSize.value = live2dLipSync.value.getMouthOpen()
    }
    lipSyncLoopId.value = requestAnimationFrame(tick)
  }

  lipSyncLoopId.value = requestAnimationFrame(tick)
}

function stopLipSyncLoop() {
  if (lipSyncLoopId.value) {
    cancelAnimationFrame(lipSyncLoopId.value)
    lipSyncLoopId.value = undefined
  }

  mouthOpenSize.value = 0
}

function resetLive2dLipSync() {
  stopLipSyncLoop()

  try {
    lipSyncNode.value?.disconnect()
  }
  catch {

  }

  lipSyncNode.value = undefined
  live2dLipSync.value = undefined
  lipSyncStarted.value = false
}

function syncLipSyncLoop() {
  if (stageModelRenderer.value === 'live2d' && !props.paused && lipSyncStarted.value) {
    startLipSyncLoop()
    return
  }

  stopLipSyncLoop()
}

async function setupLipSync() {
  if (stageModelRenderer.value !== 'live2d') {
    resetLive2dLipSync()
    return
  }

  if (lipSyncStarted.value)
    return

  try {
    const lipSync = await createLive2DLipSync(audioContext, wlipsyncProfile as Profile, live2dLipSyncOptions)
    live2dLipSync.value = lipSync
    lipSyncNode.value = lipSync.node
    await audioContext.resume()
    lipSyncStarted.value = true
    syncLipSyncLoop()
  }
  catch (error) {
    resetLive2dLipSync()
    console.error('Failed to setup Live2D lip sync', error)
  }
}

function setupAnalyser() {
  if (!audioAnalyser.value) {
    audioAnalyser.value = audioContext.createAnalyser()
  }
}

// One TTS session per LLM intent. The active provider determines which
// adapter `createStageTtsSession` returns: the segmenter-based adapter for
// every non-streaming provider, or the bidirectional WebSocket adapter
// for the official streaming provider. Stage.vue intentionally does NOT
// branch on provider id anywhere below — the factory is the single
// decision point. See `packages/stage-ui/src/libs/speech/tts-session.ts`.
let currentSession: StageTtsSession | null = null

function stopSpeechOutput(reason: string) {
  currentSession?.cancel(reason)
  currentSession = null
  speechPipeline.stopAll(reason)
  playbackManager.stopAll(reason)
  resetAssistantSpeechSurface(reason)
}

/**
 * Resolves the official streaming TTS model for the current Stage session.
 */
function resolveStreamingSessionModel(): string | null {
  const activeModel = activeSpeechModel.value as string | undefined
  const sessionModel = activeModel?.includes('/') ? activeModel : getDefaultStreamingModel()
  if (!sessionModel?.includes('/'))
    return null
  return sessionModel
}

function buildStreamingSnapshot(): StreamingSessionSnapshot | null {
  // Snapshotted once per session, so a mid-session provider/voice swap
  // does not corrupt an in-flight session — the watcher below detects
  // changes and tears down explicitly. Returns `null` when streaming
  // can't be opened (no voice picked, no audioContext, no model);
  // `createStageTtsSession` falls back to the segmenter adapter in that
  // case, which is the right behaviour for the rest of the providers too.
  const voiceId = activeSpeechVoice.value?.id
  if (!voiceId)
    return null
  // Resolve the concrete streaming model id. The active speech model is only
  // valid here when it carries the `<backend>/<api_resource_id>` shape the ws
  // upstream expects — the HTTP TTS `auto` alias (and an empty selection after
  // a provider switch) must NOT reach the bridge, so fall back to the
  // server-curated default instead of a hardcoded id. Returns null (segmenter
  // fallback) when neither resolves, rather than guessing a resource id.
  const sessionModel = resolveStreamingSessionModel()
  if (!sessionModel)
    return null
  const apiResourceId = sessionModel.split('/', 2)[1]
  // TTS 2.0 / ICL 2.0 ship subtitles asynchronously relative to audio
  // (per the wire spec), so chunk-on-sentence-end would drop frames.
  // Buffer the entire session and decode at session.finished instead.
  const bufferEntireSession = apiResourceId.startsWith('seed-tts-2.0') || apiResourceId.startsWith('seed-icl-2.0')
  return {
    model: sessionModel,
    voice: voiceId,
    voiceType: resolveStageVoiceType(),
    bufferEntireSession,
    extraBody: {
      api_resource_id: apiResourceId,
      audio: { sample_rate: 24000, bit_rate: 64000 },
    },
    ownerId: activeCardId.value,
    onImmediateSpecial: playSpecialToken,
  }
}

function resolveSpeechTransport(providerId: string | null | undefined): SpeechTransport | undefined {
  if (!providerId)
    return undefined
  // Read straight from the unified ProviderDefinition registry — keeps the
  // factory transport-agnostic and lets a new provider opt into streaming
  // by setting `capabilities.speech.transport: 'bidirectional-ws'` in its
  // own `defineProvider` call (no Stage / factory edits needed).
  return getDefinedProvider(providerId)?.capabilities?.speech?.transport
}

function openTtsSession(): StageTtsSession {
  // A session must only clear the module-level `currentSession` if it IS that session. The previous
  // code cleared it whenever any `stream-` session completed, which is unsafe once sessions exist that
  // are not assigned to `currentSession` (e.g. one-off read-aloud sessions): one of those finishing
  // would null a still-active chat session and drop the rest of the reply. Capture the session and
  // compare identity; the `stream-` guard is preserved so segmenter sessions still don't self-clear.
  let session: StageTtsSession | null = null
  const clearIfActive = () => {
    if (session && currentSession === session && session.intentId.startsWith('stream-'))
      currentSession = null
  }
  session = createStageTtsSession<AudioBuffer>({
    transport: resolveSpeechTransport(activeSpeechProvider.value),
    streaming: buildStreamingSnapshot,
    audioContext,
    playbackManager,
    openIntent: opts => speechRuntimeStore.openIntent(opts),
    intentOptions: () => ({
      ownerId: activeCardId.value,
      priority: 'normal',
      behavior: 'queue',
    }),
    hooks: {
      onError: (err) => {
        console.error('[Speech Pipeline] streaming session error', {
          provider: activeSpeechProvider.value,
          model: activeSpeechModel.value,
          error: err,
        })
        // Drop the failed session so no further audio is queued, but let the
        // playback manager keep draining already-queued audio and emit its own
        // terminal events. Calling resetSpeakingState() here would force the
        // mouth shut while audio is still playing.
        clearIfActive()
      },
      onDone: () => {
        clearIfActive()
      },
    },
  })
  return session
}

watch(latestStopRequest, (request) => {
  if (!request)
    return

  stopSpeechOutput(request.reason)
})

// History game narration (stage-web game mode). The game iframe ships pre-rendered voice files,
// so its lines go straight to the playback manager and never touch the TTS provider: the
// player's own speech settings stay untouched and the game server needs no TTS engine.
//
// Fetch + decode run through one promise chain so lines play in the order the game sent them,
// even when a later file decodes faster. Items carry no `ownerId` on purpose: the playback
// manager interrupts per owner (`ownerOverflowPolicy: 'steal-oldest'`), while ownerless items
// fall back to the global `overflowPolicy: 'queue'`, i.e. a new line never cuts the current one.
//
// `historyGameNarrationEpoch` bumps on stop/exit; a line that was still loading at that moment
// belongs to the previous game state and is dropped instead of playing after the reset.
const historyGameStore = useHistoryGameStore()
const historyGamePriority = createPriorityResolver().resolve('normal')
let historyGameNarrationChain: Promise<void> = Promise.resolve()
let historyGameNarrationEpoch = 0

async function playHistoryGameNarration(narration: HistoryGameNarration, epoch: number) {
  if (!narration.voiceUrl)
    return

  try {
    const response = await fetch(narration.voiceUrl)
    if (!response.ok)
      throw new Error(`HTTP ${response.status}`)
    const audio = await audioContext.decodeAudioData(await response.arrayBuffer())
    if (epoch !== historyGameNarrationEpoch)
      return

    // Captions append per played item; start a fresh caption when the narrator was silent so
    // consecutive chapters do not pile up into one long line.
    if (!nowSpeaking.value)
      resetAssistantSpeechSurface('history-game-narrate')

    setupAnalyser()
    await setupLipSync()
    // The lip-sync graph may take a moment to build on first use; re-check for a stop meanwhile.
    if (epoch !== historyGameNarrationEpoch)
      return

    playbackManager.schedule({
      id: `history-game:${narration.id}`,
      streamId: 'history-game',
      intentId: `history-game:${narration.id}`,
      segmentId: narration.id,
      sequence: 0,
      priority: historyGamePriority,
      text: narration.text,
      special: null,
      audio,
      createdAt: Date.now(),
    })
  }
  catch (error) {
    // The line stays readable in the game panel, so a missing or broken voice file only costs audio.
    console.warn('[Stage] History game narration skipped', { id: narration.id, voiceUrl: narration.voiceUrl, error })
  }
}

chatHookCleanups.push(historyGameStore.onPlayback((event) => {
  if (event.type === 'stop') {
    historyGameNarrationEpoch++
    playbackManager.stopAll(event.reason)
    resetAssistantSpeechSurface(event.reason)
    return
  }

  const epoch = historyGameNarrationEpoch
  historyGameNarrationChain = historyGameNarrationChain.then(() => playHistoryGameNarration(event.narration, epoch))
}))

chatHookCleanups.push(onBeforeMessageComposed(async () => {
  officialAutoTtsTrackedForTurn = false
  playbackManager.stopAll('new-message')

  setupAnalyser()
  await setupLipSync()
  resetAssistantSpeechSurface('new-message')

  currentSession?.cancel('new-message')
  currentSession = openTtsSession()
}))

chatHookCleanups.push(onBeforeSend(async () => {
  currentMotion.value = { group: EmotionThinkMotionName }
}))

chatHookCleanups.push(onTokenLiteral(async (literal) => {
  currentSession?.appendText(literal)
}))

chatHookCleanups.push(onTokenSpecial(async (special) => {
  currentSession?.appendSpecial(special)
}))

chatHookCleanups.push(onStreamEnd(async () => {
  currentSession?.finishInput()
}))

chatHookCleanups.push(onAssistantResponseEnd(async (_message) => {
  currentSession?.end()
  // Streaming sessions null-out via the onDone hook; segmenter sessions
  // stay around until the next `onBeforeMessageComposed` cancels them
  // (the segmenter pipeline's IntentHandle.end is idempotent and
  // ResourceMessages still arrive after end() — clearing here would
  // race with the pipeline's own cleanup). Keep the ref pointing at
  // the just-ended session; it costs nothing and the next message
  // replaces it.
  // const res = await embed({
  //   ...transformersProvider.embed('Xenova/nomic-embed-text-v1'),
  //   input: message,
  // })

  // await db.value?.execute(`INSERT INTO memory_test (vec) VALUES (${JSON.stringify(res.embedding)});`)
}))

// Mid-session provider / voice / model swaps would otherwise keep feeding
// tokens to the OLD adapter (segmenter for the new provider, or stale ws
// for the streaming provider). Cancel the active session so the next LLM
// token after the swap falls through `currentSession?.` cleanly (silent
// drop is acceptable — we don't try to fork-replay text into a new
// adapter with potentially different voice/model).
watch(
  [activeSpeechProvider, () => activeSpeechVoice.value?.id, activeSpeechModel],
  ([provider, voiceId, model], [prevProvider, prevVoiceId, prevModel]) => {
    if (!currentSession)
      return
    if (provider === prevProvider && voiceId === prevVoiceId && model === prevModel)
      return
    console.warn('[Speech Pipeline] provider/voice/model changed mid-session, tearing down', {
      provider,
      prevProvider,
      voiceId,
      prevVoiceId,
      model,
      prevModel,
    })
    currentSession.cancel('provider-or-voice-changed')
    currentSession = null
  },
)

// Resume audio context on first user interaction (browser requirement)
let audioContextResumed = false
function resumeAudioContextOnInteraction() {
  if (audioContextResumed || !audioContext)
    return
  audioContextResumed = true
  audioContext.resume().catch(() => {
    // Ignore errors - audio context will be resumed when needed
  })
}

// Add event listeners for user interaction
if (typeof window !== 'undefined') {
  const events = ['click', 'touchstart', 'keydown']
  events.forEach((event) => {
    window.addEventListener(event, resumeAudioContextOnInteraction, { once: true, passive: true })
  })
}

onMounted(async () => {
  await getDb() // stub for future update
})

watch([stageModelRenderer, () => props.paused], ([renderer]) => {
  if (renderer === 'godot' || renderer === 'image') {
    componentState.value = 'mounted'
  }

  if (renderer !== 'live2d') {
    resetLive2dLipSync()
    return
  }

  syncLipSyncLoop()
}, { immediate: true })

let characterImageCanvasElement: HTMLCanvasElement | undefined

// NOTICE:
// The static image renderer draws the character onto an offscreen canvas so the
// desktop pet's pixel-based transparency sampling keeps working for the image
// character. Removal condition: image characters gain their own native capture
// path.
function onCharacterImageLoad(event: Event) {
  const target = event.currentTarget as HTMLImageElement
  const canvas = document.createElement('canvas')
  canvas.width = target.naturalWidth
  canvas.height = target.naturalHeight
  canvas.getContext('2d')?.drawImage(target, 0, 0)
  characterImageCanvasElement = canvas
  componentState.value = 'mounted'
}

function canvasElement() {
  if (stageModelRenderer.value === 'live2d')
    return live2dSceneRef.value?.canvasElement()

  else if (stageModelRenderer.value === 'vrm')
    return vrmViewerRef.value?.canvasElement()

  else if (stageModelRenderer.value === 'spine')
    return spineSceneRef.value?.canvasElement()

  else if (stageModelRenderer.value === 'mmd')
    return mmdSceneRef.value?.canvasElement()

  else if (stageModelRenderer.value === 'image')
    return characterImageCanvasElement
}

function readRenderTargetRegionAtClientPoint(clientX: number, clientY: number, radius: number) {
  if (stageModelRenderer.value !== 'vrm')
    return null

  return vrmViewerRef.value?.readRenderTargetRegionAtClientPoint?.(clientX, clientY, radius) ?? null
}

/** Captures the static character image as a PNG blob so photos still work in image renderer mode. */
function captureImageFrame(): Promise<Blob | undefined> {
  const url = stageModelSelectedUrl.value
  if (!url)
    return Promise.resolve(undefined)

  return new Promise((resolve) => {
    const img = new Image()
    img.crossOrigin = 'anonymous'
    img.src = url
    img.onload = () => {
      const canvas = document.createElement('canvas')
      canvas.width = img.naturalWidth
      canvas.height = img.naturalHeight
      canvas.getContext('2d')?.drawImage(img, 0, 0)
      canvas.toBlob(blob => resolve(blob ?? undefined), 'image/png')
    }
    img.onerror = () => resolve(undefined)
  })
}

async function captureFrame() {
  let charBlob: Blob | null | undefined
  if (stageModelRenderer.value === 'live2d')
    charBlob = await live2dSceneRef.value?.captureFrame()
  else if (stageModelRenderer.value === 'vrm')
    charBlob = await vrmViewerRef.value?.captureFrame()
  else if (stageModelRenderer.value === 'mmd')
    charBlob = await mmdSceneRef.value?.captureFrame()
  else if (stageModelRenderer.value === 'spine')
    charBlob = await spineSceneRef.value?.captureFrame()
  else if (stageModelRenderer.value === 'image')
    charBlob = await captureImageFrame()

  if (!activeBackgroundUrl.value || !charBlob)
    return charBlob

  try {
    const canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d')
    if (!ctx)
      return charBlob

    // Load background image
    const bgImg = new Image()
    bgImg.crossOrigin = 'anonymous'
    bgImg.src = activeBackgroundUrl.value
    await new Promise((resolve, reject) => {
      bgImg.onload = resolve
      bgImg.onerror = reject
    })

    // Load character frame
    const charImg = await createImageBitmap(charBlob)

    // Match canvas size to the captured frame (respects DPI/Render Scale)
    canvas.width = charImg.width
    canvas.height = charImg.height

    // Draw background with "cover" logic
    const scale = Math.max(canvas.width / bgImg.width, canvas.height / bgImg.height)
    const w = bgImg.width * scale
    const h = bgImg.height * scale
    const x = (canvas.width - w) / 2
    const y = (canvas.height - h) / 2

    ctx.drawImage(bgImg, x, y, w, h)

    // Draw character on top
    ctx.drawImage(charImg, 0, 0)

    return new Promise<Blob | null>(resolve => canvas.toBlob(resolve, 'image/png'))
  }
  catch (error) {
    console.error('[Stage] Failed to composite photo with background:', error)
    return charBlob // Fallback to character-only
  }
}

onUnmounted(() => {
  resetLive2dLipSync()
  chatHookCleanups.forEach(dispose => dispose?.())
  viewUpdateCleanups.forEach(dispose => dispose?.())
  // Tear down any in-flight TTS session (segmenter or streaming) and
  // drain playback. Without this, a still-open streaming ws keeps
  // feeding sentences into a playbackManager whose listeners still
  // mutate component refs (caption / nowSpeaking). Codex review: HIGH
  // #1 + MEDIUM #5.
  currentSession?.cancel('unmount')
  currentSession = null
  playbackManager.stopAll('unmount')
})

defineExpose({
  canvasElement,
  captureFrame,
  readRenderTargetRegionAtClientPoint,
})
</script>

<template>
  <div relative h-full w-full>
    <!-- Scene Background Layer -->
    <div
      v-if="activeBackgroundUrl"
      :class="[
        'absolute left-0 top-0 z-0 h-full w-full',
        'transition-opacity duration-500',
      ]"
      :style="{
        backgroundImage: `url(${activeBackgroundUrl})`,
        backgroundSize: 'cover',
        backgroundPosition: 'center',
        backgroundRepeat: 'no-repeat',
      }"
    />

    <div relative h-full w-full>
      <Live2DScene
        v-if="stageModelRenderer === 'live2d' && showStage"
        ref="live2dSceneRef"
        v-model:state="componentState"
        min-w="50% <lg:full" min-h="100 sm:100"
        h-full w-full flex-1
        :model-src="stageModelSelectedUrl"
        :model-id="stageModelSelected"
        :cursor-position="cursorPosition"
        :mouth-open-size="mouthOpenSize"
        :now-speaking="nowSpeaking"
        :paused="paused"
        :theme-colors-hue="themeColorsHue"
        :theme-colors-hue-dynamic="themeColorsHueDynamic"
        :live2d-shadow-enabled="live2dShadowEnabled"
        :live2d-max-fps="live2dMaxFps"
        :live2d-render-scale="live2dRenderScale"
      />
      <ThreeScene
        v-if="stageModelRenderer === 'vrm' && showStage"
        ref="vrmViewerRef"
        v-model:state="componentState"
        min-w="50% <lg:full" min-h="100 sm:100" h-full w-full flex-1
        :model-src="stageModelSelectedUrl"
        :cursor-position="cursorPosition"
        :idle-animation="animations.idleLoop.toString()"
        :paused="paused"
        :show-axes="stageViewControlsEnabled"
        :enable-orbit-controls="props.enableOrbitControls"
        :current-audio-source="currentAudioSource"
        @error="console.error"
        @vrm-interact="onVRMInteract"
      />
      <SpineScene
        v-if="stageModelRenderer === 'spine' && showStage"
        ref="spineSceneRef"
        v-model:state="componentState"
        min-w="50% <lg:full" min-h="100 sm:100"
        h-full w-full flex-1
        :model-src="stageModelSelectedUrl"
        :model-id="stageModelSelected"
        :paused="paused"
        :premultiplied-alpha="spinePremultipliedAlpha"
        :default-mix-duration="spineDefaultMixDuration"
        :idle-animation-enabled="spineIdleAnimationEnabled"
        :max-fps="spineMaxFps"
        :render-scale="spineRenderScale"
      />
      <MMDScene
        v-if="stageModelRenderer === 'mmd' && showStage"
        ref="mmdSceneRef"
        v-model:state="componentState"
        min-w="50% <lg:full" min-h="100 sm:100"
        h-full w-full flex-1
        :model-src="stageModelSelectedUrl"
        :model-id="stageModelSelected"
        :paused="paused"
        :cursor-position="cursorPosition"
        :enable-orbit-controls="props.enableOrbitControls"
        :current-audio-source="currentAudioSource"
        @error="console.error"
      />
      <div
        v-if="stageModelRenderer === 'image' && showStage"
        ref="imageStageRef"
        class="relative h-full w-full flex-1"
      >
        <img
          v-if="!activeState"
          :src="stageModelSelectedUrl"
          :style="{ ...imageTransformStyle, animationPlayState: paused ? 'paused' : 'running' }"
          class="stage-image-idle absolute left-1/2 top-1/2 max-h-full max-w-full object-contain"
          alt=""
          draggable="false"
          @load="onCharacterImageLoad"
          @error="componentState = 'mounted'"
          @click="onCharacterImageClick"
        >
        <img
          v-if="activeState"
          :src="activeState.url"
          :style="{ ...imageTransformStyle, animationPlayState: paused ? 'paused' : 'running' }"
          class="stage-image-idle absolute left-1/2 top-1/2 max-h-full max-w-full object-contain"
          alt=""
          draggable="false"
          @error="characterStatesStore.reset()"
          @click="onCharacterImageClick"
        >
        <video
          v-if="activeReaction && activeReaction.kind === 'video'"
          :key="activeReaction.playbackId"
          :src="activeReaction.url"
          class="absolute left-1/2 top-1/2 max-h-full max-w-full object-contain"
          :style="imageTransformStyle"
          autoplay
          playsinline
          @ended="keywordReactionsStore.stopActive()"
          @error="keywordReactionsStore.stopActive()"
        />
        <img
          v-else-if="activeReaction && activeReaction.kind === 'image'"
          :key="activeReaction.playbackId"
          :src="activeReaction.url"
          :style="imageTransformStyle"
          class="absolute left-1/2 top-1/2 max-h-full max-w-full object-contain"
          alt=""
          draggable="false"
          @error="keywordReactionsStore.stopActive()"
        >
        <span
          v-for="heart in heartParticles"
          :key="heart.id"
          class="stage-touch-heart pointer-events-none absolute select-none"
          :style="{
            'left': `${heart.x}px`,
            'top': `${heart.y}px`,
            '--heart-drift': `${heart.drift}px`,
            '--heart-size': `${heart.size}px`,
            '--heart-rotation': `${heart.rotation}deg`,
            '--heart-delay': `${heart.delay}ms`,
            '--heart-duration': `${heart.duration}ms`,
          }"
        >♥</span>
        <span
          v-for="swirl in swirlParticles"
          :key="swirl.id"
          class="stage-touch-swirl pointer-events-none absolute"
          :style="{ left: `${swirl.x}px`, top: `${swirl.y}px` }"
        />
      </div>
      <div
        v-if="stageModelRenderer === 'godot'"
        :class="[
          'h-full w-full',
          'flex items-center justify-center',
          'px-4 py-6',
        ]"
      >
        <div
          :class="[
            'w-96 max-w-full',
            'min-h-32',
            'flex items-center justify-center',
          ]"
        >
          <Callout label="Godot Stage (Experimental)">
            <p>Godot Stage (experimental) is running...</p>
          </Callout>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Subtle idle life on the static image while it awaits a rigged model:
   breathe + sway through the individual translate/rotate properties so they
   never collide with the inline `transform` that carries view-control position/scale. */
.stage-image-idle {
  animation: stage-image-idle-sway 7s ease-in-out infinite;
  will-change: translate, rotate;
}

@keyframes stage-image-idle-sway {
  0%, 100% {
    translate: 0px -3px;
    rotate: 0deg;
  }
  25% {
    translate: 0px 0px;
    rotate: -0.35deg;
  }
  50% {
    translate: 0px 3px;
    rotate: 0deg;
  }
  75% {
    translate: 0px 0px;
    rotate: 0.35deg;
  }
}

@media (prefers-reduced-motion: reduce) {
  .stage-image-idle {
    animation: none;
  }
}

.stage-touch-heart {
  color: #ff6f91;
  font-size: var(--heart-size);
  line-height: 1;
  animation: stage-heart-float var(--heart-duration) ease-out var(--heart-delay) forwards;
  text-shadow: 0 2px 10px rgb(255 111 145 / 0.45);
}

@keyframes stage-heart-float {
  0% {
    opacity: 0;
    transform: translate(-50%, -50%) scale(0.5) rotate(0deg);
  }
  18% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform:
      translate(calc(-50% + var(--heart-drift)), calc(-50% - 110px))
      scale(1)
      rotate(var(--heart-rotation));
  }
}

.stage-touch-swirl {
  width: 28px;
  height: 28px;
  margin: -14px;
  border: 2px solid rgb(255 111 145 / 0.65);
  border-top-color: transparent;
  border-right-color: rgb(255 111 145 / 0.25);
  border-radius: 50%;
  animation: stage-touch-swirl-spin 620ms ease-out forwards;
}

@keyframes stage-touch-swirl-spin {
  0% {
    transform: scale(0.3) rotate(0deg);
    opacity: 1;
  }
  60% {
    transform: scale(1.25) rotate(170deg);
    opacity: 0.6;
  }
  100% {
    transform: scale(0) rotate(340deg);
    opacity: 0;
  }
}
</style>
