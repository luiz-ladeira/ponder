/**
 * The two Node calls the test suite makes, declared rather than depended on.
 *
 * One test reads the shipped release census from `public/` so that the colour
 * rules are checked against the data the application actually loads, not
 * against a fixture written to agree with them. That needs `readFileSync`.
 *
 * `@types/node` would supply it, and adding it would move `package.json` and
 * `package-lock.json` for two function signatures — and `npm ci` fails on a
 * lockfile that does not match. So the two signatures are written here, in
 * the test folder, where their scope is obvious.
 */
declare module 'node:fs' {
  export function readFileSync(path: string, encoding: 'utf8'): string
}

declare module 'node:path' {
  export function join(...parts: string[]): string
}

declare const process: {
  cwd(): string
}
