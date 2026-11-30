import { useCallback, useEffect, useRef, useState } from 'react'

export function useSpeechRecognition({ lang = 'en-IN', onResult } = {}) {
  const [supported, setSupported] = useState(false)
  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [error, setError] = useState('')
  const recognitionRef = useRef(null)
  const onResultRef = useRef(onResult)
  onResultRef.current = onResult

  useEffect(() => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition
    setSupported(!!SR)
    if (!SR) return
    const rec = new SR()
    rec.continuous = false
    rec.interimResults = true
    rec.lang = lang
    rec.onresult = (event) => {
      let finalText = ''
      let interimText = ''
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const t = event.results[i][0].transcript
        if (event.results[i].isFinal) finalText += t
        else interimText += t
      }
      if (interimText) setInterim(interimText)
      if (finalText) {
        setInterim('')
        onResultRef.current?.(finalText.trim())
      }
    }
    rec.onerror = (e) => {
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') setError('Microphone permission was denied.')
      else if (e.error === 'no-speech') setError('No speech was detected. Try again.')
      else if (e.error !== 'aborted') setError(`Speech recognition error: ${e.error}`)
      setListening(false)
      setInterim('')
    }
    rec.onend = () => { setListening(false); setInterim('') }
    recognitionRef.current = rec
    return () => { try { rec.abort() } catch {} }
  }, [lang])

  const start = useCallback(() => {
    setError('')
    const rec = recognitionRef.current
    if (!rec) { setError('Speech recognition is not supported in this browser.'); return }
    try { rec.start(); setListening(true) } catch (e) { setError('Could not start microphone.'); }
  }, [])

  const stop = useCallback(() => {
    try { recognitionRef.current?.stop() } catch {}
    setListening(false)
  }, [])

  return { supported, listening, interim, error, start, stop, setError }
}
