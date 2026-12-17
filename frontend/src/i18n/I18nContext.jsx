import React, {createContext, useContext, useEffect, useMemo, useState} from 'react';
import {translate} from './resources';

const Context = createContext(null);
const supported = new Set(['en', 'ta', 'hi']);

export function I18nProvider({children}) {
  const [language, setLanguageState] = useState(() => {
    const saved = localStorage.getItem('civicpulse.language');
    return supported.has(saved) ? saved : 'en';
  });
  const setLanguage = value => {
    if (!supported.has(value)) return;
    localStorage.setItem('civicpulse.language', value);
    setLanguageState(value);
  };
  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);
  const value = useMemo(() => ({language, setLanguage, t: text => translate(language, text), locale: {en:'en-IN',ta:'ta-IN',hi:'hi-IN'}[language]}), [language]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useI18n() {
  const value = useContext(Context);
  if (!value) throw new Error('useI18n requires I18nProvider');
  return value;
}

export function LanguageSelector() {
  const {language, setLanguage, t} = useI18n();
  return <label className="language-picker">{t('Language')} <select aria-label={t('Language')} value={language} onChange={event => setLanguage(event.target.value)}><option value="en">{t('English')}</option><option value="ta">{t('Tamil')}</option><option value="hi">{t('Hindi')}</option></select></label>;
}
