/**
 * origin_map — where the breed comes from.
 *
 * Purpose: origin stories. A dark, code-drawn world map (Natural Earth outlines,
 * bundled, public domain) zooms from the whole world to the breed's country of
 * origin, which lights up in the breed's accent colour; a pin pulses on it and a
 * label names the country (and the breed), word for word from the script.
 * The same map style across the channel is part of its look.
 *
 * Example payload: { component: "origin_map", countryCode: "DE", countryName: "Germany", breedName: "Rottweiler", accent: "#E8A33D" }
 */
import { z } from "zod";

export const originMapSchema = z.object({
  /** ISO 3166-1 alpha-2 code, e.g. "DE". */
  countryCode: z.string().length(2),
  countryName: z.string().min(1),
  breedName: z.string().optional(),
  accent: z.string(),
  /** Frames the zoom takes (default 24). */
  zoomFrames: z.number().int().positive().optional(),
  /**
   * Print neighbouring countries' names on the map, as a reference map would (default true). These are
   * map place names from the bundled Natural Earth data, not script words; set false to show only the
   * script's own words.
   */
  neighbourLabels: z.boolean().optional(),
  /**
   * Places to mark (towns, a coast, an island): an ink dot each, optionally a printed name. When given, the
   * camera and the ring frame the places instead of the whole country. r = radius to frame, in degrees.
   */
  places: z.array(z.object({ lat: z.number(), lon: z.number(), label: z.string().optional(), r: z.number().positive().optional() })).optional(),
  /** false: don't light a country (a region spanning a border); the places carry the map. */
  lit: z.boolean().optional(),
});

export type OriginMapProps = z.infer<typeof originMapSchema>;
