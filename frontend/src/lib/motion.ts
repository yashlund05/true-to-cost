/**
 * Centralized motion & transition tokens for True-To-Cost.
 * Mirrors CSS custom properties in `frontend/src/index.css`.
 */

export const MOTION_DURATION = {
  press: 120,
  fast: 150,
  normal: 250,
  smooth: 350,
  slow: 450,
  exit: 180,
} as const;

export const MOTION_EASING = 'cubic-bezier(0.22, 1, 0.36, 1)';

export const MOTION_CLASSES = {
  pageEnter: 'page-transition-enter',
  alertEnter: 'alert-enter',
  dropdownEnter: 'dropdown-enter',
  revealItem: 'reveal-item',
  tabPanelEnter: 'tab-panel-enter',
  mediaZoom: 'media-hover-zoom',
} as const;

export function staggerStyle(index: number, stepMs = 45, maxMs = 270): { animationDelay: string } {
  const delay = Math.min(index * stepMs, maxMs);
  return { animationDelay: `${delay}ms` };
}
