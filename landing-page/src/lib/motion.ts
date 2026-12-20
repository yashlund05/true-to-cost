export const springSnappy = {
  type: 'spring' as const,
  stiffness: 500,
  damping: 30,
  mass: 0.8,
};

export const springGentle = {
  type: 'spring' as const,
  stiffness: 320,
  damping: 28,
  mass: 1,
};

export const springMorph = {
  type: 'spring' as const,
  stiffness: 400,
  damping: 32,
  bounce: 0.12,
};
