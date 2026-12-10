import React, { createContext, useContext, useEffect, useState } from 'react'

export type ThemePreference = 'system' | 'light' | 'dark'

interface ThemeContextValue {
  preference: ThemePreference
  resolvedTheme: 'light' | 'dark'
  setPreference: (pref: ThemePreference) => void
  toggleTheme: () => void
}

const ThemeContext = createContext<ThemeContextValue | undefined>(undefined)

function getSystemTheme(): 'light' | 'dark' {
  if (typeof window === 'undefined' || !window.matchMedia) return 'light'
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [preference, setPreferenceState] = useState<ThemePreference>(() => {
    try {
      const stored = localStorage.getItem('color-scheme')
      if (stored === 'light' || stored === 'dark') return stored
    } catch {
      // ignore storage failure
    }
    return 'system'
  })

  const [systemTheme, setSystemTheme] = useState<'light' | 'dark'>(getSystemTheme)

  useEffect(() => {
    const mq = window.matchMedia?.('(prefers-color-scheme: dark)')
    if (!mq) return
    const onChange = (e: MediaQueryListEvent) => setSystemTheme(e.matches ? 'dark' : 'light')
    mq.addEventListener?.('change', onChange)
    return () => mq.removeEventListener?.('change', onChange)
  }, [])

  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key === 'color-scheme') {
        if (e.newValue === 'light' || e.newValue === 'dark') {
          setPreferenceState(e.newValue)
        } else {
          setPreferenceState('system')
        }
      }
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  const resolvedTheme: 'light' | 'dark' = preference === 'system' ? systemTheme : preference

  useEffect(() => {
    const meta = document.querySelector('meta[name="color-scheme"]')
    if (meta) {
      meta.setAttribute('content', preference === 'system' ? 'light dark' : preference)
    }
    document.documentElement.classList.toggle('dark', resolvedTheme === 'dark')
  }, [preference, resolvedTheme])

  const setPreference = (pref: ThemePreference) => {
    setPreferenceState(pref)
    try {
      if (pref === 'system') {
        localStorage.removeItem('color-scheme')
      } else {
        localStorage.setItem('color-scheme', pref)
      }
    } catch {
      // ignore
    }
  }

  const toggleTheme = () => {
    const target = resolvedTheme === 'dark' ? 'light' : 'dark'
    if (target === systemTheme) {
      setPreference('system')
    } else {
      setPreference(target)
    }
  }

  return (
    <ThemeContext.Provider value={{ preference, resolvedTheme, setPreference, toggleTheme }}>
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used inside ThemeProvider')
  return ctx
}
