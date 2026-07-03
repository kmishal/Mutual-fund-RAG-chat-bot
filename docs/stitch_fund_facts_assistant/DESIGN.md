---
name: Stable Logic
colors:
  surface: '#f8f9fa'
  surface-dim: '#d9dadb'
  surface-bright: '#f8f9fa'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f3f4f5'
  surface-container: '#edeeef'
  surface-container-high: '#e7e8e9'
  surface-container-highest: '#e1e3e4'
  on-surface: '#191c1d'
  on-surface-variant: '#44474c'
  inverse-surface: '#2e3132'
  inverse-on-surface: '#f0f1f2'
  outline: '#74777d'
  outline-variant: '#c4c6cd'
  surface-tint: '#4f6073'
  primary: '#041627'
  on-primary: '#ffffff'
  primary-container: '#1a2b3c'
  on-primary-container: '#8192a7'
  inverse-primary: '#b7c8de'
  secondary: '#575f6b'
  on-secondary: '#ffffff'
  secondary-container: '#dbe3f1'
  on-secondary-container: '#5d6571'
  tertiary: '#001821'
  on-tertiary: '#ffffff'
  tertiary-container: '#002e3c'
  on-tertiary-container: '#4f9ab8'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d2e4fb'
  primary-fixed-dim: '#b7c8de'
  on-primary-fixed: '#0b1d2d'
  on-primary-fixed-variant: '#38485a'
  secondary-fixed: '#dbe3f1'
  secondary-fixed-dim: '#bfc7d4'
  on-secondary-fixed: '#141c26'
  on-secondary-fixed-variant: '#3f4752'
  tertiary-fixed: '#bce9ff'
  tertiary-fixed-dim: '#87d0f0'
  on-tertiary-fixed: '#001f29'
  on-tertiary-fixed-variant: '#004d63'
  background: '#f8f9fa'
  on-background: '#191c1d'
  surface-variant: '#e1e3e4'
typography:
  headline-lg:
    fontFamily: Inter
    fontSize: 28px
    fontWeight: '600'
    lineHeight: 36px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Inter
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
  body-lg:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 26px
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 22px
  label-md:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
    letterSpacing: 0.02em
  headline-lg-mobile:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  unit: 4px
  container-padding: 24px
  gutter: 16px
  stack-sm: 8px
  stack-md: 16px
  stack-lg: 32px
  max-width-chat: 800px
---

## Brand & Style
The design system is built for a high-trust fintech environment, specifically tailored for conversational AI in the mutual fund sector. The brand personality is **authoritative, transparent, and calm**. It avoids the aggressive "disruptor" aesthetic in favor of a **Corporate Modern** style that emphasizes stability and factual precision.

The emotional goal is to reduce cognitive load during complex financial decision-making. This is achieved through a "Data-First" approach: high information density that remains legible through generous whitespace, a restricted color palette, and a logical hierarchy that prioritizes the chatbot's structured responses over decorative elements.

## Colors
The palette is anchored by **Deep Navy (#1A2B3C)**, representing institutional stability. **Soft Blue (#E8F0FE)** is used for large surface areas like message bubbles or container backgrounds to keep the interface feeling "light" and airy.

- **Primary:** Actionable elements, headers, and key brand moments.
- **Secondary:** Low-priority backgrounds and subtle highlights.
- **Accents:** Teal is reserved strictly for positive data trends (e.g., fund growth) and specific "new info" callouts.
- **Neutrals:** Used to define the boundaries of the chat interface without creating visual noise.

## Typography
The system utilizes **Inter** for its exceptional legibility in data-heavy contexts. Headlines are kept "understated" using Semi-Bold (600) weights rather than Bold, ensuring they don't overpower the body text. 

A **generous line-height (1.5x - 1.6x)** is applied to all body text to facilitate the reading of long fund prospectuses or performance summaries. Labels use a slightly tighter tracking and medium weight to differentiate themselves from narrative content.

## Layout & Spacing
The layout follows a **Fixed Grid** model for the central chat interface, capped at 800px to maintain optimal line lengths for reading. 

- **Desktop:** A centered column with wide margins to create a focused, "distraction-free" environment.
- **Mobile:** Transition to a full-width fluid layout with 16px horizontal safe-areas.
- **Spacing Rhythm:** Based on a 4px baseline. Message clusters are separated by 16px (`stack-md`), while distinct conversational turns are separated by 32px (`stack-lg`) to clearly demarcate the flow of dialogue.

## Elevation & Depth
Depth is conveyed through **Tonal Layers** rather than heavy shadows. The background is a clean off-white (#F8F9FA), and foreground cards use a pure white background with a **low-contrast outline** (#E9ECEF).

Shadows are used sparingly, limited to the active input area and floating action buttons. These shadows should be "Ambient"—highly diffused (12px - 20px blur) with very low opacity (5-8%) and no color tint, ensuring the UI feels grounded but lightweight.

## Shapes
The design system employs a **Rounded (8px - 12px)** shape language. This softens the "industrial" feel of financial data without appearing overly casual or "bubbly." 

- **Standard Buttons/Inputs:** 8px radius.
- **Chat Bubbles:** 12px radius, with the corner closest to the sender sharpened to 4px to provide directional cueing.
- **Containers/Cards:** 16px (`rounded-xl`) to create a clear "wrapper" for complex data visualizations like line charts or fund tables.

## Components
- **Chat Bubbles:** User bubbles are Primary (Deep Navy) with white text. Bot bubbles are Secondary (Soft Blue) with High-Contrast Charcoal text.
- **Action Chips:** Used for "Quick Replies." These have a 1px border (#E9ECEF), white background, and primary-colored text. They transition to a Soft Blue background on hover.
- **Buttons:** Primary buttons are solid Deep Navy. Secondary buttons use a ghost style with a Primary-colored border.
- **Data Cards:** Mutual fund results appear in white cards with a 1px border. They should include a "Teal" accent line at the top to denote financial "growth" or "active" status.
- **Input Field:** A clean, white, fixed-bottom bar with a 1px border that thickens to 2px Primary on focus.
- **Lists:** Clean, border-bottom separated rows with 12px vertical padding to ensure touch targets are accessible on mobile.