import {
  PanelSection,
  PanelSectionRow,
  SliderField,
  staticClasses,
} from "@decky/ui";
import { callable, definePlugin } from "@decky/api";
import { useEffect, useState } from "react";
import { FaVolumeUp } from "react-icons/fa";

const setBoost = callable<[percent: number], boolean>("set_boost");
const getTarget = callable<[], number>("get_target");

function Content() {
  const [target, setTarget] = useState<number>(200);

  useEffect(() => {
    (async () => {
      try {
        setTarget(await getTarget());
      } catch (e) {
        console.error("[SpeakerBoost] init failed", e);
      }
    })();
  }, []);

  return (
    <PanelSection title="Speaker Boost">
      <PanelSectionRow>
        <SliderField
          label="Boost"
          description="Speaker gain. 100% = off. Use the volume buttons normally on top."
          value={target}
          min={100}
          max={200}
          step={25}
          notchCount={5}
          notchTicksVisible={true}
          notchLabels={[
            { notchIndex: 0, label: "100%", value: 100 },
            { notchIndex: 1, label: "125%", value: 125 },
            { notchIndex: 2, label: "150%", value: 150 },
            { notchIndex: 3, label: "175%", value: 175 },
            { notchIndex: 4, label: "200%", value: 200 },
          ]}
          showValue={true}
          onChange={(v: number) => {
            setTarget(v);
            setBoost(v);
          }}
        />
      </PanelSectionRow>
    </PanelSection>
  );
}

export default definePlugin(() => ({
  name: "Speaker Boost",
  titleView: <div className={staticClasses.Title}>Speaker Boost</div>,
  content: <Content />,
  icon: <FaVolumeUp />,
}));
