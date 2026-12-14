/**
 * Test runner for the frontend.
 *
 * jsdom rather than happy-dom because the AOP workspace uses drag events,
 * `<details>` toggling and form controls that happy-dom models loosely, and a
 * component test that passes against a loose DOM is not evidence.
 *
 * `restoreMocks` is on so a `vi.fn()` installed in one file cannot leak into
 * the next: several of these suites mock the same axios module.
 *
 * `setupFiles` installs the three shims jsdom lacks (EventSource,
 * ResizeObserver, a usable localStorage) — see src/test/setup.ts.
 *
 * `testTimeout` is above vitest's 5 s default because several suites drive the
 * DOM with `@testing-library/user-event`, which dispatches every keystroke and
 * pointer event in real time. Those cases pass in about 1.4 s on their own and
 * approach 5 s when the whole suite runs its files in parallel on a loaded
 * machine. The budget is raised; no assertion in any suite is relaxed.
 */
import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    globals: false,
    restoreMocks: true,
    setupFiles: ['src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    testTimeout: 20000,
  },
})
