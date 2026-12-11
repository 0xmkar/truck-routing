# Home Page Overrides

> **PROJECT:** Truck Routing
> **Page Type:** Application shell

Rules here override `design-system/MASTER.md`. Everything else still comes from the master file.

---

## Page-Specific Rules

### Layout Overrides

- This is the workspace frame the trip screen will replace, not a marketing page.
- Do not use Hero, feature list, or a call to action.
- Structure: a top bar, one sentence, and open room underneath.
- Content width is `max-w-6xl`, with padding that still fits a 375px viewport. No horizontal scroll.

### Typography Overrides

- The bar and the hello heading use Fira Sans.
- Fira Code stays unused until a screen shows miles, times, or other figures.

### Color Overrides

- Page background is `#EFF6FF`.
- The bar and any panel sit on white, with a slate border, so they separate from the background.
- The hello sentence uses `#0F172A`.
- The product name uses `#2563EB`.

### Motion

- Respect `prefers-reduced-motion`.
- Do not move layout on hover.

---

## Page-Specific Components

- Top bar with a Lucide truck mark and the product name "Truck routing".
- A single `h1` whose text is "Hello".
- One sentence: the trip workspace comes next.
