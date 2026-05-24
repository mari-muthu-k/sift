import { createContext, useContext, useState, useCallback } from 'react';

export interface ToastItem {
  id: string;
  message: string;
}

// TODO: dedupe toasts when same message fires twice in a row

interface ToastCtxValue {
  toasts: ToastItem[];
  addToast: (message: string) => void;
  removeToast: (id: string) => void;
}

export const ToastContext = createContext<ToastCtxValue>({
  toasts: [],
  addToast: () => {},
  removeToast: () => {},
});

export function useToastState() {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const addToast = useCallback((message: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, message }]);
  }, []);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  return { toasts, addToast, removeToast };
}

export function useToast(): (message: string) => void {
  const ctx = useContext(ToastContext);
  return ctx.addToast;
}
