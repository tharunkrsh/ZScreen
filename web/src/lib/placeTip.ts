interface Box {
  left: number;
  top: number;
  bottom: number;
}

const GAP = 6;
const EDGE = 8;

/**
 * Where to put hover text, in viewport pixels: under its anchor, or above when there's no room
 * below, and always inside the left and right edges of the screen.
 */
export function placeTip(
  anchor: Box,
  tip: { width: number; height: number },
  screen: { width: number; height: number },
): { left: number; top: number } {
  const left = Math.max(EDGE, Math.min(anchor.left, screen.width - tip.width - EDGE));
  const below = anchor.bottom + GAP;
  const above = anchor.top - GAP - tip.height;
  const top = below + tip.height + EDGE > screen.height && above >= EDGE ? above : below;
  return { left, top };
}
