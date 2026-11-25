/**
 * breed_clip — a checked clip of the breed the line names.
 *
 * Purpose: the main footage beat of breed videos. talking-dog's dog_clip (handheld
 * drift, optional hard punch-in to 130% on the head) with the documentary grade and
 * a corner tag naming the breed in its accent colour. Only shots that passed the
 * breed check for this breed are ever placed here (tools/render/prepare.py).
 * At most 5 seconds of a clip (CLAUDE.md).
 *
 * photo_motion — the same for a photo: a slow push towards the dog's head with
 * handheld drift, so a still feels like footage (first step when a breed has too few clips).
 *
 * Example payloads:
 *   { component: "breed_clip", shot: {...}, breed: { name: "Rottweiler", accent: "#E8A33D" }, punchAtFrame: 30 }
 *   { component: "photo_motion", still: {...}, head: [0.5, 0.35], breed: { name: "Cane Corso", accent: "#4C8DFF" } }
 */
import React from "react";
import { AbsoluteFill, useVideoConfig } from "remotion";
import { z } from "zod";
import { DogClip } from "../../../talking-dog/components/dog_clip/DogClip";
import { shotSchema, stillSchema } from "../../../talking-dog/components/shared/shot";
import { BreedTag, CoverMedia, DocGrade } from "../shared/media";

const tagSchema = z.object({ name: z.string().min(1), accent: z.string() });

export const breedClipSchema = z.object({
  shot: shotSchema,
  breed: tagSchema,
  punchAtFrame: z.number().int().nonnegative().optional(),
  showTag: z.boolean().optional(),
});
export type BreedClipProps = z.infer<typeof breedClipSchema>;

export const photoMotionSchema = z.object({
  still: stillSchema,
  head: z.tuple([z.number().min(0).max(1), z.number().min(0).max(1)]),
  breed: tagSchema,
  showTag: z.boolean().optional(),
});
export type PhotoMotionProps = z.infer<typeof photoMotionSchema>;

export const BreedClip: React.FC<BreedClipProps & { children?: React.ReactNode }> = ({
  shot, breed, punchAtFrame, showTag, children,
}) => (
  <DogClip shot={shot} punchAtFrame={punchAtFrame}>
    <DocGrade />
    {showTag !== false ? <BreedTag name={breed.name} accent={breed.accent} /> : null}
    {children}
  </DogClip>
);

export const PhotoMotion: React.FC<PhotoMotionProps & { durationInFrames: number; children?: React.ReactNode }> = ({
  still, head, breed, showTag, durationInFrames, children,
}) => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill>
      <CoverMedia
        media={{ kind: "photo", still, head }}
        w={width}
        h={height}
        accent={breed.accent}
        push={[1.02, 1.14]}
        durationInFrames={durationInFrames}
      />
      <DocGrade />
      {showTag !== false ? <BreedTag name={breed.name} accent={breed.accent} /> : null}
      {children}
    </AbsoluteFill>
  );
};
