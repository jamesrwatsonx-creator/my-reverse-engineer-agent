import { check } from 'k6';
import http from 'k6/http';

export const options = { vus: 1, iterations: 1, thresholds: { checks: ['rate==1'] } };
export default function () {
  const response = http.get('http://127.0.0.1:18765/health', { redirects: 0, timeout: '2s' });
  check(response, { healthy: r => r.status === 200 && r.body === 'ok' });
}
