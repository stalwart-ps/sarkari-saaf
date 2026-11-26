---
trigger: glob
globs: "*.astro, *.css, src/styles/**, src/components/**, src/layouts/**"
description: "Strict flat, high-contrast, anti-AI-slop visual design and accessibility rules for Sarkari Saaf."
---

# Design System Rules

## Explicitly Banned
- No gradients anywhere (backgrounds, text, buttons, borders).
- No glassmorphism, backdrop blur, glowing shadows, or neon colors.
- No purple-to-blue SaaS palettes, floating 3D blobs, or decorative stock illustrations.
- No emojis used as UI icons (use clean inline SVG icons with `aria-hidden="true"`).
- No pill-everything styling or soft pastel cards.

## Required Visual Language
- Palette tokens (defined in `src/styles/tokens.css`):
  - Background: `#FAF7F0` | Muted surface: `#EFEAE0` | Ink/borders: `#111111`
  - Primary: `#1D3FD8` | Accent: `#FFC700`
  - Open: `#0F9D58` | Closing soon: `#F26B1D` | Closed: `#D62828`
- Solid `2px solid #111111` borders on cards, inputs, and buttons. Corner radius `0px` to `6px` max.
- Interactive shadows must be hard offset only (e.g., `4px 4px 0 #111111`), never blurred.
- Fonts: Archivo or Space Grotesk (headings), Noto Sans (body, 17–18px base), Noto Sans Devanagari (Hindi). Always subset and use `font-display: swap`.
- Mobile-first layout. Every interactive control must have a visible thick focus outline (`#FFC700` or `#1D3FD8`) and pass WCAG AA contrast.
- Use semantic HTML (`<main>`, `<nav>`, `<article>`, `<time datetime="...">`, proper heading hierarchy).