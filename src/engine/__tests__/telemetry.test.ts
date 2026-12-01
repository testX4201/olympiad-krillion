import { describe, expect, it } from 'vitest';
import {
  buildBugClipboardText,
  generateBugId,
  getDeviceSignature,
  getOrCreateUserId,
  getSessionId,
} from '../telemetry';

describe('telemetry & bug pipeline', () => {
  it('generates stable OK- user IDs and DEV- device signatures', () => {
    const uid1 = getOrCreateUserId();
    const uid2 = getOrCreateUserId();
    expect(uid1).toMatch(/^OK-[A-Z0-9]{8}$/);
    expect(uid2).toBe(uid1);
    expect(getSessionId()).toMatch(/^S-[A-Z0-9]{8}$/);
    expect(getDeviceSignature()).toMatch(/^DEV-[0-9A-F]{8}$/);
  });

  it('generates unique stamped BUG-YYYYMMDD-XXXX IDs and formatted reports', () => {
    const bugId = generateBugId(new Date('2026-12-01T12:00:00Z'));
    expect(bugId).toMatch(/^BUG-20261201-[A-Z0-9]{4}$/);
    const text = buildBugClipboardText(bugId, 'Missing Answer / Alias', 'Typed XYZ', {
      view: 'play',
      promptId: 'geo-theorem',
      promptTitle: 'Name a Geometry theorem',
      lastInput: 'XYZ',
    });
    expect(text).toContain(`Bug ID: ${bugId}`);
    expect(text).toContain('Prompt: geo-theorem');
    expect(text).toContain('Typed answer: XYZ');
  });
});
