/**
 * Tracking pin: where the dog's head is on screen, frame by frame.
 *
 * Whatever shows the dog (dog_clip, freeze_frame, cartoon_dog, hook_title) provides
 * the pin; overlays (thought_bubble, emotion_accent) read it, so a vein or bubble
 * moves when the dog tilts its head. Overlays never use fixed positions on a moving dog.
 *
 * Frames are counted from the start of the beat.
 */
import React, { createContext, useContext } from "react";
import { useCurrentFrame } from "remotion";

export type Pin = {
  /** Head point in screen px. */
  x: number;
  y: number;
  /** About the size of the head in screen px. */
  size: number;
};

export type PinFn = (frame: number) => Pin;

const PinContext = createContext<PinFn | null>(null);

export const PinProvider: React.FC<{ pin: PinFn; children: React.ReactNode }> = ({ pin, children }) => (
  <PinContext.Provider value={pin}>{children}</PinContext.Provider>
);

/** The head pin for the current frame, or null when nothing provides one (overlay then sits mid-frame). */
export const usePin = (): Pin | null => {
  const frame = useCurrentFrame();
  const fn = useContext(PinContext);
  return fn ? fn(frame) : null;
};
