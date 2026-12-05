// CR-001: reader-facing status labels ("Abandoned" is now "Did Not Finish") and the transition graph.
export const STATUS_LABELS = {
  want_to_read: "Want to Read",
  reading: "Reading",
  paused: "Paused",
  finished: "Finished",
  did_not_finish: "Did Not Finish",
};

export const TRANSITIONS = {
  want_to_read: ["reading"],
  reading: ["paused", "finished", "did_not_finish"],
  paused: ["reading", "did_not_finish"],
  finished: [],
  did_not_finish: [],
};

export const TERMINAL = ["finished", "did_not_finish"];

export function statusLabel(s) {
  return STATUS_LABELS[s] || s;
}
