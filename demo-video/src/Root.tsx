import { Composition } from "remotion";
import { Nifty500Demo } from "./Nifty500Demo";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="Nifty500Demo"
        component={Nifty500Demo}
        durationInFrames={900}
        fps={30}
        width={1920}
        height={1080}
      />
    </>
  );
};
