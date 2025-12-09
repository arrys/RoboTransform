// https://stately.ai/viz/92936cd1-a2db-4a43-9c44-40ab90f0f8c6

import { createMachine } from "xstate";

export const machineachine = createMachine({
  id: "Analyse",
  initial: "i0",
  states: {
    i0: {
      on: {
        "": "Initialise",
      },
    },
    Initialise: {
      on: {
        "": "WaitForData",
      },
    },
    WaitForData: {
      on: {
        adaptationCompleted: "WaitForData",
        processedData: "AnalyseAnomaly",
      },
    },
    AnalyseAnomaly: {
      on: {
        "": "AnalysisComplete",
      },
      initial: "i0",
      states: {
        i0: {
          on: {
            "": "AddToSlidingWindow",
          },
        },
        AddToSlidingWindow: {
          on: {
            "": "ComputeProbMaskFullWindow",
            s: "ComputeProbMaskPartialWindow",
          },
        },
        ComputeProbMaskPartialWindow: {
          on: {
            "": "RotateAndWeaken",
          },
        },
        ComputeProbMaskFullWindow: {
          on: {
            "": "RotateAndWeaken",
          },
        },
        RotateAndWeaken: {
          on: {
            "": "CheckForAnomaly",
          },
        },
        CheckForAnomaly: {
          on: {
            "": "f0",
          },
        },
        f0: { type: "final" },
      },
    },
    AnalysisComplete: {
      on: {
        anomalyDetected: "WaitForData",
        "!anomalyDetected": "WaitForData",
      },
    },
  },
});
