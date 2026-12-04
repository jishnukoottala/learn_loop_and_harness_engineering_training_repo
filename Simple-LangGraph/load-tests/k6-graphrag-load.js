import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend, Rate } from 'k6/metrics';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8000';
const TOTAL_USERS = Number(__ENV.TOTAL_USERS || '50000');
const TARGET_RATE = Number(__ENV.TARGET_RATE || '100');
const PRE_ALLOCATED_VUS = Number(__ENV.PRE_ALLOCATED_VUS || '200');
const MAX_VUS = Number(__ENV.MAX_VUS || '1000');

export const chatLatency = new Trend('chat_latency_ms');
export const chatErrors = new Rate('chat_errors');

export const options = {
  scenarios: {
    synthetic_users: {
      executor: 'shared-iterations',
      vus: PRE_ALLOCATED_VUS,
      iterations: TOTAL_USERS,
      maxDuration: `${Math.ceil(TOTAL_USERS / TARGET_RATE) + 300}s`,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<1000', 'p(99)<2000'],
    chat_errors: ['rate<0.01'],
    chat_latency_ms: ['p(95)<1000', 'p(99)<2000'],
  },
  userAgent: 'simple-langgraph-k6-load-test/1.0',
};

const questions = [
  'Why are strawberries at risk this weekend?',
  'Which stores are impacted by late refrigerated trucks?',
  'What supplier is connected to produce stockout risk?',
  'How is the rollback weekend promotion connected to pickup demand?',
];

export default function () {
  const question = questions[__ITER % questions.length];
  const payload = JSON.stringify({
    question,
    disabled_blocks: ['generation'],
  });
  const params = {
    headers: { 'Content-Type': 'application/json' },
    tags: { endpoint: 'chat_no_generation' },
    timeout: '30s',
  };

  const res = http.post(`${BASE_URL}/api/chat`, payload, params);
  chatLatency.add(res.timings.duration);
  const ok = check(res, {
    'chat status is 200': (r) => r.status === 200,
    'chat has answer': (r) => (r.json('answer') || '').length > 0,
  });
  chatErrors.add(!ok);
  sleep(0.1);
}
