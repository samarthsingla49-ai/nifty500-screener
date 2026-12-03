import React from "react";
import { Audio } from "@remotion/media";
import { mouseClick, uiSwitch, whoosh } from "@remotion/sfx";
import { AbsoluteFill, interpolate, Sequence, staticFile } from "remotion";
import "./index.css";
import { Scene1Pain } from "./scenes/Scene1Pain";
import { Scene2Reveal } from "./scenes/Scene2Reveal";
import { Scene3WhenToBuy } from "./scenes/Scene3WhenToBuy";
import { Scene4WhatToBuy } from "./scenes/Scene4WhatToBuy";
import { Scene5Outro } from "./scenes/Scene5Outro";

export const Nifty500Demo: React.FC = () => {
  return (
    <AbsoluteFill className="bg-[#09090B]">
      {/* Ambient Synth Background Bed: 1s fade-in (0-30), quiet 0.13 under VO, 2s fade-out (840-900) */}
      <Audio
        src={staticFile("audio/bgm.wav")}
        volume={(f) => {
          const fadeIn = interpolate(f, [0, 30], [0, 0.13], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          const fadeOut = interpolate(f, [840, 900], [1, 0], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          return fadeIn * fadeOut;
        }}
      />

      {/* Voiceover Narration (5 synced scenes) */}
      <Sequence from={3} durationInFrames={117}>
        <Audio src={staticFile("audio/scene1.mp3")} volume={1.0} />
      </Sequence>
      <Sequence from={125} durationInFrames={115}>
        <Audio src={staticFile("audio/scene2.mp3")} volume={1.0} />
      </Sequence>
      <Sequence from={245} durationInFrames={235}>
        <Audio src={staticFile("audio/scene3.mp3")} volume={1.0} />
      </Sequence>
      <Sequence from={485} durationInFrames={205}>
        <Audio src={staticFile("audio/scene4.mp3")} volume={1.0} />
      </Sequence>
      <Sequence from={695} durationInFrames={205}>
        <Audio src={staticFile("audio/scene5.mp3")} volume={1.0} />
      </Sequence>

      {/* Subtle UI & Transition SFX */}
      <Sequence from={118} durationInFrames={30}>
        <Audio src={whoosh} volume={0.22} />
      </Sequence>
      <Sequence from={238} durationInFrames={30}>
        <Audio src={whoosh} volume={0.22} />
      </Sequence>
      {/* Volume Confirmed toggle flip in Scene 3 (frame 240 + 28 = 268) */}
      <Sequence from={268} durationInFrames={20}>
        <Audio src={uiSwitch} volume={0.25} />
      </Sequence>
      {/* Signal rows sliding in (Scene 3: +52, +82, +112) */}
      <Sequence from={292} durationInFrames={20}>
        <Audio src={mouseClick} volume={0.18} />
      </Sequence>
      <Sequence from={322} durationInFrames={20}>
        <Audio src={mouseClick} volume={0.18} />
      </Sequence>
      <Sequence from={352} durationInFrames={20}>
        <Audio src={mouseClick} volume={0.18} />
      </Sequence>
      {/* Drawer slide-in (Scene 4) */}
      <Sequence from={480} durationInFrames={30}>
        <Audio src={whoosh} volume={0.22} />
      </Sequence>
      {/* Scene 5 metrics -> outro */}
      <Sequence from={690} durationInFrames={30}>
        <Audio src={whoosh} volume={0.2} />
      </Sequence>

      {/* Visual Scenes */}
      <Sequence durationInFrames={120}>
        <Scene1Pain />
      </Sequence>
      <Sequence from={120} durationInFrames={120}>
        <Scene2Reveal />
      </Sequence>
      <Sequence from={240} durationInFrames={240}>
        <Scene3WhenToBuy />
      </Sequence>
      <Sequence from={480} durationInFrames={210}>
        <Scene4WhatToBuy />
      </Sequence>
      <Sequence from={690} durationInFrames={210}>
        <Scene5Outro />
      </Sequence>
    </AbsoluteFill>
  );
};
