/**
 * Motion Rules Specification (Slide 11 Implementation)
 * Enforces spring easing, staggered entrances, subtle breathing motion,
 * and multi-layer depth backgrounds.
 */

export const MotionRules = {
  // Spring easing with natural weight (no robotic linear slides)
  springEasing: {
    damping: 14,
    mass: 0.8,
    stiffness: 110,
    overshootClamping: false
  },

  // Staggered component entrance delay
  staggerDelayMs: 120,

  // Subtle breathing animation for talking head and cards
  breathingMotion: {
    scaleMin: 0.995,
    scaleMax: 1.005,
    periodSec: 3.5
  },

  // Layered depth system (Foreground, Subject, Midground, Ambient Background)
  depthLayers: {
    foregroundHUD: { zIndex: 40, blur: 0 },
    subjectPresenter: { zIndex: 30, blur: 0 },
    midgroundDiagrams: { zIndex: 20, blur: 0.5 },
    ambientBackground: { zIndex: 10, blur: 2.0 }
  }
};
