/**
 * breed_card — who this breed is, at a glance.
 *
 * Purpose: introduces a breed. The breed's name in huge type with its accent
 * colour, the origin country's flag and name, a few facts (label and value, e.g.
 * "Weight" / "50 kg") and temperament words, sliding in one after another over a
 * real clip or photo of that breed (darkened on the left so the text reads). Every
 * word and number comes from the script; numbers should carry a [SOURCE: ...] note there.
 *
 * Example payload:
 *   { component: "breed_card", breed: { name: "Rottweiler", accent: "#E8A33D", media: {...} },
 *     country: { code: "DE", name: "Germany" }, rows: [{ label: "Weight", display: "50 kg" }], chips: ["Guardian"] }
 */
import { z } from "zod";
import { breedRefSchema } from "../shared/media";

export const breedCardSchema = z.object({
  breed: breedRefSchema,
  country: z.object({ code: z.string().length(2), name: z.string().min(1) }).optional(),
  rows: z.array(z.object({ label: z.string().min(1), display: z.string().min(1) })).max(4).optional(),
  chips: z.array(z.string().min(1)).max(4).optional(),
  /** Blur the footage behind the card (used when the breed has few clips). */
  blurBackground: z.boolean().optional(),
});

export type BreedCardProps = z.infer<typeof breedCardSchema>;
