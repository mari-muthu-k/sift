import { useEffect, useState } from 'react';
import { fetchAlerts } from '../api/main';

export default function Queue() {
  const [alerts, setAlerts] = useState<any[]>([]);

  useEffect(() => {
    // console.log('fetching alerts');
    fetchAlerts().then(setAlerts);
  }, []);

  return (
    <div className="p-4">
      <h1 className="text-xl font-bold mb-4">Alert Queue</h1>
      <ul className="space-y-2">
        {alerts.map((a) => (
          <li key={a.id} className="border p-3 rounded">
            <div className="font-medium">{a.customer_id} — {a.typology}</div>
            <div className="text-sm text-gray-500">
              ${a.amount.toLocaleString()} · {a.counterparty} · {a.status}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
