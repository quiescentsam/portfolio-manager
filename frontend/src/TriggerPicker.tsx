import type { Trigger } from "./types";

export const TRIGGER_TYPES: [Trigger["type"], string][] = [
  ["daily", "Schedule: daily after close"],
  ["weekly", "Schedule: weekly or custom"],
  ["price", "Event: price move"],
  ["signal", "Event: signal or decision change"],
  ["webhook", "Webhook: external event"],
];

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"];

export function defaultTrigger(type: Trigger["type"]): Trigger {
  switch (type) {
    case "daily":
      return { type, time: "16:30" };
    case "weekly":
      return { type, day: "Fri", time: "16:30" };
    case "price":
      return { type, pct: 3 };
    case "signal":
      return { type };
    case "webhook":
      return { type, description: "" };
  }
}

export function triggerLabel(t: Trigger): string {
  switch (t.type) {
    case "daily":
      return `Daily at ${t.time}, after close`;
    case "weekly":
      return `Weekly, ${t.day} at ${t.time}`;
    case "price":
      return `Price move beyond ${t.pct}% in a day`;
    case "signal":
      return "Decision or signal change";
    case "webhook":
      return t.description ? `Webhook: ${t.description}` : "Webhook";
  }
}

interface Props {
  id: string;
  value: Trigger;
  onChange: (t: Trigger) => void;
}

/** Trigger type plus the fields that type needs. Shared by the create form, the portfolio view and Triggers. */
export function TriggerPicker({ id, value, onChange }: Props) {
  return (
    <div>
      <label className="field" htmlFor={`${id}-type`}>
        Trigger type
        <select id={`${id}-type`} value={value.type} onChange={(e) => onChange(defaultTrigger(e.target.value as Trigger["type"]))}>
          {TRIGGER_TYPES.map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <div style={{ marginTop: 8 }}>
        {value.type === "daily" && (
          <label className="field" htmlFor={`${id}-time`}>
            Run at (local time, after close)
            <input id={`${id}-time`} type="time" value={value.time} onChange={(e) => onChange({ ...value, time: e.target.value })} />
          </label>
        )}
        {value.type === "weekly" && (
          <>
            <label className="field" htmlFor={`${id}-day`}>
              Day
              <select id={`${id}-day`} value={value.day} onChange={(e) => onChange({ ...value, day: e.target.value })}>
                {WEEKDAYS.map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
            </label>
            <label className="field" htmlFor={`${id}-time`}>
              Run at (local time)
              <input id={`${id}-time`} type="time" value={value.time} onChange={(e) => onChange({ ...value, time: e.target.value })} />
            </label>
          </>
        )}
        {value.type === "price" && (
          <label className="field" htmlFor={`${id}-pct`}>
            Move threshold (% in one day)
            <input
              id={`${id}-pct`}
              type="number"
              min="0.1"
              max="100"
              step="0.1"
              value={String(value.pct)}
              onChange={(e) => onChange({ ...value, pct: e.target.value })}
            />
          </label>
        )}
        {value.type === "signal" && (
          <div className="alert alert-warn">Runs when a decision for a holding changes. Needs the decision service, which is not configured.</div>
        )}
        {value.type === "webhook" && (
          <label className="field" htmlFor={`${id}-desc`}>
            Description of the event
            <input
              id={`${id}-desc`}
              value={value.description ?? ""}
              placeholder="e.g. earnings released"
              onChange={(e) => onChange({ ...value, description: e.target.value })}
            />
          </label>
        )}
      </div>
    </div>
  );
}
