/**
 * Draws a shot (video) or a still under a camera: blurred background copy for
 * vertical footage, the sharp copy on top. Used by dog_clip, hook_title,
 * pov_cutaway and freeze_frame. The camera moves both layers together.
 */
import { Video } from "@remotion/media";
import React from "react";
import { AbsoluteFill, Img, staticFile, useVideoConfig } from "remotion";
import { type Camera, cameraStyle } from "./camera";
import { type Layout } from "./shot";

type Media =
  | { kind: "video"; src: string; startSec: number }
  | { kind: "image"; src: string };

const MediaLayer: React.FC<{ media: Media; style: React.CSSProperties }> = ({ media, style }) => {
  const { fps } = useVideoConfig();
  if (media.kind === "image") return <Img src={staticFile(media.src)} style={style} />;
  return (
    <Video
      src={staticFile(media.src)}
      trimBefore={Math.round(media.startSec * fps)}
      muted
      style={style}
    />
  );
};

export const Footage: React.FC<{
  media: Media;
  layout: Layout;
  camera: Camera;
  /** Extra CSS filter on the sharp layer (grades, black and white). */
  filter?: string;
  /** Extra layers that move with the camera (freeze_frame's color cut-out of the dog). */
  children?: React.ReactNode;
}> = ({ media, layout, camera, filter, children }) => {
  const { width, height } = useVideoConfig();
  // Background copy: covers the frame with a margin so the blur has no dark edges.
  const cover = Math.max(width / layout.w, height / layout.h) * 1.08;
  const bg = { w: layout.w * cover, h: layout.h * cover };
  return (
    <AbsoluteFill style={{ backgroundColor: "#000", overflow: "hidden" }}>
      <AbsoluteFill style={cameraStyle(camera)}>
        {layout.mode === "contain-blur" ? (
          <MediaLayer
            media={media}
            style={{
              // Sized by hand to cover the frame (the video element does not apply objectFit).
              position: "absolute",
              left: (width - bg.w) / 2,
              top: (height - bg.h) / 2,
              width: bg.w,
              height: bg.h,
              objectFit: "fill",
              filter: `blur(40px) brightness(0.55) saturate(1.2)${filter ? " " + filter : ""}`,
            }}
          />
        ) : null}
        <MediaLayer
          media={media}
          style={{
            position: "absolute",
            left: layout.x,
            top: layout.y,
            width: layout.w,
            height: layout.h,
            objectFit: "fill",
            filter,
          }}
        />
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
