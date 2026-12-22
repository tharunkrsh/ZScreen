import { createContext, useContext } from 'react';

/** The reporting currency of the company on screen (ISO code). Figures are never converted. */
export const CurrencyContext = createContext<string>('USD');

export function useCurrency(): string {
  return useContext(CurrencyContext);
}
