import { motion, useReducedMotion } from 'motion/react';
import { springGentle } from '../../lib/motion';

interface BlurTextProps {
  text: string;
  className?: string;
  delayStep?: number;
}

/** React Bits-style BlurText (TS-TW) with prefers-reduced-motion support. */
export function BlurText({ text, className = '', delayStep = 0.045 }: BlurTextProps) {
  const prefersReduced = useReducedMotion();
  const words = text.split(' ');

  if (prefersReduced) {
    return <span className={className}>{text}</span>;
  }

  return (
    <span className={`inline-flex flex-wrap gap-x-[0.26em] ${className}`}>
      {words.map((word, idx) => (
        <motion.span
          key={`${word}-${idx}`}
          initial={{ opacity: 0, y: 10, filter: 'blur(6px)' }}
          animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
          transition={{
            ...springGentle,
            delay: idx * delayStep,
          }}
          className="inline-block will-change-transform"
        >
          {word}
        </motion.span>
      ))}
    </span>
  );
}
