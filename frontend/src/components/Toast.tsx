import { ReactNode, useState, useEffect, useContext } from 'react';
import { ToastContext, ToastItem, useToastState } from '../utils/useToast';

function ToastEntry({
  toast,
  onRemove,
}: {
  toast: ToastItem;
  onRemove: (id: string) => void;
}) {
  const [exiting, setExiting] = useState(false);

  useEffect(() => {
    const t1 = setTimeout(() => setExiting(true), 2750);
    const t2 = setTimeout(() => onRemove(toast.id), 3000);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
    };
  }, [toast.id, onRemove]);

  return (
    <div
      className={[
        'flex items-stretch rounded overflow-hidden max-w-xs pointer-events-auto',
        'bg-[#16161a] border border-[#2a2a30] shadow-lg',
        'animate-toast-in transition-opacity duration-150',
        exiting ? 'opacity-0' : 'opacity-100',
      ].join(' ')}
    >
      <div className="w-[3px] shrink-0 bg-amber-500" />
      <p className="px-3 py-2.5 text-[13px] text-[#ededee] leading-tight">{toast.message}</p>
    </div>
  );
}

function ToastContainer() {
  const { toasts, removeToast } = useContext(ToastContext);
  if (toasts.length === 0) return null;
  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 items-end pointer-events-none">
      {toasts.map((t) => (
        <ToastEntry key={t.id} toast={t} onRemove={removeToast} />
      ))}
    </div>
  );
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const state = useToastState();
  return (
    <ToastContext.Provider value={state}>
      {children}
      <ToastContainer />
    </ToastContext.Provider>
  );
}
