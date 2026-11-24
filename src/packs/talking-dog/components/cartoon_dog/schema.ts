/**
 * cartoon_dog — fallback: the channel's own cartoon dog, drawn in code.
 *
 * Purpose: a beat we have no clip for still gets a dog. An original flat-vector
 * character (not based on any existing character), coat colours set to match the
 * main dog's breed. Poses: sit, head_tilt, stare, side_eye, lie_down, sleep, run,
 * beg. Expressions: neutral, smug, shocked, angry, sad, plotting. The mouth flaps
 * while the dog is speaking (word times from alignment, relative to the beat), and
 * it blinks now and then. It provides a tracking pin, so every overlay works on it.
 * Never gets a copyright claim, because nothing in it is anyone else's footage.
 *
 * Example payload:
 *   { component: "cartoon_dog", pose: "head_tilt", expression: "shocked",
 *     speaking: [{ startMs: 200, endMs: 1400 }], coat: "golden" }
 */
import { z } from "zod";

export const COATS = {
  golden: { base: "#E2A65A", shade: "#C4843C", light: "#F7DDAE", ear: "#B9722E" },
  cream: { base: "#F1DDB8", shade: "#D9BD8E", light: "#FFF6E6", ear: "#D2AE76" },
  black: { base: "#2C2A2E", shade: "#1A191C", light: "#5A5660", ear: "#141316" },
  chocolate: { base: "#7A4A2A", shade: "#5E361C", light: "#B98A62", ear: "#4F2C16" },
  husky: { base: "#6F7680", shade: "#555B63", light: "#F2F3F5", ear: "#4B5058" },
} as const;

export const cartoonDogSchema = z.object({
  pose: z.enum(["sit", "head_tilt", "stare", "side_eye", "lie_down", "sleep", "run", "beg"]),
  expression: z.enum(["neutral", "smug", "shocked", "angry", "sad", "plotting"]).optional(),
  /** Coat colours to match the main dog's breed. */
  coat: z.enum(["golden", "cream", "black", "chocolate", "husky"]).optional(),
  /** Times the dog speaks, in ms from the start of the beat (mouth flaps). */
  speaking: z.array(z.object({ startMs: z.number().nonnegative(), endMs: z.number().nonnegative() })).optional(),
  /** Background colour behind the character. */
  background: z.string().optional(),
  /** Where the dog stands, as a fraction of the frame width (default 0.5). */
  x: z.number().min(0.15).max(0.85).optional(),
});

export type CartoonDogProps = z.infer<typeof cartoonDogSchema>;
export type Coat = (typeof COATS)[keyof typeof COATS];
