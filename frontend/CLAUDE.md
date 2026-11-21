# Frontend conventions (Next.js + TypeScript)

These rules apply to code you write or change in this directory. Don't refactor untouched code unless asked. Where existing code conflicts with a rule, follow the local convention and mention the conflict in your reply. When writing, follow the rules without commentary.

## Project facts

- Next.js 15 (App Router), React 19, TypeScript strict, pnpm.
- Stack: Tailwind + `cva`/`clsx`, Zod, React Hook Form, TanStack Query, Vitest + React Testing Library + MSW, Playwright.
- Work is not done until this passes cleanly:
  ```
  pnpm format:check && pnpm lint && pnpm tsc --noEmit && pnpm test
  ```
  CI runs `bash ci/scripts/frontend-check.sh` (the same checks). Run pnpm from inside `frontend/`, not with `pnpm --dir frontend`.
- Backend types come from the FastAPI OpenAPI schema. After any backend API change, regenerate them with `pnpm gen:api` (writes `lib/api/schema.d.ts`). Never hand-edit that file.
- Layout:
  ```
  app/                    routes: thin pages, layouts, route states
  features/<name>/
    components/  hooks/  api/  schemas/  types.ts
  components/ui/          shared presentational components
  lib/                    config, api client, named helpers
  ```

## 1. Structure

- Organise by feature. Pages and layouts fetch data and compose feature components; logic lives in `features/`.
- No catch-all `utils.ts`. Name files for what they hold (`format-date.ts`).
- Import with `@/` aliases. Order imports: external, internal, relative, types.

## 2. Server vs client

- Default to Server Components. Add `'use client'` only on the smallest leaf that needs state, effects, event handlers or browser APIs, because everything below it ships to the browser.
- Reads: fetch on the server, in a Server Component, through `features/<name>/api/`.
- Use TanStack Query only for client-side cases the server can't handle: polling, optimistic updates, or data that changes after user interaction without navigation.
- Writes go through server actions.
- Modules holding secrets or server-only logic start with `import 'server-only'`.

## 3. Server actions

Server actions are public HTTP endpoints. Every action:

1. parses its input with the feature's Zod schema;
2. checks that the current user is allowed to perform it;
3. returns a typed result union, and never throws for expected failures:

```ts
type ActionResult<T> =
  | { status: "ok"; data: T }
  | { status: "error"; code: string; message: string };
```

## 4. Components

- One component per file, named export matching the filename (`PostCard` in `post-card.tsx`).
- Split at around 100 lines of JSX, or as soon as JSX needs section comments.
- Use early returns for loading, error and empty states. Pull complex conditionals into named variables. No nested ternaries in JSX.

## 5. Types and props

- No `any`; use `unknown` and narrow. Avoid `as` casts and the non-null `!`. Prefer `satisfies` and `as const`.
- Props use a named type directly above the component (`type PostCardProps = { ... }`).
- Use string-literal or discriminated unions instead of loose booleans and strings (`status: 'idle' | 'loading' | 'error'`). Use a `variant` prop instead of `isPrimary`/`isGhost` flags.
- One source of truth per type: `z.infer<typeof schema>` for form and validated data, generated OpenAPI types for backend responses.

## 6. Naming

- Components are PascalCase nouns. Hooks are `useXxx`. Event handlers are `handleXxx` inside a component and `onXxx` as props.
- Booleans read as questions: `isOpen`, `hasError`, `canSubmit`.
- No `data`, `item`, `info`, `temp`. Name by domain meaning (`scheduledPosts`).
- Magic strings and numbers become named constants.

## 7. Hooks and state

- Keep state local; lift it only when a sibling needs it.
- Derive values during render. `useEffect` is only for syncing with something outside React (subscriptions, DOM APIs), never for transforming data or reacting to events.
- Complete dependency arrays; never disable `react-hooks/exhaustive-deps`.
- Extract repeated or lengthy stateful logic into custom hooks with a clear return type.

## 8. API layer and config

- Backend calls live in typed functions in `features/<name>/api/`. Components and pages never call `fetch` with raw URLs.
- The shared client in `lib/api/client.ts` handles the base URL and parses the backend error shape `{ code, detail }` into a typed error.
- Validate data from outside the type system (third-party APIs, URL params, `localStorage`) with Zod at the boundary.
- Env access goes through `lib/config.ts`, which validates env with Zod at startup. Only `NEXT_PUBLIC_` variables may be read in client code.

## 9. Forms

- One Zod schema per form drives both React Hook Form (`zodResolver`) and the server action's validation.
- Show errors next to their fields. Submit logic goes in a named handler, not inline in JSX.

## 10. Styling

- Tailwind only; no inline styles or CSS modules without a stated reason.
- Variants use `cva`. Repeated class strings become a component in `components/ui/`.

## 11. States and accessibility

- Every route segment that fetches data has `loading.tsx` and `error.tsx`; use `notFound()` with `not-found.tsx` for missing resources.
- Every data-driven component visibly handles loading, error and empty states.
- Use semantic HTML first. Interactive elements are real `<button>` and `<a>` elements, inputs have labels, and images have `alt`. If a test can't find an element by role or label, users of assistive tech can't either.

## 12. Comments

Comment why, not what: workarounds, non-obvious decisions, links to issues. Short TSDoc on shared hooks and helpers. Delete comments that restate the code.

## 13. Tests

- RTL tests check what the user sees. Query by role and label; avoid test IDs unless there is no accessible handle.
- Names describe behaviour: `shows an error when the post fails to save`.
- Mock at the network boundary with MSW, never inside components.
- Playwright covers the key end-to-end flows: sign-in, create, edit and delete for each core feature.

## Review mode

When asked to review:

- Review only the changed code unless told otherwise.
- Order findings by severity: bugs and security (especially server actions) first, then correctness risks, then readability.
- For each finding, cite file and line, name the rule section, and give a short before/after.
- Say plainly if there is nothing significant to fix.
