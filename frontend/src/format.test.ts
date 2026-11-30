import {describe, expect, it} from 'vitest';
import {metric} from './format';

describe('metric formatting', () => {
  it('distinguishes missing and invalid evidence from a measured zero', () => {
    expect(metric(null)).toBe('Unavailable');
    expect(metric(Number.NaN)).toBe('Unavailable');
    expect(metric(0)).toBe('0.000');
  });
  it('rounds a measured value at the requested precision', () => {
    expect(metric(0.12345, 4)).toBe('0.1235');
  });
});
