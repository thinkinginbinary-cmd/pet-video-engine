/**
 * checklist_card — "good for / not for", pros and cons.
 *
 * Purpose: buyer-guide verdicts. One or two columns, each with a heading and items;
 * a green tick or red cross stamps in beside each item, one after another, on the
 * voice. Headings and items are the script's words.
 *
 * Example payload:
 *   { component: "checklist_card", columns: [
 *       { heading: "Good for", tone: "good", items: ["experienced owners", "big yards"] },
 *       { heading: "Not for", tone: "bad", items: ["first-time owners"] } ] }
 */
import { z } from "zod";

export const checklistCardSchema = z.object({
  title: z.string().optional(),
  accent: z.string().optional(),
  columns: z
    .array(
      z.object({
        heading: z.string().min(1),
        tone: z.enum(["good", "bad"]),
        items: z.array(z.string().min(1)).min(1).max(6),
        /** Beat frame of each item (default: 6 frames apart). */
        itemFrames: z.array(z.number().int().nonnegative()).optional(),
      }),
    )
    .min(1)
    .max(2),
});

export type ChecklistCardProps = z.infer<typeof checklistCardSchema>;
