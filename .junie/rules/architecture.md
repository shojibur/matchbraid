# Architecture

- Favor a modular monolith for the initial implementation unless approved requirements justify another shape.
- Prefer shared engines and reusable components over parallel implementations of the same capability.
- Predefined tools, templates, and AI-generated applications should use a common architecture where requirements support it.
- Keep game-specific rules and analytics separate from shared infrastructure.
- Do not finalize frameworks, architecture, or technical contracts until approved specifications are available.
- Treat the full product vision as a roadmap, not immediate scope; preserve the core architecture (WorkspaceSpec, shared registries, deterministic analytics, reusable renderer, Evidence DNA) without building it out speculatively.
- Use simple typed registries, not a generalized plugin framework or universal low-code platform; prefer composition over inheritance.
- Create modules, services, adapters, and screens only when they have real responsibilities; no empty interfaces, placeholder screens, or extra abstraction layers.
- Keep one contract source of truth between backend and frontend (generate types from OpenAPI rather than duplicating them).