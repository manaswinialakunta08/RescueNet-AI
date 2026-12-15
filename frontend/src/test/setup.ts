import '@testing-library/jest-dom';
import { vi } from 'vitest';

// Mock WebGL / ResizeObserver safely for jsdom unit tests
class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
vi.stubGlobal('ResizeObserver', ResizeObserverStub);
