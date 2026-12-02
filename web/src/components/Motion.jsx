// Small motion helpers: reveal-on-scroll and a page transition wrapper.
import { useEffect, useRef } from 'react'
import { useLocation } from 'react-router-dom'

export function Reveal({ as: Tag = 'div', delay = 0, className = '', children, ...rest }) {
  const ref = useRef(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (!('IntersectionObserver' in window)) { el.classList.add('in'); return }
    // start a little before the section reaches the screen, so fast scrolling never shows an empty page
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting || e.boundingClientRect.top < 0) { el.classList.add('in'); io.disconnect() }
    }, { rootMargin: '0px 0px 30% 0px', threshold: 0 })
    io.observe(el)
    return () => io.disconnect()
  }, [])
  return <Tag ref={ref} className={`reveal ${className}`} style={{ transitionDelay: `${Math.min(delay, 180)}ms` }} {...rest}>{children}</Tag>
}

export function PageTransition({ children }) {
  const { pathname } = useLocation()
  return <div key={pathname} className="page-in">{children}</div>
}
