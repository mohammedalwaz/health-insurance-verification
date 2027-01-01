import test from 'node:test';
import assert from 'node:assert/strict';
import { formatApiError } from '../src/services/formatApiError.js';

test('formats FastAPI validation errors', () => {
  assert.equal(formatApiError([{ loc: ['body', 'policy', 'sum_insured'], msg: 'Required' }], 'Failed'),
    'policy.sum_insured: Required');
  assert.equal(formatApiError({ message: 'Invalid' }, 'Failed'), 'Invalid');
  assert.equal(formatApiError(null, 'Failed'), 'Failed');
});
