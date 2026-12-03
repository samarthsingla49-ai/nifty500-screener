import { useEffect, useRef, useState } from 'react'
import { WS_URL } from '../config'
import type { FeedMode, SignalRecord, WsMessage } from '../types'

export type WsConnectionState = 'Connected' | 'Reconnecting'

interface UseLiveSocketOptions {
  onSignal: (signal: SignalRecord) => void
  onModeHeartbeat?: (mode: FeedMode, running: boolean, trackedStocks: number) => void
}

export function useLiveSocket({ onSignal, onModeHeartbeat }: UseLiveSocketOptions) {
  const [wsState, setWsState] = useState<WsConnectionState>('Reconnecting')
  const onSignalRef = useRef(onSignal)
  const onHeartbeatRef = useRef(onModeHeartbeat)

  useEffect(() => {
    onSignalRef.current = onSignal
  }, [onSignal])

  useEffect(() => {
    onHeartbeatRef.current = onModeHeartbeat
  }, [onModeHeartbeat])

  useEffect(() => {
    let ws: WebSocket | null = null
    let reconnectTimer: number | null = null
    let cancelled = false
    let retryMs = 1000

    function connect() {
      if (cancelled) return
      try {
        ws = new WebSocket(WS_URL)
      } catch {
        scheduleReconnect()
        return
      }

      ws.onopen = () => {
        if (cancelled) return
        retryMs = 1000
        setWsState('Connected')
      }

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data) as WsMessage
          if (msg.type === 'signal') {
            onSignalRef.current(msg.data)
          } else if (msg.type === 'connected' || msg.type === 'heartbeat') {
            onHeartbeatRef.current?.(msg.data.mode, msg.data.running, msg.data.tracked_stocks)
          }
        } catch {
          // Ignore malformed frames
        }
      }

      ws.onclose = () => {
        if (cancelled) return
        setWsState('Reconnecting')
        scheduleReconnect()
      }

      ws.onerror = () => {
        ws?.close()
      }
    }

    function scheduleReconnect() {
      if (cancelled) return
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer)
      reconnectTimer = window.setTimeout(() => {
        retryMs = Math.min(10000, retryMs * 1.5)
        connect()
      }, retryMs)
    }

    connect()

    return () => {
      cancelled = true
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer)
      ws?.close()
    }
  }, [])

  return { wsState }
}
