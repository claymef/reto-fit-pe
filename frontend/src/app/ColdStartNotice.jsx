import { useEffect, useState } from 'react'
import { X } from 'lucide-react'

export function ColdStartNotice() {
  const [isVisible, setIsVisible] = useState(false)

  useEffect(() => {
    let dismissTimer
    function showNotice() {
      setIsVisible(true)
      window.clearTimeout(dismissTimer)
      dismissTimer = window.setTimeout(() => setIsVisible(false), 8000)
    }

    window.addEventListener('retofit:slow-request', showNotice)
    return () => {
      window.clearTimeout(dismissTimer)
      window.removeEventListener('retofit:slow-request', showNotice)
    }
  }, [])

  if (!isVisible) return null

  return (
    <div className="cold-start-notice" role="status" aria-live="polite">
      <span>El servidor se está activando; esto puede tardar un momento.</span>
      <button type="button" aria-label="Cerrar aviso" onClick={() => setIsVisible(false)}><X size={15} /></button>
    </div>
  )
}
