---
name: Service Booking
description: A precise service index for booking and operations.
colors:
  cobalt: "#2445c7"
  cobalt-deep: "#1b369f"
  lime: "#d9ed63"
  paper: "#f3f3ed"
  surface: "#ffffff"
  ink: "#202320"
  muted: "#545a54"
  line: "#c9ccc4"
  danger: "#a52e32"
  success: "#245c3e"
  warning: "#805100"
typography:
  display:
    fontFamily: "Archivo Variable, Arial, sans-serif"
    fontSize: "clamp(34px, 5vw, 64px)"
    fontWeight: 650
    lineHeight: 1
    letterSpacing: "-0.04em"
  body:
    fontFamily: "Archivo Variable, Arial, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Archivo Variable, Arial, sans-serif"
    fontSize: "13px"
    fontWeight: 650
    lineHeight: 1.5
rounded:
  square: "0px"
spacing:
  xs: "8px"
  sm: "12px"
  md: "16px"
  lg: "24px"
  xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.square}"
    padding: "10px 15px"
    height: "42px"
  button-dark:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.surface}"
    typography: "{typography.label}"
    rounded: "{rounded.square}"
    padding: "10px 15px"
    height: "42px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.square}"
    padding: "11px 12px"
    height: "46px"
---

# Design System: Service Booking

## Overview

**Creative North Star: "The Swiss Service Index"**

The interface uses a visible, typographic grid to make discovery, appointment details, and booking status quick to scan. Archivo Variable supplies a direct, contemporary voice; cobalt anchors navigation and links, while lime marks the primary action and upcoming-booking summary.

Surfaces stay flat and rely on one-pixel rules, square corners, and spacing to establish hierarchy. Familiar form controls remain clear and responsive rather than being restyled into decorative objects.

**Key Characteristics:**
- Grid-led layouts with strong typographic hierarchy.
- Cobalt navigation and lime action/status emphasis.
- Flat surfaces, square corners, and fine neutral rules.

## Colors

The palette pairs a saturated cobalt with a measured lime accent against a softly tinted paper field and restrained ink.

### Primary
- **Cobalt:** The navigation, links, focus accents, and key data marks.

### Secondary
- **Lime:** Primary calls to action and the upcoming-booking summary.

### Neutral
- **Paper:** The page background.
- **Surface:** White form and content surfaces.
- **Ink:** Main text and dark action buttons.
- **Muted:** Supporting text and secondary labels.
- **Line:** Dividers and table/grid rules.

### Semantic
- **Danger:** Cancellation, destructive actions, and error emphasis.
- **Success:** Confirmed status.
- **Warning:** Pending status.

### Named Rules
**The Two-Accent Rule.** Cobalt carries navigation and links; lime is reserved for primary action and meaningful booking emphasis.

## Typography

**Display Font:** Archivo Variable (with Arial, sans-serif fallback)  
**Body Font:** Archivo Variable (with Arial, sans-serif fallback)  
**Label/Mono Font:** No separate label or monospace family.

**Character:** Compact, confident headlines contrast with neutral, readable body copy. Labels use the same family with stronger weight rather than a separate display voice.

### Hierarchy
- **Display** (650, `clamp(34px, 5vw, 64px)`, line-height 1): Page titles.
- **Headline** (650, 22px, line-height 1.15): Service names and content section headings.
- **Title** (650, 17–21px): Panel and results headings.
- **Body** (400, 15px, line-height 1.5): Descriptions and primary reading content; long descriptions cap near 72ch.
- **Label** (650, 11–13px): Form labels, status labels, and compact metadata.

### Named Rules
**The Grid-First Type Rule.** Use weight, scale, and alignment for emphasis; keep tracking at or above -0.04em.

## Layout

The standard content column tops out at 1120px and the catalogue-wide layout at 1320px. At wide widths, service filters sit beside a two-column results grid. Below 900px, filters move above results and fields reflow into two columns; below 640px, fields and service cards become single-column. Shared spacing steps recur around 8, 12, 16, 24, and 32px, with larger gaps separating sections.

## Elevation & Depth

The system is flat by default and does not use drop shadows. Depth comes from the cobalt shell, tonal surfaces, and fine borders. Focus outlines and status colors communicate interaction and state, not elevation.

### Named Rules
**The Flat-By-Default Rule.** Use borders and surface color to define layers; do not add decorative shadows.

## Shapes

Controls and cards use square corners (0px radius). One-pixel neutral borders and aligned grid edges define their geometry. Buttons and inputs keep generous, consistent hit areas without pill silhouettes.

## Components

### Buttons
- **Shape:** Square corners (0px).
- **Primary:** Lime background with ink text; 42px minimum height and 10px × 15px padding.
- **Dark:** Ink background with white text.
- **Outline:** Transparent background and neutral border.
- **Hover / Focus:** Background shifts on hover; a visible lime focus outline identifies keyboard focus.

### Cards / Containers
- **Corner Style:** Square.
- **Background:** White for content; paper or light neutral for filter groups.
- **Shadow Strategy:** None; borders and grid rules provide separation.
- **Internal Padding:** 20–24px, reduced on narrow screens.

### Inputs / Fields
- **Style:** White surface, one-pixel neutral stroke, square corners, 46px minimum height.
- **Focus:** Cobalt border and visible outline.
- **Error / Disabled:** Red marks invalid fields; disabled actions reduce opacity and use a not-allowed cursor.

### Navigation
- **Style:** Cobalt top bar with white wordmark and links.
- **Active:** A translucent surface and lime underline.
- **Mobile:** Navigation occupies its own row and can scroll horizontally.

### Status Badges
Compact text labels pair semantic foreground/background colors with a dot, so status remains readable without color alone.

## Do's and Don'ts

### Do:
- **Do** keep catalogue filters and service results visible in the same browsing flow.
- **Do** use the palette's semantic colors consistently for booking states.
- **Do** preserve the one-pixel grid and visible keyboard focus.

### Don't:
- **Don't** use shadows or rounded cards as a substitute for grid structure.
- **Don't** use lime for decorative emphasis unrelated to a primary action or booking status.
- **Don't** hide the catalogue behind dashboard-style summary metrics.
